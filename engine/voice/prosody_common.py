"""Shared 48 kHz Pedalboard broadcast mastering, resampling, SNR measurement, and 30fps prosody telemetry."""

from __future__ import annotations

import math
from math import gcd
import numpy as np
import pedalboard as pb
from scipy.signal import resample_poly
from engine.schema_v3 import ProsodyFrameCurve


def resample_high_quality(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """Polyphase anti-aliased resampling preserving vocal air without artifacts."""
    arr = np.asarray(audio, dtype=np.float32).ravel()
    if orig_sr == target_sr or len(arr) == 0:
        return arr
    g = gcd(int(orig_sr), int(target_sr))
    up = int(target_sr) // g
    down = int(orig_sr) // g
    out = resample_poly(arr, up, down).astype(np.float32)
    return np.nan_to_num(out, nan=0.0, posinf=1.0, neginf=-1.0)


def measure_audio_metrics(audio: np.ndarray, sr: int) -> dict:
    """Computes peak dBFS, active RMS dBFS, estimated speech SNR, and clipping sample count."""
    arr = np.asarray(audio, dtype=np.float32).ravel()
    if len(arr) == 0:
        return {"peak_dbfs": -96.0, "rms_dbfs": -96.0, "estimated_snr_db": 0.0, "clipping_samples": 0}

    peak = float(np.max(np.abs(arr)))
    clipping = int(np.sum(np.abs(arr) >= 0.999))
    win = max(1, int(round(0.02 * sr)))
    n_frames = max(1, len(arr) // win)
    frames = arr[: n_frames * win].reshape(n_frames, win)
    frame_rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)

    noise_floor = float(np.percentile(frame_rms, 12))
    speech_level = float(np.percentile(frame_rms, 85))
    active_rms = float(np.mean(frame_rms[frame_rms > noise_floor * 1.5])) if np.any(frame_rms > noise_floor * 1.5) else float(np.mean(frame_rms))

    peak_db = round(20.0 * math.log10(max(peak, 1e-6)), 2)
    rms_db = round(20.0 * math.log10(max(active_rms, 1e-6)), 2)
    snr_db = round(20.0 * math.log10(max(speech_level, 1e-6) / max(noise_floor, 1e-6)), 2)
    return {
        "peak_dbfs": peak_db,
        "rms_dbfs": rms_db,
        "estimated_snr_db": snr_db,
        "clipping_samples": clipping,
    }


def apply_broadcast_mastering_chain(
    audio: np.ndarray,
    sr: int,
    *,
    eq_preset: str = "kaiga_broadcast_warm",
    is_tts: bool = False,
) -> np.ndarray:
    """Applies local Spotify Pedalboard broadcast vocal mastering at zero cost."""
    arr = np.asarray(audio, dtype=np.float32).ravel()
    if len(arr) == 0:
        return arr

    if eq_preset == "natural_clean":
        plugins = [
            pb.HighpassFilter(cutoff_frequency_hz=75.0),
            pb.Compressor(threshold_db=-20.0, ratio=2.2, attack_ms=10.0, release_ms=100.0),
            pb.Limiter(threshold_db=-1.5, release_ms=60.0),
        ]
    elif is_tts:
        # Tailored for Kokoro ISTFTNet vocoder: trims sub-rumble & boxy 340Hz mud, tames harshness, adds studio air
        plugins = [
            pb.HighpassFilter(cutoff_frequency_hz=85.0),
            pb.PeakFilter(cutoff_frequency_hz=340.0, gain_db=-1.8, q=1.2),
            pb.PeakFilter(cutoff_frequency_hz=6600.0, gain_db=-1.6, q=2.2),
            pb.HighShelfFilter(cutoff_frequency_hz=9500.0, gain_db=1.4, q=0.7),
            pb.Compressor(threshold_db=-18.5, ratio=2.6, attack_ms=8.0, release_ms=90.0),
            pb.Limiter(threshold_db=-1.5, release_ms=60.0),
        ]
    elif eq_preset == "crisp_analyst":
        plugins = [
            pb.HighpassFilter(cutoff_frequency_hz=90.0),
            pb.NoiseGate(threshold_db=-44.0, ratio=3.5, attack_ms=4.0, release_ms=110.0),
            pb.PeakFilter(cutoff_frequency_hz=280.0, gain_db=-1.5, q=1.1),
            pb.PeakFilter(cutoff_frequency_hz=3400.0, gain_db=2.5, q=1.0),
            pb.HighShelfFilter(cutoff_frequency_hz=10000.0, gain_db=1.8, q=0.7),
            pb.Compressor(threshold_db=-18.0, ratio=3.2, attack_ms=7.0, release_ms=85.0),
            pb.Limiter(threshold_db=-1.5, release_ms=60.0),
        ]
    else:
        # kaiga_broadcast_warm (default Mode A studio voice chain)
        plugins = [
            pb.HighpassFilter(cutoff_frequency_hz=80.0),
            pb.NoiseGate(threshold_db=-44.0, ratio=3.5, attack_ms=4.0, release_ms=120.0),
            pb.LowShelfFilter(cutoff_frequency_hz=155.0, gain_db=2.0, q=0.7),
            pb.PeakFilter(cutoff_frequency_hz=320.0, gain_db=-1.2, q=1.2),
            pb.PeakFilter(cutoff_frequency_hz=3100.0, gain_db=2.0, q=1.0),
            pb.HighShelfFilter(cutoff_frequency_hz=10500.0, gain_db=1.5, q=0.7),
            pb.Compressor(threshold_db=-18.0, ratio=2.8, attack_ms=8.0, release_ms=95.0),
            pb.Limiter(threshold_db=-1.5, release_ms=60.0),
        ]

    board = pb.Pedalboard(plugins)
    processed = board(arr[np.newaxis, :], float(sr))[0].astype(np.float32)

    # Gentle RMS target (-17.5 dBFS active speech) so voice sits commandingly above ducked BGM
    metrics = measure_audio_metrics(processed, sr)
    cur_rms_db = metrics["rms_dbfs"]
    if -42.0 < cur_rms_db < -6.0:
        gain = 10.0 ** ((-17.5 - cur_rms_db) / 20.0)
        gain = min(gain, 2.2)
        processed = np.clip(processed * np.float32(gain), -0.88, 0.88).astype(np.float32)

    return processed


def extract_prosody_curve(
    audio: np.ndarray,
    sr: int,
    *,
    fps: int = 30,
    total_frames: int | None = None,
) -> ProsodyFrameCurve:
    """Extracts 30fps vocal energy, normalized F0 pitch contour, onset bursts, and pauses."""
    arr = np.asarray(audio, dtype=np.float32).ravel()
    if len(arr) == 0:
        n = total_frames or fps
        return ProsodyFrameCurve(
            fps=fps,
            rms=[0.0] * n,
            pitch_norm=[0.5] * n,
            onset=[0.0] * n,
            is_pause=[True] * n,
            emphasis_frames=[],
        )

    n_frames = total_frames or max(1, int(math.ceil((len(arr) / float(sr)) * fps)))
    samples_per_frame = max(1, int(round(sr / float(fps))))

    rms_vals = np.zeros(n_frames, dtype=np.float32)
    for f in range(n_frames):
        s0 = min(len(arr), int(round(f * (sr / float(fps)))))
        s1 = min(len(arr), s0 + samples_per_frame)
        if s1 > s0:
            seg = arr[s0:s1]
            rms_vals[f] = float(np.sqrt(np.mean(seg ** 2)))

    rms_hi = float(np.percentile(rms_vals, 96)) if n_frames > 4 else float(np.max(rms_vals))
    rms_norm = np.clip(rms_vals / max(rms_hi, 1e-4), 0.0, 1.0)
    is_pause_arr = rms_norm < 0.085

    # Onset impulse = positive frame-to-frame RMS rise gated above floor
    diffs = np.diff(rms_norm, prepend=rms_norm[0])
    onset_raw = np.maximum(0.0, diffs)
    onset_hi = float(np.percentile(onset_raw, 97)) if n_frames > 8 else float(np.max(onset_raw))
    onset_norm = np.clip(onset_raw / max(onset_hi, 0.04), 0.0, 1.0)
    onset_norm[is_pause_arr] = 0.0

    # Fast 16 kHz YIN pitch contour so even 12-minute recordings finish in ~1.5s
    pitch_norm = np.full(n_frames, 0.5, dtype=np.float32)
    try:
        import librosa

        sr_p = 16000
        arr_16k = resample_high_quality(arr, sr, sr_p) if sr != sr_p else arr
        hop = max(160, int(round(sr_p / float(fps))))
        f0 = librosa.yin(arr_16k, fmin=70.0, fmax=360.0, sr=sr_p, frame_length=1024, hop_length=hop)
        valid = np.isfinite(f0) & (f0 >= 75.0) & (f0 <= 350.0)
        # Mask pitch during silent frames
        m_len = min(n_frames, len(f0))
        f0_slice = f0[:m_len]
        v_slice = valid[:m_len] & (~is_pause_arr[:m_len])
        if np.sum(v_slice) >= 4:
            lo_p = float(np.percentile(f0_slice[v_slice], 10))
            hi_p = max(lo_p + 25.0, float(np.percentile(f0_slice[v_slice], 90)))
            norm_p = np.clip((f0_slice - lo_p) / (hi_p - lo_p), 0.0, 1.0)
            idx_all = np.arange(n_frames)
            idx_valid = np.flatnonzero(v_slice)
            pitch_norm = np.interp(idx_all, idx_valid, norm_p[idx_valid]).astype(np.float32)
    except Exception:
        pass

    # Detect local prosody emphasis peaks spaced >= 0.75s apart
    score = 0.55 * rms_norm + 0.45 * onset_norm
    min_gap = max(12, int(round(fps * 0.75)))
    emphasis_frames: list[int] = []
    last_emph = -min_gap
    for f in range(1, n_frames - 1):
        if is_pause_arr[f]:
            continue
        if score[f] >= 0.58 and score[f] >= score[f - 1] and score[f] >= score[f + 1]:
            if f - last_emph >= min_gap:
                emphasis_frames.append(int(f))
                last_emph = f

    return ProsodyFrameCurve(
        fps=fps,
        rms=[round(float(x), 3) for x in rms_norm],
        pitch_norm=[round(float(x), 3) for x in pitch_norm],
        onset=[round(float(x), 3) for x in onset_norm],
        is_pause=[bool(x) for x in is_pause_arr],
        emphasis_frames=emphasis_frames,
    )
