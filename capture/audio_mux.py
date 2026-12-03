from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from planner.asset_matcher import AssetMatcher
from planner.schema import LockedVideoPlan

ROOT = Path(__file__).resolve().parent.parent


def _detect_sequence_pattern(seq_dir: Path) -> str:
    sample = next(seq_dir.glob("element-*.jpeg"), None)
    if sample is None:
        sample = next(seq_dir.glob("element-*.png"), None)
    if sample is None:
        raise FileNotFoundError(f"No element-*.jpeg or element-*.png frames found in {seq_dir}")
    stem = sample.stem  # e.g. element-000 or element-0000
    digits = len(stem.split("-")[-1])
    ext = sample.suffix
    return str(seq_dir / f"element-%0{digits}d{ext}")


def build_ffmpeg_mux_command(
    video_or_seq: Path,
    plan: LockedVideoPlan,
    output_mp4: Path,
    matcher: AssetMatcher | None = None,
) -> list[str]:
    """Builds a deterministic FFmpeg command encoding video/sequence + narration + ducked BGM + beat-locked SFX."""
    matcher = matcher or AssetMatcher()
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    fps = float(plan.fps or 24)

    narration_path = Path(plan.narration_wav)
    if not narration_path.is_absolute():
        narration_path = ROOT / narration_path

    bgm_rel = plan.bgm_path or matcher.resolve_bgm(plan.bgm_mood)
    bgm_path = ROOT / bgm_rel

    is_seq = video_or_seq.is_dir()
    if is_seq:
        pattern = _detect_sequence_pattern(video_or_seq)
        cmd: list[str] = [
            ffmpeg_bin,
            "-y",
            "-framerate", str(int(fps)),
            "-i", pattern,
            "-i", str(narration_path),
        ]
    else:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i", str(video_or_seq),
            "-i", str(narration_path),
        ]

    has_bgm = bgm_path.exists()
    input_idx = 2
    filter_parts: list[str] = []
    mix_labels: list[str] = []

    filter_parts.append(
        "[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        "asplit=2[narr_sc][narr_mix]"
    )
    mix_labels.append("[narr_mix]")

    if has_bgm:
        cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
        bgm_idx = input_idx
        input_idx += 1
        filter_parts.append(
            f"[{bgm_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"volume=-14dB[bgm_q]"
        )
        filter_parts.append(
            "[bgm_q][narr_sc]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=300[bgm_duck]"
        )
        mix_labels.append("[bgm_duck]")
    else:
        filter_parts.append("[narr_sc]anullsink")

    for beat in plan.beats:
        if beat.sfx_cue == "none":
            continue
        sfx_rel = matcher.resolve_sfx(beat.sfx_cue)
        if not sfx_rel:
            continue
        sfx_path = ROOT / sfx_rel
        if not sfx_path.exists():
            continue

        if beat.sfx_cue in ("slash", "impact_bass", "shatter") and beat.impact_word_frame > beat.start_frame:
            trigger_sec = max(0.0, (beat.impact_word_frame - 1) / fps)
        else:
            trigger_sec = max(0.0, beat.start_frame / fps)

        delay_ms = int(round(trigger_sec * 1000))
        cmd.extend(["-i", str(sfx_path)])
        sfx_idx = input_idx
        input_idx += 1
        sfx_label = f"[sfx{sfx_idx}]"
        filter_parts.append(
            f"[{sfx_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms},volume=0.72{sfx_label}"
        )
        mix_labels.append(sfx_label)

    inputs_str = "".join(mix_labels)
    filter_parts.append(
        f"{inputs_str}amix=inputs={len(mix_labels)}:duration=first:normalize=0,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.95[aout]"
    )

    video_encode_args = (
        ["-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        if is_seq
        else ["-c:v", "copy"]
    )

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "0:v:0",
        "-map", "[aout]",
        *video_encode_args,
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(output_mp4),
    ])
    return cmd


def mux_final_audio(
    video_or_seq: Path,
    plan: LockedVideoPlan,
    output_mp4: Path,
) -> Path:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = build_ffmpeg_mux_command(video_or_seq, plan, output_mp4)
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg audio mux failed ({res.returncode}):\n{res.stderr}")
    return output_mp4
