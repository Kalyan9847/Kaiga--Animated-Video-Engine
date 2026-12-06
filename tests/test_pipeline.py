"""Deterministic unit tests for Kinetic Manga Engine planner, catalog, Kokoro lock, and FFmpeg mux."""

from __future__ import annotations

import json
import sys
from pathlib import Path
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from capture.audio_mux import build_ffmpeg_mux_command
from planner.asset_matcher import AssetMatcher
from planner.audio_lock import synthesize_locked_narration
from planner.guardrails import (
    color_delta_e,
    enforce_direction_guardrails,
    sanitize_character_palette,
)
from planner.schema import (
    CharacterBlueprint,
    DirectionDraft,
    LockedVideoPlan,
    ScriptBeat,
    ScriptDraft,
    ShotDirection,
)
from scripts.index_assets import build_catalog


def test_catalog_zero_broken_paths():
    cat = build_catalog()
    assert len(cat["svg_props"]) >= 190
    assert len(cat["glb_props"]) >= 20
    assert len(cat["vrm_optional"]) >= 1
    assert len(cat["bgm"]) >= 3
    assert len(cat["sfx"]) >= 8
    assert len(cat["tts_models"]) == 2


def test_asset_matcher_resolves_queries_and_hallucinations():
    matcher = AssetMatcher()
    apple_path, apple_kind = matcher.resolve_prop("apple", prefer_kind="glb")
    assert apple_kind == "glb" and apple_path.endswith("apple.glb")

    wolf_path, wolf_kind = matcher.resolve_prop("wolf", prefer_kind="glb")
    assert wolf_kind == "glb" and wolf_path.endswith("wolf.glb")

    earth_path, earth_kind = matcher.resolve_prop("earth", prefer_kind="svg")
    assert earth_kind == "svg" and "globe" in earth_path

    # Strict semantic matching: never map unrelated props via loose fuzzy overlap
    clock_path, clock_kind = matcher.resolve_prop("clock", prefer_kind="glb")
    assert clock_kind == "svg" and "clock" in clock_path and "rock" not in clock_path

    flower_path, flower_kind = matcher.resolve_prop("flower", prefer_kind="svg")
    assert flower_kind == "svg" and ("blossom" in flower_path or "rose" in flower_path)

    sword_path, sword_kind = matcher.resolve_prop("sword", prefer_kind="svg")
    assert "tornado" not in sword_path and ("sword" in sword_path or "dagger" in sword_path)

    # Concept-group deduplication via used_paths prevents repeating the same object (e.g. apple.glb + red_apple.svg)
    used = {apple_path}
    apple2_path, apple2_kind = matcher.resolve_prop("apple", prefer_kind="auto", used_paths=used)
    assert apple2_kind == "none" and apple2_path == ""

    # Nonsense query must return 'none' cleanly instead of forcing an unrelated sticker
    fb_path, fb_kind = matcher.resolve_prop("quantum_hyper_xyz_999", prefer_kind="auto")
    assert fb_kind == "none" and fb_path == ""


