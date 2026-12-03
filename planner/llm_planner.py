from __future__ import annotations

import json
import os
from pathlib import Path
import httpx
from ollama import ResponseError, chat
from pydantic import BaseModel, ValidationError
from planner.asset_matcher import AssetMatcher, _tokenize
from planner.audio_lock import MOOD_DEFAULT_VOICE, synthesize_locked_narration
from planner.guardrails import (
    enforce_direction_guardrails,
    enrich_script_emotions,
    sanitize_character_palette,
)
from planner.schema import (
    DirectionDraft,
    LockedBeatPlan,
    LockedVideoPlan,
    ScriptDraft,
)

SCRIPT_SYSTEM_PROMPT = """You are a viral short-form anime director and scriptwriter.
Given a topic and target duration, output ONLY valid JSON matching ScriptDraft.
Story & Acting Rules:
- Follow a clear 3-act arc: immediate Hook in Beat 1 -> escalating concrete physical consequences -> dramatic climax turn -> bookend Ending that echoes the opening.
- Every beat MUST describe a concrete, visible physical scene or object (NOT vague abstract poetry).
- Each beat's narration MUST be 11 to 17 spoken words (~3.5s when read aloud): complete, vivid, punchy sentences.
- Vary emotion across beats (shocked, excited, angry, sad, smug, neutral) so the character visibly reacts — NEVER leave every beat neutral.
- Pick 1 vivid impact_word that appears verbatim in that beat's narration.
- Keep title to 2-4 uppercase words.
- Choose cohesive character palette hex codes (skin_hex warm anime peach like #FFE2C8, vivid contrasting eye_hex like #2563EB or #E11D48, dark/rich hair_hex)."""

DIRECTION_SYSTEM_PROMPT = """You are an anime short-form shot director.
For every beat in the provided script, output ONLY valid JSON matching DirectionDraft.
Shot Card Purpose (never repeat the same shot_card twice in a row; balance all cards):
- CharacterHookCard: tight emotional close-up (always use for beat 1, optional bookend finale)
- SlashRevealCard: dynamic anime pose + slash smear + foreground hero prop reveal
- ManhwaWhipCard: sharp multi-plane framing + radial whip-pan transition on sudden turns
- PhysicsDropCard: falling 3D blocks / gravity cascade for weight, crashing, or swarm beats
- ExplainerDiagramCard: ONLY for beats with numbers, percentages, timers, or scale (max 2-3 per video; fill gauge_label & gauge_value)
- SplitMangaPanelCard: diagonal split manga panels for tension, reactions, or environmental contrast
Available Camera Moves (vary every beat; include one static_tension hold before the climax): dolly_push_in, dolly_pull_out, low_angle_orbit, whip_pan_left, whip_pan_right, dutch_tilt, top_down_drop, static_tension.
Available Poses: idle, pointing, shocked, arms_crossed, sword_slash, head_tilt.
Prop Rules (STRICT):
- Pick prop_query ONLY from the provided AVAILABLE PROPS list that LITERALLY matches an object or concept mentioned in THAT beat's narration — otherwise output "none" so the character reaction carries the frame.
- NEVER invent unrelated objects and NEVER repeat the same prop_query across different beats.
- Use prop_shader="realistic_pbr" sparingly on SlashRevealCard contrast reveals; otherwise "cel_ink"."""


def _call_structured_llm(
    schema_cls: type[BaseModel],
    system_prompt: str,
    user_prompt: str,
    *,
    model: str = "nemotron-3-nano:4b",
    backend: str = "ollama",
    max_retries: int = 2,
) -> BaseModel:
    schema = schema_cls.model_json_schema()
    prompt_body = user_prompt
    last_err: Exception | None = None

    for attempt in range(max_retries + 1):
        if backend == "openai_compat":
            base_url = os.getenv("OPENAI_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
            api_key = os.getenv("OPENAI_API_KEY", "ollama")
            resp = httpx.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0.25 if attempt == 0 else 0.1,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt_body},
                    ],
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": schema_cls.__name__,
                            "strict": True,
                            "schema": schema,
                        },
                    },
                },
                timeout=120,
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"].strip()
        else:
            kwargs = dict(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt_body},
                ],
                format=schema,
                options={
                    "temperature": 0.42 if attempt == 0 else 0.25,
                    "repeat_penalty": 1.28,
                    "num_ctx": 8192,
                    "num_predict": 3072,
                },
            )
            try:
                res = chat(**kwargs, think=False)
            except ResponseError as exc:
                if "think" in str(exc).lower():
                    res = chat(**kwargs)
                else:
                    raise
            raw = res.message.content.strip()

        try:
            parsed = schema_cls.model_validate_json(raw)
            if isinstance(parsed, ScriptDraft):
                seen_norm: list[set[str]] = []
                dup_ids: list[int] = []
                for b in parsed.beats:
                    toks = set(_tokenize(b.narration))
                    if toks and any(len(toks & prev) / max(1, len(toks | prev)) >= 0.65 for prev in seen_norm):
                        dup_ids.append(b.beat_id)
                    seen_norm.append(toks)
                if len(dup_ids) >= 2:
                    raise ValueError(
                        f"Beats {dup_ids} repeat earlier narration lines. Rewrite every beat with a brand-new concrete event."
                    )
            return parsed
        except (ValidationError, ValueError) as exc:
            last_err = exc
            prompt_body = f"{user_prompt}\n\nFix validation error strictly:\n{exc}"

    raise RuntimeError(f"{schema_cls.__name__} failed after retries: {last_err}")


