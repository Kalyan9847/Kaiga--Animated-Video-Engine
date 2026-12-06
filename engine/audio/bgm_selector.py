"""Topic-aware BGM track & section offset selector over the curated 10-track library."""

from __future__ import annotations

import json
from pathlib import Path
from engine.schema_v2 import AudioProgramV2

ROOT = Path(__file__).resolve().parent.parent.parent
BGM_MANIFEST_PATH = ROOT / "assets" / "bgm" / "bgm_manifest.json"
CALIBRATION_PATH = ROOT / "assets" / "audio_calibration.json"


def load_bgm_manifest() -> list[dict]:
    if not BGM_MANIFEST_PATH.exists():
        return []
    data = json.loads(BGM_MANIFEST_PATH.read_text(encoding="utf-8"))
    return list(data.get("tracks", []))


def load_calibrated_aac_offset(default: float = 1.28) -> float:
    if CALIBRATION_PATH.exists():
        try:
            d = json.loads(CALIBRATION_PATH.read_text(encoding="utf-8"))
            return float(d.get("output_aac_offset_frames", default))
        except Exception:
            pass
    return default


def select_bgm_program(
    topic: str,
    *,
    preferred_track_id: str | None = None,
    avoid_track_ids: list[str] | None = None,
    avoid_pairs: list[tuple[str, str]] | None = None,
    preferred_ids_pool: list[str] | None = None,
) -> AudioProgramV2:
    """Selects a topic-matched BGM track and an unused bar-aligned section entry offset."""
    tracks = load_bgm_manifest()
    if not tracks:
        return AudioProgramV2(
            bgm_track_id="explainer",
            bgm_path="assets/bgm/explainer.mp3",
            bgm_bpm=103.0,
            bgm_section_id="intro",
            bgm_start_offset_sec=0.0,
            output_aac_offset_frames=load_calibrated_aac_offset(),
        )

    by_id = {t["id"]: t for t in tracks}
    chosen: dict | None = None
    if preferred_track_id and preferred_track_id in by_id:
        chosen = by_id[preferred_track_id]
    else:
        avoid = set(avoid_track_ids or [])
        pool = [t for t in tracks if not preferred_ids_pool or t["id"] in preferred_ids_pool]
        if not pool:
            pool = tracks

        low = topic.lower()
        scored: list[tuple[float, dict]] = []
        for t in pool:
            sc = 0.0
            for tag in t.get("mood_tags", []):
                if tag in low:
                    sc += 3.0
            # Topic-family heuristics
            if any(k in low for k in ("coffee", "morning", "sleep", "dream", "alarm", "habit", "tired")):
                if t["id"] in ("morning_lofi", "curious_pluck", "calm_cosmos"):
                    sc += 4.0
            elif any(k in low for k in ("brain", "neuron", "science", "biology", "physics", "gravity", "bridge")):
                if t["id"] in ("science_pulse", "curious_pluck", "documentary_rise"):
                    sc += 4.0
            elif any(k in low for k in ("history", "marathon", "mystery", "paradox", "secret", "story")):
                if t["id"] in ("story_mystery", "documentary_rise", "witty_jazz_hop"):
                    sc += 4.0
            elif any(k in low for k in ("game", "puzzle", "quiz", "trick")):
                if t["id"] in ("retro_arcade", "bright_editorial"):
                    sc += 4.0
            if t["id"] in avoid:
                sc -= 10.0
            scored.append((sc, t))
        scored.sort(key=lambda kv: (-kv[0], kv[1]["id"]))
        chosen = scored[0][1]

    # Pick a bar-aligned section offset that wasn't paired with this track recently
    used_pairs = set(avoid_pairs or [])
    sections = chosen.get("sections") or [{"id": "intro", "offset_sec": 0.0}]
    picked_sec = sections[0]
    for sec in sections:
        if (chosen["id"], sec["id"]) not in used_pairs:
            picked_sec = sec
            break

    return AudioProgramV2(
        bgm_track_id=chosen["id"],
        bgm_path=chosen["path"],
        bgm_bpm=float(chosen.get("bpm", 104.0)),
        bgm_section_id=str(picked_sec["id"]),
        bgm_start_offset_sec=float(picked_sec.get("offset_sec", 0.0)),
        bgm_volume_db=-16.0,
        duck_ratio=7.0,
        fade_in_sec=0.6,
        fade_out_sec=1.4,
        output_aac_offset_frames=load_calibrated_aac_offset(),
    )
