"""Measures AAC encoder priming / audio-video mux offset via normalized cross-correlation."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.audio import sfx
from engine.audio.sfx import SR

CALIBRATION_PATH = ROOT / "assets" / "audio_calibration.json"


def measure_aac_priming_offset(fps: int = 24) -> dict:
    """Builds a probe silent video + sharp click at t=1.0s, muxes through FFmpeg AAC 48kHz, and measures lag."""
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        probe_vid = td / "probe.mp4"
        probe_wav = td / "click.wav"
        probe_narr = td / "narr.wav"
        muxed_mp4 = td / "muxed.mp4"
        decoded_wav = td / "decoded.wav"

        # 2.0s silent black test video @ 24fps
        subprocess.run(
            [
                ffmpeg_bin, "-y", "-f", "lavfi", "-i", f"color=c=black:s=320x240:r={fps}:d=2.0",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(probe_vid),
            ],
            check=True, capture_output=True,
        )
        # Sharp impulse click placed at exact frame 24 (1.000s)
        click_sig = sfx.click(1.0, 0.9)
        sf.write(str(probe_wav), click_sig, SR, subtype="PCM_16")
        sf.write(str(probe_narr), np.zeros(SR * 2, dtype=np.float32), SR, subtype="PCM_16")

        subprocess.run(
            [
                ffmpeg_bin, "-y", "-i", str(probe_vid), "-i", str(probe_narr), "-i", str(probe_wav),
                "-filter_complex", "[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[n];[2:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,adelay=1000|1000[c];[n][c]amix=inputs=2:duration=first:normalize=0[aout]",
                "-map", "0:v:0", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-shortest", str(muxed_mp4),
            ],
            check=True, capture_output=True,
        )
        subprocess.run(
            [ffmpeg_bin, "-y", "-i", str(muxed_mp4), "-vn", "-ac", "1", "-ar", str(SR), "-acodec", "pcm_f32le", str(decoded_wav)],
            check=True, capture_output=True,
        )

        dec, _ = sf.read(str(decoded_wav), dtype="float32")
        ref, _ = sf.read(str(probe_wav), dtype="float32")
        # Normalized cross-correlation around expected 1.0s mark
        corr = np.correlate(dec, ref, mode="valid")
        peak_sample = int(np.argmax(corr))
        expected_sample = SR * 1
        offset_samples = peak_sample - expected_sample
        offset_frames = round(offset_samples / float(SR) * fps, 3)

    result = {
        "fps": fps,
        "sample_rate": SR,
        "codec": "aac",
        "offset_samples": offset_samples,
        "output_aac_offset_frames": max(0.0, offset_frames),
    }
    CALIBRATION_PATH.parent.mkdir(parents=True, exist_ok=True)
    CALIBRATION_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Calibrate FFmpeg AAC encoder priming lag.")
    parser.add_argument("--fps", type=int, default=24)
    args = parser.parse_args()
    res = measure_aac_priming_offset(args.fps)
    print("Audio calibration saved ->", json.dumps(res))