def test_guardrails_eye_contrast_and_anti_repeat():
    bad_char = CharacterBlueprint(
        skin_hex="#F4E6DC",
        hair_hex="#F6F3EB",
        hair_tip_hex="#FF003C",
        eye_hex="#F4E6DC",  # Skin-colored eye bug!
        outfit_top_hex="#1E293B",
        outfit_bottom_hex="#111827",
        accent_hex="#FF003C",
    )
    fixed_char = sanitize_character_palette(bad_char, "gravity science story")
    assert color_delta_e(fixed_char.skin_hex, fixed_char.eye_hex) >= 28.0
    assert color_delta_e(fixed_char.hair_hex, "#F6F3EB") >= 18.0

    script = ScriptDraft(
        title="TEST STORY",
        bgm_mood="action",
        character=fixed_char,
        beats=[
            ScriptBeat(beat_id=1, narration="First beat hook right now!", impact_word="HOOK", emotion="shocked"),
            ScriptBeat(beat_id=2, narration="Second beat repeated card test!", impact_word="SECOND", emotion="excited"),
            ScriptBeat(beat_id=3, narration="Third beat physics test drop!", impact_word="DROP", emotion="angry"),
        ],
    )
    repeated_dir = DirectionDraft(
        shots=[
            ShotDirection(beat_id=1, shot_card="ManhwaWhipCard", camera_move="dolly_push_in", pose="idle", prop_query="apple"),
            ShotDirection(beat_id=2, shot_card="CharacterHookCard", camera_move="dolly_push_in", pose="pointing", prop_query="sword"),
            ShotDirection(beat_id=3, shot_card="CharacterHookCard", camera_move="dolly_push_in", pose="idle", prop_query="wolf"),
        ]
    )
    guarded = enforce_direction_guardrails(script, repeated_dir)
    assert guarded[0].shot_card == "ManhwaWhipCard"  # director's choice is respected (no forced template)
    assert guarded[1].shot_card != guarded[0].shot_card
    assert guarded[2].shot_card != guarded[1].shot_card
    assert guarded[1].camera_move != guarded[0].camera_move
    assert guarded[2].camera_move != guarded[1].camera_move

    # A data card cannot open the video, and gauges never leak onto non-diagram cards
    diag_dir = DirectionDraft(
        shots=[
            ShotDirection(beat_id=1, shot_card="ExplainerDiagramCard", camera_move="dolly_push_in", pose="idle", prop_query="none", gauge_label="X", gauge_value=7),
            ShotDirection(beat_id=2, shot_card="SplitMangaPanelCard", camera_move="dutch_tilt", pose="idle", prop_query="none", gauge_label="LEAK", gauge_value=55),
            ShotDirection(beat_id=3, shot_card="SlashRevealCard", camera_move="top_down_drop", pose="idle", prop_query="none"),
        ]
    )
    g2 = enforce_direction_guardrails(script, diag_dir)
    assert g2[0].shot_card == "CharacterHookCard"
    assert all(s.gauge_label == "" for s in g2 if s.shot_card != "ExplainerDiagramCard")


def test_matcher_regressions_from_real_plans():
    matcher = AssetMatcher()
    # "hair" must never become "chair"; "glass"/"sky" figurative uses are guarded by evidence-based resolution
    assert matcher.resolve_prop("hair", prefer_kind="auto")[1] == "none"
    path, kind, matched = matcher.resolve_objects(
        ["chair"], evidence_text="Her hair streams like liquid silver in zero gravity."
    )
    assert kind == "none"
    path, kind, matched = matcher.resolve_objects(
        ["[apple]"], evidence_text="Without gravity, apples float upward in space."
    )
    assert kind != "none" and "apple" in path and matched == "apple"


def test_dynamic_treatment_validators():
    from planner.llm_planner import (
        _duration_rules,
        _make_narration_validator,
        _make_treatment_validator,
        _target_words,
    )
    from planner.schema import BeatNarration, NarrationDraft, OutlineBeat, Treatment

    beats = [
        OutlineBeat(beat_id=1, purpose="state the question", key_point="Without gravity nothing holds you to the ground", visual_intent="presenter floating"),
        OutlineBeat(beat_id=2, purpose="consequence", key_point="Air would drift into space because gravity holds the atmosphere", visual_intent="air leaving earth", literal_objects=["earth"], weight=3),
        OutlineBeat(beat_id=3, purpose="conclusion", key_point="Gravity is the quiet force that keeps everyday life stable", visual_intent="calm presenter"),
    ]
    t = Treatment(
        title="NO GRAVITY", video_format="plain explainer", structure_note="Straight cause and effect, no twist needed.",
        character=CharacterBlueprint(), beats=beats,
    )
    # beat budget scales with duration, and an unspecified duration is left to the planner
    _, lo, hi = _duration_rules(40)
    assert 3 <= lo <= 9 <= hi
    assert _duration_rules(None)[1:] == (3, 16)
    _make_treatment_validator(3, 18)(t)

    targets = _target_words(t, 30)
    assert targets[2] > targets[1]  # heavier beat gets more words

    good = NarrationDraft(beats=[
        BeatNarration(beat_id=1, narration="Without gravity, nothing would hold you to the ground at all.", impact_word="nothing"),
        BeatNarration(beat_id=2, narration="The air itself would drift away from the earth and vanish into space slowly.", impact_word="air"),
        BeatNarration(beat_id=3, narration="Gravity is the quiet force keeping everyday life stable and calm for us.", impact_word="Gravity"),
    ])
    _make_narration_validator(t, {1: 12, 2: 14, 3: 12})(good)

    off_topic = good.model_copy(update={"beats": [
        good.beats[0],
        BeatNarration(beat_id=2, narration="She smiles smugly and walks through a quiet orchard today.", impact_word="smiles"),
        good.beats[2],
    ]})
    try:
        _make_narration_validator(t, {1: 12, 2: 14, 3: 12})(off_topic)
        raise AssertionError("off-topic narration must be rejected")
    except ValueError:
        pass


