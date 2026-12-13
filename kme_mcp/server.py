"""Local Model Context Protocol (MCP) Server for Kinetic Manga Engine 'Kaiga' (v2 + v3).

Enables Frontier AI Clients (Antigravity, Codex, Claude Code, Cursor) to act as the
research & narrative brain while Kaiga handles open-data fetching, voice mastering/Kokoro,
2.5D papercraft rendering, playable HTML sandboxes, thumbnails, shorts, and LinkedIn PDFs.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.audio.bgm_selector import load_bgm_manifest
from engine.audio.foley_and_sfx import ensure_sfx_library, source_cc0_sfx
from engine.characters.persona_factory import PERSONA_ARCHETYPES, cast_persona_for_video
from engine.compiler import compile_and_lock_spec, render_contact_sheet_v2, render_spec_v2
from engine.compiler_v3 import compile_and_lock_spec_v3, compile_v3_full_bundle, render_contact_sheet_v3
from engine.data.data_connectors import (
    fetch_arxiv_trend,
    fetch_fred_csv_series,
    fetch_github_repo_stats,
    fetch_sec_edgar_facts,
    fetch_world_bank_indicator,
    load_csv_series,
)
from engine.data.sim_models import get_simulation_template
from engine.qa.provenance_auditor import run_v3_provenance_qc
from engine.qa.qc_gate import run_qc_audit
from engine.qa.uniqueness_ledger import get_recent_exclusions
from engine.schema_v2 import VideoSpecV2
from engine.schema_v3 import VideoSpecV3
from engine.script.conversational_writer import (
    DEFAULT_FAST_MODEL,
    draft_conversational_script,
    stage_scenes_from_script,
)
from engine.script.director_v3 import plan_v3_episode, plan_v3_from_voice_memo
from engine.script.linter import lint_v3_spec
from engine.themes import THEME_REGISTRY, get_theme, pick_theme_for_topic
from engine.voice.voice_sculptor import master_human_voice
from planner.asset_matcher import AssetMatcher
from planner.audio_lock import DEFAULT_VOICES_PATH


# ---------------------------------------------------------------------------
# Resource Providers (v2 + Kaiga v3)
# ---------------------------------------------------------------------------

def res_themes() -> str:
    return json.dumps(
        {
            "themes": {k: v.model_dump() for k, v in THEME_REGISTRY.items()},
            "schema": THEME_REGISTRY["editorial_cream"].model_json_schema(),
        },
        indent=2,
    )


def res_voices() -> str:
    import numpy as np

    voices: list[str] = []
    if DEFAULT_VOICES_PATH.exists():
        d = np.load(str(DEFAULT_VOICES_PATH))
        voices = sorted(list(d.files))
    grouped = {
        "american_female": [v for v in voices if v.startswith("af_")],
        "american_male": [v for v in voices if v.startswith("am_")],
        "british_female": [v for v in voices if v.startswith("bf_")],
        "british_male": [v for v in voices if v.startswith("bm_")],
        "other_languages": [v for v in voices if not v.startswith(("af_", "am_", "bf_", "bm_"))],
    }
    return json.dumps(
        {
            "kokoro_voices": grouped,
            "recommended_kaiga_v3_blend": "am_michael:0.70,bm_daniel:0.30",
            "mode_a_voicesculptor": "48kHz DeepFilterNet3 + Pedalboard + faster-whisper local mastering",
        },
        indent=2,
    )


def res_bgm() -> str:
    return json.dumps({"tracks": load_bgm_manifest()}, indent=2)


def res_environments() -> str:
    return json.dumps(
        {
            "procedural_presets": [
                "bedroom_morning_sun", "cafe_counter", "neural_synapse_lab", "office_2pm_slump",
                "morning_terrace", "city_skyline", "chalkboard_studio", "blueprint_grid",
                "nature_horizon", "cosmos_nebula", "abstract_kinetic_mesh", "kamishibai_diorama",
                "retro_grid_80s", "cozy_library", "kitchen_counter", "minimal_gradient",
            ],
        },
        indent=2,
    )


def res_props() -> str:
    matcher = AssetMatcher()
    return json.dumps(
        {
            "svg_count": len(matcher.svg_items),
            "glb_count": len(matcher.glb_items),
            "sfx_cues": [c["id"] for c in ensure_sfx_library().get("cues", [])],
        },
        indent=2,
    )


def res_v3_niches() -> str:
    niches = {}
    for p in sorted((ROOT / "profiles" / "niches").glob("*.json")):
        niches[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return json.dumps({"niches": niches}, indent=2)


def res_v3_brands() -> str:
    brands = {}
    for p in sorted((ROOT / "profiles" / "brands").glob("*.json")):
        brands[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return json.dumps({"brands": brands}, indent=2)


def res_v3_scenes_and_schema() -> str:
    return json.dumps(
        {
            "scene_kinds": [
                "kamishibai_thesis",
                "manga_multi_panel",
                "papercraft_chart",
                "paper_architecture",
                "papercraft_stress_test",
                "origami_geo_map",
                "archival_excerpt",
                "ink_code_terminal",
                "shadowbox_3d_diorama",
                "playable_bridge_cta",
            ],
            "sim_kinds": [
                "unit_economics_runway",
                "queue_latency_cascade",
                "compound_cashflow",
                "token_cost_scaling",
                "supply_chain_shock",
            ],
            "data_connectors": [
                "sec_edgar",
                "fred",
                "world_bank",
                "natural_earth",
                "arxiv",
                "github",
                "user_csv",
            ],
            "VideoSpecV3_schema": VideoSpecV3.model_json_schema(),
        },
        indent=2,
    )


RESOURCES: dict[str, tuple[str, str, Any]] = {
    "kme://catalog/themes": ("Visual Theme Registry", "Registered v2 themes and schema", res_themes),
    "kme://catalog/voices": ("Voice Catalog", "All Kokoro voices, blends, and Mode A VoiceSculptor", res_voices),
    "kme://catalog/bgm": ("Programmatic BGM Library", "10 original BGM tracks", res_bgm),
    "kme://catalog/environments": ("Dynamic Background Environments", "v2 procedural presets", res_environments),
    "kme://catalog/props": ("Props & SFX Catalog", "Verified props & SFX cues", res_props),
    "kme://v3/niches": ("Kaiga v3 Niche Packs", "Pluggable high-RPM & B2B niche presets", res_v3_niches),
    "kme://v3/brands": ("Kaiga v3 Brand Kits", "Neo-Kamishibai kozo palettes & B2B templates", res_v3_brands),
    "kme://v3/schema": ("Kaiga v3 Scene & Spec Contract", "10 papercraft scenes, simulations, connectors & VideoSpecV3 JSON schema", res_v3_scenes_and_schema),
}


# ---------------------------------------------------------------------------
# Legacy v2 Tool Implementations (Preserved 100%)
# ---------------------------------------------------------------------------

def tool_cast_persona_and_voice(
    topic: str,
    tone: str = "",
    avoid_persona_ids: list[str] | None = None,
    voice_override: str | None = None,
) -> dict:
    ex = get_recent_exclusions()
    avoid = avoid_persona_ids if avoid_persona_ids is not None else ex["avoid_persona_ids"]
    persona = cast_persona_for_video(topic, tone=tone, avoid_persona_ids=avoid, voice_override=voice_override)
    return {"ok": True, "persona": persona.model_dump(), "available_personas": sorted(PERSONA_ARCHETYPES.keys())}


def tool_draft_conversational_script(
    topic: str,
    brief: str = "",
    duration_sec: int = 45,
    persona_name: str = "the host",
    model: str = DEFAULT_FAST_MODEL,
) -> dict:
    outline, lines, lint_report = draft_conversational_script(
        topic, brief=brief, duration_sec=duration_sec, persona_name=persona_name, model=model
    )
    return {
        "ok": True,
        "outline": outline.model_dump(),
        "lines": [l.model_dump() for l in lines],
        "lint_report": lint_report,
    }


def tool_compose_scene_graph(
    topic: str,
    outline: dict,
    lines: list[dict],
    persona: dict,
    theme_id: str | None = None,
    bgm_track_id: str | None = None,
    out_spec_path: str = "output/_mcp_draft_spec.json",
    model: str = DEFAULT_FAST_MODEL,
) -> dict:
    from engine.audio.bgm_selector import select_bgm_program
    from engine.schema_v2 import CharacterPersona
    from engine.script.conversational_writer import BeatPlanDraft, ConversationalBeatLine

    ex = get_recent_exclusions()
    theme = get_theme(theme_id) if theme_id else pick_theme_for_topic(topic, exclude_ids=ex["avoid_theme_ids"])
    persona_obj = CharacterPersona.model_validate(persona)
    outline_obj = BeatPlanDraft.model_validate(outline)
    line_objs = [ConversationalBeatLine.model_validate(l) for l in lines]

    matcher = AssetMatcher()
    drawable = sorted({i["name"].replace("_", " ") for i in matcher.svg_items + matcher.glb_items})
    beats = stage_scenes_from_script(
        topic, outline_obj, line_objs, drawable, allow_manga_sfx=theme.allow_manga_sfx_text, model=model
    )
    audio = select_bgm_program(
        topic, preferred_track_id=bgm_track_id, avoid_track_ids=ex["avoid_bgm_ids"], avoid_pairs=ex["avoid_bgm_pairs"]
    )
    spec = VideoSpecV2(
        version="2.0",
        topic=topic,
        title=outline_obj.title.upper(),
        theme=theme,
        character=persona_obj,
        audio=audio,
        beats=beats,
    )
    p = Path(out_spec_path)
    if not p.is_absolute():
        p = ROOT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
    return {
        "ok": True,
        "spec_path": str(p),
        "title": spec.title,
        "theme_id": spec.theme.theme_id,
        "persona_id": spec.character.persona_id,
        "bgm_track_id": spec.audio.bgm_track_id,
        "beats_count": len(spec.beats),
    }


def tool_source_sfx(query: str, cue_id: str, max_dur_sec: float = 2.0) -> dict:
    return source_cc0_sfx(query, cue_id, max_dur_sec=max_dur_sec)


def tool_compile_and_lock(spec_path: str, work_dir: str = "output/_work_mcp") -> dict:
    sp = Path(spec_path) if Path(spec_path).is_absolute() else ROOT / spec_path
    wd = Path(work_dir) if Path(work_dir).is_absolute() else ROOT / work_dir
    spec = VideoSpecV2.model_validate_json(sp.read_text(encoding="utf-8"))
    locked = compile_and_lock_spec(spec, wd)
    beats_with_props = sum(1 for b in locked.beats if any(p.kind != "none" for p in b.props))
    return {
        "ok": True,
        "locked_spec_path": str(wd / "locked_spec_v2.json"),
        "duration_sec": locked.duration_sec,
        "total_frames": locked.total_frames,
        "prop_coverage_pct": round(100.0 * beats_with_props / max(1, len(locked.beats)), 1),
    }


def tool_render_contact_sheet(locked_spec_path: str, out_png: str = "output/_work_mcp/contact_sheet.png") -> dict:
    lp = Path(locked_spec_path) if Path(locked_spec_path).is_absolute() else ROOT / locked_spec_path
    op = Path(out_png) if Path(out_png).is_absolute() else ROOT / out_png
    spec = VideoSpecV2.model_validate_json(lp.read_text(encoding="utf-8"))
    png = render_contact_sheet_v2(spec, op)
    return {"ok": True, "contact_sheet_png": str(png), "beats_count": len(spec.beats)}


def tool_render_final_video(
    locked_spec_path: str,
    output_mp4: str = "output/mcp_output.mp4",
    dual_audio: bool = False,
) -> dict:
    lp = Path(locked_spec_path) if Path(locked_spec_path).is_absolute() else ROOT / locked_spec_path
    om = Path(output_mp4) if Path(output_mp4).is_absolute() else ROOT / output_mp4
    spec = VideoSpecV2.model_validate_json(lp.read_text(encoding="utf-8"))
    rep = render_spec_v2(spec, om, lp.parent, dual_audio=dual_audio)
    return {"ok": True, **rep}


def tool_audit_video_qc(output_mp4: str, locked_spec_path: str, brief: str = "") -> dict:
    om = Path(output_mp4) if Path(output_mp4).is_absolute() else ROOT / output_mp4
    lp = Path(locked_spec_path) if Path(locked_spec_path).is_absolute() else ROOT / locked_spec_path
    spec = VideoSpecV2.model_validate_json(lp.read_text(encoding="utf-8"))
    rep = run_qc_audit(om, spec, frames_dir=lp.parent / "frames", brief=brief)
    return {"ok": True, **rep}


# ---------------------------------------------------------------------------
# Kaiga v3 Frontier MCP Tool Implementations (For Codex / Antigravity Brain!)
# ---------------------------------------------------------------------------

def tool_fetch_public_domain_data(
    source_type: str,
    query_or_id: str,
    extra_param: str = "",
    out_json_path: str = "",
) -> dict:
    """Fetches 100% copyright-safe raw data from SEC EDGAR, FRED, World Bank, arXiv, GitHub, or CSV."""
    st = source_type.strip().lower()
    if st == "sec_edgar":
        series, prov = fetch_sec_edgar_facts(query_or_id)
    elif st == "fred":
        series, prov = fetch_fred_csv_series(query_or_id)
    elif st == "world_bank":
        ind = extra_param or "NY.GDP.MKTP.CD"
        series, prov = fetch_world_bank_indicator(query_or_id, ind)
    elif st == "arxiv":
        series, prov = fetch_arxiv_trend(query_or_id)
    elif st == "github":
        series, prov = fetch_github_repo_stats(query_or_id)
    elif st == "user_csv":
        series, prov = load_csv_series(query_or_id)
    else:
        raise ValueError(f"Unsupported source_type '{source_type}'.")

    payload = {"series": series.model_dump(), "provenance": prov.model_dump()}
    if out_json_path:
        p = Path(out_json_path) if Path(out_json_path).is_absolute() else ROOT / out_json_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return {"ok": True, **payload}


def tool_get_simulation_template(sim_kind: str, title: str = "") -> dict:
    sim, prov = get_simulation_template(sim_kind, title=title)  # type: ignore[arg-type]
    return {"ok": True, "simulation": sim.model_dump(), "provenance": prov.model_dump()}


def tool_master_voice_mode_a(
    raw_audio_path: str,
    out_wav_path: str = "output/mastered_voice_a.wav",
    eq_preset: str = "kaiga_broadcast_warm",
    remove_dead_air_ms: int = 650,
) -> dict:
    om = Path(out_wav_path) if Path(out_wav_path).is_absolute() else ROOT / out_wav_path
    rep = master_human_voice(raw_audio_path, om, eq_preset=eq_preset, remove_dead_air_ms=remove_dead_air_ms)
    return {"ok": True, **rep}


def tool_validate_and_save_v3_spec(
    spec_json: dict | str,
    out_spec_path: str = "output/kaiga_mcp_spec_v3.json",
) -> dict:
    """Validates a Frontier AI (Antigravity / Codex) authored VideoSpecV3 JSON against copyright & lint rules."""
    raw = json.dumps(spec_json) if isinstance(spec_json, dict) else spec_json
    spec = VideoSpecV3.model_validate_json(raw)
    lint = lint_v3_spec(spec)
    p = Path(out_spec_path) if Path(out_spec_path).is_absolute() else ROOT / out_spec_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
    return {"ok": lint["passed"], "spec_path": str(p), "lint": lint, "beats_count": len(spec.beats)}


def tool_compile_v3_episode(
    spec_path: str,
    out_dir: str = "output/kaiga_mcp_episode",
    bundle_all: bool = True,
    preview_only: bool = False,
    include_sandbox: bool = False,
) -> dict:
    """Compiles any VideoSpecV3 into Video (16:9 + 9:16 Shorts), LinkedIn Carousel PDF, and Images (3 Thumbnails, Slide PNGs, Summary Poster PNG)."""
    sp = Path(spec_path) if Path(spec_path).is_absolute() else ROOT / spec_path
    od = Path(out_dir) if Path(out_dir).is_absolute() else ROOT / out_dir
    spec = VideoSpecV3.model_validate_json(sp.read_text(encoding="utf-8"))
    rep = compile_v3_full_bundle(
        spec,
        od,
        bundle_all=bundle_all,
        preview_only=preview_only,
        include_sandbox=include_sandbox,
    )
    return {"ok": True, **rep}


def tool_plan_v3_from_voice_memo(
    voice_audio_path: str,
    topic: str = "",
    niche_id: str = "b2b_client_studio",
    brand_id: str = "kaiga_kozo_classic",
    out_spec_path: str = "output/memo_spec_v3.json",
) -> dict:
    spec = plan_v3_from_voice_memo(voice_audio_path, topic=topic, niche_id=niche_id, brand_id=brand_id)
    p = Path(out_spec_path) if Path(out_spec_path).is_absolute() else ROOT / out_spec_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
    return {"ok": True, "spec_path": str(p), "beats_count": len(spec.beats), "title": spec.title}


def tool_audit_v3_provenance_qc(output_mp4: str, locked_spec_path: str) -> dict:
    om = Path(output_mp4) if Path(output_mp4).is_absolute() else ROOT / output_mp4
    lp = Path(locked_spec_path) if Path(locked_spec_path).is_absolute() else ROOT / locked_spec_path
    spec = VideoSpecV3.model_validate_json(lp.read_text(encoding="utf-8"))
    rep = run_v3_provenance_qc(om, spec, frames_dir=lp.parent / "frames_v3")
    return {"ok": True, **rep}


TOOLS: dict[str, tuple[str, dict, Any]] = {
    # Legacy v2 tools
    "cast_persona_and_voice": (
        "Cast one distinct v2 host persona and matched signature voice.",
        {"type": "object", "properties": {"topic": {"type": "string"}, "tone": {"type": "string"}, "avoid_persona_ids": {"type": "array", "items": {"type": "string"}}, "voice_override": {"type": "string"}}, "required": ["topic"]},
        tool_cast_persona_and_voice,
    ),
    "draft_conversational_script": (
        "Run legacy v2 conversational scriptwriter and linter.",
        {"type": "object", "properties": {"topic": {"type": "string"}, "brief": {"type": "string"}, "duration_sec": {"type": "integer"}, "persona_name": {"type": "string"}, "model": {"type": "string"}}, "required": ["topic"]},
        tool_draft_conversational_script,
    ),
    "compose_scene_graph": (
        "Compose a validated VideoSpecV2 scene graph.",
        {"type": "object", "properties": {"topic": {"type": "string"}, "outline": {"type": "object"}, "lines": {"type": "array"}, "persona": {"type": "object"}, "theme_id": {"type": "string"}, "bgm_track_id": {"type": "string"}, "out_spec_path": {"type": "string"}}, "required": ["topic", "outline", "lines", "persona"]},
        tool_compose_scene_graph,
    ),
    "source_sfx": (
        "Resolve procedural foley or CC0 Freesound SFX.",
        {"type": "object", "properties": {"query": {"type": "string"}, "cue_id": {"type": "string"}, "max_dur_sec": {"type": "number"}}, "required": ["query", "cue_id"]},
        tool_source_sfx,
    ),
    "compile_and_lock": (
        "Compile VideoSpecV2 into locked_spec_v2.json.",
        {"type": "object", "properties": {"spec_path": {"type": "string"}, "work_dir": {"type": "string"}}, "required": ["spec_path"]},
        tool_compile_and_lock,
    ),
    "render_contact_sheet": (
        "Render a v2 preview contact sheet PNG.",
        {"type": "object", "properties": {"locked_spec_path": {"type": "string"}, "out_png": {"type": "string"}}, "required": ["locked_spec_path"]},
        tool_render_contact_sheet,
    ),
    "render_final_video": (
        "Render v2 final video + QC.",
        {"type": "object", "properties": {"locked_spec_path": {"type": "string"}, "output_mp4": {"type": "string"}, "dual_audio": {"type": "boolean"}}, "required": ["locked_spec_path"]},
        tool_render_final_video,
    ),
    "audit_video_qc": (
        "Run v2 QC audit.",
        {"type": "object", "properties": {"output_mp4": {"type": "string"}, "locked_spec_path": {"type": "string"}, "brief": {"type": "string"}}, "required": ["output_mp4", "locked_spec_path"]},
        tool_audit_video_qc,
    ),
    # Kaiga v3 Frontier MCP tools
    "fetch_public_domain_data": (
        "OPTIONAL helper: fetch raw SEC EDGAR, FRED, World Bank, arXiv, GitHub, or CSV data. Skip whenever you extract and cite public facts directly.",
        {"type": "object", "properties": {"source_type": {"type": "string"}, "query_or_id": {"type": "string"}, "extra_param": {"type": "string"}, "out_json_path": {"type": "string"}}, "required": ["source_type", "query_or_id"]},
        tool_fetch_public_domain_data,
    ),
    "get_simulation_template": (
        "Get a calibrated Stress-Test Bench SimulationModelSpec (unit_economics_runway, queue_latency_cascade, token_cost_scaling, compound_cashflow, supply_chain_shock).",
        {"type": "object", "properties": {"sim_kind": {"type": "string"}, "title": {"type": "string"}}, "required": ["sim_kind"]},
        tool_get_simulation_template,
    ),
    "master_voice_mode_a": (
        "Process raw human voice recording via DeepFilterNet3 + Pedalboard into 48 kHz studio WAV.",
        {"type": "object", "properties": {"raw_audio_path": {"type": "string"}, "out_wav_path": {"type": "string"}, "eq_preset": {"type": "string"}, "remove_dead_air_ms": {"type": "integer"}}, "required": ["raw_audio_path"]},
        tool_master_voice_mode_a,
    ),
    "validate_and_save_v3_spec": (
        "Validate a Codex/Antigravity-authored VideoSpecV3 JSON against copyright firewall & anti-slop linter and save to disk.",
        {"type": "object", "properties": {"spec_json": {"type": "object"}, "out_spec_path": {"type": "string"}}, "required": ["spec_json"]},
        tool_validate_and_save_v3_spec,
    ),
    "plan_v3_from_voice_memo": (
        "Convert a raw human voice memo into a synchronized VideoSpecV3 JSON.",
        {"type": "object", "properties": {"voice_audio_path": {"type": "string"}, "topic": {"type": "string"}, "niche_id": {"type": "string"}, "brand_id": {"type": "string"}, "out_spec_path": {"type": "string"}}, "required": ["voice_audio_path"]},
        tool_plan_v3_from_voice_memo,
    ),
    "compile_v3_episode": (
        "Compile VideoSpecV3 into 3 core deliverables: Video (16:9 MP4 + 9:16 Shorts), PDF (LinkedIn Carousel), and Images (3 Thumbnails + Slide PNGs + Summary Poster PNG). HTML sandbox is disabled unless include_sandbox=true.",
        {"type": "object", "properties": {"spec_path": {"type": "string"}, "out_dir": {"type": "string"}, "bundle_all": {"type": "boolean"}, "preview_only": {"type": "boolean"}, "include_sandbox": {"type": "boolean"}}, "required": ["spec_path"]},
        tool_compile_v3_episode,
    ),
    "audit_v3_provenance_qc": (
        "Run Kaiga v3 Copyright Provenance, Visual Dead-Zone, Text Overflow & -14 LUFS QC audit.",
        {"type": "object", "properties": {"output_mp4": {"type": "string"}, "locked_spec_path": {"type": "string"}}, "required": ["output_mp4", "locked_spec_path"]},
        tool_audit_v3_provenance_qc,
    ),
}


def handle_jsonrpc_request(req: dict) -> dict | None:
    """Handles one MCP JSON-RPC 2.0 request (used by stdlib fallback transport and smoke tests)."""
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if req_id is None:
        return None

    try:
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"resources": {}, "tools": {}},
                "serverInfo": {"name": "kinetic-manga-engine-v2", "version": "3.0.0"},
            }
        elif method == "resources/list":
            result = {
                "resources": [
                    {"uri": uri, "name": name, "description": desc, "mimeType": "application/json"}
                    for uri, (name, desc, _) in RESOURCES.items()
                ]
            }
        elif method == "resources/read":
            uri = params.get("uri", "")
            if uri not in RESOURCES:
                raise ValueError(f"Unknown resource URI: {uri}")
            _, _, fn = RESOURCES[uri]
            result = {"contents": [{"uri": uri, "mimeType": "application/json", "text": fn()}]}
        elif method == "tools/list":
            result = {
                "tools": [
                    {"name": name, "description": desc, "inputSchema": schema}
                    for name, (desc, schema, _) in TOOLS.items()
                ]
            }
        elif method == "tools/call":
            tname = params.get("name", "")
            args = params.get("arguments") or {}
            if tname not in TOOLS:
                raise ValueError(f"Unknown tool: {tname}")
            _, _, fn = TOOLS[tname]
            out = fn(**args)
            result = {"content": [{"type": "text", "text": json.dumps(out, indent=2)}], "isError": False}
        else:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    except Exception as exc:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32000, "message": str(exc)}}


KAIGA_MCP_INSTRUCTIONS = (
    "You are acting as Kaiga Studio's sole Frontier Intelligence & Editorial Director. "
    "No local LLM runs in this workflow: YOU own 100% of research, factual data extraction, narrative design, "
    "scriptwriting, chart data, simulation parameterization, and thumbnail/carousel copy. "
    "Read kme://v3/schema, kme://v3/niches, and kme://v3/brands first. Extract real public numbers yourself "
    "(citing source_type='ai_researched_public_data' or calling fetch_public_domain_data optionally), "
    "pick or customize a simulation via get_simulation_template, write cohesive multi-chapter causal beats "
    "(with contractions, zero AI-slop openers, and diverse scene_kind visuals), validate cleanly via "
    "validate_and_save_v3_spec until ok=true, then compile via compile_v3_episode. "
    "Note: DeepFilterNet3 + faster-whisper ONLY execute if voice.mode='human_mode_a' with custom user voice audio."
)


def create_mcp_server():
    """Builds and configures an MCPServer instance with all Kaiga v2 + v3 resources and tools."""
    from mcp.server.mcpserver import MCPServer

    mcp = MCPServer("kinetic-manga-engine-v3", instructions=KAIGA_MCP_INSTRUCTIONS)
    for uri, (_, desc, fn) in RESOURCES.items():
        mcp.resource(uri, description=desc, mime_type="application/json")(fn)
    for name, (desc, _, fn) in TOOLS.items():
        mcp.tool(name=name, description=desc)(fn)
    return mcp


def serve(
    transport: str = "stdio",
    *,
    host: str = "127.0.0.1",
    port: int = 8766,
    tunneled: bool = False,
) -> None:
    """Starts Kaiga MCP server over local stdio or Streamable HTTP / SSE for ChatGPT Developer Mode."""
    if transport != "stdio":
        from mcp.server.transport_security import TransportSecuritySettings

        mcp = create_mcp_server()
        sec = TransportSecuritySettings(enable_dns_rebinding_protection=not tunneled)
        endpoint = "/mcp" if transport == "streamable-http" else "/sse"
        sys.stderr.write(f"Kaiga MCP v3 ({transport}) listening at http://{host}:{port}{endpoint}\n")
        sys.stderr.flush()
        if transport == "streamable-http":
            mcp.run(
                transport="streamable-http",
                host=host,
                port=port,
                stateless_http=True,
                json_response=True,
                transport_security=sec,
            )
        else:
            mcp.run(transport="sse", host=host, port=port, transport_security=sec)
        return

    try:
        mcp = create_mcp_server()
        mcp.run(transport="stdio")
        return
    except ImportError:
        pass

    try:
        from mcp.server.fastmcp import FastMCP  # type: ignore

        mcp_legacy = FastMCP("kinetic-manga-engine-v3")
        for uri, (_, desc, fn) in RESOURCES.items():
            mcp_legacy.resource(uri, description=desc, mime_type="application/json")(fn)
        for name, (desc, _, fn) in TOOLS.items():
            mcp_legacy.tool(name=name, description=desc)(fn)
        mcp_legacy.run(transport="stdio")
        return
    except ImportError:
        pass

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_jsonrpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


def serve_stdio() -> None:
    serve(transport="stdio")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kaiga v3 MCP Server (stdio, streamable-http, sse)")
    parser.add_argument("--transport", default="stdio", choices=["stdio", "streamable-http", "sse"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument(
        "--tunneled",
        action="store_true",
        help="Allow external Host headers when proxied via cloudflared/ngrok for ChatGPT Developer Mode.",
    )
    cli_args = parser.parse_args()
    serve(cli_args.transport, host=cli_args.host, port=cli_args.port, tunneled=cli_args.tunneled)
