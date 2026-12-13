"""Mode A VoiceSculptor: 100% free local real-voice studio mastering via FFmpeg, DeepFilterNet3 & Pedalboard."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
import numpy as np
import soundfile as sf
from engine.voice.prosody_common import apply_broadcast_mastering_chain, measure_audio_metrics

ROOT = Path(__file__).resolve().parent.parent.parent
DEEP_FILTER_BIN = ROOT / "assets" / "bin" / ("deep-filter.exe" if shutil.which("cmd") else "deep-filter")


def tighten_dead_air(
    audio: np.ndarray,
    sr: int,
    *,
    max_pause_ms: int = 650,
    keep_pause_ms: int = 240,
    fade_ms: int = 14,
) -> tuple[np.ndarray, float]:
    """Smoothly shortens long silent gaps without unnatural clipped breaths."""
    arr = np.asarray(audio, dtype=np.float32).ravel()
    if len(arr) < sr * 0.5:
        return arr, 0.0

    win = max(1, int(round(0.02 * sr)))
    n_frames = len(arr) // win
    if n_frames < 4:
        return arr, 0.0

    frames = arr[: n_frames * win].reshape(n_frames, win)
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    peak_rms = float(np.percentile(rms, 92))
    thresh = max(0.004, peak_rms * 0.065)
    silent = rms < thresh

    max_pause_frames = max(4, int(round(max_pause_ms / 20.0)))
    keep_frames = max(2, int(round(keep_pause_ms / 20.0)))
    fade_samples = min(win * 2, max(16, int(round(fade_ms * sr / 1000.0))))

    segments: list[np.ndarray] = []
    trimmed_samples = 0
    idx = 0
    while idx < n_frames:
        if not silent[idx]:
            start = idx
            while idx < n_frames and not silent[idx]:
                idx += 1
            seg = arr[start * win : idx * win].copy()
            segments.append(seg)
        else:
            start = idx
            while idx < n_frames and silent[idx]:
                idx += 1
            run_len = idx - start
            if run_len > max_pause_frames:
                # Keep half of keep_frames on each edge so breath decay & onset remain natural
                half_keep = max(1, keep_frames // 2)
                head = arr[start * win : (start + half_keep) * win].copy()
                tail = arr[(idx - half_keep) * win : idx * win].copy()
                if len(head) >= fade_samples:
                    head[-fade_samples:] *= np.linspace(1.0, 0.0, fade_samples, dtype=np.float32)
                if len(tail) >= fade_samples:
                    tail[:fade_samples] *= np.linspace(0.0, 1.0, fade_samples, dtype=np.float32)
                segments.append(np.concatenate([head, tail]))
                trimmed_samples += max(0, (run_len - 2 * half_keep) * win)
            else:
                segments.append(arr[start * win : idx * win].copy())

    tail_rem = arr[n_frames * win :]
    if len(tail_rem) > 0:
        segments.append(tail_rem)

    out = np.concatenate(segments) if segments else arr
    return out.astype(np.float32), round(trimmed_samples / float(sr), 3)


def master_human_voice(
    input_audio_path: str | Path,
    out_wav_path: str | Path,
    *,
    eq_preset: str = "kaiga_broadcast_warm",
    remove_dead_air_ms: int = 650,
    use_deepfilter: bool = True,
) -> dict:
    """Processes any raw human recording into clean 48 kHz studio narration WAV."""
    in_path = Path(input_audio_path)
    if not in_path.is_absolute() and not in_path.exists():
        in_path = ROOT / in_path
    if not in_path.exists():
        raise FileNotFoundError(f"Mode A voice recording not found: {input_audio_path}")

    out_path = Path(out_wav_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    target_sr = 48000

    with tempfile.TemporaryDirectory(prefix="kaiga_vs_") as tmp:
        tmp_dir = Path(tmp)
        std_wav = tmp_dir / "std_48k.wav"
        res = subprocess.run(
            [ffmpeg_bin, "-y", "-i", str(in_path), "-ac", "1", "-ar", str(target_sr), "-vn", str(std_wav)],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0 or not std_wav.exists():
            raise RuntimeError(f"FFmpeg decode failed for {in_path}:\n{res.stderr}")

        raw_samples, sr = sf.read(str(std_wav), dtype="float32", always_2d=False)
        raw_arr = np.asarray(raw_samples, dtype=np.float32).ravel()
        pre_metrics = measure_audio_metrics(raw_arr, sr)

        clean_wav = std_wav
        used_df = False
        if use_deepfilter and DEEP_FILTER_BIN.exists():
            df_out_dir = tmp_dir / "df_clean"
            df_out_dir.mkdir(parents=True, exist_ok=True)
            df_res = subprocess.run(
                [str(DEEP_FILTER_BIN), "-D", "--pf", "-o", str(df_out_dir), str(std_wav)],
                capture_output=True,
                text=True,
                check=False,
            )
            cand = df_out_dir / std_wav.name
            if df_res.returncode == 0 and cand.exists() and cand.stat().st_size > 1024:
                clean_wav = cand
                used_df = True

        clean_samples, _ = sf.read(str(clean_wav), dtype="float32", always_2d=False)
        mastered = apply_broadcast_mastering_chain(
            np.asarray(clean_samples, dtype=np.float32).ravel(),
            target_sr,
            eq_preset=eq_preset,
            is_tts=False,
        )
        trimmed_sec = 0.0
        if remove_dead_air_ms > 0:
            mastered, trimmed_sec = tighten_dead_air(mastered, target_sr, max_pause_ms=remove_dead_air_ms)

        sf.write(str(out_path), mastered, target_sr, subtype="PCM_16")
        post_metrics = measure_audio_metrics(mastered, target_sr)

    return {
        "input_path": str(in_path),
        "output_wav": str(out_path),
        "sample_rate": target_sr,
        "duration_sec": round(len(mastered) / float(target_sr), 3),
        "trimmed_dead_air_sec": trimmed_sec,
        "deepfilternet_applied": used_df,
        "pre_metrics": pre_metrics,
        "post_metrics": post_metrics,
    }
