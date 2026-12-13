"""Prints plan_report.json files in a readable form. Usage: python scripts/show_plan_reports.py <dir> [<dir> ...]"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def show(report_path: Path) -> None:
    r = json.loads(report_path.read_text(encoding="utf-8"))
    print("=" * 100)
    print(f"{r['topic']} | format={r['video_format']} | target={r['target_duration_sec']}s actual={r['actual_duration_sec']}s | brief={r['brief_given']}")
    print("structure_note:", r["structure_note"])
    print("warnings:", r["warnings"])
    for b in r["beats"]:
        print(f"  {b['beat_id']} [{b['shot_card']}] purpose={b['purpose']!r} words={b['actual_words']}/{b['target_words']}")
        print("     key  :", b["key_point"])
        print("     say  :", b["narration"])
        print("     prop :", b["prop"], "| asked:", b["requested_objects"], "| no asset:", b["objects_without_asset"])


if __name__ == "__main__":
    for d in sys.argv[1:]:
        show(Path(d) / "plan_report.json")
