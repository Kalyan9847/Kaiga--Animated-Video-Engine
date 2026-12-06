"""Cross-video uniqueness ledger preventing YouTube 'Inauthentic / Repetitive Content' flags."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from engine.schema_v2 import VideoSpecV2

DEFAULT_HISTORY_PATH = Path(__file__).resolve().parent.parent.parent / "output" / ".channel_history.json"


def load_history(history_path: Path = DEFAULT_HISTORY_PATH) -> list[dict]:
    if not history_path.exists():
        return []
    try:
        data = json.loads(history_path.read_text(encoding="utf-8"))
        return list(data.get("videos", []))
    except Exception:
        return []


def get_recent_exclusions(history_path: Path = DEFAULT_HISTORY_PATH, window: int = 3) -> dict:
    """Returns recently used personas, themes, BGM track IDs, and (track, section) pairs to avoid."""
    items = load_history(history_path)
    recent = items[-window:] if window > 0 else items
    last_one = items[-1:] if items else []
    return {
        "avoid_persona_ids": [x["persona_id"] for x in recent if x.get("persona_id")],
        "avoid_theme_ids": [x["theme_id"] for x in last_one if x.get("theme_id")],
        "avoid_bgm_ids": [x["bgm_track_id"] for x in last_one if x.get("bgm_track_id")],
        "avoid_bgm_pairs": [
            (x["bgm_track_id"], x["bgm_section_id"])
            for x in recent
            if x.get("bgm_track_id") and x.get("bgm_section_id")
        ],
    }


def check_uniqueness(spec: VideoSpecV2, history_path: Path = DEFAULT_HISTORY_PATH) -> dict:
    """Evaluates uniqueness both inside the video (backgrounds, graphics) and across recent channel uploads."""
    items = load_history(history_path)
    warnings: list[str] = []
    errors: list[str] = []

    distinct_bgs = {b.background.preset_id for b in spec.beats}
    if len(spec.beats) >= 5 and len(distinct_bgs) < 3:
        errors.append(f"Only {len(distinct_bgs)} distinct background(s) used; require >= 3 script-relevant backgrounds.")

    if items:
        last = items[-1]
        if last.get("persona_id") == spec.character.persona_id and last.get("topic") != spec.topic:
            warnings.append(f"Consecutive upload reuses persona '{spec.character.persona_id}'.")
        if last.get("bgm_track_id") == spec.audio.bgm_track_id and last.get("bgm_section_id") == spec.audio.bgm_section_id:
            warnings.append(
                f"Consecutive upload reuses BGM '{spec.audio.bgm_track_id}' at exact section '{spec.audio.bgm_section_id}'."
            )

    return {
        "ok": len(errors) == 0,
        "distinct_backgrounds_count": len(distinct_bgs),
        "distinct_backgrounds": sorted(distinct_bgs),
        "errors": errors,
        "warnings": warnings,
    }


def record_video_history(spec: VideoSpecV2, output_mp4: str, history_path: Path = DEFAULT_HISTORY_PATH) -> Path:
    items = load_history(history_path)
    entry = {
        "job_id": spec.job_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "topic": spec.topic,
        "output_mp4": output_mp4,
        "theme_id": spec.theme.theme_id,
        "persona_id": spec.character.persona_id,
        "voice_spec": spec.character.voice.voice_spec,
        "bgm_track_id": spec.audio.bgm_track_id,
        "bgm_section_id": spec.audio.bgm_section_id,
        "distinct_backgrounds": sorted({b.background.preset_id for b in spec.beats}),
        "motion_graphics": sorted({b.motion_graphic.kind for b in spec.beats if b.motion_graphic.kind != "none"}),
    }
    items.append(entry)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(json.dumps({"version": "2.0", "videos": items[-50:]}, indent=2), encoding="utf-8")
    return history_path
