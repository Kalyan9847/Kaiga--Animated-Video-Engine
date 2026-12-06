"""Dynamic 3-stage planner: Treatment -> Narration -> Direction.

Nothing here assumes a fixed story shape. The LLM first decides what kind of video the topic/brief needs
(explainer, how-to, comparison, story, myth-vs-fact, ...), how many beats it needs and what each beat is for.
Narration is then written from those beats, and only afterwards are shot cards / props chosen to serve them.
"""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Callable
import httpx
from ollama import ResponseError, chat
from pydantic import BaseModel, ValidationError
from planner.asset_matcher import AssetMatcher, _tokenize
from planner.audio_lock import (
    MOOD_DEFAULT_VOICE,
    _load_ref_audio_input,
    _resolve_ref_text_and_mode,
    normalize_tts_engine,
    synthesize_locked_narration,
)
from planner.guardrails import enforce_direction_guardrails, sanitize_character_palette
from planner.schema import (
    DirectionDraft,
    LockedBeatPlan,
    LockedVideoPlan,
    NarrationDraft,
    ScriptBeat,
    ScriptDraft,
    Treatment,
)

WORDS_PER_SEC = 2.8  # measured spoken pace of the Kokoro voice incl. pauses in earlier renders
BEAT_PAUSE_SEC = 0.20

TREATMENT_SYSTEM_PROMPT = """You are the creative director of a short vertical video (9:16) presented by a recurring anime-style presenter character.
Read the TOPIC and the BRIEF. The BRIEF is the user's own description: follow its facts, requested structure, tone, must-include items and exclusions exactly. If there is no brief, work only from the topic and stay general.

YOU decide the shape of the video. Do not use a template:
- Choose the format that fits (explainer, step-by-step, comparison, myth vs fact, list, timeline, story, announcement...). A story arc, hook, climax or twist is only right if THIS topic needs one. Many good videos are a straight, plain explanation.
- Choose how many beats there are and how long each runs (weight). Only keep a beat if it gives the viewer NEW information.
- purpose: say in your own words what the beat does for the viewer.
- key_point: the specific claim, fact, step or event of that beat. No vague poetry, no filler.
- visual_intent: what the viewer sees while it is said.
- literal_objects: plain object names only (no brackets), max 3, and ONLY include an object if it is genuinely part of key_point. Prefer matching names from DRAWABLE OBJECTS when they fit naturally; NEVER force an unrelated item from DRAWABLE OBJECTS. Use [] when the idea is abstract.
- tone: how the presenter should feel at that beat. Vary it only when the content changes mood.
Facts: use only what the brief states or what is widely established. Never invent statistics, names, dates or quotes; if unsure, stay qualitative.
Output ONLY valid JSON for the Treatment schema. Character palette: warm anime skin (#FFE2C8-like), a contrasting eye colour, dark rich hair."""

NARRATION_SYSTEM_PROMPT = """You write the spoken voice-over for a short video, one line per beat.
- Each line must communicate THAT beat's key_point in clear spoken language, using about the target word count given.
- The lines form ONE continuous narration: connect them naturally, never repeat an earlier line, never contradict the brief.
- Match the voice to the video format (an explainer speaks plainly and directly; a story may be narrated). Do not invent a protagonist, 'she/he' characters, objects, or events that are not in the brief or key points.
- No invented numbers or names. impact_word must be one word that appears exactly in that line.
Output ONLY valid JSON for the NarrationDraft schema."""

DIRECTION_SYSTEM_PROMPT = """You are the shot director. For every beat, choose how it is shown. Output ONLY valid JSON for the DirectionDraft schema.
Shot cards (choose per beat from its purpose and visual_intent; avoid the same card twice in a row; use the whole set when it fits):
- CharacterHookCard: presenter close-up speaking directly to the viewer, emphasis or emotion.
- SlashRevealCard: dynamic reveal of ONE featured object or idea.
- ManhwaWhipCard: fast switch of topic / transition.
- PhysicsDropCard: weight, falling, piling up, collisions, quantity.
- ExplainerDiagramCard: a measurable value, comparison, counter or process; fill gauge_label (1-2 words) and gauge_value.
- SplitMangaPanelCard: contrast, before/after, two things side by side.
Camera moves: dolly_push_in, dolly_pull_out, low_angle_orbit, whip_pan_left, whip_pan_right, dutch_tilt, top_down_drop, static_tension. Vary them; use static_tension only where a calm held moment helps.
Poses: idle, pointing, shocked, arms_crossed, sword_slash, head_tilt. Pick a pose that fits what is said (pointing to explain, arms_crossed to assert, shocked for surprising facts).
prop_query: copy one of the beat's literal_objects, or "none". prop_shader "cel_ink" by default; "realistic_pbr" only for a deliberate real-vs-cartoon contrast."""


