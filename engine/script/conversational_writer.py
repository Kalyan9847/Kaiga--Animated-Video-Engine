"""Two-pass conversational scriptwriter & scene stager tuned for fast 3.8B-4B Ollama models (and external MCP AIs)."""

from __future__ import annotations

import json
import os
import re
from typing import Literal
import httpx
from ollama import ResponseError, chat
from pydantic import BaseModel, Field, ValidationError
from engine.schema_v2 import (
    BackgroundPresetV2,
    BackgroundSpec,
    CameraMoveV2,
    CameraSpec,
    CharacterAction,
    EmotionV2,
    GestureV2,
    MotionGraphicPrimitive,
    SceneBeatV2,
    SfxEvent,
    StagedProp,
)
from engine.script.linter import (
    extract_key_brief_terms,
    lint_script_beats,
    pick_clean_impact_word,
    strip_display_markup,
)

DEFAULT_FAST_MODEL = "nemotron-3-nano:4b"

OUTLINE_PROMPT = """You plan short, engaging, informative videos for everyday viewers.
Read the TOPIC and BRIEF. Never invent statistics or fake studies, and include every key concept from the BRIEF.

Follow a clear 4-step chronological arc across 6 to 9 beats:
1. Hook (Beat 1, pace "snappy"): relatable everyday moment or question (6-9 spoken words).
2. Mechanism / Why It Happens (Beats 2-4, mix "normal" and "breathe_hold"): explain every core cause from the BRIEF in logical cause-and-effect order BEFORE giving any fix.
3. Practical Fix / Actionable Solution (Beats 5-7, "normal"): concrete steps the viewer can try.
4. Uplifting Close (Final Beat, "snappy" or "breathe_hold"): upbeat benefit or clear takeaway.

Pick an ideal background setting name per beat from:
bedroom_morning_sun, cafe_counter, neural_synapse_lab, office_2pm_slump, morning_terrace, city_skyline, chalkboard_studio, blueprint_grid, nature_horizon, cosmos_nebula, abstract_kinetic_mesh, kamishibai_diorama, retro_grid_80s, cozy_library, kitchen_counter, minimal_gradient.

Choose at least 4 DIFFERENT backgrounds across the video so scenes evolve naturally with the story.
Title must be 2 to 5 catchy uppercase words with zero repeated words.
Output ONLY valid JSON matching the schema."""

CONVERSATIONAL_REWRITE_PROMPT = """You turn video outlines into warm, friendly, natural spoken narration—like a smart friend explaining something interesting out loud.

STRICT VOICE RULES (for Kokoro TTS):
1. Sound conversational! Use everyday contractions (you're, don't, that's, here's, it's, won't) and direct second-person ("you").
2. Short breath clauses: max 12-14 words between commas, periods, or ellipses. Put spaces around em-dashes like "this — and that".
3. NO robotic textbook phrasing ("furthermore", "consequently", "guaranteed by", "throughout the day") and NO abrupt sound-effect prefixes like "alarm siren—".
4. NEVER write camera/visual directions aloud ("title card", "close-up", "we see", "cut to").
5. Spell out numbers & times for speech while keeping display formatting inside [[spoken|display]]!
   Example: "Wait [[sixty to ninety minutes|60-90 min]] after waking up, then watch that [[two P M|2 PM]] crash vanish."
6. Respect each beat's target word count so pacing alternates naturally between snappy punches and calm explanations.

GOOD vs BAD examples:
BAD: "[[alarm siren|siren]]—grab coffee, then hit that 2 PM wall."
GOOD: "Your alarm goes off, you grab coffee fast, then crash hard at [[two P M|2 PM]]."

BAD: "The shield is gone and the crash begins as unblocked adenosine floods your system hours later."
GOOD: "Then hours later, the caffeine wears off — and all that trapped adenosine hits your brain at once."

Output ONLY valid JSON matching the schema."""

