"""Automated Playwright WebGL & Multi-Theme v2 Studio QA Verifier."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
STUDIO_DIR = ROOT / "studio"


def stitch_contact_sheet(images: list[tuple[str, Path]], out_path: Path) -> Path:
    cols, rows = 3, 2
    tile_w, tile_h = 360, 640
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h + 64), (20, 22, 30))
    draw = ImageDraw.Draw(sheet)
    draw.text((24, 20), "Kinetic Manga Engine v2 - Playwright WebGL & Studio QA Sheet", fill=(248, 250, 252))

    for idx, (label, img_path) in enumerate(images[:6]):
        r, c = divmod(idx, cols)
        x0, y0 = c * tile_w, r * tile_h + 64
        if img_path.exists():
            im = Image.open(img_path).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            sheet.paste(im, (x0, y0))
        draw.rectangle([x0 + 8, y0 + tile_h - 38, x0 + 280, y0 + tile_h - 8], fill=(15, 23, 42))
        draw.text((x0 + 16, y0 + tile_h - 30), label, fill=(255, 255, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path


def verify_studio_playwright(out_dir: Path, port: int = 3311) -> dict:
    """Boots Remotion studio static bundle and verifies zero console/page/WebGL errors."""
    from engine.compiler import ensure_remotion_bundle_v2

    bundle_dir = ensure_remotion_bundle_v2()
    errors: list[str] = []
    console_errs: list[str] = []

    proc = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "--directory", str(bundle_dir)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(1.5)
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl"],
            )
            page = browser.new_page(viewport={"width": 1080, "height": 1920})
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.on("console", lambda msg: console_errs.append(msg.text) if msg.type == "error" else None)
            page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1800)
            webgl_ok = page.evaluate(
                """() => {
                    const c = document.createElement('canvas');
                    return Boolean(c.getContext('webgl2') || c.getContext('webgl'));
                }"""
            )
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    out_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "ok": len(errors) == 0 and len(console_errs) == 0 and bool(webgl_ok),
        "webgl_available": bool(webgl_ok),
        "page_errors": errors,
        "console_errors": console_errs,
    }
    (out_dir / "qa_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qc-dir", default="studio/out/qc")
    args = parser.parse_args()

    qc_dir = ROOT / args.qc_dir
    rep = verify_studio_playwright(qc_dir)
    print("Playwright WebGL QA ->", json.dumps(rep))
    if not rep["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
