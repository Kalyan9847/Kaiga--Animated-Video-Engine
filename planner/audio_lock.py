from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Literal
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro
from planner.schema import VisemeSpan, WordTimestamp

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = ROOT / "assets" / "tts" / "kokoro-v1.0.onnx"
DEFAULT_VOICES_PATH = ROOT / "assets" / "tts" / "voices-v1.0.bin"
DEFAULT_QWEN3_MODEL = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
LOCAL_QWEN3_DIR = ROOT / "assets" / "tts" / "Qwen3-TTS-12Hz-0.6B-Base"

TtsEngine = Literal["kokoro", "qwen3"]

MOOD_DEFAULT_VOICE: dict[str, str] = {
    "action": "am_fenrir",
    "moody": "am_adam",
    "explainer": "af_heart",
}

_KOKORO_CACHE: dict[tuple[str, str], Kokoro] = {}
_QWEN3_CACHE: dict[tuple[str, str], Any] = {}
_QWEN3_PROMPT_CACHE: dict[tuple[str, str, str, bool], Any] = {}


def normalize_tts_engine(engine: str | None) -> TtsEngine:
    raw = (engine or "kokoro").strip().lower().replace("_", "-")
    if raw in ("kokoro", "kokoro-82m", "kokoro-onnx"):
        return "kokoro"
    if raw in ("qwen3", "qwen3-tts", "qwen", "qwen3-0.6b", "qwen3-tts-0.6b"):
        return "qwen3"
    raise ValueError(f"Unsupported TTS engine '{engine}'. Choose 'kokoro' or 'qwen3'.")


def resolve_qwen3_model_id(model_id: str | None = None) -> str:
    if model_id and model_id.strip():
        return model_id.strip()
    env_model = os.getenv("QWEN3_TTS_MODEL", "").strip()
    if env_model:
        return env_model
    if LOCAL_QWEN3_DIR.exists():
        return str(LOCAL_QWEN3_DIR)
    return DEFAULT_QWEN3_MODEL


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


def get_qwen3_tts(
    model_id: str | None = None,
    *,
    device: str = "auto",
) -> Any:
    """Lazily loads and caches a Qwen3-TTS model (0.6B-Base by default for voice cloning)."""
    resolved_model = resolve_qwen3_model_id(model_id)
    key = (resolved_model, device)
    if key in _QWEN3_CACHE:
        return _QWEN3_CACHE[key]

    try:
        import torch
    except ImportError as exc:
        raise ImportError(
            "PyTorch is required for Qwen3-TTS. Install torch inside km/ first."
        ) from exc

    try:
        from qwen_tts import Qwen3TTSModel
    except ImportError as exc:
        raise ImportError(
            "Qwen3-TTS package is not installed in this environment. "
            "Install it with: pip install qwen-tts (or faster-qwen3-tts on Transformers 5)."
        ) from exc

    if device == "auto":
        resolved_device = "cuda:0" if torch.cuda.is_available() else "cpu"
    else:
        resolved_device = device

    if resolved_device.startswith("cuda") and torch.cuda.is_available():
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    else:
        dtype = torch.float32

    model = Qwen3TTSModel.from_pretrained(
        resolved_model,
        device_map=resolved_device,
        dtype=dtype,
    )
    _QWEN3_CACHE[key] = model
    return model


