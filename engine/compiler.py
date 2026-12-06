"""Universal Engine Adapter & Compiler (VideoSpecV2 -> locked assets, TTS timing, Remotion render, FFmpeg mux, QC)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from PIL import Image, ImageDraw
from capture.audio_mux import mux_final_audio
from engine.audio.bgm_selector import load_bgm_manifest, select_bgm_program
from engine.audio.foley_and_sfx import ensure_sfx_library
from engine.characters.persona_factory import (
    cast_persona_for_video,
    ensure_persona_background_contrast,
    get_persona,
)
from engine.qa.qc_gate import run_qc_audit
from engine.qa.uniqueness_ledger import get_recent_exclusions, record_video_history
from engine.schema_v2 import VideoSpecV2
from engine.script.conversational_writer import (
    DEFAULT_FAST_MODEL,
    clean_title,
    draft_conversational_script,
    stage_scenes_from_script,
)
from engine.themes import get_theme, pick_theme_for_topic
from planner.asset_matcher import AssetMatcher
from planner.audio_lock import synthesize_locked_narration

ROOT = Path(__file__).resolve().parent.parent
STUDIO_DIR = ROOT / "studio"
STUDIO_BUNDLE_DIR = STUDIO_DIR / "build"
BUNDLE_HASH_FILE = STUDIO_BUNDLE_DIR / ".source_hash"
PROFILES_DIR = ROOT / "profiles"


def load_channel_profile(profile_id_or_path: str | Path | None) -> dict:
    if not profile_id_or_path:
        p = PROFILES_DIR / "general_open.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    cand = Path(profile_id_or_path)
    if not cand.exists():
        cand = PROFILES_DIR / f"{str(profile_id_or_path).removesuffix('.json')}.json"
    if not cand.exists():
        raise FileNotFoundError(f"Channel profile not found: {profile_id_or_path}")
    return json.loads(cand.read_text(encoding="utf-8"))


def compute_studio_source_hash() -> str:
    """Computes SHA-256 over studio/src/ and studio/public/ (excluding _runtime/) to auto-invalidate stale bundles."""
    h = hashlib.sha256()
    for base in (STUDIO_DIR / "src", STUDIO_DIR / "public"):
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(STUDIO_DIR).as_posix()
            if rel.startswith("public/_runtime/"):
                continue
            h.update(rel.encode("utf-8"))
            st = p.stat()
            h.update(f":{st.st_size}:{int(st.st_mtime)}".encode("utf-8"))
    return h.hexdigest()


def ensure_remotion_bundle_v2(force: bool = False) -> Path:
    cur_hash = compute_studio_source_hash()
    cached_hash = BUNDLE_HASH_FILE.read_text(encoding="utf-8").strip() if BUNDLE_HASH_FILE.exists() else ""
    if STUDIO_BUNDLE_DIR.exists() and not force and cached_hash == cur_hash:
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
    BUNDLE_HASH_FILE.write_text(cur_hash, encoding="utf-8")
    return STUDIO_BUNDLE_DIR


def _stage_runtime_assets(spec: VideoSpecV2) -> tuple[VideoSpecV2, Path | None]:
    """Copies any job-local plate/depth/diorama files into studio/public/_runtime/<job_id>/ for staticFile()."""
    job_id = spec.job_id or uuid.uuid4().hex[:10]
    runtime_dir = STUDIO_DIR / "public" / "_runtime" / job_id
    staged_any = False
    updated_beats = []

    for b in spec.beats:
        bg = b.background
        updates = {}
        for field in ("plate_image_path", "depth_map_path"):
            val = getattr(bg, field, "")
            if val and not val.startswith("_runtime/"):
                src = Path(val)
                if not src.is_absolute():
                    src = ROOT / src
                if src.exists():
                    runtime_dir.mkdir(parents=True, exist_ok=True)
                    dst = runtime_dir / src.name
                    shutil.copy2(src, dst)
                    updates[field] = f"_runtime/{job_id}/{src.name}"
                    staged_any = True
        if updates:
            bg = bg.model_copy(update=updates)
            updated_beats.append(b.model_copy(update={"background": bg}))
        else:
            updated_beats.append(b)

    if staged_any:
        return spec.model_copy(update={"job_id": job_id, "beats": updated_beats}), runtime_dir
    return spec.model_copy(update={"job_id": job_id}), None


def plan_spec_v2_from_topic(
    topic: str,
    *,
    brief: str = "",
    duration_sec: int = 45,
    model: str = DEFAULT_FAST_MODEL,
    backend: str = "ollama",
    profile_id: str | None = None,
    theme_id: str | None = None,
    persona_id: str | None = None,
    bgm_track_id: str | None = None,
    voice_override: str | None = None,
    tts_engine: str = "kokoro",
    ref_audio: str | Path | None = None,
    ref_text: str | None = None,
) -> tuple[VideoSpecV2, dict]:
    """Autonomously builds a full VideoSpecV2 from a topic + brief using fast local LLM + diversity rules."""
    profile = load_channel_profile(profile_id)
    exclusions = get_recent_exclusions()

    # 1. Theme selection
    allowed_themes = profile.get("allowed_themes") or []
    if theme_id:
        theme = get_theme(theme_id)
    else:
        pool_ex = exclusions["avoid_theme_ids"]
        chosen_theme = pick_theme_for_topic(topic, exclude_ids=pool_ex)
        if allowed_themes and chosen_theme.theme_id not in allowed_themes:
            avail = [t for t in allowed_themes if t not in pool_ex] or allowed_themes
            chosen_theme = get_theme(avail[0])
        theme = chosen_theme

    if profile.get("allow_manga_sfx_text") is not None:
        theme = theme.model_copy(update={"allow_manga_sfx_text": bool(profile["allow_manga_sfx_text"])})

    # 2. Persona + signature voice casting
    if persona_id:
        persona = get_persona(persona_id)
        if voice_override:
            persona = persona.model_copy(update={"voice": persona.voice.model_copy(update={"voice_spec": voice_override})})
        elif tts_engine == "qwen3" and ref_audio:
            persona = persona.model_copy(update={"voice": persona.voice.model_copy(update={"engine": "qwen3", "voice_spec": str(ref_audio), "ref_text": ref_text})})
    else:
        persona = cast_persona_for_video(
            topic,
            avoid_persona_ids=exclusions["avoid_persona_ids"],
            allowed_persona_ids=profile.get("allowed_personas") or None,
            voice_override=voice_override,
            tts_engine=tts_engine,
            ref_audio=ref_audio,
            ref_text=ref_text,
        )

    # 3. 2-Pass conversational scriptwriter + linter
    outline, lines, lint_report = draft_conversational_script(
        topic,
        brief=brief,
        duration_sec=duration_sec,
        persona_name=persona.display_name,
        model=model,
        backend=backend,
    )

    # 4. Scene staging (backgrounds, gestures, multi-props, motion graphics, camera moves)
    matcher = AssetMatcher()
    drawable = sorted({i["name"].replace("_", " ") for i in matcher.svg_items + matcher.glb_items})
    scene_beats = stage_scenes_from_script(
        topic,
        outline,
        lines,
        drawable,
        allow_manga_sfx=theme.allow_manga_sfx_text,
        model=model,
        backend=backend,
    )

    # 5. Topic-matched BGM program + section entry offset
    audio_prog = select_bgm_program(
        topic,
        preferred_track_id=bgm_track_id,
        avoid_track_ids=exclusions["avoid_bgm_ids"],
        avoid_pairs=exclusions["avoid_bgm_pairs"],
        preferred_ids_pool=profile.get("allowed_bgm_ids") or None,
    )

    aspect = profile.get("aspect", "9:16")
    width, height = (1920, 1080) if aspect == "16:9" else (1080, 1080) if aspect == "1:1" else (1080, 1920)

    spec = VideoSpecV2(
        version="2.0",
        job_id=uuid.uuid4().hex[:10],
        topic=topic,
        title=clean_title(outline.title).upper(),
        aspect=aspect,
        width=width,
        height=height,
        fps=24,
        channel_profile_id=profile.get("profile_id", "general_open"),
        theme=theme,
        character=persona,
        audio=audio_prog,
        beats=scene_beats,
    )
    return spec, lint_report


def compile_and_lock_spec(
    spec: VideoSpecV2,
    work_dir: Path,
    *,
    tts_language: str = "English",
    tts_device: str = "auto",
) -> VideoSpecV2:
    """Compiles any VideoSpecV2: resolves SFX/props, synthesizes TTS, locks 24fps frames/words/visemes, checks contrast."""
    work_dir.mkdir(parents=True, exist_ok=True)
    sfx_manifest = ensure_sfx_library()
    sfx_by_id = {c["id"]: c for c in sfx_manifest.get("cues", [])}
    bgm_by_id = {t["id"]: t for t in load_bgm_manifest()}
    matcher = AssetMatcher()

    # Check character color contrast against theme backgrounds
    clean_persona = ensure_persona_background_contrast(
        spec.character,
        [spec.theme.bg_primary, spec.theme.bg_secondary],
    )

    # Synthesize TTS with persona's signature voice + variable pace pauses + [[spoken|display]] spans
    narration_wav_path = work_dir / "narration.wav"
    beat_inputs = [
        {
            "beat_id": b.beat_id,
            "narration": b.narration,
            "impact_word": b.impact_word,
            "target_pace": b.target_pace,
        }
        for b in spec.beats
    ]
    _, dur_sec, total_frames, timed = synthesize_locked_narration(
        beat_inputs,
        narration_wav_path,
        tts_engine=clean_persona.voice.engine,
        voice=clean_persona.voice.voice_spec,
        speed=clean_persona.voice.speed,
        pause_scale=clean_persona.voice.pause_scale,
        fps=spec.fps,
        ref_audio=clean_persona.voice.voice_spec if clean_persona.voice.engine == "qwen3" else None,
        ref_text=clean_persona.voice.ref_text,
        tts_language=tts_language,
        tts_device=tts_device,
    )
    timed_map = {t["beat_id"]: t for t in timed}

    used_prop_paths: set[str] = set()
    locked_beats = []
    for b in spec.beats:
        tb = timed_map[b.beat_id]
        ev_text = f"{tb['narration']} {b.role} {' '.join(p.query for p in b.props)}"
        resolved_props = matcher.resolve_staged_props(
            b.props, evidence_text=ev_text, used_paths=used_prop_paths
        )

        resolved_sfx = []
        for sev in b.sfx_events:
            info = sfx_by_id.get(sev.cue_id)
            path = info["path"] if info else matcher.resolve_sfx(sev.cue_id)
            lag = float(info.get("peak_lag_frames", 0.0)) if info else sev.peak_lag_frames
            if path:
                resolved_sfx.append(sev.model_copy(update={"resolved_path": path, "peak_lag_frames": lag}))

        locked_beats.append(
            b.model_copy(
                update={
                    "props": resolved_props,
                    "sfx_events": resolved_sfx,
                    "jp_sfx": b.jp_sfx if spec.theme.allow_manga_sfx_text else "",
                    "start_sec": tb["start_sec"],
                    "end_sec": tb["end_sec"],
                    "start_frame": tb["start_frame"],
                    "end_frame": tb["end_frame"],
                    "impact_word_frame": tb["impact_word_frame"],
                    "words": tb["words"],
                    "visemes": tb["visemes"],
                }
            )
        )

    bgm_meta = bgm_by_id.get(spec.audio.bgm_track_id, {})
    credits = list(spec.credits)
    if bgm_meta.get("credits") and bgm_meta["credits"] not in credits:
        credits.append(bgm_meta["credits"])

    locked = spec.model_copy(
        update={
            "character": clean_persona,
            "narration_wav": str(narration_wav_path),
            "duration_sec": dur_sec,
            "total_frames": total_frames,
            "beats": locked_beats,
            "credits": credits,
        }
    )
    locked_path = work_dir / "locked_spec_v2.json"
    locked_path.write_text(locked.model_dump_json(indent=2), encoding="utf-8")
    return locked


def render_contact_sheet_v2(locked_spec: VideoSpecV2, out_png: Path, *, gl_renderer: str = "angle") -> Path:
    """Renders 1 representative mid-beat still per beat via `remotion still` and stitches a contact sheet."""
    remotion_cmd = str(STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion"))
    staged_spec, runtime_dir = _stage_runtime_assets(locked_spec)
    tmp_dir = out_png.parent / f"_stills_{staged_spec.job_id}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    spec_path = tmp_dir / "staged_spec.json"
    spec_path.write_text(staged_spec.model_dump_json(indent=2), encoding="utf-8")

    try:
        entry = str(ensure_remotion_bundle_v2())
        stills: list[tuple[str, Path]] = []
        for b in staged_spec.beats[:9]:
            mid_f = (b.start_frame + b.end_frame) // 2
            img_p = tmp_dir / f"beat_{b.beat_id:02d}.jpeg"
            cmd = [
                remotion_cmd,
                "still",
                entry,
                "KineticMangaShort",
                str(img_p),
                f"--frame={mid_f}",
                "--image-format=jpeg",
                f"--props={spec_path}",
                f"--gl={gl_renderer}",
            ]
            res = subprocess.run(cmd, cwd=str(STUDIO_DIR), capture_output=True, text=True, check=False)
            if res.returncode != 0:
                raise RuntimeError(f"Remotion still failed at frame {mid_f}:\n{res.stdout}\n{res.stderr}")
            stills.append((f"B{b.beat_id} [{b.background.preset_id}]", img_p))

        cols = 3
        rows = max(1, (len(stills) + cols - 1) // cols)
        tw, th = 360, 640
        sheet = Image.new("RGB", (cols * tw, rows * th + 64), (20, 22, 30))
        draw = ImageDraw.Draw(sheet)
        draw.text(
            (20, 20),
            f"{staged_spec.title} | Host: {staged_spec.character.display_name} | Theme: {staged_spec.theme.theme_id}",
            fill=(248, 250, 252),
        )
        for idx, (lbl, p) in enumerate(stills):
            r, c = divmod(idx, cols)
            x0, y0 = c * tw, r * th + 64
            if p.exists():
                im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                sheet.paste(im, (x0, y0))
            draw.rectangle([x0 + 8, y0 + th - 36, x0 + tw - 8, y0 + th - 8], fill=(15, 23, 42))
            draw.text((x0 + 14, y0 + th - 28), lbl[:44], fill=(255, 255, 255))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out_png)
        return out_png
    finally:
        if runtime_dir and runtime_dir.exists():
            shutil.rmtree(runtime_dir, ignore_errors=True)


def render_spec_v2(
    locked_spec: VideoSpecV2,
    output_mp4: Path,
    work_dir: Path,
    *,
    concurrency: int = 2,
    gl_renderer: str = "angle",
    dual_audio: bool = False,
    brief: str = "",
    rebuild_bundle: bool = False,
) -> dict:
    """Full deterministic render + two-pass 48kHz audio mux + QC gate + uniqueness history recording."""
    t0 = time.perf_counter()
    remotion_cmd = str(STUDIO_DIR / "node_modules" / ".bin" / ("remotion.cmd" if os.name == "nt" else "remotion"))
    staged_spec, runtime_dir = _stage_runtime_assets(locked_spec)
    staged_path = work_dir / "locked_spec_v2.json"
    staged_path.write_text(staged_spec.model_dump_json(indent=2), encoding="utf-8")

    seq_dir = work_dir / "frames"
    if seq_dir.exists():
        shutil.rmtree(seq_dir, ignore_errors=True)
    seq_dir.mkdir(parents=True, exist_ok=True)

    try:
        entry = str(ensure_remotion_bundle_v2(force=rebuild_bundle))
        cmd = [
            remotion_cmd,
            "render",
            entry,
            "KineticMangaShort",
            str(seq_dir),
            "--sequence",
            "--image-format=jpeg",
            "--jpeg-quality=92",
            f"--props={staged_path}",
            f"--gl={gl_renderer}",
            f"--concurrency={concurrency}",
        ]
        res = subprocess.run(cmd, cwd=str(STUDIO_DIR), capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Remotion v2 sequence render failed:\n{res.stdout}\n{res.stderr}")
    finally:
        if runtime_dir and runtime_dir.exists():
            shutil.rmtree(runtime_dir, ignore_errors=True)

    t_render = time.perf_counter()
    mux_final_audio(seq_dir, staged_spec, output_mp4, include_bgm=True, two_pass=True)
    nobgm_mp4 = None
    if dual_audio:
        nobgm_mp4 = output_mp4.with_name(f"{output_mp4.stem}_nobgm{output_mp4.suffix}")
        mux_final_audio(seq_dir, staged_spec, nobgm_mp4, include_bgm=False, two_pass=True)
    t_mux = time.perf_counter()

    qc_report = run_qc_audit(output_mp4, staged_spec, frames_dir=seq_dir, brief=brief)
    record_video_history(staged_spec, str(output_mp4))

    report = {
        "version": "2.0",
        "topic": staged_spec.topic,
        "title": staged_spec.title,
        "theme_id": staged_spec.theme.theme_id,
        "persona_id": staged_spec.character.persona_id,
        "voice_spec": staged_spec.character.voice.voice_spec,
        "bgm_track_id": staged_spec.audio.bgm_track_id,
        "bgm_section_id": staged_spec.audio.bgm_section_id,
        "duration_sec": staged_spec.duration_sec,
        "total_frames": staged_spec.total_frames,
        "beats_count": len(staged_spec.beats),
        "output_mp4": str(output_mp4),
        "nobgm_mp4": str(nobgm_mp4) if nobgm_mp4 else None,
        "locked_spec": str(staged_path),
        "qc_passed": qc_report["passed"],
        "timings_sec": {
            "remotion_render": round(t_render - t0, 2),
            "audio_mux_and_encode": round(t_mux - t_render, 2),
            "total": round(t_mux - t0, 2),
        },
    }
    output_mp4.with_suffix(".report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
