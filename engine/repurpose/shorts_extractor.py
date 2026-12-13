"""Extracts responsive 9:16 Vertical Funnel Shorts directly from a long-form or multi-beat VideoSpecV3."""

from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path
from engine.schema_v3 import ProsodyFrameCurve, SceneBeatV3, VideoSpecV3


def _shift_beat_timings(
    beat: SceneBeatV3,
    offset_sec: float,
    offset_frames: int,
    new_beat_id: int,
) -> SceneBeatV3:
    words = []
    for w in beat.words:
        words.append({
            **w,
            "start_sec": round(max(0.0, float(w["start_sec"]) - offset_sec), 4),
            "end_sec": round(max(0.0, float(w["end_sec"]) - offset_sec), 4),
            "start_frame": max(0, int(w["start_frame"]) - offset_frames),
            "end_frame": max(1, int(w["end_frame"]) - offset_frames),
        })
    visemes = []
    for v in beat.visemes:
        visemes.append({
            **v,
            "start_frame": max(0, int(v["start_frame"]) - offset_frames),
            "end_frame": max(0, int(v["end_frame"]) - offset_frames),
        })
    return beat.model_copy(
        update={
            "beat_id": new_beat_id,
            "start_sec": round(max(0.0, beat.start_sec - offset_sec), 4),
            "end_sec": round(max(0.0, beat.end_sec - offset_sec), 4),
            "start_frame": max(0, beat.start_frame - offset_frames),
            "end_frame": max(1, beat.end_frame - offset_frames),
            "impact_word_frame": max(0, beat.impact_word_frame - offset_frames),
            "words": words,
            "visemes": visemes,
        }
    )


def extract_vertical_funnel_shorts(
    locked_spec: VideoSpecV3,
    out_dir: Path,
    *,
    max_shorts: int = 2,
    max_short_sec: float = 52.0,
) -> list[VideoSpecV3]:
    """Slices top-retention segments from a locked VideoSpecV3 into responsive 1080x1920 Shorts."""
    beats = locked_spec.beats
    if not beats:
        return []

    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Identify anchor beats: marked short_extract_candidate OR hook + stress-test climax
    anchors: list[int] = [i for i, b in enumerate(beats) if b.short_extract_candidate]
    if 0 not in anchors:
        anchors.insert(0, 0)
    for i, b in enumerate(beats):
        if b.scene_kind == "papercraft_stress_test" and i not in anchors:
            anchors.append(i)
    # Deduplicate overlapping windows cleanly
    selected_windows: list[tuple[int, int]] = []
    used_beats: set[int] = set()
    for start_idx in anchors:
        if len(selected_windows) >= max_shorts:
            break
        if start_idx in used_beats:
            continue
        end_idx = start_idx
        while end_idx + 1 < len(beats):
            cand_dur = beats[end_idx + 1].end_sec - beats[start_idx].start_sec
            if cand_dur > max_short_sec:
                break
            end_idx += 1
            if cand_dur >= 24.0 and beats[end_idx].scene_kind in ("papercraft_stress_test", "playable_bridge_cta", "papercraft_chart"):
                break
        for k in range(start_idx, end_idx + 1):
            used_beats.add(k)
        selected_windows.append((start_idx, end_idx))

    shorts: list[VideoSpecV3] = []
    fps = locked_spec.fps or 30
    curve = locked_spec.prosody_curve

    for s_idx, (i0, i1) in enumerate(selected_windows, start=1):
        sub_beats = beats[i0 : i1 + 1]
        t0 = sub_beats[0].start_sec
        t1 = sub_beats[-1].end_sec
        f0 = sub_beats[0].start_frame
        f1 = sub_beats[-1].end_frame
        dur = max(0.5, t1 - t0)

        short_wav = out_dir / f"short_{s_idx:02d}_audio.wav"
        src_wav = Path(locked_spec.narration_wav)
        if src_wav.exists():
            subprocess.run(
                [ffmpeg_bin, "-y", "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", str(src_wav), "-ac", "1", "-ar", "48000", str(short_wav)],
                capture_output=True,
                text=True,
                check=True,
            )

        reindexed = [_shift_beat_timings(b, t0, f0, idx + 1) for idx, b in enumerate(sub_beats)]
        total_f = max(1, f1 - f0)
        reindexed[-1] = reindexed[-1].model_copy(update={"end_frame": total_f, "end_sec": round(dur, 4)})

        sliced_curve = ProsodyFrameCurve(
            fps=fps,
            rms=curve.rms[f0:f1] if curve.rms else [],
            pitch_norm=curve.pitch_norm[f0:f1] if curve.pitch_norm else [],
            onset=curve.onset[f0:f1] if curve.onset else [],
            is_pause=curve.is_pause[f0:f1] if curve.is_pause else [],
            emphasis_frames=[ef - f0 for ef in (curve.emphasis_frames or []) if f0 <= ef < f1],
        )

        short_spec = locked_spec.model_copy(
            update={
                "job_id": f"{locked_spec.job_id}_short_{s_idx:02d}",
                "aspect": "9:16",
                "width": 1080,
                "height": 1920,
                "beats": reindexed,
                "narration_wav": str(short_wav) if short_wav.exists() else locked_spec.narration_wav,
                "total_frames": total_f,
                "duration_sec": round(dur, 4),
                "prosody_curve": sliced_curve,
                "show_captions_16x9": True,
            }
        )
        shorts.append(short_spec)
    return shorts
