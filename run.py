"""Single-command CLI orchestrator for Kinetic Manga Engine.

Pipeline:
  1. Small-LLM Script & Shot Planning (Ollama / OpenAI-compat JSON Schema)
  2. Offline Kokoro-82M TTS + Phoneme/Word/Viseme Timing Lock
  3. Guardrails + Asset Resolution (assets/catalog.json)
  4. Deterministic Remotion 4 + R3F v9 + Pre-Baked Rapier Render (1080x1920 @ 24fps)
  5. FFmpeg Single-Pass H.264 Encode + Sidechain Audio Mux (Narration + -14dB BGM + Beat-Locked SFX)
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from capture.audio_mux import mux_final_audio
from planner.llm_planner import plan_and_lock_video
from planner.schema import LockedVideoPlan

ROOT = Path(__file__).resolve().parent
STUDIO_DIR = ROOT / "studio"
STUDIO_BUNDLE_DIR = STUDIO_DIR / "build"


def ensure_remotion_bundle(force: bool = False) -> Path:
    """Pre-bundles studio/ once so per-video renders skip webpack bundling overhead."""
    if STUDIO_BUNDLE_DIR.exists() and not force:
        return STUDIO_BUNDLE_DIR
    remotion_cmd = str(STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion"))
    res = subprocess.run(
        [remotion_cmd, "bundle", "src/index.ts", str(STUDIO_BUNDLE_DIR)],
        cwd=str(STUDIO_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Remotion bundle failed:\n{res.stdout}\n{res.stderr}")
    return STUDIO_BUNDLE_DIR


def render_frame_sequence(
    locked_plan_path: Path,
    seq_dir: Path,
    *,
    concurrency: int = 2,
    gl_renderer: str = "angle",
    use_bundle: bool = True,
) -> Path:
    remotion_cmd = str(STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion"))
    entry = str(ensure_remotion_bundle()) if use_bundle else "src/index.ts"
    if seq_dir.exists():
        shutil.rmtree(seq_dir, ignore_errors=True)
    seq_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        remotion_cmd,
        "render",
        entry,
        "KineticMangaShort",
        str(seq_dir),
        "--sequence",
        "--image-format=jpeg",
        "--jpeg-quality=92",
        f"--props={locked_plan_path}",
        f"--gl={gl_renderer}",
        f"--concurrency={concurrency}",
    ]
    res = subprocess.run(cmd, cwd=str(STUDIO_DIR), capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Remotion sequence render failed:\n{res.stdout}\n{res.stderr}")
    return seq_dir


def run_pipeline(
    topic: str,
    output_mp4: Path,
    *,
    brief: str = "",
    duration: int | None = None,
    accent: str | None = None,
    model: str = "nemotron-3-nano:4b",
    backend: str = "ollama",
    voice: str | None = None,
    use_3d_vrm_hook: bool = False,
    concurrency: int = 2,
    gl_renderer: str = "angle",
    plan_json_override: Path | None = None,
    rebuild_bundle: bool = False,
) -> dict:
    t0 = time.perf_counter()
    work_dir = output_mp4.parent / f"_work_{output_mp4.stem}"
    work_dir.mkdir(parents=True, exist_ok=True)

    if rebuild_bundle:
        ensure_remotion_bundle(force=True)

    if plan_json_override and plan_json_override.exists():
        print(f"1/4 Loading locked plan override -> {plan_json_override}")
        plan = LockedVideoPlan.model_validate_json(plan_json_override.read_text(encoding="utf-8"))
        locked_path = work_dir / "locked_plan.json"
        locked_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    else:
        print(f"1/4 Planning & Kokoro Audio Lock ({model})...")
        plan = plan_and_lock_video(
            topic,
            brief=brief,
            duration_sec=duration,
            accent_hex=accent,
            model=model,
            backend=backend,
            voice=voice,
            use_3d_vrm_hook=use_3d_vrm_hook,
            work_dir=work_dir,
        )
        locked_path = work_dir / "locked_plan.json"

    t_plan = time.perf_counter()
    print(
        f"    -> '{plan.title}' | {len(plan.beats)} beats | "
        f"{plan.duration_sec:.2f}s ({plan.total_frames} frames @ {plan.fps}fps) | "
        f"Plan+TTS in {t_plan - t0:.2f}s"
    )

    print(f"2/4 Rendering 1080x1920 2.5D Manga sequence via Remotion (--gl={gl_renderer})...")
    seq_dir = work_dir / "frames"
    render_frame_sequence(locked_path, seq_dir, concurrency=concurrency, gl_renderer=gl_renderer)
    t_render = time.perf_counter()
    print(f"    -> Sequence rendered in {t_render - t_plan:.2f}s")

    print("3/4 Encoding H.264 + mixing Kokoro narration, -14dB ducked BGM & beat-locked SFX...")
    mux_final_audio(seq_dir, plan, output_mp4)
    t_mux = time.perf_counter()

    report = {
        "topic": plan.topic,
        "title": plan.title,
        "style": plan.style,
        "duration_sec": plan.duration_sec,
        "total_frames": plan.total_frames,
        "beats_count": len(plan.beats),
        "output_mp4": str(output_mp4),
        "locked_plan": str(locked_path),
        "timings_sec": {
            "plan_and_tts": round(t_plan - t0, 2),
            "remotion_render": round(t_render - t_plan, 2),
            "audio_mux_and_encode": round(t_mux - t_render, 2),
            "total": round(t_mux - t0, 2),
        },
    }
    report_path = output_mp4.with_suffix(".report.json")
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"4/4 Done! Output -> {output_mp4} (total {report['timings_sec']['total']}s)")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Kinetic Manga Engine — Viral 2.5D Anime Video Generator")
    parser.add_argument("--topic", required=True, help="Short topic / working title of the video")
    parser.add_argument("--brief", default=None, help="Detailed description: facts, structure, tone, must-include items, exclusions")
    parser.add_argument("--brief-file", default=None, help="Path to a text/markdown file with the detailed brief")
    parser.add_argument("--duration", type=int, default=None, help="Target seconds. Omit to let the planner choose from the content")
    parser.add_argument("--style", default="kamishibai_paper", choices=["kamishibai_paper"], help="Locked visual style")
    parser.add_argument("--accent", default=None, help="Optional spot accent hex color (e.g. #FF003C)")
    parser.add_argument("--model", default="nemotron-3-nano:4b", help="Local Ollama or OpenAI-compat model")
    parser.add_argument("--backend", default="ollama", choices=["ollama", "openai_compat"])
    parser.add_argument("--voice", default=None, help="Optional Kokoro voice override (e.g. af_heart, am_fenrir)")
    parser.add_argument("--vrm-hook", action="store_true", help="Render Beat 1 using optional 3D Seed-san.vrm")
    parser.add_argument("--concurrency", type=int, default=2, help="Remotion render worker concurrency")
    parser.add_argument("--gl", default="angle", help="Chromium GL backend (angle | swangle)")
    parser.add_argument("--plan-json", default=None, help="Optional pre-locked plan JSON to render directly")
    parser.add_argument("--rebuild-bundle", action="store_true", help="Force rebuild Remotion studio bundle")
    parser.add_argument("--out", default="output/short.mp4", help="Final output MP4 path")
    args = parser.parse_args()

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    plan_override = Path(args.plan_json) if args.plan_json else None

    brief_text = args.brief or ""
    if args.brief_file:
        brief_text = (brief_text + "\n" + Path(args.brief_file).read_text(encoding="utf-8")).strip()

    run_pipeline(
        args.topic,
        out_path,
        brief=brief_text,
        duration=args.duration,
        accent=args.accent,
        model=args.model,
        backend=args.backend,
        voice=args.voice,
        use_3d_vrm_hook=args.vrm_hook,
        concurrency=args.concurrency,
        gl_renderer=args.gl,
        plan_json_override=plan_override,
        rebuild_bundle=args.rebuild_bundle,
    )


if __name__ == "__main__":
    main()