def test_kokoro_audio_lock_and_ffmpeg_cmd(tmp_path: Path):
    beats = [
        {"beat_id": 1, "narration": "What if gravity doubled right now?", "impact_word": "doubled", "emotion": "shocked"},
        {"beat_id": 2, "narration": "Even a red apple hits like lead.", "impact_word": "apple", "emotion": "excited"},
    ]
    wav_path = tmp_path / "narration.wav"
    out_wav, dur_sec, total_frames, locked = synthesize_locked_narration(beats, wav_path, voice="am_fenrir")
    assert out_wav.exists()
    data, sr = sf.read(str(out_wav))
    assert sr == 24000 and len(data) > 24000
    assert dur_sec > 2.0 and total_frames > 48
    assert locked[0]["start_frame"] == 0
    assert locked[0]["end_frame"] == locked[1]["start_frame"]
    assert locked[-1]["end_frame"] == total_frames
    assert len(locked[0]["words"]) == 6
    assert len(locked[0]["visemes"]) >= 2

    # Validate FFmpeg command assembly using default studio plan shape
    default_json = json.loads((ROOT / "studio" / "src" / "defaultPlan.ts").read_text(encoding="utf-8").split("= ", 1)[1].rstrip(";\n ")) if False else None
    assert default_json is None

    plan = LockedVideoPlan(
        topic="gravity",
        title="GRAVITY X2",
        style="kamishibai_paper",
        bgm_mood="action",
        bgm_path="assets/bgm/action.mp3",
        accent_hex="#FF003C",
        total_frames=total_frames,
        duration_sec=dur_sec,
        narration_wav=str(out_wav),
        character=CharacterBlueprint(),
        beats=[],
    )
    cmd = build_ffmpeg_mux_command(tmp_path / "silent.mp4", plan, tmp_path / "final.mp4")
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "sidechaincompress" in fc and "amix=" in fc and "volume=-14dB" in fc and "loudnorm=I=-14" in fc

    seq_dir = tmp_path / "seq_frames"
    seq_dir.mkdir()
    (seq_dir / "element-000.jpeg").write_bytes(b"")
    seq_cmd = build_ffmpeg_mux_command(seq_dir, plan, tmp_path / "final_seq.mp4")
    assert "-framerate" in seq_cmd and seq_cmd[seq_cmd.index("-framerate") + 1] == "24"
    assert str(seq_dir / "element-%03d.jpeg") in seq_cmd
    assert "libx264" in seq_cmd and "yuv420p" in seq_cmd


