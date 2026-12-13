"""5x Consecutive Small-LLM Zero-Image Planner & Kokoro Stress Test."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from planner.guardrails import color_delta_e
from planner.llm_planner import plan_and_lock_video

TOPICS: list[tuple[str, str, int | None]] = [
    ("What if there is no gravity", "", None),
    (
        "How a vaccine trains the immune system",
        "Audience: teenagers. Explain in plain steps: a harmless piece of a germ is shown to the body, immune cells "
        "learn to recognise it, memory cells remain so a real infection is fought faster. No scary tone, no statistics.",
        40,
    ),
    ("Why do we get hiccups", "Short and light. Mention the diaphragm and that most hiccups stop on their own.", 30),
    ("Cats vs dogs: which is the better pet", "Compare on three points only: time needed, space needed, independence. Neutral conclusion.", 45),
    ("The legend of the samurai who sliced a falling apple", "Tell it as a short story with a twist ending.", None),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="nemotron-3-nano:4b")
    parser.add_argument("--backend", default="ollama")
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()

    out_root = ROOT / "output" / "stress_test"
    out_root.mkdir(parents=True, exist_ok=True)
    results = []

    for i in range(args.runs):
        topic, brief, duration = TOPICS[i % len(TOPICS)]
        run_dir = out_root / f"run_{i+1}"
        run_dir.mkdir(parents=True, exist_ok=True)
        t0 = time.perf_counter()
        plan = plan_and_lock_video(
            topic,
            brief=brief,
            duration_sec=duration,
            model=args.model,
            backend=args.backend,
            work_dir=run_dir,
        )
        elapsed = time.perf_counter() - t0

        # Assertions
        delta_e = color_delta_e(plan.character.skin_hex, plan.character.eye_hex)
        assert delta_e >= 28.0, f"Low eye/skin contrast {delta_e:.1f} on run {i+1}"
        assert Path(plan.narration_wav).exists(), "Missing narration.wav"
        assert plan.total_frames > 0 and len(plan.beats) >= 3

        seen_props: set[str] = set()
        for b_idx, b in enumerate(plan.beats):
            if b.prop_kind != "none" and b.prop_path:
                studio_asset = ROOT / "studio" / "public" / b.prop_path
                assert studio_asset.exists(), f"Missing studio asset: {studio_asset}"
                assert b.prop_path not in seen_props, f"Duplicate prop {b.prop_path} at beat {b.beat_id}"
                seen_props.add(b.prop_path)
            if b_idx > 0:
                prev = plan.beats[b_idx - 1]
                assert b.shot_card != prev.shot_card, f"Repeated shot_card at beat {b.beat_id}"
                assert b.camera_move != prev.camera_move, f"Repeated camera_move at beat {b.beat_id}"

        results.append({
            "run": i + 1,
            "topic": topic,
            "format_chosen_by_planner": plan.video_format,
            "structure_note": plan.structure_note,
            "title": plan.title,
            "beats": len(plan.beats),
            "requested_duration": duration,
            "duration_sec": plan.duration_sec,
            "eye_skin_delta_e": round(delta_e, 1),
            "elapsed_sec": round(elapsed, 2),
        })
        print(f"[PASS {i+1}/{args.runs}] '{plan.title}' format='{plan.video_format}' ({len(plan.beats)} beats, {plan.duration_sec:.1f}s) in {elapsed:.2f}s")

    summary_path = out_root / "stress_report.json"
    summary_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"All {args.runs}/{args.runs} stress test runs PASSED -> {summary_path}")


if __name__ == "__main__":
    main()
