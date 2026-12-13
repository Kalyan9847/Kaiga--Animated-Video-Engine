"""Kaiga v3 CLI Orchestrator — 2.5D Papercraft Business-Manga Engine & Playable Sandbox Studio."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from engine.compiler_v3 import compile_v3_full_bundle
from engine.data.data_connectors import (
    fetch_arxiv_trend,
    fetch_fred_csv_series,
    fetch_sec_edgar_facts,
    fetch_world_bank_indicator,
    load_csv_series,
)
from engine.data.sim_models import get_simulation_template
from engine.schema_v3 import VideoSpecV3
from engine.script.director_v3 import plan_v3_episode, plan_v3_from_voice_memo
from engine.voice.teleprompter_ui import run_teleprompter_server

ROOT = Path(__file__).resolve().parent


def _resolve_optional_data(args: argparse.Namespace):
    series = []
    provs = []
    if getattr(args, "sec_ticker", None):
        s, p = fetch_sec_edgar_facts(args.sec_ticker)
        series.append(s)
        provs.append(p)
    if getattr(args, "fred_id", None):
        s, p = fetch_fred_csv_series(args.fred_id)
        series.append(s)
        provs.append(p)
    if getattr(args, "wb_country", None) and getattr(args, "wb_indicator", None):
        s, p = fetch_world_bank_indicator(args.wb_country, args.wb_indicator)
        series.append(s)
        provs.append(p)
    if getattr(args, "arxiv_query", None):
        s, p = fetch_arxiv_trend(args.arxiv_query)
        series.append(s)
        provs.append(p)
    if getattr(args, "data_csv", None):
        s, p = load_csv_series(args.data_csv)
        series.append(s)
        provs.append(p)
    return series, provs


def main() -> None:
    parser = argparse.ArgumentParser(description="Kinetic Manga Engine 'Kaiga' v3")
    sub = parser.add_subparsers(dest="command", required=True)

    # build
    p_build = sub.add_parser("build", help="Compile a full Kaiga v3 episode bundle from --spec or --topic")
    p_build.add_argument("--spec", default=None, help="Path to VideoSpecV3 JSON (MCP / Codex Director output)")
    p_build.add_argument("--topic", default="", help="Topic if auto-planning with LLM")
    p_build.add_argument("--niche", default="fintech_economics")
    p_build.add_argument("--brand", default="kaiga_kozo_classic")
    p_build.add_argument("--aspect", default="16:9", choices=["16:9", "9:16", "1:1"])
    p_build.add_argument("--duration", type=int, default=120, help="Target seconds (up to 720 = 12 min)")
    p_build.add_argument("--voice-mode", default="kokoro_mode_b", choices=["kokoro_mode_b", "human_mode_a"])
    p_build.add_argument("--voice-audio", default="", help="Path to human recording (.wav/.m4a) for human_mode_a")
    p_build.add_argument("--kokoro-voice", default=None, help="Kokoro voice or blend spec")
    p_build.add_argument("--backend", default=None, choices=["ollama", "groq", "openai_compat"])
    p_build.add_argument("--model", default=None)
    p_build.add_argument("--sec-ticker", default=None)
    p_build.add_argument("--fred-id", default=None)
    p_build.add_argument("--wb-country", default=None)
    p_build.add_argument("--wb-indicator", default=None)
    p_build.add_argument("--arxiv-query", default=None)
    p_build.add_argument("--data-csv", default=None)
    p_build.add_argument("--sim-kind", default=None)
    p_build.add_argument("--bundle-all", action="store_true")
    p_build.add_argument("--preview-only", action="store_true")
    p_build.add_argument("--dual-audio", action="store_true")
    p_build.add_argument("--no-nvenc", action="store_true")
    p_build.add_argument("--rebuild-bundle", action="store_true")
    p_build.add_argument("--concurrency", type=int, default=4)
    p_build.add_argument("--out", default="output/kaiga_v3")

    # from-memo
    p_memo = sub.add_parser("from-memo", help="Voice-Memo-First: raw audio recording -> Kaiga v3 bundle")
    p_memo.add_argument("--voice-audio", required=True)
    p_memo.add_argument("--topic", default="")
    p_memo.add_argument("--niche", default="b2b_client_studio")
    p_memo.add_argument("--brand", default="kaiga_kozo_classic")
    p_memo.add_argument("--aspect", default="16:9", choices=["16:9", "9:16", "1:1"])
    p_memo.add_argument("--data-csv", default=None)
    p_memo.add_argument("--sec-ticker", default=None)
    p_memo.add_argument("--fred-id", default=None)
    p_memo.add_argument("--wb-country", default=None)
    p_memo.add_argument("--wb-indicator", default=None)
    p_memo.add_argument("--arxiv-query", default=None)
    p_memo.add_argument("--bundle-all", action="store_true")
    p_memo.add_argument("--preview-only", action="store_true")
    p_memo.add_argument("--out", default="output/kaiga_memo")

    # record
    p_rec = sub.add_parser("record", help="Launch local Mode A Beat Teleprompter & WAV recorder")
    p_rec.add_argument("--spec", required=True)
    p_rec.add_argument("--out-dir", default="output/voice_takes")
    p_rec.add_argument("--port", type=int, default=8765)

    args = parser.parse_args()

    if args.command == "record":
        spec = VideoSpecV3.model_validate_json(Path(args.spec).read_text(encoding="utf-8"))
        run_teleprompter_server(
            [b.model_dump() for b in spec.beats],
            Path(args.out_dir),
            port=args.port,
        )
        return

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir

    if args.command == "from-memo":
        series, provs = _resolve_optional_data(args)
        spec = plan_v3_from_voice_memo(
            args.voice_audio,
            topic=args.topic,
            niche_id=args.niche,
            brand_id=args.brand,
            aspect=args.aspect,
            data_series=series,
            provenance_ledger=provs,
        )
        rep = compile_v3_full_bundle(
            spec,
            out_dir,
            bundle_all=args.bundle_all,
            preview_only=args.preview_only,
        )
        print(json.dumps(rep, indent=2))
        return

    # build
    if args.spec:
        spec = VideoSpecV3.model_validate_json(Path(args.spec).read_text(encoding="utf-8"))
        # CLI voice overrides allow quick Kokoro vs Mode A switching on any spec
        updates = {}
        if args.voice_audio:
            updates["voice"] = spec.voice.model_copy(update={"mode": "human_mode_a", "raw_audio_path": args.voice_audio})
        elif args.voice_mode:
            updates["voice"] = spec.voice.model_copy(
                update={
                    "mode": args.voice_mode,
                    "kokoro_voice_spec": args.kokoro_voice or spec.voice.kokoro_voice_spec,
                }
            )
        if args.aspect != spec.aspect:
            w, h = (1920, 1080) if args.aspect == "16:9" else (1080, 1080) if args.aspect == "1:1" else (1080, 1920)
            updates.update({"aspect": args.aspect, "width": w, "height": h})
        if updates:
            spec = spec.model_copy(update=updates)
    else:
        if not args.topic:
            parser.error("Provide --spec <VideoSpecV3.json> or --topic '...'")
        series, provs = _resolve_optional_data(args)
        sim_obj = None
        if args.sim_kind:
            sim_obj, sim_prov = get_simulation_template(args.sim_kind)
            provs.append(sim_prov)
        spec = plan_v3_episode(
            args.topic,
            niche_id=args.niche,
            brand_id=args.brand,
            aspect=args.aspect,
            target_duration_sec=args.duration,
            data_series=series,
            provenance_ledger=provs,
            simulation=sim_obj,
            voice_mode=args.voice_mode,
            voice_audio_path=args.voice_audio,
            kokoro_voice_spec=args.kokoro_voice,
            backend=args.backend,
            model=args.model,
        )

    rep = compile_v3_full_bundle(
        spec,
        out_dir,
        bundle_all=args.bundle_all,
        preview_only=args.preview_only,
        concurrency=args.concurrency,
        dual_audio=args.dual_audio,
        use_nvenc=not args.no_nvenc,
        force_bundle=args.rebuild_bundle,
    )
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
