"""Procedural foley & Freesound CC0 SFX catalog manager with measured peak_lag_frames."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent.parent
SFX_DIR = ROOT / "assets" / "sfx"
MANIFEST_PATH = SFX_DIR / "sfx_manifest.json"
SHOTCRAFT_SFX_SCRIPT = ROOT / ".claude" / "skills" / "video-shotcraft" / "assets" / "scripts" / "sfx-source.py"

from engine.audio import sfx
from engine.audio.sfx import SR, norm


def _build_procedural_library() -> dict[str, tuple[Callable[[], np.ndarray], str]]:
    """24 distinct crisp foley & motion cues (0 game-bleep bloat, realistic/cinematic)."""
    return {
        "pop_soft": (lambda: sfx.pop(0.9, 360.0, 1080.0), "Soft bubble UI pop"),
        "pop_high": (lambda: sfx.pop(0.85, 580.0, 1680.0), "Bright accent pop"),
        "whoosh_air": (lambda: sfx.whoosh(0.32, 0.9), "Smooth air camera whoosh"),
        "whoosh_fast": (lambda: sfx.whoosh(0.18, 0.95), "Fast whip transition whoosh"),
        "chime_idea": (lambda: sfx.ding(0.9, 1318.5), "Clear lightbulb/idea bell chime"),
        "sparkle_up": (lambda: sfx.sparkle_chime(0.9), "Uplifting arpeggiated takeaway chime"),
        "impact_soft": (lambda: sfx.thump(0.95, 72.0), "Subtle cinematic landing thump"),
        "impact_bass": (lambda: sfx.thump(1.0, 52.0), "Deep impact sub drop"),
        "paper_slide": (lambda: sfx.paper_slide(0.95), "Crisp paper card slide"),
        "paper_flip": (lambda: sfx.paper_slide(0.85), "Single page flip"),
        "alarm_tick": (lambda: sfx.alarm_tick(0.9), "Alarm clock chime & mechanical tick"),
        "pour_cup": (lambda: sfx.liquid_pour(0.95), "Liquid pour into ceramic mug"),
        "heartbeat_pulse": (lambda: sfx.heartbeat(0.95), "Double lub-dub heartbeat"),
        "switch_click": (lambda: sfx.click(1.0, 0.95), "Mechanical switch click"),
        "wood_tap": (lambda: sfx.clack(0.9, 0.9), "Wooden tabletop tap"),
        "riser": (lambda: sfx.riser_swell(1.1, 0.9), "Cinematic tension riser"),
        "shatter": (lambda: sfx.crash(0.9), "Ceramic/glass scatter"),
        "whip": (lambda: sfx.whoosh(0.20, 0.95), "Whip pan whoosh"),
        "slash": (lambda: norm(sfx.whoosh(0.22, 0.9) + sfx.hp(sfx.noise(0.22), 3200) * sfx.env_exp(0.22, 0.06) * 0.5), "Blade/slash air sweep"),
        "ui_pop": (lambda: sfx.pop(0.9, 440.0, 1320.0), "Card pop-in"),
        "clock_chime": (lambda: sfx.ding(0.85, 880.0), "Warm timer chime"),
        "alert_ding": (lambda: sfx.ding(0.9, 1568.0), "Warning callout chime"),
        "card_deal": (lambda: sfx.paper_slide(0.85), "Card deal snap"),
        "step_beat": (lambda: sfx.clack(1.2, 0.8), "Crisp cadence tap"),
    }


def measure_peak_lag_frames(wav_path: Path, fps: int = 24) -> float:
    """Measures onset-to-peak lag in frames so FFmpeg places attack peaks accurately on beat frames."""
    data, sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
    arr = np.mean(data, axis=1) if data.ndim == 2 else data
    if len(arr) == 0:
        return 0.0
    win = max(1, int(0.01 * sr))
    rms = np.sqrt(np.convolve(arr**2, np.ones(win) / win, mode="valid") + 1e-12)
    peak_idx = int(np.argmax(rms))
    peak_sec = peak_idx / float(sr)
    return round(peak_sec * fps, 3)


def _encode_sfx_mp3(tmp_wav: Path, out_mp3: Path) -> None:
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    res = subprocess.run(
        [ffmpeg_bin, "-y", "-i", str(tmp_wav), "-ar", "48000", "-ac", "1", "-b:a", "160k", str(out_mp3)],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg SFX encode failed for {out_mp3}:\n{res.stderr}")


def ensure_sfx_library(*, overwrite_procedural: bool = False) -> dict:
    """Ensures all 24+ SFX files exist locally and builds sfx_manifest.json with peak_lag_frames."""
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    lib = _build_procedural_library()
    existing_manifest: dict = {}
    if MANIFEST_PATH.exists():
        try:
            existing_manifest = {e["id"]: e for e in json.loads(MANIFEST_PATH.read_text(encoding="utf-8")).get("cues", [])}
        except Exception:
            existing_manifest = {}

    cues_out: list[dict] = []
    for idx, (cue_id, (gen_fn, desc)) in enumerate(lib.items()):
        mp3_path = SFX_DIR / f"{cue_id}.mp3"
        prev = existing_manifest.get(cue_id, {})
        source = prev.get("source", "procedural_foley")
        lic = prev.get("license", "MIT / Original Procedural")

        if overwrite_procedural or not mp3_path.exists() or mp3_path.stat().st_size < 500:
            sfx.seed_rng(100 + idx)
            wav_arr = gen_fn()
            tmp_wav = SFX_DIR / f"_tmp_{cue_id}.wav"
            sf.write(str(tmp_wav), wav_arr, SR, subtype="PCM_16")
            _encode_sfx_mp3(tmp_wav, mp3_path)
            peak_lag = measure_peak_lag_frames(tmp_wav)
            tmp_wav.unlink(missing_ok=True)
            source = "procedural_foley"
            lic = "MIT / Original Procedural"
        else:
            # Measure directly from existing mp3 decoded via temp wav or ffmpeg/soundfile
            tmp_wav = SFX_DIR / f"_probe_{cue_id}.wav"
            ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
            subprocess.run([ffmpeg_bin, "-y", "-i", str(mp3_path), "-ar", "48000", str(tmp_wav)], capture_output=True, check=False)
            peak_lag = measure_peak_lag_frames(tmp_wav) if tmp_wav.exists() else float(prev.get("peak_lag_frames", 0.0))
            tmp_wav.unlink(missing_ok=True)

        cues_out.append(
            {
                "id": cue_id,
                "path": f"assets/sfx/{cue_id}.mp3",
                "description": desc,
                "peak_lag_frames": peak_lag,
                "source": source,
                "license": lic,
            }
        )

    manifest = {"version": "2.0", "cues": cues_out}
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def source_cc0_sfx(query: str, cue_id: str, max_dur_sec: float = 2.0) -> dict:
    """Optionally fetches a verified CC0 Freesound SFX via video-shotcraft's sfx-source.py, or falls back to procedural."""
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    target = SFX_DIR / f"{cue_id}.mp3"
    if SHOTCRAFT_SFX_SCRIPT.exists():
        tmp_search = SFX_DIR / f"_search_{cue_id}.json"
        tmp_dir = SFX_DIR / f"_dl_{cue_id}"
        try:
            subprocess.run(
                [sys.executable, str(SHOTCRAFT_SFX_SCRIPT), "search", query, "--license", "cc0", "--max-duration", str(max_dur_sec), "--limit", "3", "--output", str(tmp_search)],
                check=True, capture_output=True, text=True, timeout=25,
            )
            data = json.loads(tmp_search.read_text(encoding="utf-8"))
            cands = data if isinstance(data, list) else data.get("results", [])
            if cands:
                fid = str(cands[0].get("id", "")).lstrip("fs:")
                if fid:
                    tmp_dir.mkdir(parents=True, exist_ok=True)
                    subprocess.run(
                        [sys.executable, str(SHOTCRAFT_SFX_SCRIPT), "get", f"fs:{fid}", "--license", "cc0", "--out-dir", str(tmp_dir)],
                        check=True, capture_output=True, text=True, timeout=35,
                    )
                    mp3s = list(tmp_dir.glob("*.mp3"))
                    if mp3s:
                        shutil.copy2(mp3s[0], target)
                        peak_lag = measure_peak_lag_frames(mp3s[0])
                        return {
                            "ok": True,
                            "cue_id": cue_id,
                            "path": f"assets/sfx/{cue_id}.mp3",
                            "source": f"freesound:{fid}",
                            "license": "CC0 1.0",
                            "peak_lag_frames": peak_lag,
                        }
        except Exception:
            pass
        finally:
            tmp_search.unlink(missing_ok=True)
            shutil.rmtree(tmp_dir, ignore_errors=True)

    # Local procedural fallback guarantees zero failure even offline
    man = ensure_sfx_library()
    by_id = {c["id"]: c for c in man["cues"]}
    if cue_id in by_id:
        return {"ok": True, **by_id[cue_id]}
    # Fallback to pop_soft
    fallback = by_id.get("pop_soft", {"id": cue_id, "path": "assets/sfx/pop_soft.mp3", "peak_lag_frames": 1.0, "source": "procedural_foley", "license": "MIT"})
    return {"ok": True, **fallback}