STAGING_PROMPT = """You direct visuals, body language, props, and motion graphics for each spoken beat.
Pick visuals that DIRECTLY illustrate what the host is saying:
- NEVER pick sword_slash unless there is literally a sword or blade fight in the beat!
- VARY stance & gestures across every beat (do NOT repeat left_third + palm_present on every beat!):
  * Use stance "left_third" when props appear on the right, "right_third" when props appear on the left, "centered" or "lean_in" for direct viewer takeaways, and "close_bust" for key reveals.
  * Alternate gestures: wave_hi (greeting/hook), point_prop (explaining prop), count_fingers (numbers/steps), think_chin / shrug_confused (questions/confusion), hands_up_shock (surprising twist), slump_tired (fatigue/slump), sip_cup (drinks), thumbs_up (positive fix/close).
- Match emotion to the beat's actual meaning (a helpful closing tip MUST be "confident" or "warm", NEVER "frustrated" or "tired"!).
- Use motion_graphic on informative beats (progress_meter, stat_counter, split_compare, timeline_bar, bullet_checklist) with exact values matching the narration.
- Suggest 1-2 concrete visual props per beat ONLY from DRAWABLE OBJECTS when relevant.
Output ONLY valid JSON matching the schema."""


class OutlineBeatDraft(BaseModel):
    beat_id: int = Field(..., ge=1, le=20)
    role: str = Field(..., min_length=3, max_length=80)
    fact_or_idea: str = Field(..., min_length=6, max_length=220)
    pace: Literal["snappy", "normal", "breathe_hold"] = "normal"
    background_preset: BackgroundPresetV2 = "minimal_gradient"
    time_of_day: Literal["dawn", "morning", "noon", "afternoon", "sunset", "night", "studio"] = "studio"
    visual_objects: list[str] = Field(default_factory=list, max_length=3)


class BeatPlanDraft(BaseModel):
    title: str = Field(..., min_length=3, max_length=60)
    target_duration_sec: int = Field(45, ge=20, le=90)
    beats: list[OutlineBeatDraft] = Field(..., min_length=4, max_length=14)


class ConversationalBeatLine(BaseModel):
    beat_id: int = Field(..., ge=1, le=20)
    narration: str = Field(..., min_length=6, max_length=280)
    impact_word: str = Field(..., min_length=1, max_length=32)


class ConversationalScriptDraft(BaseModel):
    beats: list[ConversationalBeatLine] = Field(..., min_length=4, max_length=14)


class BeatStageItem(BaseModel):
    beat_id: int = Field(..., ge=1, le=20)
    stance: Literal["centered", "left_third", "right_third", "close_bust", "lean_in"] = "left_third"
    gesture_start: GestureV2 = "relaxed_idle"
    gesture_end: GestureV2 = "palm_present"
    emotion_start: EmotionV2 = "warm"
    emotion_end: EmotionV2 = "curious"
    camera_move: CameraMoveV2 = "push_in_slow"
    prop_queries: list[str] = Field(default_factory=list, max_length=3)
    graphic_kind: Literal[
        "none",
        "progress_meter",
        "stat_counter",
        "split_compare",
        "timeline_bar",
        "callout_card",
        "bullet_checklist",
    ] = "none"
    graphic_title: str = ""
    graphic_value: float = 0.0
    graphic_max: float = 100.0
    graphic_unit: str = "%"
    graphic_items: list[str] = Field(default_factory=list, max_length=4)
    sfx_cue: Literal[
        "none",
        "pop_soft",
        "whoosh_air",
        "chime_idea",
        "impact_soft",
        "alarm_tick",
        "pour_cup",
        "paper_slide",
        "sparkle_up",
    ] = "pop_soft"
    transition_in: Literal["cut", "whip_blur", "slide_wipe", "iris_pop", "cross_dissolve"] = "cut"


class SceneStagingDraft(BaseModel):
    shots: list[BeatStageItem] = Field(..., min_length=4, max_length=14)


def _extract_json(raw: str) -> str:
    txt = (raw or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.S).strip()
    return txt