def plan_and_lock_video(
    topic: str,
    *,
    duration_sec: int = 60,
    accent_hex: str | None = None,
    model: str = "nemotron-3-nano:4b",
    backend: str = "ollama",
    voice: str | None = None,
    use_3d_vrm_hook: bool = False,
    work_dir: Path,
) -> LockedVideoPlan:
    """Runs 2-pass Small-LLM Director -> Kokoro Audio Lock -> Guardrails -> LockedVideoPlan."""
    target_beats = max(4, min(20, round(duration_sec / 3.4)))

    # Micro-Call 1: Scriptwriter
    script_prompt = (
        f"TOPIC: {topic}\n"
        f"TARGET DURATION: {duration_sec} seconds (~{target_beats} beats).\n"
        f"Write exactly {target_beats} vivid beats (beat_id 1..{target_beats}), each 11-17 words (~3.5s each), and a character palette."
    )
    script: ScriptDraft = _call_structured_llm(
        ScriptDraft,
        SCRIPT_SYSTEM_PROMPT,
        script_prompt,
        model=model,
        backend=backend,
    )  # type: ignore[assignment]

    script = enrich_script_emotions(script)
    clean_char = sanitize_character_palette(script.character, topic, accent_override=accent_hex)
    resolved_accent = clean_char.accent_hex

    # Deterministic Kokoro Audio Lock (zero drift)
    selected_voice = voice or MOOD_DEFAULT_VOICE.get(script.bgm_mood, "am_fenrir")
    narration_wav_path = work_dir / "narration.wav"
    _, actual_dur_sec, total_frames, timed_beats = synthesize_locked_narration(
        [b.model_dump() for b in script.beats],
        narration_wav_path,
        voice=selected_voice,
    )

    matcher = AssetMatcher()
    all_script_text = topic + " " + " ".join(b["narration"] for b in timed_beats)
    available_candidates = matcher.suggest_candidates(all_script_text, limit=32)

    # Micro-Call 2: Shot & Asset Picker
    beat_summary = [
        {
            "beat_id": b["beat_id"],
            "narration": b["narration"],
            "impact_word": b["impact_word"],
            "emotion": b["emotion"],
        }
        for b in timed_beats
    ]
    dir_prompt = (
        f"TOPIC: {topic}\n"
        f"AVAILABLE PROPS RELEVANT TO THIS SCRIPT (pick ONLY from these or 'none', never repeat): "
        f"{', '.join(available_candidates) if available_candidates else 'none'}\n"
        f"BEATS ({len(beat_summary)} total — return exactly one ShotDirection per beat_id):\n"
        f"{json.dumps(beat_summary, indent=2)}"
    )
    direction: DirectionDraft = _call_structured_llm(
        DirectionDraft,
        DIRECTION_SYSTEM_PROMPT,
        dir_prompt,
        model=model,
        backend=backend,
    )  # type: ignore[assignment]

    guarded_shots = enforce_direction_guardrails(script, direction)

    final_beats: list[LockedBeatPlan] = []
    used_paths: set[str] = set()
    flash_count = 0
    for idx, (tb, sd) in enumerate(zip(timed_beats, guarded_shots)):
        prefer_kind = "glb" if sd.prop_shader == "realistic_pbr" else "auto"

        # Ground prop strictly in the beat's narration so small LLMs cannot hallucinate unrelated props
        nar_tokens = set(_tokenize(tb["narration"]))
        query_tokens = set(_tokenize(sd.prop_query))
        query_overlaps_narration = bool(nar_tokens & query_tokens)

        prop_path, prop_kind = "", "none"
        if sd.prop_query.strip().lower() not in ("", "none", "null"):
            if query_overlaps_narration:
                prop_path, prop_kind = matcher.resolve_prop(
                    sd.prop_query,
                    prefer_kind=prefer_kind,
                    narration=tb["narration"],
                    used_paths=used_paths,
                )
            else:
                # Try matching directly from the spoken narration first; only accept LLM query if narration has no match AND query is an exact catalog hit
                prop_path, prop_kind = matcher.resolve_prop(
                    tb["narration"],
                    prefer_kind=prefer_kind,
                    used_paths=used_paths,
                )
                if prop_kind == "none":
                    cand_path, cand_kind = matcher.resolve_prop(
                        sd.prop_query,
                        prefer_kind=prefer_kind,
                        used_paths=used_paths,
                    )
                    # Only accept non-overlapping LLM query if it's relevant to the overall topic
                    if cand_kind != "none" and (set(_tokenize(topic)) & query_tokens):
                        prop_path, prop_kind = cand_path, cand_kind
        else:
            # Even if LLM left prop_query="none", allow concrete narration nouns on prop-focused cards
            if sd.shot_card in ("SlashRevealCard", "SplitMangaPanelCard"):
                prop_path, prop_kind = matcher.resolve_prop(
                    tb["narration"],
                    prefer_kind=prefer_kind,
                    used_paths=used_paths,
                )

        if prop_path:
            used_paths.add(prop_path)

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
                prop_query=sd.prop_query,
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

    plan = LockedVideoPlan(
        topic=topic,
        title=script.title.upper(),
        style="kamishibai_paper",
        bgm_mood=script.bgm_mood,
        bgm_path=matcher.resolve_bgm(script.bgm_mood),
        accent_hex=resolved_accent,
        fps=24,
        width=1080,
        height=1920,
        total_frames=total_frames,
        duration_sec=actual_dur_sec,
        narration_wav=str(narration_wav_path),
        character=clean_char,
        beats=final_beats,
    )

    locked_path = work_dir / "locked_plan.json"
    locked_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    return plan
