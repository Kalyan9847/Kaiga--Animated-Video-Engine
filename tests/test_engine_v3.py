"""Unit, contract, simulation-parity, audio, provenance, and MCP tests for Kaiga v3."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from capture.audio_mux import build_ffmpeg_mux_command
from engine.compiler_v3 import compile_and_lock_spec_v3
from engine.data.data_connectors import (
    load_csv_series,
    load_natural_earth_countries,
    parse_fred_csv,
    parse_sec_companyfacts_json,
    parse_world_bank_json,
)
from engine.data.sim_models import evaluate_simulation, get_simulation_template
from engine.qa.provenance_auditor import check_visual_dead_zones, export_provenance_certificate
from engine.sandbox.html_bundler import build_playable_sandbox_html
from engine.schema_v3 import (
    CarouselSlideSpec,
    ChapterMarkerV3,
    DataPointV3,
    DataProvenance,
    DataSeriesV3,
    SceneBeatV3,
    ThumbnailVariantSpec,
    VideoSpecV3,
    VoiceTrackConfigV3,
)
from engine.repurpose.shorts_extractor import extract_vertical_funnel_shorts
from engine.script.director_v3 import (
    ChapterBeatDraft,
    _adapt_payload_for_scene,
    _check_chapter_repetition,
    _insert_breath_commas,
    _sanitize_narration_markup,
    load_brand_kit,
    load_niche_preset,
)
from engine.script.linter import lint_v3_spec
from engine.voice.voice_sculptor import master_human_voice
from kme_mcp.server import create_mcp_server, handle_jsonrpc_request


def test_kaiga_v3_schema_copyright_firewall_and_linter():
    niche = load_niche_preset("fintech_economics")
    brand = load_brand_kit("kaiga_kozo_classic")
    assert brand.palette.paper_bg == "#F6F3EB"
    assert brand.palette.accent_primary == "#FF003C"
    assert brand.mascot_stamp.enabled is True
    assert niche["niche_id"] == "fintech_economics"

    sim, prov = get_simulation_template("unit_economics_runway")
    # External image URLs in payloads must be rejected by copyright firewall
    with pytest.raises(ValueError, match="copyright firewall"):
        VideoSpecV3(
            topic="Bad Scraped Image Test",
            title="BAD SPEC",
            provenance_ledger=[prov],
            simulations=[sim],
            beats=[
                SceneBeatV3(
                    beat_id=1,
                    role="hook",
                    narration="Look at this stolen picture right now.",
                    impact_word="stolen",
                    payload={"img": "https://example.com/chart.png"},
                )
            ],
        )

    # Double punctuation & AI-slop opener caught by v3 linter
    bad_spec = VideoSpecV3(
        topic="Slop Test",
        title="SLOP TEST",
        provenance_ledger=[prov],
        simulations=[sim],
        beats=[
            SceneBeatV3(
                beat_id=1,
                role="hook",
                narration="Ever wondered why SaaS fails,. Let us check.",
                impact_word="fails",
                scene_kind="papercraft_stress_test",
                sim_id=sim.sim_id,
            )
        ],
    )
    lint = lint_v3_spec(bad_spec)
    assert not lint["passed"]
    assert any("AI-slop" in e or "Double punctuation" in e for e in lint["errors"])


def test_public_domain_connectors_and_csv(tmp_path: Path):
    # SEC EDGAR fixture
    sec_fx = {
        "facts": {
            "us-gaap": {
                "RevenueFromContractWithCustomerExcludingAssessedTax": {
                    "units": {"USD": [{"form": "10-K", "frame": "CY2021", "val": 26910000000}]}
                },
                "Revenues": {
                    "units": {
                        "USD": [
                            {"form": "10-K", "frame": "CY2023", "val": 60920000000},
                            {"form": "10-K", "frame": "CY2024", "val": 130500000000},
                        ]
                    }
                },
            }
        }
    }
    s_sec, p_sec = parse_sec_companyfacts_json(sec_fx, ticker="NVDA")
    assert p_sec.source_type == "sec_edgar" and p_sec.verified_copyright_safe
    assert [pt.value for pt in s_sec.points] == [26.91, 60.92, 130.5]

    # FRED CSV fixture
    s_fred, p_fred = parse_fred_csv("DATE,FEDFUNDS\n2024-01-01,5.33\n2025-01-01,4.33\n2026-01-01,3.63\n", series_id="FEDFUNDS")
    assert p_fred.source_type == "fred" and len(s_fred.points) == 3

    # World Bank fixture
    wb_fx = [{"page": 1}, [{"date": "2023", "value": 27e12, "indicator": {"value": "GDP"}}, {"date": "2024", "value": 29e12}]]
    s_wb, p_wb = parse_world_bank_json(wb_fx, country_code="USA", indicator_id="NY.GDP.MKTP.CD", scale_div=1e12)
    assert p_wb.source_type == "world_bank" and s_wb.points[-1].value == 29.0

    # Natural Earth offline GeoJSON
    geo, p_geo = load_natural_earth_countries(["USA", "IND", "JPN"])
    assert p_geo.source_type == "natural_earth" and len(geo["features"]) == 3

    # User/Client CSV
    csv_p = tmp_path / "client_arr.csv"
    csv_p.write_text("Quarter,ARR\nQ1,12.4\nQ2,18.9\nQ3,27.5\n", encoding="utf-8")
    s_csv, p_csv = load_csv_series(csv_p, unit_prefix="$", unit_suffix="M")
    assert p_csv.source_type == "user_csv" and s_csv.points[-1].value == 27.5


def test_python_typescript_simulation_parity():
    node_script = """
    const esbuild = require('./node_modules/esbuild');
    const out = esbuild.buildSync({
      entryPoints: ['src/v3/shared/simEngine.ts'],
      bundle: true,
      platform: 'node',
      format: 'cjs',
      write: false,
    });
    const mod = { exports: {} };
    new Function('exports', 'module', out.outputFiles[0].text)(mod.exports, mod);
    const inputs = JSON.parse(process.argv[1]);
    const results = {};
    for (const [k, params] of Object.entries(inputs)) {
      results[k] = mod.exports.evaluateSimulation(k, params);
    }
    console.log(JSON.stringify(results));
    """
    test_cases = {
        "unit_economics_runway": {"starting_cash_m": 16.0, "arr_m": 10.0, "gross_margin_pct": 70.0, "monthly_churn_pct": 4.5, "monthly_opex_m": 1.6},
        "queue_latency_cascade": {"traffic_rps": 980.0, "capacity_rps": 1000.0, "base_latency_ms": 20.0, "retry_multiplier": 2.5, "sla_ms": 350.0},
        "token_cost_scaling": {"avg_context_k": 48.0, "turns_per_session": 8.0, "cache_hit_pct": 25.0, "price_per_m_tokens": 3.0, "arpu_usd": 20.0},
        "supply_chain_shock": {"weekly_demand": 1200.0, "base_throughput": 1250.0, "shock_pct": 40.0, "buffer_days": 14.0},
        "compound_cashflow": {"principal_k": 50.0, "monthly_contrib_k": 1.5, "annual_return_pct": 8.5, "fee_drag_pct": 1.9},
    }
    res = subprocess.run(
        ["node", "-e", node_script, json.dumps(test_cases)],
        cwd=str(ROOT / "studio"),
        capture_output=True,
        text=True,
        check=True,
    )
    ts_results = json.loads(res.stdout)
    for kind, params in test_cases.items():
        py_res = evaluate_simulation(kind, params)  # type: ignore[arg-type]
        ts_res = ts_results[kind]
        assert py_res["xLabels"] == ts_res["xLabels"]
        assert py_res["breakingPointIndex"] == ts_res["breakingPointIndex"]
        for pv, tv in zip(py_res["primarySeries"], ts_res["primarySeries"]):
            assert abs(pv - tv) < 1e-3


def test_kokoro_expressive_and_mode_a_voice_sculptor_v3(tmp_path: Path):
    sim, prov = get_simulation_template("token_cost_scaling")
    spec = VideoSpecV3(
        job_id="voice_test",
        topic="AI Scaling Margins",
        title="WHY AGENT MARGINS COLLAPSE",
        provenance_ledger=[prov],
        simulations=[sim],
        voice=VoiceTrackConfigV3(mode="kokoro_mode_b", kokoro_voice_spec="am_michael:0.70,bm_daniel:0.30"),
        beats=[
            SceneBeatV3(
                beat_id=1,
                role="hook",
                narration="Your agent demo runs for pennies — until [[ten thousand|10,000]] users arrive.",
                impact_word="pennies",
                target_pace="snappy",
                scene_kind="kamishibai_thesis",
            ),
            SceneBeatV3(
                beat_id=2,
                role="stress_test",
                narration="Without prompt caching, gross margins flip negative fast.",
                impact_word="negative",
                target_pace="breathe_hold",
                scene_kind="papercraft_stress_test",
                sim_id=sim.sim_id,
            ),
        ],
    )
    locked, vrep = compile_and_lock_spec_v3(spec, tmp_path / "kokoro_work")
    assert vrep["mode"] == "kokoro_mode_b"
    data, sr = sf.read(locked.narration_wav)
    assert sr == 48000 and len(data) > 48000
    assert len(locked.prosody_curve.rms) == locked.total_frames
    assert locked.beats[0].end_frame == locked.beats[1].start_frame

    # Check FFmpeg v3 command supports chapters & 30fps
    seq = tmp_path / "seq"
    seq.mkdir()
    (seq / "element-000.jpeg").write_bytes(b"")
    cmd = build_ffmpeg_mux_command(seq, locked, tmp_path / "out.mp4")
    assert cmd[cmd.index("-framerate") + 1] == "30"
    assert "-ar" in cmd and cmd[cmd.index("-ar") + 1] == "48000"

    # Mode A real-voice VoiceSculptor on bundled 48kHz recording (first 5s fast crop via ffmpeg)
    short_in = tmp_path / "clip_in.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-t", "4", "-i", str(ROOT / "assets" / "tts" / "my_voice.m4a"), "-ac", "1", "-ar", "48000", str(short_in)],
        capture_output=True,
        check=True,
    )
    sculpted = master_human_voice(short_in, tmp_path / "clip_mastered.wav", remove_dead_air_ms=500)
    assert sculpted["sample_rate"] == 48000
    assert sculpted["post_metrics"]["clipping_samples"] == 0
    assert Path(sculpted["output_wav"]).exists()


def test_sandbox_bundler_provenance_cert_and_mcp_v3(tmp_path: Path):
    sim, prov = get_simulation_template("compound_cashflow")
    spec = VideoSpecV3(
        job_id="sb_test",
        topic="Fee Drag",
        title="HIDDEN FEE DRAG",
        provenance_ledger=[prov],
        simulations=[sim],
        beats=[
            SceneBeatV3(
                beat_id=1,
                role="stress_test",
                narration="Watch a two percent fee erase half your compounding.",
                impact_word="half",
                scene_kind="papercraft_stress_test",
                sim_id=sim.sim_id,
            )
        ],
    )
    html_p = build_playable_sandbox_html(spec, tmp_path / "sandbox.html")
    html_txt = html_p.read_text(encoding="utf-8")
    assert "window.__KAIGA_SANDBOX_DATA__" in html_txt
    assert "HIDDEN FEE DRAG" in html_txt

    cert = export_provenance_certificate(spec, tmp_path / "prov.json")
    assert cert["copyright_safe"] is True

    # MCP v3 JSON-RPC discovery
    r_res = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 10, "method": "resources/list", "params": {}})
    uris = {r["uri"] for r in r_res["result"]["resources"]}
    assert {"kme://v3/niches", "kme://v3/brands", "kme://v3/schema"} <= uris

    r_tools = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 11, "method": "tools/list", "params": {}})
    tnames = {t["name"] for t in r_tools["result"]["tools"]}
    assert {
        "fetch_public_domain_data",
        "get_simulation_template",
        "master_voice_mode_a",
        "validate_and_save_v3_spec",
        "compile_v3_episode",
        "audit_v3_provenance_qc",
    } <= tnames

    r_sim = handle_jsonrpc_request({
        "jsonrpc": "2.0",
        "id": 12,
        "method": "tools/call",
        "params": {"name": "get_simulation_template", "arguments": {"sim_kind": "queue_latency_cascade"}},
    })
    sim_out = json.loads(r_sim["result"]["content"][0]["text"])
    assert sim_out["ok"] and sim_out["simulation"]["sim_kind"] == "queue_latency_cascade"


def test_director_v3_helpers_and_vertical_shorts(tmp_path: Path):
    # 1. Bracket normalization & digit verbalization for crisp TTS
    raw = "NVIDIA revenue reached [[215.94|215.9B] in FY2025."
    clean = _sanitize_narration_markup(raw)
    assert "[[" in clean and "]]" in clean
    assert "two hundred fifteen" in clean
    assert "fiscal twenty twenty five" in clean

    # 2. Breath commas avoid splitting before unit nouns like 'dollars'
    long_line = "Cloud infrastructure spending jumped from eleven point seven two billion dollars to two hundred fifteen billion dollars."
    split_line = _insert_breath_commas(long_line, max_clause_words=12)
    assert "billion, dollars" not in split_line

    # 3. Cross-chapter repetition detector catches echoed beats
    prior_txt = "Every agent step burns context and cache hits hold costs down."
    prior_toks = [{"agent", "step", "burns", "context", "cache", "hits", "hold", "costs"}]
    draft = [ChapterBeatDraft(role="hook", narration="Every agent step burns context so cache hits hold cost.", impact_word="context", scene_kind="kamishibai_thesis")]
    issues = _check_chapter_repetition(draft, prior_toks, [prior_txt])
    assert issues

    # 4. Payload adaptation populates panels/nodes/pillars cleanly
    sim, prov = get_simulation_template("token_cost_scaling")
    adapted = _adapt_payload_for_scene("manga_multi_panel", {}, "Margin fell.", "margin", [], sim)
    assert len(adapted["panels"]) == 3

    # 5. Vertical 9:16 Funnel Short slicing
    spec = VideoSpecV3(
        topic="Cache Margin",
        title="CACHE MARGIN",
        provenance_ledger=[prov],
        simulations=[sim],
        beats=[
            SceneBeatV3(beat_id=1, role="hook", narration="Your agent demo burns cash cleanly.", impact_word="cash", scene_kind="kamishibai_thesis", short_extract_candidate=True),
            SceneBeatV3(beat_id=2, role="stress_test", narration="Prompt cache hits decide margin fast.", impact_word="margin", scene_kind="papercraft_stress_test", sim_id=sim.sim_id, short_extract_candidate=True),
        ],
    )
    locked, _ = compile_and_lock_spec_v3(spec, tmp_path / "lock_short")
    shorts = extract_vertical_funnel_shorts(locked, tmp_path / "shorts_out", max_shorts=1)
    assert len(shorts) == 1
    assert shorts[0].aspect == "9:16"
    assert shorts[0].width == 1080 and shorts[0].height == 1920
    assert Path(shorts[0].narration_wav).exists()


def test_mcp_streamable_http_endpoint_for_chatgpt():
    from mcp.server.transport_security import TransportSecuritySettings
    from starlette.testclient import TestClient

    srv = create_mcp_server()
    app = srv.streamable_http_app(
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    with TestClient(app) as client:
        r = client.post(
            "/mcp",
            headers={
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "Host": "kaiga-demo.trycloudflare.com",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "chatgpt-test", "version": "1.0"},
                },
            },
        )
        assert r.status_code == 200
        assert "Kaiga Studio" in r.text


def test_frontier_ai_direct_extracted_data_provenance(tmp_path: Path):
    prov = DataProvenance(
        source_id="ai_chatgpt_10k",
        source_type="ai_researched_public_data",
        citation_label="Frontier AI extracted FY2025 public filing summary",
        source_url="https://www.sec.gov/edgar/browse/?CIK=0001045810",
    )
    ds = DataSeriesV3(
        series_id="ai_nvda_rev",
        title="AI Extracted Revenue",
        chart_type="bar",
        unit_prefix="$",
        unit_suffix="B",
        points=[DataPointV3(label="FY24", value=130.5), DataPointV3(label="FY25", value=215.9)],
        provenance_id="ai_chatgpt_10k",
    )
    spec = VideoSpecV3(
        topic="AI Extracted Facts",
        title="AI EXTRACTED FACTS",
        provenance_ledger=[prov],
        data_series=[ds],
        beats=[
            SceneBeatV3(
                beat_id=1,
                role="hook",
                narration="You've seen revenue triple cleanly while margins stayed sharp.",
                impact_word="margins",
                scene_kind="papercraft_chart",
                data_series_id="ai_nvda_rev",
            )
        ],
    )
    res = handle_jsonrpc_request({
        "jsonrpc": "2.0",
        "id": 99,
        "method": "tools/call",
        "params": {
            "name": "validate_and_save_v3_spec",
            "arguments": {"spec_json": spec.model_dump(), "out_spec_path": str(tmp_path / "ai_spec.json")},
        },
    })
    out = json.loads(res["result"]["content"][0]["text"])
    assert out["ok"] is True
    cert = export_provenance_certificate(spec, tmp_path / "ai_prov.json")
    assert cert["copyright_safe"] is True
    assert spec.companion_sandbox_enabled is False

    # Summary Poster PNG generated directly from frames without needing Chromium
    from PIL import Image
    from engine.compiler_v3 import _build_summary_poster_from_frames

    fdir = tmp_path / "frames_v3"
    fdir.mkdir()
    Image.new("RGB", (320, 180), (246, 243, 235)).save(fdir / "element-000.jpeg")
    poster = _build_summary_poster_from_frames(spec, fdir, tmp_path / "poster.png")
    assert poster is not None and poster.exists()
