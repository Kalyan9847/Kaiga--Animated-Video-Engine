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

TOPICS = [
    "What if gravity doubled for 10 seconds?",
    "Why an exhausted office worker suddenly quit at 3 AM",
    "What happens inside a black hole in 60 seconds?",
    "The samurai who sliced a falling apple in mid-air",
    "How one dollar turns into a skyscraper empire",
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="nemotron-3-nano:4b")
    parser.add_argument("--backend", default="ollama")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--duration", type=int, default=30)
    args = parser.parse_args()

    out_root = ROOT / "output" / "stress_test"
    out_root.mkdir(parents=True, exist_ok=True)
    results = []

    for i in range(args.runs):
        topic = TOPICS[i % len(TOPICS)]
        run_dir = out_root / f"run_{i+1}"
        run_dir.mkdir(parents=True, exist_ok=True)
        t0 = time.perf_counter()
        plan = plan_and_lock_video(
            topic,
            duration_sec=args.duration,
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
        emotions_used: set[str] = set()
        for b_idx, b in enumerate(plan.beats):
            emotions_used.add(b.emotion)
            if b.prop_kind != "none" and b.prop_path:
                studio_asset = ROOT / "studio" / "public" / b.prop_path
                assert studio_asset.exists(), f"Missing studio asset: {studio_asset}"
                assert b.prop_path not in seen_props, f"Duplicate prop {b.prop_path} at beat {b.beat_id}"
                seen_props.add(b.prop_path)
            if b_idx > 0:
                prev = plan.beats[b_idx - 1]
                assert b.shot_card != prev.shot_card, f"Repeated shot_card at beat {b.beat_id}"
                assert b.camera_move != prev.camera_move, f"Repeated camera_move at beat {b.beat_id}"
        assert len(emotions_used) >= 3, f"Flat emotion arc {emotions_used} on run {i+1}"

        results.append({
            "run": i + 1,
            "topic": topic,
            "title": plan.title,
            "beats": len(plan.beats),
            "duration_sec": plan.duration_sec,
            "eye_skin_delta_e": round(delta_e, 1),
            "elapsed_sec": round(elapsed, 2),
        })
        print(f"[PASS {i+1}/{args.runs}] {plan.title} ({len(plan.beats)} beats, {plan.duration_sec:.1f}s) in {elapsed:.2f}s")

    summary_path = out_root / "stress_report.json"
    summary_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"All {args.runs}/{args.runs} stress test runs PASSED -> {summary_path}")


if __name__ == "__main__":
    main()
