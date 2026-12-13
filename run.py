"""Single-command CLI & AI-Adapter orchestrator for Kinetic Manga Engine (v1 & Universal v2)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from capture.audio_mux import mux_final_audio
from engine.compiler import (
    compile_and_lock_spec,
    plan_spec_v2_from_topic,
    render_contact_sheet_v2,
    render_spec_v2,
)
from engine.schema_v2 import VideoSpecV2
from engine.script.conversational_writer import DEFAULT_FAST_MODEL
from planner.audio_lock import normalize_tts_engine
from planner.llm_planner import plan_and_lock_video
from planner.schema import LockedVideoPlan

ROOT = Path(__file__).resolve().parent
STUDIO_DIR = ROOT / "studio"
STUDIO_BUNDLE_DIR = STUDIO_DIR / "build"


def ensure_remotion_bundle(force: bool = False) -> Path:
    from engine.compiler import ensure_remotion_bundle_v2

    return ensure_remotion_bundle_v2(force=force)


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


def run_pipeline_v1(
    topic: str,
    output_mp4: Path,
    *,
    brief: str = "",
    duration: int | None = None,
    accent: str | None = None,
    model: str = DEFAULT_FAST_MODEL,
    backend: str = "ollama",
    voice: str | None = None,
    tts_engine: str = "kokoro",
    ref_audio: str | Path | None = None,
    ref_text: str | None = None,
    x_vector_only: bool | None = None,
    tts_model: str | None = None,
    tts_language: str = "English",
    tts_device: str = "auto",
    use_3d_vrm_hook: bool = False,
    concurrency: int = 2,
    gl_renderer: str = "angle",
    plan_json_override: Path | None = None,
    rebuild_bundle: bool = False,
) -> dict:
    t0 = time.perf_counter()
    engine = normalize_tts_engine(tts_engine)
    work_dir = output_mp4.parent / f"_work_{output_mp4.stem}"
    work_dir.mkdir(parents=True, exist_ok=True)

    if rebuild_bundle:
        ensure_remotion_bundle(force=True)

    if plan_json_override and plan_json_override.exists():
        plan = LockedVideoPlan.model_validate_json(plan_json_override.read_text(encoding="utf-8"))
        locked_path = work_dir / "locked_plan.json"
        locked_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    else:
        plan = plan_and_lock_video(
            topic,
            brief=brief,
            duration_sec=duration,
            accent_hex=accent,
            model=model,
            backend=backend,
            voice=voice,
            tts_engine=engine,
            ref_audio=ref_audio,
            ref_text=ref_text,
            x_vector_only=x_vector_only,
            tts_model=tts_model,
            tts_language=tts_language,
            tts_device=tts_device,
            use_3d_vrm_hook=use_3d_vrm_hook,
            work_dir=work_dir,
        )
        locked_path = work_dir / "locked_plan.json"

    t_plan = time.perf_counter()
    seq_dir = work_dir / "frames"
    render_frame_sequence(locked_path, seq_dir, concurrency=concurrency, gl_renderer=gl_renderer)
    t_render = time.perf_counter()
    mux_final_audio(seq_dir, plan, output_mp4)
    t_mux = time.perf_counter()

    report = {
        "version": "1.0",
        "topic": plan.topic,
        "title": plan.title,
        "style": plan.style,
        "tts_engine": engine,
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
    output_mp4.with_suffix(".report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def run_pipeline(
    topic: str,
    output_mp4: Path,
    *,
    brief: str = "",
    duration: int | None = None,
    model: str = DEFAULT_FAST_MODEL,
    backend: str = "ollama",
    voice: str | None = None,
    tts_engine: str = "kokoro",
    ref_audio: str | Path | None = None,
    ref_text: str | None = None,
    tts_language: str = "English",
    tts_device: str = "auto",
    profile_id: str | None = None,
    theme_id: str | None = None,
    persona_id: str | None = None,
    bgm_track_id: str | None = None,
    spec_path: Path | None = None,
    preview_only: bool = False,
    dual_audio: bool = False,
    concurrency: int = 2,
    gl_renderer: str = "angle",
    rebuild_bundle: bool = False,
) -> dict:
    t0 = time.perf_counter()
    work_dir = output_mp4.parent / f"_work_{output_mp4.stem}"
    work_dir.mkdir(parents=True, exist_ok=True)

    if spec_path and spec_path.exists():
        print(f"1/4 Loading AI-provided VideoSpec v2 -> {spec_path}")
        spec_v2 = VideoSpecV2.model_validate_json(spec_path.read_text(encoding="utf-8"))
        lint_report = {"passed": True, "source": "external_spec"}
    else:
        print(f"1/4 Planning conversational v2 VideoSpec ({model})...")
        spec_v2, lint_report = plan_spec_v2_from_topic(
            topic,
            brief=brief,
            duration_sec=duration or 45,
            model=model,
            backend=backend,
            profile_id=profile_id,
            theme_id=theme_id,
            persona_id=persona_id,
            bgm_track_id=bgm_track_id,
            voice_override=voice,
            tts_engine=normalize_tts_engine(tts_engine),
            ref_audio=ref_audio,
            ref_text=ref_text,
        )
        (work_dir / "lint_report.json").write_text(json.dumps(lint_report, indent=2), encoding="utf-8")

    print(
        f"    -> Host: {spec_v2.character.display_name} ({spec_v2.character.voice.voice_spec}) | "
        f"Theme: {spec_v2.theme.theme_id} | BGM: {spec_v2.audio.bgm_track_id}@{spec_v2.audio.bgm_section_id}"
    )

    print("2/4 Compiling assets, TTS audio lock & frame timings...")
    locked = compile_and_lock_spec(
        spec_v2, work_dir, tts_language=tts_language, tts_device=tts_device
    )
    t_plan = time.perf_counter()
    print(
        f"    -> '{locked.title}' | {len(locked.beats)} beats | "
        f"{locked.duration_sec:.2f}s ({locked.total_frames} frames @ {locked.fps}fps) | {t_plan - t0:.2f}s"
    )

    if preview_only:
        sheet_path = output_mp4.with_suffix(".preview.png")
        print(f"3/4 Rendering preview contact sheet -> {sheet_path}...")
        render_contact_sheet_v2(locked, sheet_path, gl_renderer=gl_renderer)
        print("4/4 Preview complete (skipped full MP4 encode due to --preview-only).")
        return {
            "version": "2.0",
            "preview_only": True,
            "contact_sheet": str(sheet_path),
            "locked_spec": str(work_dir / "locked_spec_v2.json"),
        }

    print(f"3/4 Rendering {locked.width}x{locked.height} Composable Scene sequence via Remotion (--gl={gl_renderer})...")
    report = render_spec_v2(
        locked,
        output_mp4,
        work_dir,
        concurrency=concurrency,
        gl_renderer=gl_renderer,
        dual_audio=dual_audio,
        brief=brief,
        rebuild_bundle=rebuild_bundle,
    )
    report["timings_sec"]["plan_and_tts"] = round(t_plan - t0, 2)
    output_mp4.with_suffix(".report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"4/4 Done! Output -> {output_mp4} (QC passed: {report['qc_passed']}, total {round(time.perf_counter() - t0, 2)}s)")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Kinetic Manga Engine v2 — Universal AI-Pluggable Video Adapter")
    parser.add_argument("--topic", required=False, default="", help="Topic or story prompt (optional if --spec is provided)")
    parser.add_argument("--brief", default=None, help="Detailed description: facts, structure, tone, must-include items")
    parser.add_argument("--brief-file", default=None, help="Path to text/markdown file with detailed brief")
    parser.add_argument("--spec", default=None, help="Path to an AI-generated VideoSpecV2 JSON file (Adapter mode)")
    parser.add_argument("--profile", default=None, help="Channel profile ID or path (e.g. human_glitches, general_open)")
    parser.add_argument("--theme", default=None, help="Visual theme override (editorial_cream, dark_chalkboard, neon_lab, etc.)")
    parser.add_argument("--persona", default=None, help="Host persona override (dr_milo, sora_host, prof_clara, etc.)")
    parser.add_argument("--bgm", default=None, help="BGM track ID override from assets/bgm/bgm_manifest.json")
    parser.add_argument("--duration", type=int, default=45, help="Target seconds")
    parser.add_argument("--style", default="kamishibai_paper", help="Legacy v1 visual style flag")
    parser.add_argument("--accent", default=None, help="Legacy v1 accent hex color")
    parser.add_argument("--model", default=DEFAULT_FAST_MODEL, help="Lightweight local Ollama model (nemotron-3-nano:4b or phi4-mini:3.8b)")
    parser.add_argument("--backend", default="ollama", choices=["ollama", "openai_compat"])
    parser.add_argument("--voice", default=None, help="Optional Kokoro voice ID or blend override")
    parser.add_argument("--tts-engine", default="kokoro", choices=["kokoro", "qwen3", "qwen3-tts"])
    parser.add_argument("--ref-audio", default=None)
    parser.add_argument("--ref-text", default=None)
    parser.add_argument("--ref-text-file", default=None)
    parser.add_argument("--x-vector-only", action="store_true", default=None)
    parser.add_argument("--tts-model", default=None)
    parser.add_argument("--tts-language", default="English")
    parser.add_argument("--tts-device", default="auto")
    parser.add_argument("--vrm-hook", action="store_true")
    parser.add_argument("--preview-only", action="store_true", help="Render per-beat preview contact sheet PNG only")
    parser.add_argument("--dual-audio", action="store_true", help="Also export *_nobgm.mp4 with voice+SFX only")
    parser.add_argument("--legacy-v1", action="store_true", help="Force legacy v1 rigid 6-card renderer")
    parser.add_argument("--plan-json", default=None, help="Legacy v1 LockedVideoPlan JSON override")
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--gl", default="angle")
    parser.add_argument("--rebuild-bundle", action="store_true")
    parser.add_argument("--out", default="output/short.mp4")
    args = parser.parse_args()

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = ROOT / out_path

    brief_text = args.brief or ""
    if args.brief_file:
        brief_text = (brief_text + "\n" + Path(args.brief_file).read_text(encoding="utf-8")).strip()

    ref_text_val = args.ref_text
    if args.ref_text_file:
        ref_text_val = Path(args.ref_text_file).read_text(encoding="utf-8").strip()

    if args.legacy_v1 or args.plan_json:
        run_pipeline_v1(
            args.topic or "Legacy Video",
            out_path,
            brief=brief_text,
            duration=args.duration,
            accent=args.accent,
            model=args.model,
            backend=args.backend,
            voice=args.voice,
            tts_engine=args.tts_engine,
            ref_audio=args.ref_audio,
            ref_text=ref_text_val,
            x_vector_only=args.x_vector_only,
            tts_model=args.tts_model,
            tts_language=args.tts_language,
            tts_device=args.tts_device,
            use_3d_vrm_hook=args.vrm_hook,
            concurrency=args.concurrency,
            gl_renderer=args.gl,
            plan_json_override=Path(args.plan_json) if args.plan_json else None,
            rebuild_bundle=args.rebuild_bundle,
        )
        return

    spec_p = Path(args.spec) if args.spec else None
    if not spec_p and not args.topic:
        parser.error("Provide --topic or --spec <VideoSpecV2.json>.")

    run_pipeline(
        args.topic or "",
        out_path,
        brief=brief_text,
        duration=args.duration,
        model=args.model,
        backend=args.backend,
        voice=args.voice,
        tts_engine=args.tts_engine,
        ref_audio=args.ref_audio,
        ref_text=ref_text_val,
        tts_language=args.tts_language,
        tts_device=args.tts_device,
        profile_id=args.profile,
        theme_id=args.theme,
        persona_id=args.persona,
        bgm_track_id=args.bgm,
        spec_path=spec_p,
        preview_only=args.preview_only,
        dual_audio=args.dual_audio,
        concurrency=args.concurrency,
        gl_renderer=args.gl,
        rebuild_bundle=args.rebuild_bundle,
    )


if __name__ == "__main__":
    main()