def _load_ref_audio_input(ref_audio: str | Path) -> str | tuple[np.ndarray, int]:
    """Loads local reference audio as mono float32 (waveform, sr) or passes URLs through."""
    if isinstance(ref_audio, str) and ref_audio.strip().startswith(("http://", "https://", "data:")):
        return ref_audio.strip()

    raw_path = Path(ref_audio)
    if not raw_path.is_absolute() and not raw_path.exists():
        candidate = ROOT / raw_path
        if candidate.exists():
            raw_path = candidate
    if not raw_path.exists():
        raise FileNotFoundError(
            f"Voice-cloning reference audio not found: {ref_audio}. "
            "Pass --ref-audio pointing to a clear 3-10s WAV/MP3 sample of your voice."
        )

    try:
        data, sr = sf.read(str(raw_path), dtype="float32", always_2d=False)
    except Exception:
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            raise
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_wav = Path(tmp.name)
        try:
            res = subprocess.run(
                [ffmpeg_bin, "-y", "-i", str(raw_path), "-ac", "1", "-ar", "24000", str(tmp_wav)],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                raise RuntimeError(f"Failed to decode reference audio {raw_path}:\n{res.stderr}")
            data, sr = sf.read(str(tmp_wav), dtype="float32", always_2d=False)
        finally:
            tmp_wav.unlink(missing_ok=True)

    arr = np.asarray(data, dtype=np.float32)
    if arr.ndim == 2:
        arr = np.mean(arr, axis=1, dtype=np.float32)
    arr = arr.ravel()
    if len(arr) == 0:
        raise ValueError(f"Reference audio file is empty: {raw_path}")
    return arr, int(sr)


def _resolve_ref_text_and_mode(
    ref_audio: str | Path,
    ref_text: str | None,
    x_vector_only: bool | None,
) -> tuple[str | None, bool]:
    clean_text = (ref_text or "").strip()
    if not clean_text and not (isinstance(ref_audio, str) and ref_audio.startswith(("http://", "https://", "data:"))):
        txt_sibling = Path(ref_audio).with_suffix(".txt")
        if not txt_sibling.is_absolute() and not txt_sibling.exists():
            txt_sibling = ROOT / txt_sibling
        if txt_sibling.exists():
            clean_text = txt_sibling.read_text(encoding="utf-8").strip()

    if x_vector_only is not None:
        use_xvec = bool(x_vector_only)
    else:
        # Full ICL voice cloning needs ref_text; fall back to x-vector mode if transcript wasn't supplied
        use_xvec = not bool(clean_text)

    if not use_xvec and not clean_text:
        raise ValueError(
            "Qwen3-TTS full ICL voice cloning requires --ref-text (transcript of --ref-audio), "
            "or pass --x-vector-only to clone from speaker embedding alone."
        )
    return (clean_text or None), use_xvec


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


def _resample_audio(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    if orig_sr == target_sr or len(audio) == 0:
        return audio
    new_len = max(1, int(round(len(audio) * (target_sr / float(orig_sr)))))
    x_old = np.linspace(0.0, 1.0, num=len(audio), endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=new_len, endpoint=False)
    return np.interp(x_new, x_old, audio).astype(np.float32)


def _trim_speech_edges(audio: np.ndarray, sr: int, pad_sec: float = 0.035) -> np.ndarray:
    """Trims excessive leading/trailing silence while keeping a small natural pad."""
    if len(audio) == 0:
        return audio
    peak = float(np.max(np.abs(audio)))
    if peak <= 1e-4:
        return audio
    thresh = peak * 0.015
    active = np.flatnonzero(np.abs(audio) > thresh)
    if len(active) == 0:
        return audio
    pad = int(round(pad_sec * sr))
    i0 = max(0, int(active[0]) - pad)
    i1 = min(len(audio), int(active[-1]) + pad + 1)
    return audio[i0:i1]


def _detect_speech_window(audio: np.ndarray, sr: int) -> tuple[float, float]:
    """Finds active speech [start_sec, end_sec] using 20ms RMS energy frames."""
    dur = len(audio) / float(sr)
    if dur <= 0.15 or len(audio) == 0:
        return 0.0, max(0.05, dur)
    win = max(1, int(round(0.02 * sr)))
    n_frames = max(1, len(audio) // win)
    trimmed = audio[: n_frames * win].reshape(n_frames, win)
    rms = np.sqrt(np.mean(trimmed ** 2, axis=1))
    max_rms = float(np.max(rms))
    if max_rms <= 1e-4:
        return 0.04, max(0.15, dur - 0.04)
    active = np.flatnonzero(rms > max_rms * 0.08)
    if len(active) == 0:
        return 0.04, max(0.15, dur - 0.04)
    s = max(0.0, (int(active[0]) * win) / float(sr))
    e = min(dur, ((int(active[-1]) + 1) * win) / float(sr))
    if e - s < 0.12:
        return 0.02, max(0.14, dur - 0.02)
    return s, e


_DISPLAY_SPAN_RE = re.compile(r"\[\[([^\|\]]+)\|([^\]]+)\]\]")


def parse_spoken_display_segments(narration: str) -> tuple[str, list[tuple[str, str, int]]]:
    """Splits optional [[spoken|display]] spans into (spoken_text, [(display_tok, spoken_joined, word_count)])."""
    segments: list[tuple[str, str, int]] = []
    spoken_parts: list[str] = []
    cursor = 0
    raw = narration.strip()
    for m in _DISPLAY_SPAN_RE.finditer(raw):
        pre = re.sub(r"\s*—+\s*", " — ", raw[cursor : m.start()]).strip()
        if pre:
            for tok in pre.split():
                segments.append((tok, tok, 1))
                spoken_parts.append(tok)
        sp_phrase = m.group(1).strip()
        disp_phrase = m.group(2).strip()
        sp_words = [w for w in sp_phrase.split() if w]
        disp_tokens = [w for w in disp_phrase.split() if w]
        if sp_words and disp_tokens:
            # Distribute spoken word spans across display tokens cleanly (usually 1 display token like "60-90 min" or "2 PM")
            if len(disp_tokens) == 1:
                segments.append((disp_tokens[0], " ".join(sp_words), len(sp_words)))
            else:
                # Pair tokens proportionally so multi-word display spans stay crisp
                per = max(1, len(sp_words) // len(disp_tokens))
                idx = 0
                for d_i, d_tok in enumerate(disp_tokens):
                    cnt = (len(sp_words) - idx) if d_i == len(disp_tokens) - 1 else min(per, len(sp_words) - idx)
                    cnt = max(1, cnt)
                    seg_sp = sp_words[idx : idx + cnt]
                    segments.append((d_tok, " ".join(seg_sp), len(seg_sp)))
                    idx += cnt
            spoken_parts.extend(sp_words)
        cursor = m.end()

    tail = re.sub(r"\s*—+\s*", " — ", raw[cursor:]).strip()
    if tail:
        for tok in tail.split():
            segments.append((tok, tok, 1))
            spoken_parts.append(tok)

    spoken_text = " ".join(spoken_parts).strip()
    return spoken_text, segments


def _align_display_words(
    narration: str,
    impact_word: str,
    clusters: list[tuple[float, float, str]],
    audio_dur: float,
    beat_start_sec: float,
    fps: int,
    *,
    audio: np.ndarray | None = None,
    sr: int = 24000,
) -> tuple[list[WordTimestamp], int]:
    spoken_text, display_segments = parse_spoken_display_segments(narration)
    raw_words = [w for w in spoken_text.split() if w]
    if not raw_words:
        return [], int(round(beat_start_sec * fps))

    impact_clean = re.sub(r"[^a-zA-Z0-9]", "", impact_word).lower()
    word_spans: list[tuple[float, float]] = []

    if clusters and len(clusters) == len(raw_words):
        word_spans = [(s, e) for s, e, _ in clusters]
    else:
        if clusters:
            win_start = clusters[0][0]
            win_end = clusters[-1][1]
        elif audio is not None and len(audio) > 0:
            win_start, win_end = _detect_speech_window(audio, sr)
        else:
            win_start = 0.04
            win_end = max(win_start + 0.2, audio_dur - 0.05)
        span = max(0.15, win_end - win_start)
        weights = [
            max(2.0, float(len(re.sub(r"[^a-zA-Z0-9]", "", w)))) + (1.5 if w[-1] in ",;:" else (2.5 if w[-1] in ".!?" else 0.0))
            for w in raw_words
        ]
        total_w = float(sum(weights))
        cursor = win_start
        for w_len in weights:
            dt = span * (w_len / total_w)
            word_spans.append((cursor, cursor + dt))
            cursor += dt

    # Collapse spoken word spans onto display_segments so [[sixty to ninety|60-90]] renders cleanly
    grouped: list[tuple[str, str, tuple[float, float]]] = []
    w_idx = 0
    for disp_tok, sp_joined, cnt in display_segments:
        if w_idx >= len(word_spans):
            break
        end_idx = min(len(word_spans) - 1, w_idx + max(1, cnt) - 1)
        grouped.append((disp_tok, sp_joined, (word_spans[w_idx][0], word_spans[end_idx][1])))
        w_idx = end_idx + 1

    out_words: list[WordTimestamp] = []
    impact_frame = int(round((beat_start_sec + word_spans[0][0]) * fps))
    matched_impact = False

    for disp_tok, sp_joined, (ls, le) in grouped:
        abs_s = beat_start_sec + ls
        abs_e = beat_start_sec + le
        sf_idx = int(round(abs_s * fps))
        ef_idx = max(sf_idx + 1, int(round(abs_e * fps)))
        clean_disp = re.sub(r"[^a-zA-Z0-9]", "", disp_tok).lower()
        clean_sp = re.sub(r"[^a-zA-Z0-9]", "", sp_joined).lower()
        is_imp = bool(
            impact_clean
            and (
                impact_clean == clean_disp
                or impact_clean in clean_disp
                or impact_clean == clean_sp
                or impact_clean in clean_sp
            )
        )
        if is_imp and not matched_impact:
            impact_frame = sf_idx
            matched_impact = True
        out_words.append(
            WordTimestamp(
                text=disp_tok,
                start_sec=round(abs_s, 4),
                end_sec=round(abs_e, 4),
                start_frame=sf_idx,
                end_frame=ef_idx,
                is_impact=is_imp,
            )
        )

    if not matched_impact and out_words:
        mid = out_words[min(len(out_words) - 1, max(0, len(out_words) - 2))]
        mid.is_impact = True
        impact_frame = mid.start_frame

    return out_words, impact_frame


def _spectral_viseme(chunk: np.ndarray, sr: int, rms: float) -> Literal["aa", "ih", "ou", "ee", "oh"]:
    """Maps a speech frame without phoneme timings to a natural vowel viseme using RMS + spectral centroid."""
    if len(chunk) < 16:
        return "aa" if rms > 0.08 else ("oh" if rms > 0.045 else "ih")
    spec = np.abs(np.fft.rfft(chunk * np.hanning(len(chunk))))
    freqs = np.fft.rfftfreq(len(chunk), d=1.0 / float(sr))
    power = float(np.sum(spec))
    centroid = float(np.sum(freqs * spec) / power) if power > 1e-8 else 1200.0
    if rms > 0.14 and centroid < 1700.0:
        return "aa"
    if centroid < 950.0:
        return "ou" if rms < 0.09 else "oh"
    if centroid > 2100.0:
        return "ee"
    return "aa" if rms > 0.09 else "ih"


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

    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    norm_audio = audio * (0.85 / peak) if peak > 1e-4 else audio

    for rel_f in range(total_f):
        t_mid = (rel_f + 0.5) / fps
        s0 = int(rel_f * samples_per_frame)
        s1 = min(len(norm_audio), s0 + samples_per_frame)
        frame_slice = norm_audio[s0:s1]
        rms = float(np.sqrt(np.mean(frame_slice ** 2))) if s1 > s0 else 0.0
        if rms < 0.015:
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
            chosen = _spectral_viseme(frame_slice, sr, rms)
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


def _get_qwen3_voice_prompt(
    model: Any,
    model_key: str,
    ref_audio: str | Path,
    ref_text: str | None,
    x_vector_only: bool,
) -> Any:
    ref_sig = str(ref_audio)
    if not ref_sig.startswith(("http://", "https://", "data:")):
        p = Path(ref_audio)
        if not p.is_absolute() and not p.exists():
            p = ROOT / p
        mtime = p.stat().st_mtime if p.exists() else 0.0
        ref_sig = f"{p.resolve()}:{mtime}"

    cache_key = (model_key, ref_sig, ref_text or "", x_vector_only)
    if cache_key not in _QWEN3_PROMPT_CACHE:
        audio_input = _load_ref_audio_input(ref_audio)
        _QWEN3_PROMPT_CACHE[cache_key] = model.create_voice_clone_prompt(
            ref_audio=audio_input,
            ref_text=ref_text,
            x_vector_only_mode=x_vector_only,
        )
    return _QWEN3_PROMPT_CACHE[cache_key]


def resolve_kokoro_voice(kokoro: Kokoro, voice_spec: str) -> str | np.ndarray:
    """Resolves a Kokoro voice ID, a saved .npy style vector, or a weighted blend (e.g. 'am_fenrir:0.7,jm_kumo:0.3')."""
    spec = (voice_spec or "").strip()
    if not spec:
        return "af_heart" if "af_heart" in kokoro.voices else next(iter(kokoro.voices))

    # 1. Saved custom NumPy style vector (.npy)
    if spec.lower().endswith(".npy"):
        npy_path = Path(spec)
        if not npy_path.is_absolute() and not npy_path.exists():
            npy_path = ROOT / npy_path
        if not npy_path.exists():
            raise FileNotFoundError(f"Custom Kokoro voice .npy file not found: {voice_spec}")
        arr = np.asarray(np.load(str(npy_path)), dtype=np.float32)
        return arr

    # 2. Weighted or equal-weight blend formula (e.g. 'am_fenrir:0.7,jm_kumo:0.3' or 'af_heart+jf_alpha')
    if any(sep in spec for sep in (",", "+", ":", "*")):
        tokens = [tok.strip() for tok in re.split(r"[,+]", spec) if tok.strip()]
        if not tokens:
            raise ValueError(f"Invalid Kokoro voice blend expression: {voice_spec!r}")
        parts: list[tuple[str, float]] = []
        for tok in tokens:
            if ":" in tok:
                name, w_str = tok.split(":", 1)
                weight = float(w_str.strip())
            elif "*" in tok:
                name, w_str = tok.split("*", 1)
                weight = float(w_str.strip())
            else:
                name, weight = tok, 1.0
            v_name = name.strip()
            if v_name not in kokoro.voices:
                raise ValueError(
                    f"Unknown Kokoro voice '{v_name}' in blend '{voice_spec}'. "
                    f"Available voices include: {', '.join(sorted(kokoro.voices.keys())[:12])}..."
                )
            if weight < 0:
                raise ValueError(f"Blend weight for '{v_name}' must be non-negative, got {weight}")
            parts.append((v_name, weight))

        total_w = sum(w for _, w in parts)
        if total_w <= 0:
            raise ValueError(f"Sum of Kokoro blend weights must be > 0, got {total_w}")

        blended: np.ndarray | None = None
        for v_name, weight in parts:
            vec = np.asarray(kokoro.get_voice_style(v_name), dtype=np.float32)
            scaled = vec * np.float32(weight / total_w)
            blended = scaled if blended is None else (blended + scaled)
        assert blended is not None
        return blended.astype(np.float32)

    # 3. Single named Kokoro voice
    if spec not in kokoro.voices:
        return "af_heart" if "af_heart" in kokoro.voices else next(iter(kokoro.voices))
    return spec


def synthesize_locked_narration(
    beats: list[dict],
    out_wav_path: Path,
    *,
    tts_engine: str = "kokoro",
    voice: str = "am_fenrir",
    speed: float = 1.0,
    pause_scale: float = 1.0,
    fps: int = 24,
    pause_between_beats_sec: float = 0.20,
    model_path: Path = DEFAULT_MODEL_PATH,
    voices_path: Path = DEFAULT_VOICES_PATH,
    ref_audio: str | Path | None = None,
    ref_text: str | None = None,
    x_vector_only: bool | None = None,
    tts_model: str | None = None,
    tts_language: str = "English",
    tts_device: str = "auto",
) -> tuple[Path, float, int, list[dict]]:
    """Synthesizes each beat via Kokoro-82M ONNX (single or NumPy-blended voice) or Qwen3-TTS and locks 24fps timings."""
    engine = normalize_tts_engine(tts_engine)
    target_sr = 24000
    pace_pauses = {"snappy": 0.12, "normal": 0.22, "breathe_hold": 0.45}

    kokoro: Kokoro | None = None
    kokoro_voice: str | np.ndarray = voice
    qwen3_model: Any = None
    qwen3_prompt: Any = None

    if engine == "kokoro":
        kokoro = get_kokoro(model_path, voices_path)
        kokoro_voice = resolve_kokoro_voice(kokoro, voice)
    else:
        resolved_ref = ref_audio or os.getenv("QWEN3_TTS_REF_AUDIO", "").strip()
        if not resolved_ref:
            raise ValueError(
                "Qwen3-TTS voice cloning requires a reference audio sample (--ref-audio path/to/voice.wav "
                "or QWEN3_TTS_REF_AUDIO)."
            )
        resolved_ref_text, use_xvec = _resolve_ref_text_and_mode(
            resolved_ref,
            ref_text if ref_text is not None else os.getenv("QWEN3_TTS_REF_TEXT"),
            x_vector_only,
        )
        resolved_model_id = resolve_qwen3_model_id(tts_model)
        qwen3_model = get_qwen3_tts(resolved_model_id, device=tts_device)
        qwen3_prompt = _get_qwen3_voice_prompt(
            qwen3_model,
            resolved_model_id,
            resolved_ref,
            resolved_ref_text,
            use_xvec,
        )

    all_chunks: list[np.ndarray] = []
    locked_beats: list[dict] = []
    cursor_samples = 0

    for idx, beat in enumerate(beats):
        raw_text = beat["narration"].strip()
        spoken_text, _ = parse_spoken_display_segments(raw_text)
        timings: list = []
        if engine == "kokoro":
            assert kokoro is not None
            audio, got_sr, timings = kokoro.create_timed(
                text=spoken_text,
                voice=kokoro_voice,
                speed=speed,
                lang="en-us",
            )
            audio = np.asarray(audio, dtype=np.float32).ravel()
        else:
            wavs, got_sr = qwen3_model.generate_voice_clone(
                text=spoken_text,
                language=tts_language,
                voice_clone_prompt=qwen3_prompt,
            )
            raw_wav = wavs[0] if isinstance(wavs, (list, tuple)) else wavs
            audio = np.asarray(raw_wav, dtype=np.float32).ravel()
            audio = _trim_speech_edges(audio, int(got_sr))

        if int(got_sr) != target_sr:
            audio = _resample_audio(audio, int(got_sr), target_sr)

        is_last = idx == len(beats) - 1
        pace = beat.get("target_pace")
        beat_pause = pace_pauses.get(pace, pause_between_beats_sec) * float(pause_scale)
        pause_samples = np.zeros(int(round(max(0.05, beat_pause) * target_sr)), dtype=np.float32)
        chunk = audio if is_last else np.concatenate([audio, pause_samples])

        beat_start_sec = cursor_samples / float(target_sr)
        beat_dur_sec = len(chunk) / float(target_sr)
        beat_end_sec = beat_start_sec + beat_dur_sec

        start_frame = int(round(beat_start_sec * fps))
        end_frame = max(start_frame + 12, int(round(beat_end_sec * fps)))

        clusters = _group_phoneme_clusters(timings)
        words, impact_frame = _align_display_words(
            raw_text,
            beat.get("impact_word", ""),
            clusters,
            len(audio) / float(target_sr),
            beat_start_sec,
            fps,
            audio=audio,
            sr=target_sr,
        )
        visemes = _extract_viseme_spans(audio, target_sr, timings, start_frame, end_frame, fps)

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

    full_audio = np.concatenate(all_chunks) if all_chunks else np.zeros(target_sr, dtype=np.float32)
    # Peak normalize speech gently to -1.5 dBFS
    peak = float(np.max(np.abs(full_audio))) if len(full_audio) else 1.0
    if peak > 1e-4:
        full_audio = full_audio * (0.84 / peak)

    out_wav_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav_path), full_audio, target_sr, subtype="PCM_16")

    total_sec = len(full_audio) / float(target_sr)
    total_frames = max(1, int(math.ceil(total_sec * fps)))
    if locked_beats:
        locked_beats[-1]["end_frame"] = total_frames
        locked_beats[-1]["end_sec"] = round(total_sec, 4)

    return out_wav_path, round(total_sec, 4), total_frames, locked_beats
