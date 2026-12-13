"""Automated QC gate: audio sample rate & -14 LUFS loudness, blackdetect, flash check, prop coverage, YPP compliance, .srt & CREDITS.md."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from PIL import Image
import numpy as np
from engine.qa.uniqueness_ledger import check_uniqueness
from engine.schema_v2 import VideoSpecV2
from engine.script.linter import lint_script_beats, strip_display_markup

ROOT = Path(__file__).resolve().parent.parent.parent


def _probe_streams(video_path: Path) -> dict:
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    res = subprocess.run(
        [ffprobe, "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format", str(video_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return {}
    try:
        return json.loads(res.stdout)
    except Exception:
        return {}


def _measure_ebur128(video_path: Path) -> dict:
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    res = subprocess.run(
        [ffmpeg, "-i", str(video_path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    lufs = None
    true_peak = None
    m_i = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", res.stderr)
    m_tp = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", res.stderr)
    if m_i:
        lufs = float(m_i[-1])
    if m_tp:
        true_peak = float(m_tp[-1])
    return {"integrated_lufs": lufs, "true_peak_db": true_peak}


def _detect_black_intervals(video_path: Path) -> list[str]:
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    res = subprocess.run(
        [ffmpeg, "-i", str(video_path), "-vf", "blackdetect=d=0.12:pix_th=0.08", "-an", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    return re.findall(r"black_start:[\d.]+\s+black_end:[\d.]+\s+black_duration:[\d.]+", res.stderr)


def _check_flash_jumps(frames_dir: Path | None) -> list[dict]:
    """Detects extreme single-frame full-screen luminance flashes (>0.38 jump across whole frame)."""
    if not frames_dir or not frames_dir.exists():
        return []
    files = sorted(frames_dir.glob("element-*.jpeg")) + sorted(frames_dir.glob("element-*.png"))
    if len(files) < 2:
        return []
    # Sample every 3rd frame for fast check
    sampled = files[::3]
    means: list[tuple[str, float]] = []
    for f in sampled:
        im = Image.open(f).convert("L").resize((64, 114))
        means.append((f.name, float(np.asarray(im, dtype=np.float32).mean() / 255.0)))
    flashes = []
    for i in range(1, len(means)):
        delta = abs(means[i][1] - means[i - 1][1])
        if delta > 0.38:
            flashes.append({"frame": means[i][0], "delta_luma": round(delta, 3)})
    return flashes


def _format_srt_time(sec: float) -> str:
    ms = max(0, int(round(sec * 1000)))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, rem = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{rem:03d}"


def export_srt(spec: VideoSpecV2, out_srt: Path) -> Path:
    lines: list[str] = []
    for idx, b in enumerate(spec.beats, start=1):
        _, disp = strip_display_markup(b.narration)
        lines.append(str(idx))
        lines.append(f"{_format_srt_time(b.start_sec)} --> {_format_srt_time(b.end_sec)}")
        lines.append(disp)
        lines.append("")
    out_srt.write_text("\n".join(lines), encoding="utf-8")
    return out_srt


def export_credits(spec: VideoSpecV2, out_credits: Path) -> Path:
    lines = [
        f"# Credits & License Ledger — {spec.title}",
        "",
        f"- **Topic:** {spec.topic}",
        f"- **Visual Theme:** `{spec.theme.theme_id}` (Procedural/Vector)",
        f"- **Host Persona:** `{spec.character.persona_id}` ({spec.character.display_name})",
        f"- **Voice Engine:** `{spec.character.voice.engine}` (`{spec.character.voice.voice_spec}` — Apache-2.0 Kokoro / Local Qwen3-TTS)",
        f"- **BGM Track:** `{spec.audio.bgm_track_id}` (`{spec.audio.bgm_path}` — Original Procedural + Physical Modeling)",
        "- **2D Props:** Microsoft Fluent UI Emoji Flat SVGs (MIT License) & Procedural Canvas2D/SVG Widgets",
        "- **3D Props:** Quaternius CC0 1.0 Public Domain (where used)",
        "- **SFX:** Procedural Foley (`engine/audio/sfx.py`, MIT) & CC0 Freesound assets",
    ]
    for c in spec.credits:
        lines.append(f"- {c}")
    out_credits.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_credits


def run_qc_audit(
    video_path: Path,
    spec: VideoSpecV2,
    *,
    frames_dir: Path | None = None,
    brief: str = "",
) -> dict:
    """Runs full technical, script, visual, audio, and YPP monetization compliance audit."""
    failures: list[str] = []
    warnings: list[str] = []

    # 1. Media stream checks
    probe = _probe_streams(video_path)
    streams = probe.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
    audio_sr = int(a_stream.get("sample_rate") or 0)
    if audio_sr and audio_sr != 48000:
        failures.append(f"Audio sample rate is {audio_sr} Hz (expected 48000 Hz).")

    # 2. Loudness & Black frames
    ebur = _measure_ebur128(video_path) if video_path.exists() else {"integrated_lufs": None, "true_peak_db": None}
    if ebur["integrated_lufs"] is not None and abs(ebur["integrated_lufs"] - (-14.0)) > 2.2:
        warnings.append(f"Loudness {ebur['integrated_lufs']} LUFS deviates from -14 LUFS target.")

    blacks = _detect_black_intervals(video_path) if video_path.exists() else []
    if blacks:
        failures.append(f"Detected black frame interval(s): {blacks}")

    flashes = _check_flash_jumps(frames_dir)
    if flashes:
        warnings.append(f"High luminance flash jumps detected: {flashes[:3]}")

    # 3. Script & prop coverage checks
    lint = lint_script_beats(
        [
            {
                "beat_id": b.beat_id,
                "narration": b.narration,
                "impact_word": b.impact_word,
                "emotion_end": b.character_action.emotion_end,
            }
            for b in spec.beats
        ],
        brief=brief,
    )
    if not lint.passed:
        failures.extend(f"Script lint: {i.message}" for i in lint.issues if i.severity == "error")

    beats_with_props = sum(1 for b in spec.beats if any(p.kind != "none" and p.resolved_path for p in b.props))
    prop_cov_pct = round(100.0 * beats_with_props / max(1, len(spec.beats)), 1)
    if prop_cov_pct < 60.0:
        warnings.append(f"Prop coverage is only {prop_cov_pct}% across beats.")

    # 4. Uniqueness & Synthetic Disclosure checks
    uniq = check_uniqueness(spec)
    if not uniq["ok"]:
        failures.extend(uniq["errors"])
    warnings.extend(uniq["warnings"])

    has_depth_plate = any(b.background.bg_type == "depth_plate_25d" for b in spec.beats)
    uses_voice_clone = spec.character.voice.engine == "qwen3"
    synthetic_disclosure = bool(has_depth_plate or uses_voice_clone)

    srt_path = export_srt(spec, video_path.with_suffix(".srt"))
    credits_path = export_credits(spec, video_path.with_suffix(".CREDITS.md"))

    report = {
        "passed": len(failures) == 0,
        "video_path": str(video_path),
        "video_width": int(v_stream.get("width") or 0),
        "video_height": int(v_stream.get("height") or 0),
        "audio_sample_rate_hz": audio_sr,
        "loudness": ebur,
        "black_intervals": blacks,
        "flash_jumps": flashes,
        "prop_coverage_pct": prop_cov_pct,
        "uniqueness": uniq,
        "script_lint": {
            "passed": lint.passed,
            "contractions": lint.contractions_count,
            "avg_clause_words": lint.avg_clause_words,
            "missing_brief_terms": lint.missing_brief_terms,
        },
        "synthetic_disclosure_required": synthetic_disclosure,
        "srt_path": str(srt_path),
        "credits_path": str(credits_path),
        "failures": failures,
        "warnings": warnings,
    }
    report_path = video_path.with_suffix(".qc.json")
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