def _call_small_llm(
    schema_cls: type[BaseModel],
    system_prompt: str,
    user_prompt: str,
    *,
    model: str = DEFAULT_FAST_MODEL,
    backend: str = "ollama",
    max_retries: int = 2,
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
                timeout=120,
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
                    "repeat_penalty": 1.15,
                    "num_ctx": 8192,
                    "num_predict": 2048,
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
            parsed = schema_cls.model_validate_json(_extract_json(raw))
            last_parsed = parsed
            return parsed
        except (ValidationError, ValueError) as exc:
            last_err = exc
            prompt_body = f"{user_prompt}\n\nFix validation error strictly:\n{exc}"

    if last_parsed is not None:
        return last_parsed
    raise RuntimeError(f"{schema_cls.__name__} failed on {model}: {last_err}")


def _pace_word_target(pace: str) -> int:
    if pace == "snappy":
        return 8
    if pace == "breathe_hold":
        return 13
    return 15


def clean_title(raw_title: str) -> str:
    """Removes adjacent duplicate words and keeps banner titles crisp (2-5 words)."""
    words = [w for w in re.sub(r"\s+", " ", (raw_title or "").strip()).split() if w]
    deduped: list[str] = []
    for w in words:
        if not deduped or w.lower() != deduped[-1].lower():
            deduped.append(w)
    if len(deduped) > 5:
        deduped = deduped[:5]
    return " ".join(deduped) or "QUICK EXPLAINER"


def _polish_conversational_line(raw: str) -> str:
    """Deterministic cleanup removing residual essay stiffness & ensuring clean TTS punctuation."""
    txt = re.sub(r"\s+", " ", (raw or "").strip())
    txt = txt.replace("’", "'")
    # Collapse spurious tokenizer spaces inside contractions ("doesn' t" -> "doesn't") & prefixes ("un- cleared" -> "un-cleared")
    txt = re.sub(r"\b([A-Za-z]+)'\s+(t|re|s|ll|ve|d|m)\b", r"\1'\2", txt, flags=re.I)
    txt = re.sub(r"\b(un|re|non|pre|anti|post|co)\s*-\s+([a-z])", r"\1-\2", txt, flags=re.I)
    # Strip abrupt SFX openers like "[[alarm siren|siren]]—" at sentence start
    txt = re.sub(r"^\[\[[^\]]+\]\]\s*[—\-]+\s*", "", txt)
    txt = re.sub(r"^(?:alarm siren|sfx|sound)\s*[—\-:]+\s*", "", txt, flags=re.I)
    txt = re.sub(r"\s*—+\s*", " — ", txt)
    replacements = (
        (r"\bdo not\b", "don't"),
        (r"\bdoes not\b", "doesn't"),
        (r"\bcannot\b", "can't"),
        (r"\byou are\b", "you're"),
        (r"\bit is\b", "it's"),
        (r"\bthat is\b", "that's"),
        (r"\bwill not\b", "won't"),
        (r"\bguaranteed by\b", "simply by"),
    )
    for pat, rep in replacements:
        txt = re.sub(pat, rep, txt, flags=re.I)
    # Remove accidental stage directions in parentheses/brackets (preserving [[spoken|display]])
    txt = re.sub(r"\((?:cut|zoom|camera|title|sfx|pause)[^)]*\)", "", txt, flags=re.I).strip()
    if txt:
        txt = txt[0].upper() + txt[1:] if len(txt) > 1 and txt[0].islower() else txt
        if txt[-1] not in ".!?":
            txt += "."
    return txt


def draft_conversational_script(
    topic: str,
    *,
    brief: str = "",
    duration_sec: int = 45,
    persona_name: str = "the host",
    model: str = DEFAULT_FAST_MODEL,
    backend: str = "ollama",
) -> tuple[BeatPlanDraft, list[ConversationalBeatLine], dict]:
    """Runs Pass 1 (variable-pace outline) + Pass 2 (conversational rewrite + lint repair)."""
    must_terms = extract_key_brief_terms(brief)
    terms_note = f"\nMUST INCLUDE CONCEPTS FROM BRIEF: {', '.join(must_terms)}" if must_terms else ""

    outline_user = (
        f"TOPIC: {topic}\n"
        f"TARGET DURATION: ~{duration_sec} seconds (7-9 beats recommended).\n"
        f"BRIEF:\n{brief.strip() if brief.strip() else '(none given)'}"
        f"{terms_note}"
    )
    outline: BeatPlanDraft = _call_small_llm(
        BeatPlanDraft, OUTLINE_PROMPT, outline_user, model=model, backend=backend
    )  # type: ignore[assignment]

    # Normalize beat IDs sequentially 1..N and enforce >= 4 distinct visual scenes without consecutive repeats
    bg_cycle: list[BackgroundPresetV2] = [
        "morning_terrace",
        "neural_synapse_lab",
        "chalkboard_studio",
        "nature_horizon",
        "blueprint_grid",
        "cozy_library",
    ]
    used_bgs: set[str] = set()
    prev_bg: str | None = None
    normalized_beats: list[OutlineBeatDraft] = []
    for i, b in enumerate(outline.beats, start=1):
        bg = b.background_preset
        if bg == prev_bg or (len(used_bgs) < 4 and i > 1 and bg in used_bgs):
            bg = next((cand for cand in bg_cycle if cand != prev_bg and cand not in used_bgs), None) or next(
                (cand for cand in bg_cycle if cand != prev_bg), bg
            )
        used_bgs.add(bg)
        prev_bg = bg
        normalized_beats.append(b.model_copy(update={"beat_id": i, "background_preset": bg}))
    outline = outline.model_copy(update={"beats": normalized_beats})

    beat_specs = [
        {
            "beat_id": b.beat_id,
            "role": b.role,
            "fact_or_idea": b.fact_or_idea,
            "pace": b.pace,
            "target_words": _pace_word_target(b.pace),
        }
        for b in outline.beats
    ]
    rewrite_user = (
        f"HOST NAME: {persona_name}\nTOPIC: {topic}\n"
        f"BRIEF:\n{brief.strip() if brief.strip() else '(general informative explanation)'}\n"
        f"BEATS:\n{json.dumps(beat_specs, indent=2)}"
    )
    rewritten: ConversationalScriptDraft = _call_small_llm(
        ConversationalScriptDraft,
        CONVERSATIONAL_REWRITE_PROMPT,
        rewrite_user,
        model=model,
        backend=backend,
    )  # type: ignore[assignment]

    by_id = {b.beat_id: b for b in rewritten.beats}
    lines: list[ConversationalBeatLine] = []
    for ob in outline.beats:
        raw_line = by_id.get(ob.beat_id)
        nar = _polish_conversational_line(raw_line.narration if raw_line else ob.fact_or_idea)
        imp = pick_clean_impact_word(nar, raw_line.impact_word if raw_line else "")
        lines.append(ConversationalBeatLine(beat_id=ob.beat_id, narration=nar, impact_word=imp))

    # Run conversational lint check; retry once with targeted repair if errors found
    lint_payload = [{"beat_id": l.beat_id, "narration": l.narration, "impact_word": l.impact_word} for l in lines]
    report = lint_script_beats(lint_payload, brief=brief)
    if not report.passed or report.missing_brief_terms:
        fix_notes = "; ".join(f"Beat {x.beat_id}: {x.message}" for x in report.issues)
        missing_note = (
            f"\nREQUIRED MISSING CONCEPTS TO WEAVE NATURALLY INTO EXPLANATION BEATS: {', '.join(report.missing_brief_terms)}"
            if report.missing_brief_terms
            else ""
        )
        repair_prompt = f"{rewrite_user}\n\nFix these exact issues in the script:\n{fix_notes}{missing_note}"
        repaired: ConversationalScriptDraft = _call_small_llm(
            ConversationalScriptDraft,
            CONVERSATIONAL_REWRITE_PROMPT,
            repair_prompt,
            model=model,
            backend=backend,
            max_retries=1,
        )  # type: ignore[assignment]
        r_by_id = {b.beat_id: b for b in repaired.beats}
        new_lines: list[ConversationalBeatLine] = []
        for ob in outline.beats:
            cand = r_by_id.get(ob.beat_id)
            nar = _polish_conversational_line(cand.narration if cand else next(l.narration for l in lines if l.beat_id == ob.beat_id))
            imp = pick_clean_impact_word(nar, cand.impact_word if cand else "")
            new_lines.append(ConversationalBeatLine(beat_id=ob.beat_id, narration=nar, impact_word=imp))
        lines = new_lines
        report = lint_script_beats(
            [{"beat_id": l.beat_id, "narration": l.narration, "impact_word": l.impact_word} for l in lines],
            brief=brief,
        )

    lint_dict = {
        "passed": report.passed,
        "contractions": report.contractions_count,
        "avg_clause_words": report.avg_clause_words,
        "covered_brief_terms": report.covered_brief_terms,
        "missing_brief_terms": report.missing_brief_terms,
        "issues": [{"beat_id": i.beat_id, "code": i.code, "severity": i.severity, "message": i.message} for i in report.issues],
    }
    return outline, lines, lint_dict


def _ambient_for_bg(bg_id: str) -> Literal[
    "none", "sunbeams_drift", "floating_particles", "steam_rise", "rain_streaks", "neural_pulses", "cloud_pan", "grid_scroll"
]:
    if bg_id in ("bedroom_morning_sun", "morning_terrace"):
        return "sunbeams_drift"
    if bg_id in ("cafe_counter", "kitchen_counter"):
        return "steam_rise"
    if bg_id in ("neural_synapse_lab",):
        return "neural_pulses"
    if bg_id in ("nature_horizon", "city_skyline"):
        return "cloud_pan"
    if bg_id in ("blueprint_grid", "retro_grid_80s"):
        return "grid_scroll"
    return "floating_particles"


def _contextual_gestures_and_emotions(
    idx: int,
    total: int,
    spoken_low: str,
    role_low: str,
    has_props: bool,
    prev_end_gesture: GestureV2 | None,
) -> tuple[GestureV2, GestureV2, EmotionV2, EmotionV2]:
    """Selects context-appropriate gestures & emotions when small LLMs repeat defaults."""
    if idx == 0:
        g_start, g_end = "wave_hi", ("point_prop" if has_props else "palm_present")
        e_start, e_end = "warm", "curious"
    elif idx == total - 1:
        g_start, g_end = "palm_present", "thumbs_up"
        e_start, e_end = "confident", "excited"
    elif any(k in spoken_low or k in role_low for k in ("crash", "slump", "sleepy", "tired", "wall", "drain", "exhaust")) and "no crash" not in spoken_low and "not tired" not in spoken_low:
        g_start, g_end = "palm_present", "slump_tired"
        e_start, e_end = "curious", "tired"
    elif any(k in spoken_low or k in role_low for k in ("sip", "coffee", "drink", "cup", "water", "tea")):
        g_start, g_end = "relaxed_idle", "sip_cup"
        e_start, e_end = "warm", "curious"
    elif any(k in spoken_low for k in ("minute", "hour", "two p m", "sixty", "ninety", "first", "second", "step", "percent")):
        g_start, g_end = "palm_present", "count_fingers"
        e_start, e_end = "curious", "confident"
    elif any(k in spoken_low or k in role_low for k in ("flood", "sudden", "shock", "sway", "collapse", "spike", "bang", "hit")):
        g_start, g_end = "think_chin", "hands_up_shock"
        e_start, e_end = "curious", "surprised"
    elif any(k in spoken_low for k in ("why", "wait", "block", "without", "secret", "trap", "mistake")):
        g_start, g_end = "think_chin", "shrug_confused"
        e_start, e_end = "curious", "skeptical"
    elif has_props:
        g_start, g_end = "relaxed_idle", "point_prop"
        e_start, e_end = "warm", "confident"
    else:
        g_start, g_end = "think_chin", "palm_present"
        e_start, e_end = "warm", "curious"

    if g_end == prev_end_gesture:
        fallback_cycle: list[GestureV2] = [
            "point_prop" if has_props else "count_fingers",
            "think_chin",
            "shrug_confused",
            "hands_up_shock",
            "palm_present",
        ]
        g_end = next((g for g in fallback_cycle if g != prev_end_gesture), "count_fingers")
    return g_start, g_end, e_start, e_end


def _contextual_motion_graphic(
    idx: int,
    total: int,
    spoken: str,
    display_text: str,
    impact_word: str,
    st: BeatStageItem,
    used_kinds: list[str],
) -> MotionGraphicPrimitive:
    """Builds an accurate motion graphic overlay, upgrading small-LLM all-'none' outputs cleanly."""
    if st.graphic_kind != "none":
        mg = MotionGraphicPrimitive(
            kind=st.graphic_kind,
            title=st.graphic_title or impact_word.upper(),
            value=st.graphic_value,
            max_value=st.graphic_max if st.graphic_max > 0 else 100.0,
            unit=st.graphic_unit or "%",
            items=st.graphic_items,
            position="top_card",
        )
        if mg.kind == "split_compare" and not mg.left_label:
            mg.left_label = "Before"
            mg.right_label = "After"
        return mg

    # Beat 1 uses topBanner title pill; limit automatic cards to beats 2..N-1 & max 3 per short
    if idx == 0 or len(used_kinds) >= 3:
        return MotionGraphicPrimitive(kind="none")

    low = spoken.lower()
    # 1. Numeric/duration beats -> timeline_bar or stat_counter
    num_match = re.search(r"\b(\d+(?:-\d+)?)\s*(min|minutes|hours|%|percent)?", display_text.lower())
    if num_match and "timeline_bar" not in used_kinds and any(k in low for k in ("minute", "wait", "after", "window", "hour", "before")):
        used_kinds.append("timeline_bar")
        return MotionGraphicPrimitive(
            kind="timeline_bar",
            title="OPTIMAL TIMING",
            items=["Wake Up", num_match.group(0).upper(), "Steady Focus"],
            position="top_card",
        )
    if num_match and "stat_counter" not in used_kinds:
        val_part = float(num_match.group(1).split("-")[-1])
        unit = f" {num_match.group(2)}" if num_match.group(2) else ("%" if "%" in display_text else "")
        used_kinds.append("stat_counter")
        return MotionGraphicPrimitive(
            kind="stat_counter",
            title=impact_word.upper(),
            value=val_part,
            max_value=max(100.0, val_part),
            unit=unit,
            position="top_card",
        )

    # 2. Cause/contrast beats -> split_compare or progress_meter
    if any(k in low for k in ("block", "instead", "without", "delays", "unlike", "versus", "vs")) and "split_compare" not in used_kinds:
        used_kinds.append("split_compare")
        return MotionGraphicPrimitive(
            kind="split_compare",
            title=impact_word.upper(),
            left_label="Short Lift",
            right_label="Real Clear",
            items=["Signal Masked", "Buildup Cleared"],
            position="top_card",
        )
    if any(k in low for k in ("build", "fill", "peak", "flood", "pressure", "wind", "sway", "energy")) and "progress_meter" not in used_kinds:
        used_kinds.append("progress_meter")
        return MotionGraphicPrimitive(
            kind="progress_meter",
            title=impact_word.upper(),
            value=85.0,
            max_value=100.0,
            unit="%",
            position="top_card",
        )

    # 3. Actionable tip / final step beats -> bullet_checklist (concise bullets, never verbatim truncated words)
    if idx >= total - 2 and "bullet_checklist" not in used_kinds and any(k in low for k in ("water", "sunlight", "fix", "try", "cable", "damper", "steady")):
        used_kinds.append("bullet_checklist")
        short_clauses = [re.sub(r"\s+", " ", c).strip() for c in re.split(r"[,—.;!?]+|\band\b|\bthen\b", display_text, flags=re.I) if c.strip()]
        bullets = [" ".join(c.split()[:5]).capitalize() for c in short_clauses[:3] if len(c.split()) >= 2] or [impact_word.title()]
        return MotionGraphicPrimitive(
            kind="bullet_checklist",
            title=f"KEY FIX: {impact_word.upper()}",
            items=bullets,
            position="top_card",
        )
    return MotionGraphicPrimitive(kind="none")


def stage_scenes_from_script(
    topic: str,
    outline: BeatPlanDraft,
    lines: list[ConversationalBeatLine],
    drawable_names: list[str],
    *,
    allow_manga_sfx: bool = False,
    model: str = DEFAULT_FAST_MODEL,
    backend: str = "ollama",
) -> list[SceneBeatV2]:
    """Pass 3: Turns conversational beats into full SceneBeatV2 specs with varied backgrounds, props, gestures, and graphics."""
    from planner.asset_matcher import AssetMatcher

    matcher = AssetMatcher()
    line_map = {l.beat_id: l for l in lines}
    staging_input = [
        {
            "beat_id": ob.beat_id,
            "role": ob.role,
            "spoken": strip_display_markup(line_map[ob.beat_id].narration)[0],
            "pace": ob.pace,
            "background_preset": ob.background_preset,
            "visual_objects": ob.visual_objects,
        }
        for ob in outline.beats
    ]
    user_prompt = (
        f"TOPIC: {topic}\n"
        f"DRAWABLE OBJECTS: {', '.join(drawable_names[:90])}\n"
        f"BEATS TO STAGE:\n{json.dumps(staging_input, indent=2)}"
    )
    staged: SceneStagingDraft = _call_small_llm(
        SceneStagingDraft, STAGING_PROMPT, user_prompt, model=model, backend=backend
    )  # type: ignore[assignment]
    stage_map = {s.beat_id: s for s in staged.shots}

    all_stances = [getattr(stage_map.get(ob.beat_id), "stance", "left_third") for ob in outline.beats]
    all_end_gests = [getattr(stage_map.get(ob.beat_id), "gesture_end", "palm_present") for ob in outline.beats]
    monotonous_gestures = len(set(all_end_gests)) <= 2 and len(outline.beats) >= 3
    monotonous_stances = len(set(all_stances)) == 1 and len(outline.beats) >= 3

    default_moves: list[CameraMoveV2] = [
        "push_in_slow", "pedestal_up", "pull_out_reveal", "truck_right", "orbit_subtle", "tilt_up", "static_clean"
    ]
    default_slots: list[Literal["top_right", "mid_right", "top_left", "mid_left"]] = [
        "top_right", "mid_right", "top_left", "mid_left"
    ]

    scene_beats: list[SceneBeatV2] = []
    prev_move: CameraMoveV2 | None = None
    prev_end_gesture: GestureV2 | None = None
    used_mg_kinds: list[str] = []
    used_prop_paths: set[str] = set()
    total_beats = len(outline.beats)

    for idx, ob in enumerate(outline.beats):
        ln = line_map[ob.beat_id]
        st = stage_map.get(ob.beat_id) or BeatStageItem(beat_id=ob.beat_id)
        spoken_text, display_text = strip_display_markup(ln.narration)
        spoken_low = spoken_text.lower()

        cam_move = st.camera_move
        if prev_move == cam_move:
            cam_move = next((m for m in default_moves if m != prev_move), "push_in_slow")
        prev_move = cam_move

        # Collect candidate props & auto-fill concrete matches from narration if empty
        raw_queries: list[str] = []
        for q in [*st.prop_queries, *ob.visual_objects]:
            clean_q = q.strip()
            if clean_q and clean_q.lower() not in ("none", "null") and clean_q.lower() not in [r.lower() for r in raw_queries]:
                raw_queries.append(clean_q)
        # Filter candidate props by semantic relevance to the beat's actual words (never hallucinate unrelated objects)
        spoken_tokens = {
            t for t in re.findall(r"[a-z]{3,}", f"{spoken_text} {ob.fact_or_idea}".lower())
        }
        verified_queries: list[str] = []
        # 1. Prefer concrete catalog matches found directly inside spoken text
        for cand in matcher.suggest_candidates(spoken_text, limit=8):
            p, k = matcher.resolve_prop(cand, used_paths=used_prop_paths)
            if k != "none" and p:
                verified_queries.append(cand)
                used_prop_paths.add(p)
                if len(verified_queries) >= 2:
                    break
        # 2. Only keep LLM-suggested queries whose tokens intersect spoken/idea evidence
        if len(verified_queries) < 2:
            for q in raw_queries:
                q_toks = {t for t in re.findall(r"[a-z]{3,}", q.lower())}
                if not (q_toks & spoken_tokens):
                    continue
                p, k = matcher.resolve_prop(q, used_paths=used_prop_paths)
                if k != "none" and p:
                    verified_queries.append(q)
                    used_prop_paths.add(p)
                    if len(verified_queries) >= 2:
                        break
        verified_queries = verified_queries[:2]

        # Ensure stance alternation across beats so framing feels edited rather than locked
        stance = st.stance
        if monotonous_stances:
            if not verified_queries:
                stance = "close_bust" if idx == total_beats - 1 else ("lean_in" if idx % 2 == 1 else "centered")
            else:
                stance = "right_third" if idx % 2 == 1 else "left_third"

        props: list[StagedProp] = []
        for p_idx, q in enumerate(verified_queries):
            if stance == "left_third":
                slot = "top_right" if p_idx == 0 else ("mid_right" if p_idx == 1 else "top_left")
            elif stance == "right_third":
                slot = "top_left" if p_idx == 0 else ("mid_left" if p_idx == 1 else "top_right")
            else:
                slot = default_slots[p_idx % len(default_slots)]
            props.append(
                StagedProp(
                    prop_id=f"b{ob.beat_id}_p{p_idx+1}",
                    query=q,
                    slot=slot,
                    enter_delay_frames=p_idx * 10,
                    reusable_anchor=(p_idx == 0 and any(k in spoken_low for k in ("coffee", "cup", "alarm", "brain", "clock", "bridge"))),
                )
            )

        # Diversify character body language & emotions when small 4B model emits identical defaults
        gest_start, gest_end = st.gesture_start, st.gesture_end
        emo_start, emo_end = st.emotion_start, st.emotion_end
        if monotonous_gestures or gest_end == prev_end_gesture:
            c_gs, c_ge, c_es, c_ee = _contextual_gestures_and_emotions(
                idx, total_beats, spoken_low, ob.role.lower(), bool(props), prev_end_gesture
            )
            if monotonous_gestures or gest_end == prev_end_gesture:
                gest_start, gest_end = c_gs, c_ge
            if emo_end == "curious" and emo_start == "warm":
                emo_start, emo_end = c_es, c_ee

        if idx == total_beats - 1 and emo_end in ("frustrated", "tired", "skeptical"):
            emo_end = "confident"
        if idx == 0 and emo_start in ("tired", "frustrated"):
            emo_start = "curious"
        prev_end_gesture = gest_end

        mg = _contextual_motion_graphic(idx, total_beats, spoken_text, display_text, ln.impact_word, st, used_mg_kinds)

        sfx_list = []
        if st.sfx_cue != "none":
            sfx_list.append(
                SfxEvent(
                    cue_id=st.sfx_cue,
                    trigger_at="beat_start" if idx == 0 else "impact_word",
                    volume=0.62,
                )
            )

        gaze: Literal["viewer", "prop_right", "prop_left", "up_think", "down_glance"] = "viewer"
        if props:
            gaze = "prop_right" if stance == "left_third" else ("prop_left" if stance == "right_third" else "viewer")

        scene_beats.append(
            SceneBeatV2(
                beat_id=ob.beat_id,
                role=ob.role,
                narration=ln.narration,
                impact_word=ln.impact_word,
                target_pace=ob.pace,
                background=BackgroundSpec(
                    bg_type="procedural_env",
                    preset_id=ob.background_preset,
                    time_of_day=ob.time_of_day,
                    ambient_motion=_ambient_for_bg(ob.background_preset),
                ),
                character_action=CharacterAction(
                    stance=stance,
                    gesture_start=gest_start,
                    gesture_end=gest_end,
                    emotion_start=emo_start,
                    emotion_end=emo_end,
                    gaze_target=gaze,
                ),
                camera=CameraSpec(
                    move=cam_move,
                    start_zoom=1.0,
                    end_zoom=1.07 if cam_move == "push_in_slow" else 1.0,
                    hold_end_frames=10 if ob.pace == "breathe_hold" else 5,
                    handheld_shake=0.0,
                ),
                props=props,
                motion_graphic=mg,
                sfx_events=sfx_list,
                transition_in="cut" if idx == 0 else st.transition_in,
                jp_sfx="" if not allow_manga_sfx else ("ドン!" if idx == 0 else ""),
            )
        )

    return scene_beats
