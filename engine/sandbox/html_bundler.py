"""Compiles an interactive standalone Playable Episode HTML5 simulator directly from Kaiga's shared simEngine.ts."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from engine.data.sim_models import get_simulation_template
from engine.schema_v3 import VideoSpecV3

ROOT = Path(__file__).resolve().parent.parent.parent
STUDIO_DIR = ROOT / "studio"
SANDBOX_ENTRY = STUDIO_DIR / "sandbox_template" / "SandboxApp.tsx"
SANDBOX_JS_CACHE = STUDIO_DIR / "build" / "kaiga_sandbox_bundle.js"


def ensure_sandbox_js_bundle(force: bool = False) -> Path:
    """Bundles SandboxApp.tsx + simEngine.ts + React via studio's local esbuild once."""
    if SANDBOX_JS_CACHE.exists() and not force:
        src_mtime = max(
            SANDBOX_ENTRY.stat().st_mtime,
            (STUDIO_DIR / "src" / "v3" / "shared" / "simEngine.ts").stat().st_mtime,
        )
        if SANDBOX_JS_CACHE.stat().st_mtime >= src_mtime:
            return SANDBOX_JS_CACHE

    esbuild_bin = STUDIO_DIR / "node_modules" / ".bin" / ("esbuild.cmd" if os.name == "nt" else "esbuild")
    if not esbuild_bin.exists():
        raise FileNotFoundError(f"esbuild binary not found at {esbuild_bin}")

    SANDBOX_JS_CACHE.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        [
            str(esbuild_bin),
            str(SANDBOX_ENTRY),
            "--bundle",
            "--minify",
            "--format=iife",
            "--jsx=automatic",
            f"--outfile={SANDBOX_JS_CACHE}",
        ],
        cwd=str(STUDIO_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0 or not SANDBOX_JS_CACHE.exists():
        raise RuntimeError(f"esbuild sandbox compilation failed:\n{res.stdout}\n{res.stderr}")
    return SANDBOX_JS_CACHE


def build_playable_sandbox_html(
    spec: VideoSpecV3,
    out_html_path: str | Path,
    *,
    force_rebuild_js: bool = False,
) -> Path:
    """Outputs a single zero-dependency offline HTML simulator tailored to this episode."""
    js_path = ensure_sandbox_js_bundle(force=force_rebuild_js)
    js_code = js_path.read_text(encoding="utf-8")

    sim = spec.simulations[0] if spec.simulations else get_simulation_template("unit_economics_runway")[0]
    payload = {
        "episode_title": spec.title,
        "brand": spec.brand_kit.model_dump(),
        "sim": sim.model_dump(),
        "citations": [p.citation_label for p in spec.provenance_ledger] or ["First-Principles Kaiga Model"],
    }
    safe_json = json.dumps(payload).replace("</", "<\\/")

    html = (
        "<!doctype html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8" />\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
        f"<title>{spec.title} — Interactive Kaiga Simulator</title>\n"
        "</head>\n<body style='margin:0'>\n"
        '<div id="root"></div>\n'
        f"<script>window.__KAIGA_SANDBOX_DATA__ = {safe_json};</script>\n"
        f"<script>{js_code}</script>\n"
        "</body>\n</html>\n"
    )
    dest = Path(out_html_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html, encoding="utf-8")
    return dest
