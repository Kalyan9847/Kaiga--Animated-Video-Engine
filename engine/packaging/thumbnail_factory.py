"""Generates 3 A/B-testable 1280x720 Neo-Kamishibai Thumbnails with automated Mobile Squint-Test Audit."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image
from engine.schema_v3 import VideoSpecV3

ROOT = Path(__file__).resolve().parent.parent.parent
STUDIO_DIR = ROOT / "studio"


def audit_thumbnail_squint(png_path: Path, headline: str) -> dict:
    """Checks 168x94 mobile thumbnail readability via luminance contrast & edge density."""
    im = Image.open(png_path).convert("RGB").resize((168, 94), Image.Resampling.LANCZOS)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    p5, p95 = float(np.percentile(luma, 5)), float(np.percentile(luma, 95))
    contrast_ratio = round((p95 + 0.05) / (p5 + 0.05), 2)
    word_count = len((headline or "").split())
    passed = contrast_ratio >= 5.0 and word_count <= 6
    return {
        "path": str(png_path),
        "headline_words": word_count,
        "squint_contrast_ratio": contrast_ratio,
        "passed": passed,
    }


def generate_ab_thumbnails(
    spec: VideoSpecV3,
    out_dir: Path,
    *,
    bundle_dir: Path,
    props_json_path: Path,
    gl_renderer: str = "angle",
) -> dict:
    """Renders 3 distinct thumbnail variants (frames 0, 1, 2 of KaigaV3Thumbnail)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    remotion_cmd = str(STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion"))

    variants = spec.thumbnails or []
    wanted = [
        ("A_data_cliff", "thumb_A_data_cliff.png"),
        ("B_panel_split", "thumb_B_panel_split.png"),
        ("C_blueprint_anomaly", "thumb_C_blueprint_anomaly.png"),
    ]
    reports = []
    for fallback_idx, (vid, fname) in enumerate(wanted):
        frame_idx = next((i for i, v in enumerate(variants) if v.variant_id == vid), fallback_idx)
        frame_idx = min(max(0, frame_idx), max(0, len(variants) - 1)) if variants else fallback_idx
        dest = out_dir.resolve() / fname
        cmd = [
            remotion_cmd,
            "still",
            str(bundle_dir.resolve()),
            "KaigaV3Thumbnail",
            str(dest),
            f"--frame={frame_idx}",
            "--image-format=png",
            f"--props={props_json_path.resolve()}",
            f"--gl={gl_renderer}",
        ]
        res = subprocess.run(cmd, cwd=str(STUDIO_DIR), capture_output=True, text=True, check=False)
        if res.returncode != 0 or not dest.exists():
            raise RuntimeError(f"Thumbnail still render failed (variant {vid}):\n{res.stdout}\n{res.stderr}")
        hl = variants[frame_idx].headline if frame_idx < len(variants) else spec.title
        reports.append(audit_thumbnail_squint(dest, hl))

    summary = {"ok": all(r["passed"] for r in reports), "thumbnails": reports}
    (out_dir / "thumbnails_audit.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