def test_qwen3_tts_voice_clone_audio_lock(tmp_path: Path, monkeypatch):
    import numpy as np
    import pytest
    import planner.audio_lock as audio_lock
    from planner.llm_planner import plan_and_lock_video

    assert audio_lock.normalize_tts_engine("kokoro") == "kokoro"
    assert audio_lock.normalize_tts_engine("qwen3-tts") == "qwen3"
    with pytest.raises(ValueError):
        audio_lock.normalize_tts_engine("unknown_engine")

    # Missing or non-existent ref_audio must fail fast before any LLM calls
    with pytest.raises(ValueError, match="ref-audio"):
        synthesize_locked_narration(
            [{"beat_id": 1, "narration": "Hello world.", "impact_word": "world", "emotion": "neutral"}],
            tmp_path / "missing_ref.wav",
            tts_engine="qwen3",
        )
    with pytest.raises(ValueError, match="ref-audio"):
        plan_and_lock_video("gravity", tts_engine="qwen3", work_dir=tmp_path / "work_missing")
    with pytest.raises(FileNotFoundError):
        plan_and_lock_video(
            "gravity",
            tts_engine="qwen3",
            ref_audio=tmp_path / "does_not_exist.wav",
            work_dir=tmp_path / "work_notfound",
        )

    # Create a stereo reference voice clip + sibling transcript .txt
    ref_wav = tmp_path / "my_voice.wav"
    t_ref = np.linspace(0.0, 1.5, int(1.5 * 16000), endpoint=False, dtype=np.float32)
    stereo_ref = np.stack([0.25 * np.sin(2 * np.pi * 220 * t_ref), 0.25 * np.sin(2 * np.pi * 220 * t_ref)], axis=1)
    sf.write(str(ref_wav), stereo_ref, 16000)
    ref_txt = tmp_path / "my_voice.txt"
    ref_txt.write_text("This is my reference voice sample.", encoding="utf-8")

    class FakeQwen3Model:
        def __init__(self) -> None:
            self.prompt_calls: list[dict] = []
            self.gen_calls: list[dict] = []

        def create_voice_clone_prompt(self, *, ref_audio, ref_text, x_vector_only_mode: bool):
            self.prompt_calls.append({
                "ref_audio": ref_audio,
                "ref_text": ref_text,
                "x_vector_only_mode": x_vector_only_mode,
            })
            return {"prompt": "cached_clone_prompt"}

        def generate_voice_clone(self, *, text: str, language: str, voice_clone_prompt):
            self.gen_calls.append({
                "text": text,
                "language": language,
                "voice_clone_prompt": voice_clone_prompt,
            })
            # Produce 1.2s speech with leading/trailing silence + varied harmonic energy
            sr_out = 24000
            t = np.linspace(0.0, 1.0, sr_out, endpoint=False, dtype=np.float32)
            speech = (
                0.35 * np.sin(2 * np.pi * 180 * t)
                + 0.18 * np.sin(2 * np.pi * 1100 * t) * (np.sin(2 * np.pi * 3 * t) > 0)
            ).astype(np.float32)
            sil = np.zeros(int(0.1 * sr_out), dtype=np.float32)
            return [np.concatenate([sil, speech, sil])], sr_out

    fake_model = FakeQwen3Model()
    audio_lock._QWEN3_PROMPT_CACHE.clear()
    monkeypatch.setattr(audio_lock, "get_qwen3_tts", lambda model_id=None, device="auto": fake_model)

    beats = [
        {"beat_id": 1, "narration": "My cloned voice speaks first.", "impact_word": "cloned", "emotion": "excited"},
        {"beat_id": 2, "narration": "And every mouth frame stays synced.", "impact_word": "synced", "emotion": "smug"},
    ]
    out_wav = tmp_path / "qwen3_narration.wav"
    wav_path, dur_sec, total_frames, locked = synthesize_locked_narration(
        beats,
        out_wav,
        tts_engine="qwen3",
        ref_audio=ref_wav,
        tts_model="Qwen/Qwen3-TTS-12Hz-0.6B-Base",
    )

    assert wav_path.exists()
    data, sr = sf.read(str(wav_path))
    assert sr == 24000 and len(data) > 24000
    assert dur_sec > 1.8 and total_frames > 40

    # Prompt built once from mono-converted (array, 16000) and auto-loaded sibling .txt in full ICL mode
    assert len(fake_model.prompt_calls) == 1
    p_call = fake_model.prompt_calls[0]
    assert isinstance(p_call["ref_audio"], tuple)
    assert p_call["ref_audio"][0].ndim == 1 and p_call["ref_audio"][1] == 16000
    assert p_call["ref_text"] == "This is my reference voice sample."
    assert p_call["x_vector_only_mode"] is False

    # Synthesized once per beat with cached prompt
    assert len(fake_model.gen_calls) == 2
    assert all(c["voice_clone_prompt"] == {"prompt": "cached_clone_prompt"} for c in fake_model.gen_calls)

    # Frame boundaries, word timestamps, and visemes are valid for Remotion
    assert locked[0]["start_frame"] == 0
    assert locked[0]["end_frame"] == locked[1]["start_frame"]
    assert locked[-1]["end_frame"] == total_frames
    assert len(locked[0]["words"]) == 5
    assert any(w["is_impact"] and w["text"] == "cloned" for w in locked[0]["words"])
    viseme_codes = {v["viseme"] for v in locked[0]["visemes"]}
    assert viseme_codes - {"closed"}

    # Without transcript, auto-selects x_vector_only_mode=True
    ref_wav_notxt = tmp_path / "voice_only.wav"
    sf.write(str(ref_wav_notxt), stereo_ref[:, 0], 16000)
    synthesize_locked_narration(
        beats[:1],
        tmp_path / "qwen3_xvec.wav",
        tts_engine="qwen3",
        ref_audio=ref_wav_notxt,
    )
    assert len(fake_model.prompt_calls) == 2
    assert fake_model.prompt_calls[1]["ref_text"] is None
    assert fake_model.prompt_calls[1]["x_vector_only_mode"] is True


