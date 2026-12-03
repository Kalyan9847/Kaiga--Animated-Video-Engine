"""Automated Playwright WebGL & Remotion Shot-Card QA Verifier."""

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
STUDIO_DIR = ROOT / "studio"
WITH_SERVER = ROOT / ".claude" / "skills" / "webapp-testing" / "scripts" / "with_server.py"


def stitch_contact_sheet(images: list[tuple[str, Path]], out_path: Path) -> Path:
    cols, rows = 3, 2
    tile_w, tile_h = 360, 640
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h + 64), (24, 22, 30))
    draw = ImageDraw.Draw(sheet)
    draw.text((24, 20), "Kinetic Manga Engine - Style A (Neo-Kamishibai) 6-Card QA Contact Sheet", fill=(252, 251, 247))

    for idx, (label, img_path) in enumerate(images[:6]):
        r, c = divmod(idx, cols)
        x0, y0 = c * tile_w, r * tile_h + 64
        if img_path.exists():
            im = Image.open(img_path).convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            sheet.paste(im, (x0, y0))
        draw.rectangle([x0 + 8, y0 + tile_h - 38, x0 + 225, y0 + tile_h - 8], fill=(27, 22, 32))
        draw.text((x0 + 16, y0 + tile_h - 30), label, fill=(255, 255, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path


def verify_studio_playwright(out_dir: Path, port: int = 3311) -> dict:
    """Boots Remotion studio preview / static bundle and verifies zero console/page/WebGL errors."""
    bundle_dir = STUDIO_DIR / "build"
    if not bundle_dir.exists():
        subprocess.run(
            [str(STUDIO_DIR / "node_modules" / ".bin" / "remotion.cmd"), "bundle", "src/index.ts", str(bundle_dir)],
            cwd=str(STUDIO_DIR),
            check=True,
        )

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
    cards = [
        ("1. CharacterHook", qc_dir / "shot1_hook.png"),
        ("2. SlashReveal (PBR)", qc_dir / "shot2_slash.png"),
        ("3. ExplainerDiagram", qc_dir / "shot3_diagram.png"),
        ("4. PhysicsDrop (Rapier)", qc_dir / "shot4_physics.png"),
        ("5. SplitMangaPanel", qc_dir / "shot5_split.png"),
        ("6. ManhwaWhip", qc_dir / "shot6_whip.png"),
    ]
    sheet = stitch_contact_sheet(cards, qc_dir / "contact_sheet_6cards.png")
    print("Stitched 6-card contact sheet ->", sheet)
    rep = verify_studio_playwright(qc_dir)
    print("Playwright WebGL QA ->", json.dumps(rep))
    if not rep["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
