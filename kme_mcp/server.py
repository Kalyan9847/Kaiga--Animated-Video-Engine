"""Local Model Context Protocol (MCP) Server for Universal AI-Pluggable Video Engine v2.

Supports `mcp.server.fastmcp.FastMCP` when installed (`uv pip install --python km/Scripts/python.exe mcp`),
with a zero-dependency standard-library JSON-RPC 2.0 stdio transport fallback so any MCP client
(Antigravity, Claude Code, Cursor, or automated test harnesses) can plug in immediately.
"""

from __future__ import annotations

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
from engine.qa.qc_gate import run_qc_audit
from engine.qa.uniqueness_ledger import get_recent_exclusions
from engine.schema_v2 import VideoSpecV2
from engine.script.conversational_writer import (
    DEFAULT_FAST_MODEL,
    draft_conversational_script,
    stage_scenes_from_script,
)
from engine.themes import THEME_REGISTRY, get_theme, pick_theme_for_topic
from planner.asset_matcher import AssetMatcher
from planner.audio_lock import DEFAULT_VOICES_PATH

# ---------------------------------------------------------------------------
# Resource Providers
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
            "blend_syntax_example": "am_michael:0.7,bm_daniel:0.3",
            "qwen3_local_ref_available": (ROOT / "assets" / "tts" / "my_voice.wav").exists(),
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
            "time_of_day": ["dawn", "morning", "noon", "afternoon", "sunset", "night", "studio"],
            "ambient_motion": ["none", "sunbeams_drift", "floating_particles", "steam_rise", "rain_streaks", "neural_pulses", "cloud_pan", "grid_scroll"],
        },
        indent=2,
    )


def res_props() -> str:
    matcher = AssetMatcher()
    return json.dumps(
        {
            "svg_count": len(matcher.svg_items),
            "glb_count": len(matcher.glb_items),
            "svg_names": [i["name"] for i in matcher.svg_items],
            "glb_names": [i["name"] for i in matcher.glb_items],
            "sfx_cues": [c["id"] for c in ensure_sfx_library().get("cues", [])],
        },
        indent=2,
    )


RESOURCES: dict[str, tuple[str, str, Any]] = {
    "kme://catalog/themes": ("Visual Theme Registry", "Registered themes and ThemeTokens JSON schema", res_themes),
    "kme://catalog/voices": ("Voice Catalog", "All 54 Kokoro voices, blend syntax, and Qwen3-TTS availability", res_voices),
    "kme://catalog/bgm": ("Programmatic BGM Library", "10 original BGM tracks with BPM and section offsets", res_bgm),
    "kme://catalog/environments": ("Dynamic Background Environments", "Procedural background presets, lighting, and ambient motion", res_environments),
    "kme://catalog/props": ("Props & SFX Catalog", "Verified MIT/CC0 2D SVG props, 3D GLBs, and SFX cues", res_props),
}


# ---------------------------------------------------------------------------
# Tool Implementations (always return compact <64KB JSON with file paths)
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


TOOLS: dict[str, tuple[str, dict, Any]] = {
    "cast_persona_and_voice": (
        "Cast one distinct host persona and matched signature voice while avoiding recent channel repeats.",
        {"type": "object", "properties": {"topic": {"type": "string"}, "tone": {"type": "string"}, "avoid_persona_ids": {"type": "array", "items": {"type": "string"}}, "voice_override": {"type": "string"}}, "required": ["topic"]},
        tool_cast_persona_and_voice,
    ),
    "draft_conversational_script": (
        "Run the 2-pass conversational scriptwriter and anti-robotic linter.",
        {"type": "object", "properties": {"topic": {"type": "string"}, "brief": {"type": "string"}, "duration_sec": {"type": "integer"}, "persona_name": {"type": "string"}, "model": {"type": "string"}}, "required": ["topic"]},
        tool_draft_conversational_script,
    ),
    "compose_scene_graph": (
        "Compose a validated VideoSpecV2 scene graph from script, persona, theme, and BGM.",
        {"type": "object", "properties": {"topic": {"type": "string"}, "outline": {"type": "object"}, "lines": {"type": "array"}, "persona": {"type": "object"}, "theme_id": {"type": "string"}, "bgm_track_id": {"type": "string"}, "out_spec_path": {"type": "string"}}, "required": ["topic", "outline", "lines", "persona"]},
        tool_compose_scene_graph,
    ),
    "source_sfx": (
        "Resolve procedural foley or CC0 Freesound SFX with measured peak_lag_frames.",
        {"type": "object", "properties": {"query": {"type": "string"}, "cue_id": {"type": "string"}, "max_dur_sec": {"type": "number"}}, "required": ["query", "cue_id"]},
        tool_source_sfx,
    ),
    "compile_and_lock": (
        "Compile VideoSpecV2: synthesize TTS audio lock, resolve props/SFX, and output locked_spec_v2.json.",
        {"type": "object", "properties": {"spec_path": {"type": "string"}, "work_dir": {"type": "string"}}, "required": ["spec_path"]},
        tool_compile_and_lock,
    ),
    "render_contact_sheet": (
        "Render a labeled per-beat preview contact sheet PNG before full encode.",
        {"type": "object", "properties": {"locked_spec_path": {"type": "string"}, "out_png": {"type": "string"}}, "required": ["locked_spec_path"]},
        tool_render_contact_sheet,
    ),
    "render_final_video": (
        "Render full Remotion sequence + two-pass 48kHz -14 LUFS FFmpeg mux + QC audit.",
        {"type": "object", "properties": {"locked_spec_path": {"type": "string"}, "output_mp4": {"type": "string"}, "dual_audio": {"type": "boolean"}}, "required": ["locked_spec_path"]},
        tool_render_final_video,
    ),
    "audit_video_qc": (
        "Run technical, loudness, black-frame, flash, prop coverage, and YPP uniqueness audit.",
        {"type": "object", "properties": {"output_mp4": {"type": "string"}, "locked_spec_path": {"type": "string"}, "brief": {"type": "string"}}, "required": ["output_mp4", "locked_spec_path"]},
        tool_audit_video_qc,
    ),
}


def handle_jsonrpc_request(req: dict) -> dict | None:
    """Handles one MCP JSON-RPC 2.0 request (used by stdlib fallback transport and smoke tests)."""
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if req_id is None:
        return None  # Notification (e.g. notifications/initialized)

    try:
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"resources": {}, "tools": {}},
                "serverInfo": {"name": "kinetic-manga-engine-v2", "version": "2.0.0"},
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


def serve_stdio() -> None:
    try:
        from mcp.server.fastmcp import FastMCP

        mcp = FastMCP("kinetic-manga-engine-v2")
        for uri, (_, desc, fn) in RESOURCES.items():
            mcp.resource(uri, description=desc, mime_type="application/json")(fn)
        for name, (desc, _, fn) in TOOLS.items():
            mcp.tool(name=name, description=desc)(fn)
        mcp.run(transport="stdio")
        return
    except ImportError:
        pass

    # Standard-library line-delimited JSON-RPC 2.0 MCP fallback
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


if __name__ == "__main__":
    serve_stdio()