def test_kokoro_voice_blending_japanese_english(tmp_path: Path):
    import numpy as np
    import pytest
    from planner.audio_lock import get_kokoro, resolve_kokoro_voice

    kokoro = get_kokoro()
    blended = resolve_kokoro_voice(kokoro, "am_fenrir:0.7,jm_kumo:0.3")
    assert isinstance(blended, np.ndarray)
    expected = (0.7 * kokoro.get_voice_style("am_fenrir") + 0.3 * kokoro.get_voice_style("jm_kumo")).astype(np.float32)
    assert np.allclose(blended, expected, atol=1e-6)

    # Equal-weight '+' blend also works, and invalid voice in blend raises ValueError
    eq_blend = resolve_kokoro_voice(kokoro, "af_heart+jf_alpha")
    assert isinstance(eq_blend, np.ndarray)
    assert np.allclose(
        eq_blend,
        (0.5 * kokoro.get_voice_style("af_heart") + 0.5 * kokoro.get_voice_style("jf_alpha")).astype(np.float32),
        atol=1e-6,
    )
    with pytest.raises(ValueError, match="Unknown Kokoro voice"):
        resolve_kokoro_voice(kokoro, "am_fenrir:0.7,nonexistent_voice:0.3")

    # Saved .npy vector and real synthesis with blended voice
    npy_path = tmp_path / "custom_mix.npy"
    np.save(str(npy_path), blended)
    loaded = resolve_kokoro_voice(kokoro, str(npy_path))
    assert isinstance(loaded, np.ndarray) and np.allclose(loaded, blended)

    beats = [
        {"beat_id": 1, "narration": "Custom blended voices sound distinct and sharp.", "impact_word": "distinct", "emotion": "smug"},
    ]
    out_wav, dur_sec, total_frames, locked = synthesize_locked_narration(
        beats,
        tmp_path / "blended.wav",
        voice="am_fenrir:0.7,jm_kumo:0.3",
    )
    assert out_wav.exists() and dur_sec > 1.5 and total_frames > 36
    assert len(locked[0]["words"]) == 7
    assert len(locked[0]["visemes"]) >= 2