def _extract_json_text(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
    return raw


def _call_structured_llm(
    schema_cls: type[BaseModel],
    system_prompt: str,
    user_prompt: str,
    *,
    model: str = "nemotron-3-nano:4b",
    backend: str = "ollama",
    max_retries: int = 2,
    validator: Callable[[BaseModel], None] | None = None,
    accept_last_on_fail: bool = False,
    warnings: list[str] | None = None,
) -> BaseModel:
    schema = schema_cls.model_json_schema()
    prompt_body = user_prompt
    last_err: Exception | None = None
    last_parsed: BaseModel | None = None

    for attempt in range(max_retries + 1):
        if backend == "openai_compat":
            base_url = os.getenv("OPENAI_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
            api_key = os.getenv("OPENAI_API_KEY", "ollama")
            resp = httpx.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0.45 if attempt == 0 else 0.25,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt_body},
                    ],
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": schema_cls.__name__, "strict": True, "schema": schema},
                    },
                },
                timeout=180,
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
        else:
            kwargs = dict(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt_body},
                ],
                format=schema,
                options={
                    "temperature": 0.45 if attempt == 0 else 0.25,
                    "repeat_penalty": 1.2,
                    "num_ctx": 12288,
                    "num_predict": 4096,
                },
            )
            try:
                res = chat(**kwargs, think=False)
            except ResponseError as exc:
                if "think" in str(exc).lower():
                    res = chat(**kwargs)
                else:
                    raise
            raw = res.message.content

        try:
            parsed = schema_cls.model_validate_json(_extract_json_text(raw))
            last_parsed = parsed
            if validator is not None:
                validator(parsed)
            return parsed
        except (ValidationError, ValueError) as exc:
            last_err = exc
            prompt_body = f"{user_prompt}\n\nYour previous answer was rejected. Fix this strictly and answer again:\n{exc}"

    if accept_last_on_fail and last_parsed is not None:
        if warnings is not None:
            warnings.append(f"{schema_cls.__name__}: accepted after retries with issue: {last_err}")
        return last_parsed
    raise RuntimeError(f"{schema_cls.__name__} failed after retries: {last_err}")


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / max(1, len(a | b))


def _duration_rules(duration_sec: int | None) -> tuple[str, int, int]:
    """Returns (prompt text, min_beats, max_beats) without forcing extra beats on concise topics."""
    if duration_sec:
        lo = max(3, min(6, math.ceil(duration_sec / 10.0)))
        hi = max(lo, min(22, int(duration_sec / 2.5)))
        txt = (
            f"TARGET DURATION: about {duration_sec} seconds. Choose the natural number of beats between {lo} and {hi} "
            f"that fits the topic and brief (never pad with filler beats; adjust weight instead)."
        )
        return txt, lo, hi
    txt = (
        "TARGET DURATION: not fixed. Choose target_duration_sec between 20 and 90 seconds based on how much the "
        "topic and brief really need; do not pad. Use between 3 and 16 beats."
    )
    return txt, 3, 16


def _make_treatment_validator(min_beats: int, max_beats: int) -> Callable[[BaseModel], None]:
    def _validate(obj: BaseModel) -> None:
        t: Treatment = obj  # type: ignore[assignment]
        n = len(t.beats)
        if not (min_beats <= n <= max_beats):
            raise ValueError(f"Use between {min_beats} and {max_beats} beats (you used {n}).")
        ids = [b.beat_id for b in t.beats]
        if ids != list(range(1, n + 1)):
            raise ValueError("beat_id values must be 1..N in order.")
        seen: list[set[str]] = []
        for b in t.beats:
            toks = set(_tokenize(b.key_point))
            if any(_jaccard(toks, p) >= 0.7 for p in seen if toks and p):
                raise ValueError(f"Beat {b.beat_id} repeats an earlier key_point; every beat must add new information.")
            seen.append(toks)

    return _validate


