from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Literal
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro
from planner.schema import VisemeSpan, WordTimestamp

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = ROOT / "assets" / "tts" / "kokoro-v1.0.onnx"
DEFAULT_VOICES_PATH = ROOT / "assets" / "tts" / "voices-v1.0.bin"

MOOD_DEFAULT_VOICE: dict[str, str] = {
    "action": "am_fenrir",
    "moody": "am_adam",
    "explainer": "af_heart",
}

_KOKORO_CACHE: dict[tuple[str, str], Kokoro] = {}


def get_kokoro(
    model_path: Path = DEFAULT_MODEL_PATH,
    voices_path: Path = DEFAULT_VOICES_PATH,
) -> Kokoro:
    key = (str(model_path), str(voices_path))
    if key not in _KOKORO_CACHE:
        if not model_path.exists() or not voices_path.exists():
            raise FileNotFoundError(
                f"Kokoro ONNX files missing under {model_path.parent}. Run scripts/fetch_assets.py / check assets/tts/."
            )
        _KOKORO_CACHE[key] = Kokoro(str(model_path), str(voices_path))
    return _KOKORO_CACHE[key]


def _phoneme_to_viseme(ph: str) -> Literal["closed", "aa", "ih", "ou", "ee", "oh"]:
    if not ph or ph in " .!?,;:-—\"'()":
        return "closed"
    if any(c in ph for c in "aæɑʌɐ"):
        return "aa"
    if any(c in ph for c in "oɔɒ"):
        return "oh"
    if any(c in ph for c in "uʊw"):
        return "ou"
    if any(c in ph for c in "eɛəɜ"):
        return "ee"
    if any(c in ph for c in "iɪj"):
        return "ih"
    # Consonants keep light mouth articulation rather than snapping shut mid-word
    if any(c in ph for c in "mbp"):
        return "closed"
    return "ih"


def _group_phoneme_clusters(timings: list) -> list[tuple[float, float, str]]:
    clusters: list[tuple[float, float, str]] = []
    cur_chars: list[str] = []
    cur_start: float | None = None
    cur_end: float = 0.0

    for t in timings:
        ph = getattr(t, "phoneme", "")
        s = float(getattr(t, "start", 0.0))
        e = float(getattr(t, "end", s))
        if ph.strip() == "":
            if cur_chars and cur_start is not None:
                clusters.append((cur_start, cur_end, "".join(cur_chars)))
                cur_chars = []
                cur_start = None
        else:
            if cur_start is None:
                cur_start = s
            cur_end = max(cur_end, e)
            cur_chars.append(ph)

    if cur_chars and cur_start is not None:
        clusters.append((cur_start, cur_end, "".join(cur_chars)))
    return clusters


def _align_display_words(
    narration: str,
    impact_word: str,
    clusters: list[tuple[float, float, str]],
    audio_dur: float,
    beat_start_sec: float,
    fps: int,
) -> tuple[list[WordTimestamp], int]:
    raw_words = [w for w in narration.strip().split() if w]
    if not raw_words:
        return [], int(round(beat_start_sec * fps))

    impact_clean = re.sub(r"[^a-zA-Z0-9]", "", impact_word).lower()
    word_spans: list[tuple[float, float]] = []

    if clusters and len(clusters) == len(raw_words):
        word_spans = [(s, e) for s, e, _ in clusters]
    else:
        win_start = clusters[0][0] if clusters else 0.04
        win_end = clusters[-1][1] if clusters else max(win_start + 0.2, audio_dur - 0.05)
        span = max(0.15, win_end - win_start)
        weights = [max(2, len(re.sub(r"[^a-zA-Z0-9]", "", w))) for w in raw_words]
        total_w = float(sum(weights))
        cursor = win_start
        for w_len in weights:
            dt = span * (w_len / total_w)
            word_spans.append((cursor, cursor + dt))
            cursor += dt

    out_words: list[WordTimestamp] = []
    impact_frame = int(round((beat_start_sec + word_spans[0][0]) * fps))
    matched_impact = False

    for w_text, (ls, le) in zip(raw_words, word_spans):
        abs_s = beat_start_sec + ls
        abs_e = beat_start_sec + le
        sf_idx = int(round(abs_s * fps))
        ef_idx = max(sf_idx + 1, int(round(abs_e * fps)))
        clean_tok = re.sub(r"[^a-zA-Z0-9]", "", w_text).lower()
        is_imp = bool(impact_clean and (impact_clean == clean_tok or impact_clean in clean_tok))
        if is_imp and not matched_impact:
            impact_frame = sf_idx
            matched_impact = True
        out_words.append(
            WordTimestamp(
                text=w_text,
                start_sec=round(abs_s, 4),
                end_sec=round(abs_e, 4),
                start_frame=sf_idx,
                end_frame=ef_idx,
                is_impact=is_imp,
            )
        )

    if not matched_impact and out_words:
        # Highlight the penultimate/strongest word when exact substring differs
        mid = out_words[min(len(out_words) - 1, max(0, len(out_words) - 2))]
        mid.is_impact = True
        impact_frame = mid.start_frame

    return out_words, impact_frame


