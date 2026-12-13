"""Renders Business-Manga LinkedIn / X 1080x1350 slides and compiles them into a shareable PDF."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from PIL import Image
from engine.schema_v3 import VideoSpecV3

ROOT = Path(__file__).resolve().parent.parent.parent
STUDIO_DIR = ROOT / "studio"


def export_linkedin_carousel_pdf(
    spec: VideoSpecV3,
    out_dir: Path,
    *,
    bundle_dir: Path,
    props_json_path: Path,
    gl_renderer: str = "angle",
) -> dict:
    """Renders each CarouselSlideSpec via KaigaV3CarouselSlide and packs a single LinkedIn PDF."""
    slides_dir = out_dir / "carousel_slides"
    slides_dir.mkdir(parents=True, exist_ok=True)
    remotion_cmd = str(STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion"))

    count = max(1, len(spec.carousel_slides))
    slide_paths: list[Path] = []
    for idx in range(count):
        dest = slides_dir.resolve() / f"slide_{idx + 1:02d}.png"
        cmd = [
            remotion_cmd,
            "still",
            str(bundle_dir.resolve()),
            "KaigaV3CarouselSlide",
            str(dest),
            f"--frame={idx}",
            "--image-format=png",
            f"--props={props_json_path.resolve()}",
            f"--gl={gl_renderer}",
        ]
        res = subprocess.run(cmd, cwd=str(STUDIO_DIR), capture_output=True, text=True, check=False)
        if res.returncode != 0 or not dest.exists():
            raise RuntimeError(f"Carousel slide render failed at index {idx}:\n{res.stdout}\n{res.stderr}")
        slide_paths.append(dest)

    pdf_path = out_dir / f"{spec.job_id or 'kaiga'}_carousel.pdf"
    pil_images = [Image.open(p).convert("RGB") for p in slide_paths]
    pil_images[0].save(
        str(pdf_path),
        "PDF",
        resolution=150.0,
        save_all=True,
        append_images=pil_images[1:],
    )
    for im in pil_images:
        im.close()

    return {
        "pdf_path": str(pdf_path),
        "slides_count": len(slide_paths),
        "slide_pngs": [str(p) for p in slide_paths],
    }
