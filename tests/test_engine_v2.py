"""Unit and contract tests for Universal Engine v2 (Schema, Conversational Linter, Persona Coherence, Audio v2, MCP)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from capture.audio_mux import build_ffmpeg_mux_command
from engine.audio.bgm_selector import load_bgm_manifest, select_bgm_program
from engine.audio.foley_and_sfx import ensure_sfx_library
from engine.characters.persona_factory import PERSONA_ARCHETYPES, cast_persona_for_video
from engine.qa.uniqueness_ledger import check_uniqueness, record_video_history
from engine.schema_v2 import (
    BackgroundSpec,
    CameraSpec,
    CharacterAction,
    CharacterPersona,
    MotionGraphicPrimitive,
    SceneBeatV2,
    SfxEvent,
    StagedProp,
    VideoSpecV2,
    VoiceSignature,
)
from engine.script.linter import lint_script_beats, pick_clean_impact_word, strip_display_markup
from engine.themes import get_theme, pick_theme_for_topic
from kme_mcp.server import handle_jsonrpc_request
from planner.asset_matcher import AssetMatcher
from planner.audio_lock import parse_spoken_display_segments, synthesize_locked_narration


def test_persona_voice_gender_coherence_validator():
    # Every built-in archetype must pass validation cleanly
    assert len(PERSONA_ARCHETYPES) >= 10
    for pid, p in PERSONA_ARCHETYPES.items():
        assert p.persona_id == pid

    # Masculine persona + female Kokoro voice must be rejected
    with pytest.raises(ValueError, match="cannot use female Kokoro voice"):
        CharacterPersona(
            persona_id="bad_m",
            display_name="BadM",
            body_build="average",
            face_shape="oval",
            skin_hex="#E0AC84",
            hair_style="short_crop",
            hair_hex="#222222",
            hair_highlight_hex="#444444",
            eye_style="friendly_oval",
            eye_hex="#2563EB",
            outfit_style="hoodie",
            outfit_top_hex="#334155",
            outfit_bottom_hex="#1E293B",
            voice=VoiceSignature(
                voice_spec="af_heart",
                gender_presentation="masculine",
                energy_profile="warm_friendly",
            ),
        )

    # Casting with an explicit male voice override automatically selects a masculine persona
    p_cast = cast_persona_for_video("Why tea wakes you up", voice_override="am_michael:0.7,bm_daniel:0.3")
    assert p_cast.voice.gender_presentation == "masculine"
    assert p_cast.facial_hair in ("none", "stubble", "short_beard", "mustache", "goatee")


def test_spoken_display_span_alignment_and_audio_lock(tmp_path: Path):
    raw = "Wait [[sixty to ninety minutes|60-90 min]] before your [[two P M|2 PM]] crash."
    spoken, disp = strip_display_markup(raw)
    assert spoken == "Wait sixty to ninety minutes before your two P M crash."
    assert disp == "Wait 60-90 min before your 2 PM crash."

    sp2, segs = parse_spoken_display_segments(raw)
    assert sp2 == spoken
    assert any(d == "2" or d == "PM" or "60-90" in d for d, _, _ in segs)

    beats = [
        {"beat_id": 1, "narration": raw, "impact_word": "60-90", "target_pace": "snappy"},
        {"beat_id": 2, "narration": "Grab water and sunlight first!", "impact_word": "sunlight", "target_pace": "breathe_hold"},
    ]
    wav_out = tmp_path / "narr_v2.wav"
    _, dur_sec, total_frames, locked = synthesize_locked_narration(
        beats, wav_out, voice="am_michael:0.7,bm_daniel:0.3", speed=1.05
    )
    assert wav_out.exists() and dur_sec > 2.0 and total_frames > 48
    data, sr = sf.read(str(wav_out))
    assert sr == 24000 and len(data) > 24000
    disp_words = [w["text"] for w in locked[0]["words"]]
    assert "PM" in disp_words and "sixty" not in disp_words


def test_conversational_linter_catches_robotic_leaks_and_stopwords():
    bad_beats = [
        {"beat_id": 1, "narration": "Title card zooms in while you wake up feeling very tired and groggy.", "impact_word": "the", "emotion_end": "curious"},
        {"beat_id": 2, "narration": "Let your body wake up naturally with smooth steady morning energy and clear focus.", "impact_word": "energy", "emotion_end": "tired"},
    ]
    rep = lint_script_beats(bad_beats, brief="drink water and get sunlight")
    codes = {i.code for i in rep.issues}
    assert not rep.passed
    assert "STAGE_LEAK" in codes
    assert "BAD_IMPACT_WORD" in codes
    assert "EMOTION_MISMATCH" in codes
    assert "water" in rep.missing_brief_terms and "sunlight" in rep.missing_brief_terms

    imp = pick_clean_impact_word("My eyes widen as the coffee hits!", "My")
    assert imp.lower() not in ("my", "the", "as")


def test_synonym_prop_matcher_and_reusable_anchor():
    matcher = AssetMatcher()
    props = [
        StagedProp(prop_id="p1", query="sun", slot="top_right", reusable_anchor=False),
        StagedProp(prop_id="p2", query="hot_beverage", slot="mid_right", reusable_anchor=True),
    ]
    # Even when narration says "morning light" and "coffee", synonym tags resolve both!
    resolved1 = matcher.resolve_staged_props(props, evidence_text="Get bright morning light before drinking coffee.")
    assert len(resolved1) == 2
    assert "sun.svg" in resolved1[0].resolved_path
    assert "hot_beverage.svg" in resolved1[1].resolved_path

    # Reusable anchor hot_beverage can recur across beats!
    used = {"svg_props/sun.svg"}
    resolved2 = matcher.resolve_staged_props(
        [StagedProp(prop_id="p3", query="hot_beverage", slot="top_right", reusable_anchor=True)],
        evidence_text="Wait before your first cup of coffee.",
        used_paths=used,
    )
    assert len(resolved2) == 1 and "hot_beverage.svg" in resolved2[0].resolved_path


def test_10_bgm_library_and_v2_ffmpeg_48khz_mux_and_uniqueness(tmp_path: Path):
    tracks = load_bgm_manifest()
    assert len(tracks) == 10
    assert len({t["id"] for t in tracks}) == 10

    sfx_man = ensure_sfx_library()
    assert len(sfx_man["cues"]) >= 24

    bgm = select_bgm_program("Why Drinking Coffee Right at Wakeup Crashes You at 2 PM")
    assert bgm.bgm_track_id in ("morning_lofi", "curious_pluck", "calm_cosmos")
    assert (ROOT / bgm.bgm_path).exists()

    persona = cast_persona_for_video("coffee", voice_override="am_michael:0.7,bm_daniel:0.3")
    theme = get_theme("editorial_cream")
    spec = VideoSpecV2(
        job_id="testjob",
        topic="Coffee Crash",
        title="COFFEE CRASH",
        theme=theme,
        character=persona,
        audio=bgm,
        narration_wav=str(tmp_path / "narr.wav"),
        total_frames=240,
        duration_sec=10.0,
        beats=[
            SceneBeatV2(
                beat_id=1, role="hook", narration="Grab water first.", impact_word="water",
                background=BackgroundSpec(preset_id="bedroom_morning_sun"),
                sfx_events=[SfxEvent(cue_id="alarm_tick", trigger_at="beat_start")],
                start_frame=0, end_frame=48, impact_word_frame=24,
            ),
            SceneBeatV2(
                beat_id=2, role="science", narration="Adenosine builds up.", impact_word="Adenosine",
                background=BackgroundSpec(preset_id="neural_synapse_lab"),
                start_frame=48, end_frame=96, impact_word_frame=70,
            ),
            SceneBeatV2(
                beat_id=3, role="crash", narration="Then comes the crash.", impact_word="crash",
                background=BackgroundSpec(preset_id="office_2pm_slump"),
                start_frame=96, end_frame=144, impact_word_frame=120,
            ),
            SceneBeatV2(
                beat_id=4, role="fix", narration="Wait sixty minutes.", impact_word="sixty",
                background=BackgroundSpec(preset_id="morning_terrace"),
                motion_graphic=MotionGraphicPrimitive(kind="progress_meter", title="CLEAR", value=60, max_value=100, unit="%"),
                start_frame=144, end_frame=192, impact_word_frame=168,
            ),
            SceneBeatV2(
                beat_id=5, role="close", narration="Steady all day.", impact_word="Steady",
                background=BackgroundSpec(preset_id="cafe_counter"),
                start_frame=192, end_frame=240, impact_word_frame=216,
            ),
        ],
    )

    uniq = check_uniqueness(spec, history_path=tmp_path / "hist.json")
    assert uniq["ok"] and uniq["distinct_backgrounds_count"] == 5

    cmd = build_ffmpeg_mux_command(tmp_path / "seq", spec, tmp_path / "out.mp4") if False else None
    seq_dir = tmp_path / "seq"
    seq_dir.mkdir()
    (seq_dir / "element-000.jpeg").write_bytes(b"")
    cmd = build_ffmpeg_mux_command(seq_dir, spec, tmp_path / "out.mp4", include_bgm=True)
    assert "-ar" in cmd and cmd[cmd.index("-ar") + 1] == "48000"
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "acompressor=" in fc and "afade=t=in" in fc and "sidechaincompress=" in fc

    cmd_nobgm = build_ffmpeg_mux_command(seq_dir, spec, tmp_path / "nobgm.mp4", include_bgm=False)
    fc_nb = cmd_nobgm[cmd_nobgm.index("-filter_complex") + 1]
    assert "anullsink" in fc_nb


def test_mcp_server_jsonrpc_discovery_and_tools():
    r_init = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert r_init["result"]["serverInfo"]["name"] == "kinetic-manga-engine-v2"

    r_res = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 2, "method": "resources/list", "params": {}})
    uris = {r["uri"] for r in r_res["result"]["resources"]}
    assert {"kme://catalog/themes", "kme://catalog/voices", "kme://catalog/bgm", "kme://catalog/environments", "kme://catalog/props"} <= uris

    r_bgm = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "kme://catalog/bgm"}})
    tracks = json.loads(r_bgm["result"]["contents"][0]["text"])["tracks"]
    assert len(tracks) == 10

    r_tools = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 4, "method": "tools/list", "params": {}})
    tnames = {t["name"] for t in r_tools["result"]["tools"]}
    assert {"cast_persona_and_voice", "draft_conversational_script", "compose_scene_graph", "compile_and_lock", "render_contact_sheet", "render_final_video", "audit_video_qc"} <= tnames

    r_cast = handle_jsonrpc_request({
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {"name": "cast_persona_and_voice", "arguments": {"topic": "Why suspension bridges sway in wind"}},
    })
    cast_out = json.loads(r_cast["result"]["content"][0]["text"])
    assert cast_out["ok"] and cast_out["persona"]["voice"]["voice_spec"]
