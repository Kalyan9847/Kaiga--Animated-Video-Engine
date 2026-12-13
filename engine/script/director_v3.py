"""Kaiga v3 Director: Hierarchical Context-Carry Planner (45s Shorts to 12-min Essays) & Voice-Memo Storyboarder."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Literal
import httpx
from ollama import ResponseError, chat
from pydantic import BaseModel, Field, ValidationError
from engine.data.sim_models import get_simulation_template
from engine.schema_v3 import (
    BGMConfigV3,
    BrandKitV3,
    CarouselSlideSpec,
    ChapterMarkerV3,
    DataProvenance,
    DataSeriesV3,
    SceneBeatV3,
    SceneKindV3,
    SimulationModelSpec,
    StampEmotionV3,
    ThumbnailVariantSpec,
    VideoSpecV3,
    VoiceTrackConfigV3,
)
from engine.script.linter import _jaccard, _tokenize, lint_v3_spec, pick_clean_impact_word, strip_display_markup

ROOT = Path(__file__).resolve().parent.parent.parent
NICHES_DIR = ROOT / "profiles" / "niches"
BRANDS_DIR = ROOT / "profiles" / "brands"

DEFAULT_LOCAL_MODEL = "mimo-v2.6:latest"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


def load_niche_preset(niche_id: str | None = None) -> dict:
    nid = (niche_id or "fintech_economics").removesuffix(".json")
    p = NICHES_DIR / f"{nid}.json"
    if not p.exists():
        p = NICHES_DIR / "custom_open.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def load_brand_kit(brand_id_or_path: str | Path | None = None) -> BrandKitV3:
    if not brand_id_or_path:
        p = BRANDS_DIR / "kaiga_kozo_classic.json"
        return BrandKitV3.model_validate_json(p.read_text(encoding="utf-8")) if p.exists() else BrandKitV3()
    cand = Path(brand_id_or_path)
    if not cand.exists():
        cand = BRANDS_DIR / f"{str(brand_id_or_path).removesuffix('.json')}.json"
    if not cand.exists():
        raise FileNotFoundError(f"Brand kit not found: {brand_id_or_path}")
    return BrandKitV3.model_validate_json(cand.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Compact LLM Draft Schemas for Context-Preserving Hierarchical Expansion
# ---------------------------------------------------------------------------

class ChapterOutlineItem(BaseModel):
    chapter_id: str
    title: str
    goal: str
    target_beats: int = Field(3, ge=2, le=8)
    recommended_scenes: list[SceneKindV3] = Field(default_factory=list)


class MasterBlueprintDraft(BaseModel):
    title: str = Field(..., min_length=4, max_length=58)
    narrative_spine: str = Field(..., min_length=12, max_length=400)
    chapters: list[ChapterOutlineItem] = Field(..., min_length=2, max_length=7)
    thumbnails: list[ThumbnailVariantSpec] = Field(default_factory=list, max_length=3)
    carousel_slides: list[CarouselSlideSpec] = Field(default_factory=list, max_length=8)


class ChapterBeatDraft(BaseModel):
    role: str
    narration: str = Field(..., min_length=8, max_length=500)
    impact_word: str
    target_pace: Literal["snappy", "normal", "breathe_hold"] = "normal"
    scene_kind: SceneKindV3 = "manga_multi_panel"
    transition_in: Literal["paper_fold", "manga_slash", "panel_slide", "ink_wipe", "cut"] = "panel_slide"
    camera_move: Literal[
        "multiplane_push",
        "multiplane_pull",
        "pan_left_to_right",
        "pan_right_to_left",
        "dutch_tension",
        "orbit_diorama",
        "static_hold",
    ] = "multiplane_push"
    stamp_emotion: StampEmotionV3 = "focused"
    jp_sfx: str = ""
    use_data_series: bool = False
    use_simulation: bool = False
    payload: dict[str, Any] = Field(default_factory=dict)
    short_extract_candidate: bool = False


class ChapterBeatsResponse(BaseModel):
    beats: list[ChapterBeatDraft] = Field(..., min_length=1, max_length=8)
    memory_digest_update: str = ""


_ONES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def _int_to_words(n: int) -> str:
    if n < 0:
        return "minus " + _int_to_words(-n)
    if n < 20:
        return _ONES[n]
    if n < 100:
        q, r = divmod(n, 10)
        return _TENS[q] + (f" {_ONES[r]}" if r else "")
    if n < 1000:
        q, r = divmod(n, 100)
        return f"{_ONES[q]} hundred" + (f" {_int_to_words(r)}" if r else "")
    for scale, name in ((1_000_000_000, "billion"), (1_000_000, "million"), (1000, "thousand")):
        if n >= scale:
            q, r = divmod(n, scale)
            return f"{_int_to_words(q)} {name}" + (f" {_int_to_words(r)}" if r else "")
    return str(n)


def _spoken_number(tok: str) -> str:
    raw = tok.strip()
    m_fy = re.fullmatch(r"FY(20\d{2})", raw, flags=re.I)
    if m_fy:
        yr = int(m_fy.group(1))
        hi, lo = divmod(yr, 100)
        return f"fiscal {_int_to_words(hi)} {_int_to_words(lo) if lo else 'hundred'}"
    m_num = re.fullmatch(r"(\$?)(\d+(?:\.\d+)?)([%KMBT]?)", raw, flags=re.I)
    if not m_num:
        return raw
    cur, num_s, suf = m_num.groups()
    if "." in num_s:
        whole, frac = num_s.split(".", 1)
        spoken = f"{_int_to_words(int(whole))} point " + " ".join(_ONES[int(d)] for d in frac)
    else:
        spoken = _int_to_words(int(num_s))
    suf_map = {"%": "percent", "K": "thousand", "M": "million", "B": "billion", "T": "trillion"}
    if suf.upper() in suf_map:
        spoken += f" {suf_map[suf.upper()]}"
    if cur == "$":
        spoken += " dollars"
    return spoken


def _sanitize_narration_markup(text: str) -> str:
    """Repairs malformed [[spoken|display] tags and verbalizes raw digits for crisp TTS pronunciation."""
    txt = re.sub(r"\[\[([^\|\]]+)\|([^\]]+)\](?!\])", r"[[\1|\2]]", (text or "").strip())

    def _fix_span(m: re.Match[str]) -> str:
        sp, disp = m.group(1).strip(), m.group(2).strip()
        if re.search(r"\d", sp):
            sp = re.sub(r"\$?\d+(?:\.\d+)?[%KMBT]?|FY20\d{2}", lambda nm: _spoken_number(nm.group(0)), sp)
            if disp.upper().endswith("B") and "billion" not in sp.lower():
                sp += " billion"
        return f"[[{sp}|{disp}]]"

    txt = re.sub(r"\[\[([^\|\]]+)\|([^\]]+)\]\]", _fix_span, txt)

    # Verbalize standalone digits outside [[...|...]] into [[spoken|display]] spans
    parts = re.split(r"(\[\[[^\|\]]+\|[^\]]+\]\])", txt)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(
            r"\bFY20\d{2}\b|\$\d+(?:\.\d+)?[%KMBT]?|\b\d+(?:\.\d+)?[%KMBT]?\b",
            lambda nm: f"[[{_spoken_number(nm.group(0))}|{nm.group(0)}]]",
            parts[i],
        )
    return "".join(parts)


_UNIT_NOUNS = frozenset({
    "dollars", "dollar", "cents", "percent", "billion", "million", "thousand",
    "trillion", "tokens", "calls", "users", "ms", "fps", "sec", "seconds", "years",
})
_CONJ_BREAKS = ("and", "but", "while", "before", "until", "because", "when", "where", "with", "then", "which", "so")
_PREP_BREAKS = ("to", "into", "onto", "through", "across", "from", "over", "under")


def _insert_breath_commas(text: str, max_clause_words: int = 15) -> str:
    """Ensures every spoken clause stays <=15 words for natural breathing & linter compliance."""
    txt = re.sub(r"\s*,\s*\.", ".", (text or "").strip())
    txt = re.sub(r"\s*\.\s*,", ",", txt)
    sentences = re.split(r"(?<=[.!?])\s+", txt)
    out_sents: list[str] = []
    for sent in sentences:
        clauses = [c.strip() for c in re.split(r"(,|;|—|\.{3})", sent)]
        rebuilt: list[str] = []
        for seg in clauses:
            if seg in (",", ";", "—", "..."):
                rebuilt.append(seg)
                continue
            words = seg.split()
            if len(words) <= max_clause_words:
                rebuilt.append(seg)
            else:
                mid = len(words) // 2
                split_idx = None
                radius = max(6, mid - 3)
                for break_group in (_CONJ_BREAKS, _PREP_BREAKS):
                    for offset in range(0, radius):
                        for cand in (mid - offset, mid + offset):
                            if 3 <= cand <= len(words) - 3:
                                w_low = words[cand].lower().strip(",.;:!?")
                                if w_low in break_group and w_low not in _UNIT_NOUNS:
                                    split_idx = cand
                                    break
                        if split_idx is not None:
                            break
                    if split_idx is not None:
                        break
                if split_idx is None:
                    # Fallback near midpoint while never splitting right before a unit/number suffix
                    split_idx = mid
                    while split_idx < len(words) - 3 and words[split_idx].lower().strip(",.;:!?") in _UNIT_NOUNS:
                        split_idx += 1
                rebuilt.append(" ".join(words[:split_idx]) + ", " + " ".join(words[split_idx:]))
        out_sents.append(" ".join(rebuilt).replace(" ,", ",").replace(" ;", ";").strip())
    return re.sub(r"\s{2,}", " ", " ".join(out_sents)).strip()


def _extract_json(raw: str) -> str:
    txt = (raw or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.S).strip()
    # Extract outermost JSON object if model emitted reasoning preamble
    if not txt.startswith("{"):
        m = re.search(r"\{[\s\S]*\}", txt)
        if m:
            txt = m.group(0)
    return txt


def resolve_director_backend(
    backend: str | None = None,
    model: str | None = None,
) -> tuple[str, str]:
    """Selects best available LLM backend honestly: explicit -> Groq (if key set) -> local Ollama."""
    has_groq = bool(os.getenv("GROQ_API_KEY", "").strip())
    if backend == "groq" or (not backend and has_groq):
        if not has_groq:
            raise RuntimeError("GROQ_API_KEY is not set; pass --backend ollama for local execution.")
        return "groq", model or DEFAULT_GROQ_MODEL
    if backend == "openai_compat":
        return "openai_compat", model or DEFAULT_LOCAL_MODEL
    return "ollama", model or DEFAULT_LOCAL_MODEL


def _call_director_llm(
    schema_cls: type[BaseModel],
    system_prompt: str,
    user_prompt: str,
    *,
    backend: str = "ollama",
    model: str = DEFAULT_LOCAL_MODEL,
    max_retries: int = 2,
) -> BaseModel:
    schema = schema_cls.model_json_schema()
    prompt_body = user_prompt
    last_err: Exception | None = None

    for attempt in range(max_retries + 1):
        if backend in ("groq", "openai_compat"):
            base_url = (
                "https://api.groq.com/openai/v1"
                if backend == "groq"
                else os.getenv("OPENAI_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
            )
            api_key = (
                os.getenv("GROQ_API_KEY", "")
                if backend == "groq"
                else os.getenv("OPENAI_API_KEY", "ollama")
            )
            payload: dict[str, Any] = {
                "model": model,
                "temperature": 0.35 if attempt == 0 else 0.15,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt_body},
                ],
                "response_format": {"type": "json_object"},
            }
            if backend != "groq":
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": schema_cls.__name__, "strict": False, "schema": schema},
                }
            resp = httpx.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
                timeout=120,
            )
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
        else:
            kwargs = dict(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt + f"\n\nReturn JSON matching schema:\n{json.dumps(schema)}"},
                    {"role": "user", "content": prompt_body},
                ],
                format=schema,
                options={
                    "temperature": 0.35 if attempt == 0 else 0.15,
                    "repeat_penalty": 1.12,
                    "num_ctx": 16384,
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
            raw = res.message.content

        try:
            return schema_cls.model_validate_json(_extract_json(raw))
        except (ValidationError, ValueError) as exc:
            last_err = exc
            prompt_body = f"{user_prompt}\n\nFix JSON schema validation error strictly:\n{exc}"

    raise RuntimeError(f"{schema_cls.__name__} failed on {backend}/{model}: {last_err}")


BLUEPRINT_SYSTEM_PROMPT = """You are the Head Editorial Director of Kaiga Studio (2.5D Papercraft Business-Manga Visual Essays).
You design gripping, high-information-gain video arcs (from 45s Shorts up to 12-minute Long-Form documentaries) grounded STRICTLY in the supplied public-domain DATA SERIES and SIMULATION MODEL.

RULES:
1. Never invent statistics. Cite ONLY numbers present in DATA SERIES or SIMULATION MODEL.
2. Never use cliché AI openers ("In today's fast-paced world", "Ever wondered why", "Let's dive in"). Start in-media-res with concrete stakes!
3. Scale chapter count and target_beats cleanly to TARGET DURATION (~22 words per normal beat, ~12 words per snappy beat).
4. Reserve the second half / penultimate chapter for THE PAPERCRAFT STRESS-TEST BENCH (`papercraft_stress_test`), followed by the Playable Sandbox bridge (`playable_bridge_cta`).
5. Title must be 3-6 punchy uppercase words (max 54 chars).
Output strictly valid JSON matching the schema."""

CHAPTER_SYSTEM_PROMPT = """You expand ONE chapter of a Kaiga v3 2.5D Papercraft Manga episode while honoring the NARRATIVE SPINE and RUNNING MEMORY DIGEST so long-form videos never lose context or repeat earlier points.

RULES:
1. Natural spoken English with contractions, crisp rhythm, NO double punctuation (., or ,.), NO stage directions aloud.
2. Spell out tricky numbers cleanly or wrap them as [[spoken|display]], e.g. [[two hundred fifteen billion|215.9B]].
3. Vary scene_kind across consecutive beats! Choose from:
   - kamishibai_thesis (payload: kicker, headline, subline, hero_metric, metric_label, tags)
   - manga_multi_panel (payload: panels=[{step, title, detail, metric, icon, highlight}])
   - papercraft_chart (set use_data_series=true whenever DATA SERIES exists)
   - paper_architecture (payload: title, nodes=[{id, label, sub, icon, status}])
   - papercraft_stress_test (set use_simulation=true)
   - origami_geo_map (payload: title, focus_iso, arcs)
   - archival_excerpt (payload: doc_title, doc_ref, excerpt, highlight_phrase)
   - ink_code_terminal (payload: title, lines=[{code, badge, hot}])
   - shadowbox_3d_diorama (payload: title, pillars=[{label, value, heightRatio, hot}])
   - playable_bridge_cta (payload: headline, subline, badge)
4. Keep visual movement alive: pick varied camera_move and transition_in (`paper_fold`, `manga_slash`, `panel_slide`, `ink_wipe`).
Output strictly valid JSON matching the schema."""


def _adapt_payload_for_scene(
    scene_k: SceneKindV3,
    orig_payload: dict[str, Any],
    nar_display: str,
    impact: str,
    series_list: list[DataSeriesV3],
    sim_obj: SimulationModelSpec,
) -> dict[str, Any]:
    """Ensures scene payload has native keys even when scene_kind is diversified deterministically."""
    p = dict(orig_payload or {})
    pts = series_list[0].points if series_list and series_list[0].points else []
    pre = series_list[0].unit_prefix if series_list else ""
    suf = series_list[0].unit_suffix if series_list else ""
    if scene_k == "manga_multi_panel" and not p.get("panels"):
        if len(pts) >= 3:
            sample = [pts[0], pts[len(pts) // 2], pts[-1]]
            p["panels"] = [
                {
                    "step": f"0{i + 1}",
                    "title": pt.label,
                    "detail": f"{series_list[0].title}: audited milestone.",
                    "metric": f"{pre}{pt.value:g}{suf}",
                    "icon": "layers" if i < 2 else "flame",
                    "highlight": i == len(sample) - 1,
                }
                for i, pt in enumerate(sample)
            ]
        else:
            p["panels"] = [
                {"step": "01", "title": "Surface Claim", "detail": nar_display[:65], "metric": impact.upper(), "icon": "cpu"},
                {"step": "02", "title": "Hidden Lever", "detail": sim_obj.subtitle or "Deterministic cost curve.", "metric": sim_obj.parameters[0].label if sim_obj.parameters else "SCALE", "icon": "layers"},
                {"step": "03", "title": "Real Outcome", "detail": "Verify in live stress-test.", "metric": "MARGIN", "icon": "flame", "highlight": True},
            ]
    elif scene_k == "shadowbox_3d_diorama" and not p.get("pillars"):
        sample = pts[-4:] if len(pts) >= 4 else pts
        if sample:
            mx = max(abs(x.value) for x in sample) or 1.0
            p["title"] = p.get("title") or (series_list[0].title if series_list else "COMPOUNDING STACK")
            p["pillars"] = [
                {"label": pt.label, "value": f"{pre}{pt.value:g}{suf}", "heightRatio": max(0.22, min(1.0, abs(pt.value) / mx)), "hot": i == len(sample) - 1}
                for i, pt in enumerate(sample)
            ]
    elif scene_k == "paper_architecture" and not p.get("nodes"):
        p["title"] = p.get("title") or "SYSTEM TOPOLOGY"
        p["nodes"] = [
            {"id": "n1", "label": "Input Load", "sub": sim_obj.parameters[0].label if sim_obj.parameters else "Traffic", "status": "ok"},
            {"id": "n2", "label": "Core Bottleneck", "sub": sim_obj.parameters[min(1, len(sim_obj.parameters) - 1)].label if sim_obj.parameters else "Latency", "status": "warn"},
            {"id": "n3", "label": "Margin Break", "sub": impact.upper(), "status": "hot"},
        ]
    return p


def _check_chapter_repetition(
    draft_beats: list[ChapterBeatDraft],
    prior_tokens: list[set[str]],
    prior_narrations: list[str],
) -> list[str]:
    """Detects cross-chapter or intra-chapter repetition so small models self-repair before emission."""
    issues: list[str] = []
    local_tokens: list[set[str]] = list(prior_tokens)
    for idx, b in enumerate(draft_beats):
        sp, _ = strip_display_markup(b.narration)
        toks = _tokenize(sp)
        if not toks:
            issues.append(f"Chapter beat {idx + 1} has empty spoken narration.")
            continue
        for p_idx, ptok in enumerate(local_tokens):
            if _jaccard(toks, ptok) >= 0.36:
                snippet = prior_narrations[p_idx][:70] if p_idx < len(prior_narrations) else "earlier beat"
                issues.append(
                    f"Chapter beat {idx + 1} repeats earlier beat ({snippet!r}). Write completely fresh prose advancing this chapter's goal!"
                )
                break
        local_tokens.append(toks)
    return issues


def plan_v3_episode(
    topic: str,
    *,
    niche_id: str = "fintech_economics",
    brand_id: str | Path | None = None,
    aspect: Literal["16:9", "9:16", "1:1"] = "16:9",
    target_duration_sec: int = 120,
    data_series: list[DataSeriesV3] | None = None,
    provenance_ledger: list[DataProvenance] | None = None,
    simulation: SimulationModelSpec | None = None,
    voice_mode: Literal["kokoro_mode_b", "human_mode_a"] = "kokoro_mode_b",
    voice_audio_path: str = "",
    kokoro_voice_spec: str | None = None,
    backend: str | None = None,
    model: str | None = None,
) -> VideoSpecV3:
    """Plans a context-consistent Kaiga v3 episode (45s up to 720s / 12 mins) via hierarchical chapters."""
    niche = load_niche_preset(niche_id)
    brand = load_brand_kit(brand_id or niche.get("default_brand_kit"))
    use_backend, use_model = resolve_director_backend(backend, model)

    series_list = list(data_series or [])
    prov_list = list(provenance_ledger or [])
    sim_obj = simulation
    if sim_obj is None:
        sim_obj, sim_prov = get_simulation_template(niche.get("default_sim_kind", "unit_economics_runway"))
        prov_list.append(sim_prov)
    sims_list = [sim_obj]

    # Deduplicate provenance ledger
    seen_prov: dict[str, DataProvenance] = {p.source_id: p for p in prov_list}
    prov_list = list(seen_prov.values())

    dur_clamped = max(30, min(720, int(target_duration_sec)))
    est_total_beats = max(4, min(42, round(dur_clamped / 12)))
    est_chapters = 2 if dur_clamped <= 75 else (3 if dur_clamped <= 180 else (4 if dur_clamped <= 420 else 5))

    data_summary = [
        {
            "series_id": s.series_id,
            "title": s.title,
            "unit_prefix": s.unit_prefix,
            "unit_suffix": s.unit_suffix,
            "points": [{"label": p.label, "val": p.value} for p in s.points],
        }
        for s in series_list
    ]
    sim_summary = {
        "sim_id": sim_obj.sim_id,
        "title": sim_obj.title,
        "sim_kind": sim_obj.sim_kind,
        "params": [p.label for p in sim_obj.parameters],
    }

    bp_prompt = (
        f"TOPIC: {topic}\n"
        f"NICHE: {niche.get('display_name', niche_id)}\n"
        f"TARGET DURATION SEC: {dur_clamped} (use EXACTLY {est_chapters} chapters and ~{est_total_beats} total beats across all chapters)\n"
        f"DATA SERIES:\n{json.dumps(data_summary, indent=2)}\n"
        f"SIMULATION MODEL:\n{json.dumps(sim_summary, indent=2)}\n"
    )
    blueprint: MasterBlueprintDraft = _call_director_llm(
        MasterBlueprintDraft, BLUEPRINT_SYSTEM_PROMPT, bp_prompt, backend=use_backend, model=use_model
    )  # type: ignore[assignment]

    # Clamp chapter & beat budget cleanly to requested duration (summing exactly to est_total_beats)
    selected_chapters = blueprint.chapters[:est_chapters]
    n_ch = max(1, len(selected_chapters))
    base_b, rem_b = divmod(est_total_beats, n_ch)
    ch_budgets = [max(2, base_b + (1 if i >= n_ch - rem_b else 0)) for i in range(n_ch)]

    # Rolling-memory chapter-by-chapter expansion (zero context loss up to 12 minutes!)
    all_beats: list[SceneBeatV3] = []
    chapters_out: list[ChapterMarkerV3] = []
    running_memory = f"Thesis Spine: {blueprint.narrative_spine}"
    prior_narrations: list[str] = []
    prior_tokens: list[set[str]] = []
    beat_counter = 1
    prev_scene: SceneKindV3 | None = None
    used_scenes: set[SceneKindV3] = set()
    default_scenes: list[SceneKindV3] = [
        "kamishibai_thesis", "manga_multi_panel", "papercraft_chart",
        "paper_architecture", "shadowbox_3d_diorama", "papercraft_stress_test", "playable_bridge_cta",
    ]

    for ch_idx, ch in enumerate(selected_chapters):
        is_last_ch = ch_idx == len(selected_chapters) - 1
        ch_beats_target = ch_budgets[ch_idx]
        already_spoken = "\n".join(f"- {line}" for line in prior_narrations[-8:]) or "(none yet — open in-media-res!)"
        base_ch_prompt = (
            f"EPISODE TITLE: {blueprint.title}\n"
            f"NARRATIVE SPINE: {blueprint.narrative_spine}\n"
            f"RUNNING MEMORY OF PRIOR CHAPTERS:\n{running_memory}\n\n"
            f"ALREADY SPOKEN LINES (STRICTLY DO NOT REPEAT OR PARAPHRASE):\n{already_spoken}\n\n"
            f"CURRENT CHAPTER ({ch_idx + 1}/{len(selected_chapters)}): {ch.chapter_id} — {ch.title}\n"
            f"CHAPTER GOAL: {ch.goal}\n"
            f"EXACT BEAT COUNT REQUIRED FOR THIS CHAPTER: {ch_beats_target} beats in `beats` list.\n"
            f"SUGGESTED SCENES: {ch.recommended_scenes}\n"
            f"DATA SERIES AVAILABLE: {json.dumps(data_summary)}\n"
            f"SIMULATION AVAILABLE: {json.dumps(sim_summary)}\n"
            "IMPORTANT: Produce EXACTLY the requested beat count, keep every sentence clause under 14 words with crisp commas/periods, NEVER echo ALREADY SPOKEN LINES or repeat opening thesis phrasing, and only use playable_bridge_cta as the final beat of the final chapter.\n"
        )
        ch_prompt = base_ch_prompt
        ch_resp: ChapterBeatsResponse | None = None
        for repair_attempt in range(3):
            cand_resp: ChapterBeatsResponse = _call_director_llm(
                ChapterBeatsResponse, CHAPTER_SYSTEM_PROMPT, ch_prompt, backend=use_backend, model=use_model
            )  # type: ignore[assignment]
            picked = cand_resp.beats[:ch_beats_target]
            rep_issues = _check_chapter_repetition(picked, prior_tokens, prior_narrations)
            if len(picked) < ch_beats_target and repair_attempt < 2:
                rep_issues.append(f"Returned only {len(picked)} beats; expected {ch_beats_target} distinct beats.")
            ch_resp = cand_resp
            if not rep_issues:
                break
            ch_prompt = base_ch_prompt + "\n\nCRITICAL FIXES REQUIRED:\n- " + "\n- ".join(rep_issues)
        assert ch_resp is not None

        chapters_out.append(ChapterMarkerV3(chapter_id=ch.chapter_id, title=ch.title, summary=ch.goal))
        for b_idx_in_ch, b_raw in enumerate(ch_resp.beats[:ch_beats_target]):
            scene_k = b_raw.scene_kind
            if scene_k == "playable_bridge_cta" and not is_last_ch:
                scene_k = "paper_architecture"
            if prev_scene == scene_k or (scene_k in used_scenes and len(used_scenes) < len(default_scenes)):
                scene_k = next(
                    (
                        s for s in default_scenes
                        if s != prev_scene
                        and s not in used_scenes
                        and (is_last_ch or s != "playable_bridge_cta")
                        and (s != "papercraft_chart" or bool(series_list))
                    ),
                    scene_k if scene_k != prev_scene else "manga_multi_panel",
                )

            ds_id = series_list[0].series_id if (b_raw.use_data_series or scene_k == "papercraft_chart") and series_list else ""
            if scene_k == "papercraft_chart" and not ds_id:
                scene_k = "manga_multi_panel"
            sim_id = sim_obj.sim_id if (b_raw.use_simulation or scene_k == "papercraft_stress_test") else ""
            prev_scene = scene_k
            used_scenes.add(scene_k)

            clean_nar = _insert_breath_commas(_sanitize_narration_markup(b_raw.narration), max_clause_words=15)
            sp_clean, disp_clean = strip_display_markup(clean_nar)
            prior_narrations.append(sp_clean)
            prior_tokens.append(_tokenize(sp_clean))

            imp = pick_clean_impact_word(clean_nar, b_raw.impact_word)
            adapted_payload = _adapt_payload_for_scene(scene_k, b_raw.payload, disp_clean, imp, series_list, sim_obj)
            all_beats.append(
                SceneBeatV3(
                    beat_id=beat_counter,
                    chapter_id=ch.chapter_id,
                    chapter_title=ch.title,
                    role=b_raw.role,
                    narration=clean_nar,
                    impact_word=imp,
                    target_pace=b_raw.target_pace,
                    scene_kind=scene_k,
                    transition_in=b_raw.transition_in,
                    camera_move=b_raw.camera_move,
                    stamp_emotion=b_raw.stamp_emotion,
                    jp_sfx=b_raw.jp_sfx if brand.palette.allow_jp_sfx_stamps else "",
                    data_series_id=ds_id,
                    sim_id=sim_id,
                    payload=adapted_payload,
                    short_extract_candidate=b_raw.short_extract_candidate or beat_counter == 1 or scene_k == "papercraft_stress_test",
                )
            )
            beat_counter += 1

        digest_line = ch_resp.memory_digest_update.strip() or f"{ch.title}: {ch.goal}"
        running_memory = f"{running_memory}\n- Ch{ch_idx + 1}: {digest_line}"

    # Ensure Stress-Test climax & Playable Bridge appear cleanly at the tail of >=4-beat episodes
    if not any(b.scene_kind == "papercraft_stress_test" for b in all_beats) and len(all_beats) >= 2:
        idx_st = max(0, len(all_beats) - 2)
        all_beats[idx_st] = all_beats[idx_st].model_copy(
            update={"scene_kind": "papercraft_stress_test", "sim_id": sim_obj.sim_id, "short_extract_candidate": True}
        )
    if len(all_beats) >= 4 and not any(b.scene_kind == "playable_bridge_cta" for b in all_beats):
        last_b = all_beats[-1]
        if last_b.scene_kind != "papercraft_stress_test":
            merged_payload = {
                "headline": last_b.payload.get("headline") or brand.lead_magnet_label,
                "subline": last_b.payload.get("subline") or "Test every assumption interactively in the free episode sandbox.",
                "badge": "PLAYABLE EPISODE SANDBOX",
                **last_b.payload,
            }
            all_beats[-1] = last_b.model_copy(
                update={"scene_kind": "playable_bridge_cta", "payload": merged_payload}
            )

    width, height = (1920, 1080) if aspect == "16:9" else (1080, 1080) if aspect == "1:1" else (1080, 1920)
    bgm_track = niche.get("default_bgm_track", "documentary_rise")
    bgm_path = f"assets/bgm/{bgm_track}.mp3"
    if not (ROOT / bgm_path).exists():
        bgm_path = "assets/bgm/documentary_rise.mp3"

    thumbs = blueprint.thumbnails or [
        ThumbnailVariantSpec(variant_id="A_data_cliff", headline=blueprint.title[:28], sub_label="PUBLIC DATA", jp_stamp="衝撃!"),
        ThumbnailVariantSpec(variant_id="B_panel_split", headline=blueprint.title[:28], left_metric="SURFACE", right_metric="REALITY", jp_stamp="警告!"),
        ThumbnailVariantSpec(variant_id="C_blueprint_anomaly", headline=blueprint.title[:28], sub_label="STRESS TEST", jp_stamp="危険!"),
    ]
    slides = blueprint.carousel_slides or [
        CarouselSlideSpec(slide_num=1, kicker="KAIGA BRIEFING", headline=blueprint.title, body=blueprint.narrative_spine, stat_callout="SWIPE ->"),
        CarouselSlideSpec(slide_num=2, kicker="KEY EVIDENCE", headline=sim_obj.title, body=sim_obj.subtitle or topic, stat_callout="PLAYABLE SANDBOX"),
    ]

    return VideoSpecV3(
        niche_id=niche_id,
        topic=topic,
        title=blueprint.title.upper(),
        aspect=aspect,
        width=width,
        height=height,
        fps=30,
        target_duration_sec=dur_clamped,
        narrative_spine=blueprint.narrative_spine,
        brand_kit=brand,
        voice=VoiceTrackConfigV3(
            mode=voice_mode,
            kokoro_voice_spec=kokoro_voice_spec or niche.get("recommended_kokoro_voice", "am_michael:0.70,bm_daniel:0.30"),
            raw_audio_path=voice_audio_path,
        ),
        bgm=BGMConfigV3(track_id=bgm_track, bgm_path=bgm_path),
        provenance_ledger=prov_list,
        data_series=series_list,
        simulations=sims_list,
        chapters=chapters_out,
        beats=all_beats,
        thumbnails=thumbs,
        carousel_slides=slides,
    )


def plan_v3_from_voice_memo(
    voice_audio_path: str | Path,
    *,
    topic: str = "",
    niche_id: str = "b2b_client_studio",
    brand_id: str | Path | None = None,
    aspect: Literal["16:9", "9:16", "1:1"] = "16:9",
    data_series: list[DataSeriesV3] | None = None,
    provenance_ledger: list[DataProvenance] | None = None,
    simulation: SimulationModelSpec | None = None,
    whisper_model: str = "base.en",
) -> VideoSpecV3:
    """Voice-Memo-First pipeline: masters raw recording -> Whisper segments -> builds synchronized Kaiga VideoSpecV3."""
    from engine.voice.align_and_prosody import transcribe_and_align_audio
    from engine.voice.voice_sculptor import master_human_voice

    in_path = Path(voice_audio_path)
    tmp_master = ROOT / "TEMP" / f"_memo_master_{in_path.stem}.wav"
    master_human_voice(in_path, tmp_master)
    asr = transcribe_and_align_audio(tmp_master, model_name=whisper_model)

    niche = load_niche_preset(niche_id)
    brand = load_brand_kit(brand_id or niche.get("default_brand_kit"))
    series_list = list(data_series or [])
    prov_list = list(provenance_ledger or [])
    sim_obj = simulation
    if sim_obj is None:
        sim_obj, sim_prov = get_simulation_template(niche.get("default_sim_kind", "queue_latency_cascade"))
        prov_list.append(sim_prov)
    prov_list = list({p.source_id: p for p in prov_list}.values())

    segs = asr.get("segments") or [{"text": "Founder voice memo briefing.", "start_sec": 0.0, "end_sec": 5.0}]
    # Group short Whisper segments into 4-10s visual beats
    grouped_texts: list[str] = []
    cur_buf: list[str] = []
    cur_dur = 0.0
    for seg in segs:
        txt = (seg.get("text") or "").strip()
        if not txt:
            continue
        cur_buf.append(txt)
        cur_dur += max(1.0, float(seg.get("end_sec", 0)) - float(seg.get("start_sec", 0)))
        if cur_dur >= 6.5 or len(" ".join(cur_buf).split()) >= 18:
            grouped_texts.append(" ".join(cur_buf))
            cur_buf = []
            cur_dur = 0.0
    if cur_buf:
        grouped_texts.append(" ".join(cur_buf))
    if not grouped_texts:
        grouped_texts = ["Founder systems memo."]

    scene_cycle: list[SceneKindV3] = [
        "kamishibai_thesis",
        "manga_multi_panel",
        "paper_architecture",
        "papercraft_chart" if series_list else "shadowbox_3d_diorama",
        "papercraft_stress_test",
        "playable_bridge_cta",
    ]
    beats: list[SceneBeatV3] = []
    chapters_seen: dict[str, str] = {}
    for idx, txt in enumerate(grouped_texts):
        sk = scene_cycle[idx % len(scene_cycle)] if idx < len(grouped_texts) - 1 else "playable_bridge_cta"
        if idx == len(grouped_texts) - 2 and len(grouped_texts) >= 3:
            sk = "papercraft_stress_test"
        clean_nar = _insert_breath_commas(_sanitize_narration_markup(txt), max_clause_words=15)
        imp = pick_clean_impact_word(clean_nar)
        ch_id = f"ch_{(idx // 3) + 1:02d}"
        ch_title = "Briefing" if idx < 3 else "Architecture & Model"
        chapters_seen.setdefault(ch_id, ch_title)
        payload: dict[str, Any] = {
            "kicker": "VOICE BRIEFING",
            "headline": imp.upper(),
            "subline": clean_nar[:110],
        }
        if sk == "playable_bridge_cta":
            payload["badge"] = "INTERACTIVE SANDBOX"
            payload["headline"] = brand.lead_magnet_label
        beats.append(
            SceneBeatV3(
                beat_id=idx + 1,
                chapter_id=ch_id,
                chapter_title=ch_title,
                role="memo_hook" if idx == 0 else ("stress_test" if sk == "papercraft_stress_test" else "memo_point"),
                narration=clean_nar,
                impact_word=imp,
                scene_kind=sk,
                transition_in="paper_fold" if idx == 0 else ("manga_slash" if idx % 3 == 0 else "panel_slide"),
                camera_move="multiplane_push" if idx % 2 == 0 else "pan_left_to_right",
                stamp_emotion="focused" if idx % 2 == 0 else "curious",
                data_series_id=series_list[0].series_id if (sk == "papercraft_chart" and series_list) else "",
                sim_id=sim_obj.sim_id if sk == "papercraft_stress_test" else "",
                payload=payload,
                short_extract_candidate=(idx == 0 or sk == "papercraft_stress_test"),
            )
        )

    width, height = (1920, 1080) if aspect == "16:9" else (1080, 1080) if aspect == "1:1" else (1080, 1920)
    ep_title = (topic or Path(voice_audio_path).stem.replace("_", " ")).upper()[:54]
    bgm_track = niche.get("default_bgm_track", "bright_editorial")
    bgm_path = f"assets/bgm/{bgm_track}.mp3"
    if not (ROOT / bgm_path).exists():
        bgm_path = "assets/bgm/documentary_rise.mp3"
    chapters = [ChapterMarkerV3(chapter_id=cid, title=ctitle) for cid, ctitle in chapters_seen.items()]
    carousel = [
        CarouselSlideSpec(
            slide_num=i + 1,
            kicker="VOICE MEMO BRIEF" if i == 0 else f"POINT {i + 1}",
            headline=ep_title if i == 0 else pick_clean_impact_word(g).upper(),
            body=g[:140],
            stat_callout="SWIPE ->" if i < min(3, len(grouped_texts)) - 1 else "PLAY SANDBOX",
        )
        for i, g in enumerate(grouped_texts[:3])
    ]
    return VideoSpecV3(
        niche_id=niche_id,
        topic=topic or ep_title,
        title=ep_title,
        aspect=aspect,
        width=width,
        height=height,
        fps=30,
        target_duration_sec=max(20, min(720, int(round(asr.get("duration_sec", 45))))),
        narrative_spine=f"Voice-memo briefing on {ep_title}",
        brand_kit=brand,
        voice=VoiceTrackConfigV3(
            mode="human_mode_a",
            raw_audio_path=str(in_path),
            whisper_model=whisper_model,
        ),
        bgm=BGMConfigV3(track_id=bgm_track, bgm_path=bgm_path),
        provenance_ledger=prov_list,
        data_series=series_list,
        simulations=[sim_obj],
        chapters=chapters,
        beats=beats,
        thumbnails=[
            ThumbnailVariantSpec(variant_id="A_data_cliff", headline=ep_title[:28], sub_label="BRIEFING", jp_stamp="ドン!"),
            ThumbnailVariantSpec(variant_id="B_panel_split", headline=ep_title[:28], left_metric="PROBLEM", right_metric="FIX", jp_stamp="衝撃!"),
            ThumbnailVariantSpec(variant_id="C_blueprint_anomaly", headline=ep_title[:28], sub_label="LIVE MODEL", jp_stamp="危険!"),
        ],
        carousel_slides=carousel,
    )
