"""Kaiga v3 Compiler & Multi-Asset Business Bundle Orchestrator."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from PIL import Image, ImageDraw
from capture.audio_mux import mux_final_audio
from engine.compiler import ensure_remotion_bundle_v2
from engine.data.data_connectors import load_natural_earth_countries
from engine.packaging.thumbnail_factory import generate_ab_thumbnails
from engine.qa.provenance_auditor import run_v3_provenance_qc
from engine.repurpose.carousel_exporter import export_linkedin_carousel_pdf
from engine.repurpose.shorts_extractor import extract_vertical_funnel_shorts
from engine.sandbox.html_bundler import build_playable_sandbox_html
from engine.schema_v3 import VideoSpecV3
from engine.voice.align_and_prosody import resolve_voice_track_v3

ROOT = Path(__file__).resolve().parent.parent
STUDIO_DIR = ROOT / "studio"


def compile_and_lock_spec_v3(
    spec: VideoSpecV3,
    work_dir: Path,
) -> tuple[VideoSpecV3, dict]:
    """Resolves voice (Kokoro Mode B or Real Voice Mode A), locks 30fps timings & prosody curve."""
    work_dir.mkdir(parents=True, exist_ok=True)
    job_id = spec.job_id or uuid.uuid4().hex[:10]
    spec_in = spec.model_copy(update={"job_id": job_id})

    # If any beat renders an OrigamiGeoMapScene, ensure Natural Earth provenance is recorded
    has_map = any(b.scene_kind == "origami_geo_map" for b in spec_in.beats)
    if has_map and not any(p.source_type == "natural_earth" for p in spec_in.provenance_ledger):
        _, geo_prov = load_natural_earth_countries()
        spec_in = spec_in.model_copy(update={"provenance_ledger": [*spec_in.provenance_ledger, geo_prov]})

    locked, voice_rep = resolve_voice_track_v3(spec_in, work_dir)
    locked_path = work_dir / "locked_spec_v3.json"
    locked_path.write_text(locked.model_dump_json(indent=2), encoding="utf-8")
    return locked, voice_rep


def _composition_id_for_spec(spec: VideoSpecV3) -> str:
    return "KaigaV3VerticalShort" if spec.aspect == "9:16" else "KaigaV3Landscape"


def _assemble_storyboard_png(
    locked_spec: VideoSpecV3,
    stills: list[tuple[str, Path]],
    out_png: Path,
) -> Path:
    """Tiles labeled beat stills into a neo-kamishibai kozo-paper summary poster PNG."""
    is_vert = locked_spec.aspect == "9:16"
    tw, th = (360, 640) if is_vert else (640, 360)
    cols = 3
    rows = max(1, (len(stills) + cols - 1) // cols)
    sheet = Image.new("RGB", (cols * tw, rows * th + 64), (246, 243, 235))
    draw = ImageDraw.Draw(sheet)
    draw.text(
        (20, 20),
        f"KAIGA v3 | {locked_spec.title} | {locked_spec.aspect} | Voice: {locked_spec.voice.mode}",
        fill=(27, 22, 32),
    )
    for idx, (lbl, p) in enumerate(stills):
        r, c = divmod(idx, cols)
        x0, y0 = c * tw, r * th + 64
        with Image.open(p) as raw_im:
            im = raw_im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im, (x0, y0))
        draw.rectangle([x0 + 8, y0 + th - 36, x0 + tw - 8, y0 + th - 8], fill=(27, 22, 32))
        draw.text((x0 + 14, y0 + th - 28), lbl[:44], fill=(252, 251, 247))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    return out_png


def _build_summary_poster_from_frames(
    locked_spec: VideoSpecV3,
    frames_dir: Path,
    out_png: Path,
) -> Path | None:
    """Creates a shareable Episode Summary Poster PNG from already-rendered frames without launching Chromium."""
    all_frames = sorted(frames_dir.glob("element-*.jpeg")) or sorted(frames_dir.glob("element-*.png"))
    if not all_frames:
        return None
    stills: list[tuple[str, Path]] = []
    for b in locked_spec.beats[:9]:
        mid_f = max(0, min(len(all_frames) - 1, (b.start_frame + b.end_frame) // 2))
        stills.append((f"B{b.beat_id} [{b.scene_kind}]", all_frames[mid_f]))
    return _assemble_storyboard_png(locked_spec, stills, out_png) if stills else None


def render_contact_sheet_v3(
    locked_spec: VideoSpecV3,
    out_png: Path,
    *,
    gl_renderer: str = "angle",
    force_bundle: bool = False,
) -> Path:
    """Renders 1 representative mid-beat still per beat and builds a labeled Kaiga contact sheet."""
    remotion_cmd = str(STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion"))
    bundle_dir = ensure_remotion_bundle_v2(force=force_bundle)
    tmp_dir = out_png.parent / f"_stills_v3_{locked_spec.job_id or 'tmp'}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    props_path = tmp_dir / "props_v3.json"
    props_path.write_text(locked_spec.model_dump_json(indent=2), encoding="utf-8")

    comp_id = _composition_id_for_spec(locked_spec)
    stills: list[tuple[str, Path]] = []
    for b in locked_spec.beats[:9]:
        mid_f = (b.start_frame + b.end_frame) // 2
        img_p = tmp_dir / f"beat_{b.beat_id:02d}.jpeg"
        cmd = [
            remotion_cmd,
            "still",
            str(bundle_dir),
            comp_id,
            str(img_p),
            f"--frame={mid_f}",
            "--image-format=jpeg",
            f"--props={props_path}",
            f"--gl={gl_renderer}",
        ]
        res = subprocess.run(cmd, cwd=str(STUDIO_DIR), capture_output=True, text=True, check=False)
        if res.returncode != 0 or not img_p.exists():
            raise RuntimeError(f"Remotion v3 still failed at frame {mid_f}:\n{res.stdout}\n{res.stderr}")
        stills.append((f"B{b.beat_id} [{b.scene_kind}]", img_p))

    return _assemble_storyboard_png(locked_spec, stills, out_png)


def render_video_v3(
    locked_spec: VideoSpecV3,
    output_mp4: Path,
    work_dir: Path,
    *,
    concurrency: int = 4,
    gl_renderer: str = "angle",
    dual_audio: bool = False,
    use_nvenc: bool = True,
    force_bundle: bool = False,
) -> dict:
    """Renders full 30fps Remotion frame sequence + NVENC/x264 48kHz mux + Provenance QC."""
    t0 = time.perf_counter()
    work_dir.mkdir(parents=True, exist_ok=True)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    remotion_cmd = str(STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion"))
    bundle_dir = ensure_remotion_bundle_v2(force=force_bundle)

    props_path = work_dir / "locked_spec_v3.json"
    props_path.write_text(locked_spec.model_dump_json(indent=2), encoding="utf-8")

    seq_dir = work_dir / "frames_v3"
    if seq_dir.exists():
        shutil.rmtree(seq_dir, ignore_errors=True)
    seq_dir.mkdir(parents=True, exist_ok=True)

    comp_id = _composition_id_for_spec(locked_spec)
    cmd = [
        remotion_cmd,
        "render",
        str(bundle_dir),
        comp_id,
        str(seq_dir),
        "--sequence",
        "--image-format=jpeg",
        "--jpeg-quality=92",
        f"--props={props_path}",
        f"--gl={gl_renderer}",
        f"--concurrency={concurrency}",
    ]
    res = subprocess.run(cmd, cwd=str(STUDIO_DIR), capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Remotion v3 render failed ({comp_id}):\n{res.stdout}\n{res.stderr}")

    t_render = time.perf_counter()
    mux_final_audio(seq_dir, locked_spec, output_mp4, include_bgm=True, two_pass=True, use_nvenc=use_nvenc)
    nobgm_mp4 = None
    if dual_audio:
        nobgm_mp4 = output_mp4.with_name(f"{output_mp4.stem}_nobgm{output_mp4.suffix}")
        mux_final_audio(seq_dir, locked_spec, nobgm_mp4, include_bgm=False, two_pass=True, use_nvenc=use_nvenc)
    t_mux = time.perf_counter()

    qc_rep = run_v3_provenance_qc(output_mp4, locked_spec, frames_dir=seq_dir)
    return {
        "version": "3.0",
        "composition": comp_id,
        "output_mp4": str(output_mp4),
        "nobgm_mp4": str(nobgm_mp4) if nobgm_mp4 else None,
        "duration_sec": locked_spec.duration_sec,
        "total_frames": locked_spec.total_frames,
        "qc_passed": qc_rep["passed"],
        "copyright_safe": qc_rep["copyright_safe"],
        "qc_report": qc_rep,
        "timings_sec": {
            "render": round(t_render - t0, 2),
            "mux_and_encode": round(t_mux - t_render, 2),
            "total": round(t_mux - t0, 2),
        },
    }


def compile_v3_full_bundle(
    spec: VideoSpecV3,
    out_dir: Path,
    *,
    bundle_all: bool = True,
    preview_only: bool = False,
    include_sandbox: bool | None = None,
    concurrency: int = 4,
    gl_renderer: str = "angle",
    dual_audio: bool = True,
    use_nvenc: bool = True,
    force_bundle: bool = False,
) -> dict:
    """Compiles a complete Kaiga v3 Episode Business Bundle:
    1) Main Video (16:9 Long-Form or 9:16 Short) + Responsive 9:16 Funnel Shorts
    2) Business-Manga LinkedIn PDF Carousel
    3) Shareable Images (3 High-CTR Thumbnail PNGs, Carousel Slide PNGs, Summary Poster PNG)
    4) Optional Playable Interactive HTML Sandbox (disabled by default unless explicitly requested)
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir = out_dir / "_work"
    locked, voice_rep = compile_and_lock_spec_v3(spec, work_dir)

    bundle_dir = ensure_remotion_bundle_v2(force=force_bundle)
    props_path = work_dir / "locked_spec_v3.json"

    slug = "".join(c if c.isalnum() else "_" for c in locked.title.lower()).strip("_")[:32] or "kaiga_episode"
    result: dict = {
        "version": "3.0",
        "job_id": locked.job_id,
        "title": locked.title,
        "voice_report": voice_rep,
        "locked_spec_path": str(props_path),
    }

    emit_html = bool(locked.companion_sandbox_enabled) if include_sandbox is None else bool(include_sandbox)

    if preview_only:
        sheet = out_dir / f"{slug}.preview.png"
        render_contact_sheet_v3(locked, sheet, gl_renderer=gl_renderer)
        result["preview_only"] = True
        result["contact_sheet"] = str(sheet)
        if emit_html:
            sb = build_playable_sandbox_html(locked, out_dir / f"{slug}_sandbox.html")
            result["playable_sandbox_html"] = str(sb)
        return result

    main_mp4 = out_dir / f"{slug}_{locked.aspect.replace(':', 'x')}.mp4"
    result["main_video"] = render_video_v3(
        locked,
        main_mp4,
        work_dir,
        concurrency=concurrency,
        gl_renderer=gl_renderer,
        dual_audio=dual_audio,
        use_nvenc=use_nvenc,
    )

    if bundle_all:
        poster = _build_summary_poster_from_frames(locked, work_dir / "frames_v3", out_dir / f"{slug}_summary_poster.png")
        if poster:
            result["summary_poster_png"] = str(poster)
        if emit_html:
            sb = build_playable_sandbox_html(locked, out_dir / f"{slug}_sandbox.html")
            result["playable_sandbox_html"] = str(sb)

        result["thumbnails"] = generate_ab_thumbnails(
            locked, out_dir / "thumbnails", bundle_dir=bundle_dir, props_json_path=props_path, gl_renderer=gl_renderer
        )
        result["linkedin_carousel"] = export_linkedin_carousel_pdf(
            locked, out_dir / "carousel", bundle_dir=bundle_dir, props_json_path=props_path, gl_renderer=gl_renderer
        )

        if locked.aspect == "16:9":
            shorts_specs = extract_vertical_funnel_shorts(locked, work_dir / "shorts_audio", max_shorts=2)
            rendered_shorts = []
            (out_dir / "shorts").mkdir(parents=True, exist_ok=True)
            for idx, s_spec in enumerate(shorts_specs, start=1):
                s_mp4 = out_dir / "shorts" / f"{slug}_short_{idx:02d}.mp4"
                s_rep = render_video_v3(
                    s_spec,
                    s_mp4,
                    work_dir / f"short_{idx:02d}",
                    concurrency=concurrency,
                    gl_renderer=gl_renderer,
                    dual_audio=False,
                    use_nvenc=use_nvenc,
                )
                rendered_shorts.append(s_rep)
            result["funnel_shorts"] = rendered_shorts

    summary_path = out_dir / f"{slug}_bundle_report.json"
    summary_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