def _extract_viseme_spans(
    audio: np.ndarray,
    sr: int,
    timings: list,
    beat_start_frame: int,
    beat_end_frame: int,
    fps: int,
) -> list[VisemeSpan]:
    total_f = max(1, beat_end_frame - beat_start_frame)
    frame_visemes: list[Literal["closed", "aa", "ih", "ou", "ee", "oh"]] = []
    samples_per_frame = max(1, sr // fps)

    for rel_f in range(total_f):
        t_mid = (rel_f + 0.5) / fps
        s0 = int(rel_f * samples_per_frame)
        s1 = min(len(audio), s0 + samples_per_frame)
        rms = float(np.sqrt(np.mean(audio[s0:s1] ** 2))) if s1 > s0 else 0.0
        if rms < 0.012:
            frame_visemes.append("closed")
            continue

        # Look up spoken phoneme at t_mid
        chosen: Literal["closed", "aa", "ih", "ou", "ee", "oh"] = "aa"
        if timings:
            for t in timings:
                if t.start <= t_mid <= t.end:
                    chosen = _phoneme_to_viseme(t.phoneme)
                    break
        else:
            # Energy-modulated vowel cycle if model lacked duration tensor
            chosen = "aa" if rms > 0.08 else ("oh" if rms > 0.045 else "ih")
        frame_visemes.append(chosen)

    # Merge contiguous identical visemes into compact spans
    spans: list[VisemeSpan] = []
    cur = frame_visemes[0]
    span_start = beat_start_frame
    for idx in range(1, len(frame_visemes)):
        if frame_visemes[idx] != cur:
            spans.append(VisemeSpan(viseme=cur, start_frame=span_start, end_frame=beat_start_frame + idx - 1))
            cur = frame_visemes[idx]
            span_start = beat_start_frame + idx
    spans.append(VisemeSpan(viseme=cur, start_frame=span_start, end_frame=beat_end_frame - 1))
    return spans


def synthesize_locked_narration(
    beats: list[dict],
    out_wav_path: Path,
    *,
    voice: str = "am_fenrir",
    speed: float = 1.0,
    fps: int = 24,
    pause_between_beats_sec: float = 0.20,
    model_path: Path = DEFAULT_MODEL_PATH,
    voices_path: Path = DEFAULT_VOICES_PATH,
) -> tuple[Path, float, int, list[dict]]:
    """Synthesizes each beat via offline Kokoro-82M ONNX and locks exact 24fps timings."""
    kokoro = get_kokoro(model_path, voices_path)
    if voice not in kokoro.voices:
        voice = "af_heart" if "af_heart" in kokoro.voices else next(iter(kokoro.voices))

    sr = 24000
    pause_samples = np.zeros(int(round(pause_between_beats_sec * sr)), dtype=np.float32)

    all_chunks: list[np.ndarray] = []
    locked_beats: list[dict] = []
    cursor_samples = 0

    for idx, beat in enumerate(beats):
        text = beat["narration"].strip()
        audio, got_sr, timings = kokoro.create_timed(
            text=text,
            voice=voice,
            speed=speed,
            lang="en-us",
        )
        sr = got_sr
        audio = np.asarray(audio, dtype=np.float32).ravel()

        # Trim excessive trailing/leading dead air slightly for punchy Shorts pacing
        is_last = idx == len(beats) - 1
        chunk = audio if is_last else np.concatenate([audio, pause_samples])

        beat_start_sec = cursor_samples / float(sr)
        beat_dur_sec = len(chunk) / float(sr)
        beat_end_sec = beat_start_sec + beat_dur_sec

        start_frame = int(round(beat_start_sec * fps))
        end_frame = max(start_frame + 12, int(round(beat_end_sec * fps)))

        clusters = _group_phoneme_clusters(timings)
        words, impact_frame = _align_display_words(
            text,
            beat.get("impact_word", ""),
            clusters,
            len(audio) / float(sr),
            beat_start_sec,
            fps,
        )
        visemes = _extract_viseme_spans(audio, sr, timings, start_frame, end_frame, fps)

        locked_beats.append({
            **beat,
            "start_sec": round(beat_start_sec, 4),
            "end_sec": round(beat_end_sec, 4),
            "start_frame": start_frame,
            "end_frame": end_frame,
            "impact_word_frame": max(start_frame, min(end_frame - 1, impact_frame)),
            "words": [w.model_dump() for w in words],
            "visemes": [v.model_dump() for v in visemes],
        })

        all_chunks.append(chunk)
        cursor_samples += len(chunk)

    # Ensure strictly monotonic contiguous frame boundaries across beats
    for i in range(len(locked_beats) - 1):
        locked_beats[i]["end_frame"] = locked_beats[i + 1]["start_frame"]

    full_audio = np.concatenate(all_chunks) if all_chunks else np.zeros(sr, dtype=np.float32)
    # Peak normalize speech gently to -1.5 dBFS
    peak = float(np.max(np.abs(full_audio))) if len(full_audio) else 1.0
    if peak > 1e-4:
        full_audio = full_audio * (0.84 / peak)

    out_wav_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav_path), full_audio, sr, subtype="PCM_16")

    total_sec = len(full_audio) / float(sr)
    total_frames = max(1, int(math.ceil(total_sec * fps)))
    if locked_beats:
        locked_beats[-1]["end_frame"] = total_frames
        locked_beats[-1]["end_sec"] = round(total_sec, 4)

    return out_wav_path, round(total_sec, 4), total_frames, locked_beats
