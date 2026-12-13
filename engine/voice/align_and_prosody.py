"""Unified Mode A (Real Voice + GPU Whisper Alignment) & Mode B (Expressive Kokoro) resolver."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any
import numpy as np
import soundfile as sf
from engine.schema_v3 import ProsodyFrameCurve, SceneBeatV3, VideoSpecV3
from engine.voice.kokoro_expressive import synthesize_expressive_kokoro_v3
from engine.voice.prosody_common import extract_prosody_curve, resample_high_quality
from engine.voice.voice_sculptor import master_human_voice
from planner.audio_lock import _extract_viseme_spans
from planner.schema import WordTimestamp

_WHISPER_CACHE: dict[tuple[str, str, str], Any] = {}


def _get_faster_whisper(model_name: str = "base.en", device: str = "auto") -> Any:
    import torch
    from faster_whisper import WhisperModel

    dev = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
    ctype = "float16" if dev.startswith("cuda") else "int8"
    key = (model_name, dev, ctype)
    if key not in _WHISPER_CACHE:
        try:
            _WHISPER_CACHE[key] = WhisperModel(model_name, device=dev, compute_type=ctype)
        except Exception:
            # Safe fallback to CPU int8 if CUDA CTranslate2 dlls are unavailable
            key = (model_name, "cpu", "int8")
            if key not in _WHISPER_CACHE:
                _WHISPER_CACHE[key] = WhisperModel(model_name, device="cpu", compute_type="int8")
    return _WHISPER_CACHE[key]


def transcribe_and_align_audio(
    wav_path: str | Path,
    *,
    model_name: str = "base.en",
    device: str = "auto",
    language: str = "en",
) -> dict:
    """Transcribes audio using faster-whisper and returns word-level + segment-level timestamps."""
    model = _get_faster_whisper(model_name=model_name, device=device)
    raw_arr, raw_sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
    mono = np.asarray(raw_arr, dtype=np.float32)
    if mono.ndim == 2:
        mono = np.mean(mono, axis=1, dtype=np.float32)
    audio_16k = resample_high_quality(mono.ravel(), int(raw_sr), 16000)

    segments_gen, info = model.transcribe(
        audio_16k,
        beam_size=5,
        language=language,
        word_timestamps=True,
        vad_filter=True,
    )
    segments = []
    words = []
    for seg in segments_gen:
        seg_words = []
        for w in seg.words or []:
            tok = (w.word or "").strip()
            if not tok:
                continue
            item = {
                "text": tok,
                "start_sec": round(float(w.start), 4),
                "end_sec": round(float(w.end), 4),
                "probability": round(float(getattr(w, "probability", 1.0)), 3),
            }
            words.append(item)
            seg_words.append(item)
        segments.append({
            "text": (seg.text or "").strip(),
            "start_sec": round(float(seg.start), 4),
            "end_sec": round(float(seg.end), 4),
            "words": seg_words,
        })

    return {
        "language": getattr(info, "language", language),
        "duration_sec": round(float(getattr(info, "duration", 0.0)), 3),
        "segments": segments,
        "words": words,
    }


def _map_aligned_words_to_beats(
    beats: list[SceneBeatV3],
    whisper_words: list[dict],
    audio: np.ndarray,
    sr: int,
    fps: int,
) -> list[SceneBeatV3]:
    """Maps continuous Mode A Whisper word timestamps cleanly onto SceneBeatV3 windows."""
    total_sec = len(audio) / float(sr)
    total_frames = max(1, int(math.ceil(total_sec * fps)))
    if not whisper_words:
        # Proportional energy fallback if transcript is empty
        per_f = max(12, total_frames // max(1, len(beats)))
        out = []
        for i, b in enumerate(beats):
            sf_i = i * per_f
            ef_i = total_frames if i == len(beats) - 1 else (i + 1) * per_f
            out.append(
                b.model_copy(
                    update={
                        "start_sec": round(sf_i / float(fps), 4),
                        "end_sec": round(ef_i / float(fps), 4),
                        "start_frame": sf_i,
                        "end_frame": ef_i,
                        "impact_word_frame": (sf_i + ef_i) // 2,
                        "words": [],
                        "visemes": [],
                    }
                )
            )
        return out

    # Allocate whisper words proportionally by expected word count per beat
    counts = [max(1, len(re.findall(r"\S+", b.narration))) for b in beats]
    total_exp = max(1, sum(counts))
    n_w = len(whisper_words)

    cursor_w = 0
    locked: list[SceneBeatV3] = []
    for idx, b in enumerate(beats):
        if idx == len(beats) - 1:
            end_w = n_w
        else:
            share = max(1, int(round((counts[idx] / float(total_exp)) * n_w)))
            end_w = min(n_w - (len(beats) - 1 - idx), cursor_w + share)
        slice_w = whisper_words[cursor_w:end_w] if cursor_w < end_w else [whisper_words[min(cursor_w, n_w - 1)]]
        cursor_w = max(cursor_w, end_w)

        s_sec = 0.0 if idx == 0 else slice_w[0]["start_sec"]
        e_sec = total_sec if idx == len(beats) - 1 else slice_w[-1]["end_sec"]
        sf_i = 0 if idx == 0 else int(round(s_sec * fps))
        ef_i = total_frames if idx == len(beats) - 1 else max(sf_i + 12, int(round(e_sec * fps)))

        impact_clean = re.sub(r"[^a-z0-9]", "", b.impact_word.lower())
        word_objs: list[WordTimestamp] = []
        impact_f = sf_i
        matched_imp = False
        for w in slice_w:
            wsf = int(round(w["start_sec"] * fps))
            wef = max(wsf + 1, int(round(w["end_sec"] * fps)))
            wclean = re.sub(r"[^a-z0-9]", "", w["text"].lower())
            is_imp = bool(impact_clean and (impact_clean == wclean or impact_clean in wclean))
            if is_imp and not matched_imp:
                impact_f = wsf
                matched_imp = True
            word_objs.append(
                WordTimestamp(
                    text=w["text"],
                    start_sec=w["start_sec"],
                    end_sec=w["end_sec"],
                    start_frame=wsf,
                    end_frame=wef,
                    is_impact=is_imp,
                )
            )
        if not matched_imp and word_objs:
            mid = word_objs[len(word_objs) // 2]
            mid.is_impact = True
            impact_f = mid.start_frame

        s0 = max(0, min(len(audio) - 1, int(round(s_sec * sr))))
        s1 = max(s0 + 1, min(len(audio), int(round(e_sec * sr))))
        visemes = _extract_viseme_spans(audio[s0:s1], sr, [], sf_i, ef_i, fps)

        locked.append(
            b.model_copy(
                update={
                    "start_sec": round(s_sec, 4),
                    "end_sec": round(e_sec, 4),
                    "start_frame": sf_i,
                    "end_frame": ef_i,
                    "impact_word_frame": max(sf_i, min(ef_i - 1, impact_f)),
                    "words": [wo.model_dump() for wo in word_objs],
                    "visemes": [v.model_dump() for v in visemes],
                }
            )
        )

    for i in range(len(locked) - 1):
        locked[i] = locked[i].model_copy(update={"end_frame": locked[i + 1].start_frame})
    return locked


def resolve_voice_track_v3(
    spec: VideoSpecV3,
    work_dir: Path,
) -> tuple[VideoSpecV3, dict]:
    """Synthesizes (Mode B Kokoro) or masters & aligns (Mode A Real Voice) and locks 30fps prosody."""
    work_dir.mkdir(parents=True, exist_ok=True)
    narration_wav = work_dir / "narration_v3.wav"

    if spec.voice.mode == "human_mode_a":
        if not spec.voice.raw_audio_path:
            raise ValueError("human_mode_a requires spec.voice.raw_audio_path pointing to your voice recording.")
        sculpt_report = master_human_voice(
            spec.voice.raw_audio_path,
            narration_wav,
            eq_preset=spec.voice.eq_preset,
            remove_dead_air_ms=spec.voice.remove_dead_air_ms,
        )
        audio, sr = sf.read(str(narration_wav), dtype="float32", always_2d=False)
        audio_arr = np.asarray(audio, dtype=np.float32).ravel()
        dur_sec = round(len(audio_arr) / float(sr), 4)
        total_frames = max(1, int(math.ceil(dur_sec * spec.fps)))

        asr = transcribe_and_align_audio(narration_wav, model_name=spec.voice.whisper_model)
        locked_beats = _map_aligned_words_to_beats(spec.beats, asr["words"], audio_arr, sr, spec.fps)
        prosody = extract_prosody_curve(audio_arr, sr, fps=spec.fps, total_frames=total_frames)
        voice_report = {"mode": "human_mode_a", "sculptor": sculpt_report, "word_count": len(asr["words"])}
    else:
        _, dur_sec, total_frames, locked_beats, prosody, metrics = synthesize_expressive_kokoro_v3(
            spec.beats,
            narration_wav,
            voice_spec=spec.voice.kokoro_voice_spec,
            base_speed=spec.voice.kokoro_base_speed,
            eq_preset=spec.voice.eq_preset,
            fps=spec.fps,
        )
        voice_report = {"mode": "kokoro_mode_b", "voice_spec": spec.voice.kokoro_voice_spec, "metrics": metrics}

    locked_spec = spec.model_copy(
        update={
            "voice": spec.voice.model_copy(update={"mastered_audio_path": str(narration_wav)}),
            "narration_wav": str(narration_wav),
            "duration_sec": dur_sec,
            "total_frames": total_frames,
            "beats": locked_beats,
            "prosody_curve": prosody,
        }
    )
    return locked_spec, voice_report