def _target_words(treatment: Treatment, duration_sec: int) -> dict[int, int]:
    n = len(treatment.beats)
    total_words = max(n * 5, (duration_sec - BEAT_PAUSE_SEC * n) * WORDS_PER_SEC)
    total_weight = sum(b.weight for b in treatment.beats)
    return {b.beat_id: max(5, round(total_words * b.weight / total_weight)) for b in treatment.beats}


def _make_narration_validator(treatment: Treatment, targets: dict[int, int]) -> Callable[[BaseModel], None]:
    outline = {b.beat_id: b for b in treatment.beats}

    def _validate(obj: BaseModel) -> None:
        d: NarrationDraft = obj  # type: ignore[assignment]
        got = {b.beat_id: b for b in d.beats}
        if set(got) != set(outline):
            raise ValueError(f"Return exactly one line for each beat_id {sorted(outline)}.")
        off_topic: list[int] = []
        wrong_len: list[str] = []
        repeated: list[int] = []
        prev: list[set[str]] = []
        for bid in sorted(outline):
            line = got[bid].narration
            key_tokens = set(_tokenize(outline[bid].key_point + " " + " ".join(outline[bid].literal_objects)))
            line_tokens = set(_tokenize(line))
            if key_tokens and not (key_tokens & line_tokens):
                off_topic.append(bid)
            words = len(line.split())
            if not (0.5 * targets[bid] <= words <= 1.7 * targets[bid]):
                wrong_len.append(f"beat {bid}: {words} words, target ~{targets[bid]}")
            if line_tokens and any(_jaccard(line_tokens, p) >= 0.65 for p in prev):
                repeated.append(bid)
            prev.append(line_tokens)
        if off_topic:
            raise ValueError(f"Beats {off_topic} do not communicate their key_point. Rewrite them to say the key_point.")
        if repeated:
            raise ValueError(f"Beats {repeated} repeat earlier lines. Every line must add new information.")
        if len(wrong_len) > max(1, len(outline) // 4):
            raise ValueError("Word counts are far from target: " + "; ".join(wrong_len))

    return _validate


def _pick_impact_word(narration: str, proposed: str, key_point: str) -> str:
    words = re.findall(r"[A-Za-z0-9%']+", narration)
    lowered = {w.lower(): w for w in words}
    p = re.sub(r"[^A-Za-z0-9%']", "", proposed or "").lower()
    if p and p in lowered:
        return lowered[p]
    key = set(_tokenize(key_point))
    cands = [w for w in words if w.lower() in key] or [w for w in words if len(w) > 3] or words
    return max(cands, key=len) if cands else (words[0] if words else "now")


_DIAGRAM_HINT = re.compile(
    r"\d|percent|compar|versus|\bvs\b|measure|scale|chart|graph|diagram|counter|timeline|process|rate|speed|weight|"
    r"amount|number|how (much|many|fast)|double|triple|half",
    re.I,
)


def _beat_wants_diagram(beat) -> bool:
    return bool(_DIAGRAM_HINT.search(f"{beat.purpose} {beat.key_point} {beat.visual_intent}"))


def plan_and_lock_video(
    topic: str,
    *,
    brief: str = "",
    duration_sec: int | None = None,
    accent_hex: str | None = None,
    model: str = "nemotron-3-nano:4b",
    backend: str = "ollama",
    voice: str | None = None,
    tts_engine: str = "kokoro",
    ref_audio: str | Path | None = None,
    ref_text: str | None = None,
    x_vector_only: bool | None = None,
    tts_model: str | None = None,
    tts_language: str = "English",
    tts_device: str = "auto",
    use_3d_vrm_hook: bool = False,
    work_dir: Path,
) -> LockedVideoPlan:
    """Treatment -> narration -> TTS audio lock -> direction -> asset resolution -> LockedVideoPlan."""
    engine = normalize_tts_engine(tts_engine)
    if engine == "qwen3":
        resolved_ref = ref_audio or os.getenv("QWEN3_TTS_REF_AUDIO", "").strip()
        if not resolved_ref:
            raise ValueError(
                "Qwen3-TTS voice cloning requires --ref-audio path/to/voice.wav (or QWEN3_TTS_REF_AUDIO)."
            )
        # Validate reference audio & transcript upfront before running LLM stages
        _load_ref_audio_input(resolved_ref)
        _resolve_ref_text_and_mode(
            resolved_ref,
            ref_text if ref_text is not None else os.getenv("QWEN3_TTS_REF_TEXT"),
            x_vector_only,
        )

    work_dir.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []
    matcher = AssetMatcher()
    brief = (brief or "").strip()

    # ---- Stage A: free-form treatment -------------------------------------------------------------
    dur_text, min_beats, max_beats = _duration_rules(duration_sec)
    drawable = sorted({i["name"].replace("_", " ") for i in matcher.svg_items + matcher.glb_items})
    treat_prompt = (
        f"TOPIC: {topic}\n\n"
        f"BRIEF (user's own description; follow it):\n{brief if brief else '(none given)'}\n\n"
        f"{dur_text}\n\n"
        f"DRAWABLE OBJECTS the renderer has: {', '.join(drawable)}"
    )
    treatment: Treatment = _call_structured_llm(
        Treatment,
        TREATMENT_SYSTEM_PROMPT,
        treat_prompt,
        model=model,
        backend=backend,
        validator=_make_treatment_validator(min_beats, max_beats),
        max_retries=3,
    )  # type: ignore[assignment]
    target_dur = duration_sec or int(max(20, min(90, treatment.target_duration_sec)))
    (work_dir / "treatment.json").write_text(treatment.model_dump_json(indent=2), encoding="utf-8")

    # ---- Stage B: narration written from the treatment ---------------------------------------------
    targets = _target_words(treatment, target_dur)
    beat_lines = [
        {
            "beat_id": b.beat_id,
            "purpose": b.purpose,
            "key_point": b.key_point,
            "target_words": targets[b.beat_id],
        }
        for b in treatment.beats
    ]
    nar_prompt = (
        f"TOPIC: {topic}\n\nBRIEF:\n{brief if brief else '(none given)'}\n\n"
        f"VIDEO FORMAT: {treatment.video_format}\nSTRUCTURE: {treatment.structure_note}\n"
        f"AUDIENCE/TONE: {treatment.audience_tone or 'general viewers'}\n\n"
        f"BEATS (write one narration line per beat):\n{json.dumps(beat_lines, indent=2)}"
    )
    narration: NarrationDraft = _call_structured_llm(
        NarrationDraft,
        NARRATION_SYSTEM_PROMPT,
        nar_prompt,
        model=model,
        backend=backend,
        validator=_make_narration_validator(treatment, targets),
        max_retries=3,
        accept_last_on_fail=True,
        warnings=warnings,
    )  # type: ignore[assignment]
    lines = {b.beat_id: b for b in narration.beats}
    outline = {b.beat_id: b for b in treatment.beats}

    script = ScriptDraft(
        title=treatment.title,
        bgm_mood=treatment.bgm_mood,
        character=treatment.character,
        beats=[
            ScriptBeat(
                beat_id=bid,
                narration=lines[bid].narration.strip(),
                impact_word=_pick_impact_word(lines[bid].narration, lines[bid].impact_word, outline[bid].key_point),
                emotion=outline[bid].tone,
            )
            for bid in sorted(outline)
        ],
    )

    clean_char = sanitize_character_palette(script.character, topic, accent_override=accent_hex)

    # ---- Deterministic TTS audio lock (Kokoro or Qwen3-TTS voice clone, zero drift) ----------------
    selected_voice = voice or MOOD_DEFAULT_VOICE.get(script.bgm_mood, "am_fenrir")
    narration_wav_path = work_dir / "narration.wav"
    _, actual_dur_sec, total_frames, timed_beats = synthesize_locked_narration(
        [b.model_dump() for b in script.beats],
        narration_wav_path,
        tts_engine=engine,
        voice=selected_voice,
        ref_audio=ref_audio,
        ref_text=ref_text,
        x_vector_only=x_vector_only,
        tts_model=tts_model,
        tts_language=tts_language,
        tts_device=tts_device,
    )

    # ---- Stage C: direction (how each beat is shown) -----------------------------------------------
    dir_beats = [
        {
            "beat_id": b.beat_id,
            "purpose": outline[b.beat_id].purpose,
            "narration": b.narration,
            "visual_intent": outline[b.beat_id].visual_intent,
            "literal_objects": outline[b.beat_id].literal_objects,
            "tone": b.emotion,
        }
        for b in script.beats
    ]
    dir_prompt = (
        f"TOPIC: {topic}\nVIDEO FORMAT: {treatment.video_format}\n"
        f"BEATS ({len(dir_beats)} total; return exactly one ShotDirection per beat_id):\n{json.dumps(dir_beats, indent=2)}"
    )
    direction: DirectionDraft = _call_structured_llm(
        DirectionDraft,
        DIRECTION_SYSTEM_PROMPT,
        dir_prompt,
        model=model,
        backend=backend,
        accept_last_on_fail=True,
        warnings=warnings,
    )  # type: ignore[assignment]

    diagram_ok = {b.beat_id for b in treatment.beats if _beat_wants_diagram(b)}
    guarded_shots = enforce_direction_guardrails(script, direction, diagram_ok_ids=diagram_ok)

    # ---- Asset resolution: props only from the beat's own literal objects --------------------------
    final_beats: list[LockedBeatPlan] = []
    report_beats: list[dict] = []
    used_paths: set[str] = set()
    flash_count = 0
    for idx, (tb, sd) in enumerate(zip(timed_beats, guarded_shots)):
        ob = outline[tb["beat_id"]]
        prefer_kind = "glb" if sd.prop_shader == "realistic_pbr" else "auto"
        # Ground props strictly against what is actually claimed & spoken (never hallucinated visual_intent)
        evidence = f"{tb['narration']} {ob.key_point}"
        clean_objects = [o.strip("[]()\"' ") for o in ob.literal_objects if o.strip("[]()\"' ")]
        prop_path, prop_kind, matched = matcher.resolve_objects(
            clean_objects, prefer_kind=prefer_kind, used_paths=used_paths, evidence_text=evidence
        )
        if prop_path:
            used_paths.add(prop_path)
        unmatched = [o for o in clean_objects if o != matched]

        want_flash = tb["emotion"] in ("shocked", "angry") and flash_count < 3
        if want_flash:
            flash_count += 1

        final_beats.append(
            LockedBeatPlan(
                beat_id=tb["beat_id"],
                narration=tb["narration"],
                impact_word=tb["impact_word"],
                emotion=tb["emotion"],
                shot_card=sd.shot_card,
                camera_move=sd.camera_move,
                pose=sd.pose,
                prop_query=matched or "none",
                prop_path=prop_path,
                prop_kind=prop_kind,
                prop_shader=sd.prop_shader,
                physics_preset=sd.physics_preset,
                sfx_cue=sd.sfx_cue,
                jp_sfx=sd.jp_sfx,
                gauge_label=sd.gauge_label,
                gauge_value=sd.gauge_value,
                use_3d_vrm=bool(use_3d_vrm_hook and idx == 0),
                start_sec=tb["start_sec"],
                end_sec=tb["end_sec"],
                start_frame=tb["start_frame"],
                end_frame=tb["end_frame"],
                impact_word_frame=tb["impact_word_frame"],
                impact_flash=want_flash,
                transition_whip=(idx > 0 and (sd.shot_card == "ManhwaWhipCard" or tb["emotion"] in ("shocked", "excited"))),
                slash_arc=(sd.shot_card == "SlashRevealCard"),
                words=tb["words"],
                visemes=tb["visemes"],
            )
        )
        report_beats.append(
            {
                "beat_id": tb["beat_id"],
                "purpose": ob.purpose,
                "key_point": ob.key_point,
                "visual_intent": ob.visual_intent,
                "narration": tb["narration"],
                "target_words": targets[tb["beat_id"]],
                "actual_words": len(tb["narration"].split()),
                "shot_card": sd.shot_card,
                "prop": prop_path or None,
                "requested_objects": ob.literal_objects,
                "objects_without_asset": unmatched,
            }
        )

    plan = LockedVideoPlan(
        topic=topic,
        title=script.title.upper(),
        style="kamishibai_paper",
        bgm_mood=script.bgm_mood,
        bgm_path=matcher.resolve_bgm(script.bgm_mood),
        accent_hex=clean_char.accent_hex,
        fps=24,
        width=1080,
        height=1920,
        total_frames=total_frames,
        duration_sec=actual_dur_sec,
        narration_wav=str(narration_wav_path),
        character=clean_char,
        beats=final_beats,
        video_format=treatment.video_format,
        structure_note=treatment.structure_note,
    )

    (work_dir / "plan_report.json").write_text(
        json.dumps(
            {
                "topic": topic,
                "brief_given": bool(brief),
                "tts_engine": engine,
                "video_format": treatment.video_format,
                "structure_note": treatment.structure_note,
                "target_duration_sec": target_dur,
                "actual_duration_sec": actual_dur_sec,
                "warnings": warnings,
                "beats": report_beats,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (work_dir / "locked_plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    return plan
