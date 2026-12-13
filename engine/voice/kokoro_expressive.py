"""Expressive local Kokoro-82M ONNX narration with orthographic prosody & 48kHz broadcast mastering."""

from __future__ import annotations

import math
import re
from pathlib import Path
import numpy as np
import soundfile as sf
from engine.schema_v3 import ProsodyFrameCurve, SceneBeatV3
from engine.voice.prosody_common import (
    apply_broadcast_mastering_chain,
    extract_prosody_curve,
    measure_audio_metrics,
    resample_high_quality,
)
from planner.audio_lock import (
    DEFAULT_MODEL_PATH,
    DEFAULT_VOICES_PATH,
    _align_display_words,
    _extract_viseme_spans,
    _group_phoneme_clusters,
    get_kokoro,
    parse_spoken_display_segments,
    resolve_kokoro_voice,
)


def condition_text_for_kokoro(raw_text: str) -> str:
    """Normalizes punctuation glitches and softens long clauses so Kokoro breathes naturally."""
    txt = (raw_text or "").strip()
    # Fix stray punctuation combos like ",." or ".," observed in earlier renders
    txt = re.sub(r"\s*,\s*\.", ".", txt)
    txt = re.sub(r"\s*\.\s*,", ",", txt)
    txt = re.sub(r"\s{2,}", " ", txt)
    # Normalize spaced em-dashes for clean pause prosody
    txt = re.sub(r"\s*--\s*", " — ", txt)
    return txt.strip()


def _beat_speed_multiplier(beat: SceneBeatV3, base_speed: float) -> float:
    if beat.target_pace == "snappy" or "hook" in beat.role.lower():
        mult = 1.03
    elif beat.target_pace == "breathe_hold" or any(k in beat.role.lower() for k in ("twist", "climax", "stress")):
        mult = 0.96
    else:
        mult = 1.00
    return max(0.90, min(1.09, base_speed * mult))


def synthesize_expressive_kokoro_v3(
    beats: list[SceneBeatV3],
    out_wav_path: Path,
    *,
    voice_spec: str = "am_michael:0.70,bm_daniel:0.30",
    base_speed: float = 0.99,
    eq_preset: str = "kaiga_broadcast_warm",
    fps: int = 30,
    model_path: Path = DEFAULT_MODEL_PATH,
    voices_path: Path = DEFAULT_VOICES_PATH,
) -> tuple[Path, float, int, list[SceneBeatV3], ProsodyFrameCurve, dict]:
    """Synthesizes beat-locked expressive Kokoro audio upsampled & mastered to 48 kHz WAV."""
    target_sr = 48000
    pace_pauses = {"snappy": 0.14, "normal": 0.24, "breathe_hold": 0.42}

    kokoro = get_kokoro(model_path, voices_path)
    kokoro_voice = resolve_kokoro_voice(kokoro, voice_spec)

    all_chunks: list[np.ndarray] = []
    locked_beats: list[SceneBeatV3] = []
    cursor_samples = 0

    for idx, beat in enumerate(beats):
        clean_raw = condition_text_for_kokoro(beat.narration)
        spoken_text, _ = parse_spoken_display_segments(clean_raw)
        beat_speed = _beat_speed_multiplier(beat, base_speed)

        raw_audio, got_sr, timings = kokoro.create_timed(
            text=spoken_text,
            voice=kokoro_voice,
            speed=beat_speed,
            lang="en-us",
        )
        speech_48k = resample_high_quality(np.asarray(raw_audio, dtype=np.float32).ravel(), int(got_sr), target_sr)

        is_last = idx == len(beats) - 1
        pause_sec = 0.0 if is_last else pace_pauses.get(beat.target_pace, 0.24)
        pause_samples = np.zeros(int(round(pause_sec * target_sr)), dtype=np.float32)
        chunk = np.concatenate([speech_48k, pause_samples]) if len(pause_samples) > 0 else speech_48k

        beat_start_sec = cursor_samples / float(target_sr)
        beat_dur_sec = len(chunk) / float(target_sr)
        beat_end_sec = beat_start_sec + beat_dur_sec

        start_frame = int(round(beat_start_sec * fps))
        end_frame = max(start_frame + 12, int(round(beat_end_sec * fps)))

        clusters = _group_phoneme_clusters(timings)
        words, impact_frame = _align_display_words(
            clean_raw,
            beat.impact_word,
            clusters,
            len(speech_48k) / float(target_sr),
            beat_start_sec,
            fps,
            audio=speech_48k,
            sr=target_sr,
        )
        visemes = _extract_viseme_spans(speech_48k, target_sr, timings, start_frame, end_frame, fps)

        locked_beats.append(
            beat.model_copy(
                update={
                    "narration": clean_raw,
                    "start_sec": round(beat_start_sec, 4),
                    "end_sec": round(beat_end_sec, 4),
                    "start_frame": start_frame,
                    "end_frame": end_frame,
                    "impact_word_frame": max(start_frame, min(end_frame - 1, impact_frame)),
                    "words": [w.model_dump() for w in words],
                    "visemes": [v.model_dump() for v in visemes],
                }
            )
        )
        all_chunks.append(chunk)
        cursor_samples += len(chunk)

    # Keep contiguous integer frame boundaries across beats
    for i in range(len(locked_beats) - 1):
        locked_beats[i] = locked_beats[i].model_copy(update={"end_frame": locked_beats[i + 1].start_frame})

    full_audio = np.concatenate(all_chunks) if all_chunks else np.zeros(target_sr, dtype=np.float32)

    # Ultra-subtle deterministic studio air (-62 dBFS) removes sterile digital silence between sentences
    rng = np.random.default_rng(42)
    room_air = (rng.normal(0.0, 0.00075, size=len(full_audio))).astype(np.float32)
    full_audio = apply_broadcast_mastering_chain(
        full_audio + room_air,
        target_sr,
        eq_preset=eq_preset,
        is_tts=True,
    )

    out_wav_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav_path), full_audio, target_sr, subtype="PCM_16")

    total_sec = len(full_audio) / float(target_sr)
    total_frames = max(1, int(math.ceil(total_sec * fps)))
    if locked_beats:
        locked_beats[-1] = locked_beats[-1].model_copy(
            update={"end_frame": total_frames, "end_sec": round(total_sec, 4)}
        )

    prosody = extract_prosody_curve(full_audio, target_sr, fps=fps, total_frames=total_frames)
    metrics = measure_audio_metrics(full_audio, target_sr)
    return out_wav_path, round(total_sec, 4), total_frames, locked_beats, prosody, metrics
