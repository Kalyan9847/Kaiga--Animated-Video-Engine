"""Automated Playwright QA Verifier for Kaiga v3: Remotion 16:9/9:16 + Thumbnails + Carousel + Interactive HTML Sandbox."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.compiler_v3 import compile_and_lock_spec_v3, render_contact_sheet_v3
from engine.data.data_connectors import fetch_sec_edgar_facts, load_natural_earth_countries
from engine.data.sim_models import get_simulation_template
from engine.packaging.thumbnail_factory import generate_ab_thumbnails
from engine.repurpose.carousel_exporter import export_linkedin_carousel_pdf
from engine.sandbox.html_bundler import build_playable_sandbox_html
from engine.schema_v3 import (
    CarouselSlideSpec,
    ChapterMarkerV3,
    SceneBeatV3,
    ThumbnailVariantSpec,
    VideoSpecV3,
    VoiceTrackConfigV3,
)
from engine.script.director_v3 import load_brand_kit


def verify_sandbox_playwright(html_path: Path) -> dict:
    """Opens standalone companion_sandbox.html in headless Chromium and interacts with sliders."""
    errs: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("pageerror", lambda err: errs.append(str(err)))
        page.on("console", lambda msg: errs.append(msg.text) if msg.type == "error" else None)
        page.goto(html_path.resolve().as_uri(), wait_until="networkidle")
        page.wait_for_selector('[data-testid^="slider-"]')

        before_txt = page.text_content("body") or ""
        sliders = page.locator('[data-testid^="slider-"]')
        count = sliders.count()
        assert count >= 2, f"Expected >=2 interactive sliders, got {count}"

        first_slider = sliders.nth(0)
        max_val = first_slider.get_attribute("max") or "10"
        first_slider.fill(str(max_val))
        first_slider.dispatch_event("change")
        page.wait_for_timeout(200)
        after_txt = page.text_content("body") or ""
        browser.close()

    return {
        "ok": len(errs) == 0 and before_txt != after_txt,
        "sliders_tested": count,
        "dom_updated": before_txt != after_txt,
        "errors": errs,
    }


def main() -> None:
    out_dir = ROOT / "output" / "qa_v3"
    out_dir.mkdir(parents=True, exist_ok=True)

    sec_series, sec_prov = fetch_sec_edgar_facts("NVDA", title="NVIDIA Annual Revenue ($B)")
    _, geo_prov = load_natural_earth_countries()
    sim, sim_prov = get_simulation_template("token_cost_scaling", title="AI TOKEN MARGIN BENCH")
    brand = load_brand_kit("kaiga_kozo_classic")

    spec = VideoSpecV3(
        job_id="qa_v3",
        niche_id="tech_systems_ai",
        topic="Why AI Wrapper Startups Lose Margin at Scale",
        title="WHY AI MARGINS COLLAPSE AT SCALE",
        aspect="16:9",
        width=1920,
        height=1080,
        fps=30,
        brand_kit=brand,
        voice=VoiceTrackConfigV3(mode="kokoro_mode_b", kokoro_voice_spec="am_michael:0.70,bm_daniel:0.30"),
        provenance_ledger=[sec_prov, geo_prov, sim_prov],
        data_series=[sec_series],
        simulations=[sim],
        chapters=[
            ChapterMarkerV3(chapter_id="ch_01", title="The Illusion"),
            ChapterMarkerV3(chapter_id="ch_02", title="Evidence & Simulation"),
        ],
        beats=[
            SceneBeatV3(
                beat_id=1, chapter_id="ch_01", chapter_title="The Illusion", role="hook",
                narration="Your AI demo costs pennies — until real users show up.",
                impact_word="pennies", target_pace="snappy", scene_kind="kamishibai_thesis",
                transition_in="paper_fold", stamp_emotion="shocked", jp_sfx="ドン!",
                payload={"kicker": "COLD OPEN", "headline": "PENNIES TO NEGATIVE", "subline": "Context window math breaks SaaS pricing", "hero_metric": "-42%", "metric_label": "SCALE MARGIN"},
            ),
            SceneBeatV3(
                beat_id=2, chapter_id="ch_01", chapter_title="The Illusion", role="panel_flow",
                narration="Every turn replays the full chat history, multiplying compute quietly.",
                impact_word="multiplying", scene_kind="manga_multi_panel", transition_in="manga_slash",
                stamp_emotion="curious",
                payload={"panels": [
                    {"step": "01", "title": "Turn 1 Prompt", "detail": "Small 4k context costs fractions of a cent.", "metric": "$0.002", "icon": "cpu"},
                    {"step": "02", "title": "Agent Loop", "detail": "Tool retries balloon context to 64k tokens.", "metric": "16x", "icon": "alert", "highlight": True},
                    {"step": "03", "title": "Margin Flip", "detail": "Power users cost more than their subscription.", "metric": "-$18/mo", "icon": "dollar", "highlight": True},
                ]},
            ),
            SceneBeatV3(
                beat_id=3, chapter_id="ch_02", chapter_title="Evidence & Simulation", role="primary_data",
                narration="Look at NVIDIA's audited SEC revenue surging past two hundred fifteen billion dollars.",
                impact_word="surging", scene_kind="papercraft_chart", data_series_id=sec_series.series_id,
                stamp_emotion="focused",
            ),
            SceneBeatV3(
                beat_id=4, chapter_id="ch_02", chapter_title="Evidence & Simulation", role="global_map",
                narration="Compute demand concentrates across North America, Europe, India, and Japan.",
                impact_word="concentrates", scene_kind="origami_geo_map", stamp_emotion="focused",
                payload={"title": "GLOBAL AI COMPUTE CORRIDORS", "focus_iso": ["USA", "GBR", "DEU", "IND", "JPN"]},
            ),
            SceneBeatV3(
                beat_id=5, chapter_id="ch_02", chapter_title="Evidence & Simulation", role="stress_test",
                narration="Push the context slider past sixty thousand tokens and watch gross margins collapse.",
                impact_word="collapse", target_pace="breathe_hold", scene_kind="papercraft_stress_test",
                sim_id=sim.sim_id, stamp_emotion="alert", jp_sfx="警告!",
            ),
            SceneBeatV3(
                beat_id=6, chapter_id="ch_02", chapter_title="Evidence & Simulation", role="diorama",
                narration="Three-dimensional shadowbox pillars show where uncached agent loops dominate cost.",
                impact_word="uncached", scene_kind="shadowbox_3d_diorama", stamp_emotion="smug",
            ),
        ],
        thumbnails=[
            ThumbnailVariantSpec(variant_id="A_data_cliff", headline="WHY AI MARGINS CRASH", sub_label="SEC 10-K + LIVE SIM", jp_stamp="警告!", series_points=[12, 26, 61, 130, 215]),
            ThumbnailVariantSpec(variant_id="B_panel_split", headline="DEMO VS PRODUCTION", left_metric="$0.01", right_metric="-42%", jp_stamp="衝撃!"),
            ThumbnailVariantSpec(variant_id="C_blueprint_anomaly", headline="THE CACHE CLIFF", sub_label="TRY THE SIMULATOR", jp_stamp="危険!"),
        ],
        carousel_slides=[
            CarouselSlideSpec(slide_num=1, kicker="KAIGA TEARDOWN", headline="Why AI Startups Bleed Margin at Scale", body="Context windows grow quadratically across multi-turn agent loops.", stat_callout="16x COST MULTIPLIER"),
            CarouselSlideSpec(slide_num=2, kicker="PUBLIC EVIDENCE", headline="NVIDIA Revenue Hit $215.9B", body="Infrastructure captures value while uncached wrappers compress.", series_points=[27, 61, 130, 216]),
            CarouselSlideSpec(slide_num=3, kicker="PLAYABLE MODEL", headline="Test Your Own Token Economics", body="Use the interactive Kaiga Stress-Test Bench to find your exact cache break-even.", diagram_nodes=["Context Size", "Agent Turns", "Cache Hit %", "Net Margin"]),
        ],
    )

    locked, _ = compile_and_lock_spec_v3(spec, out_dir / "_work")
    sheet_16x9 = render_contact_sheet_v3(locked, out_dir / "kaiga_v3_16x9_sheet.png", force_bundle=True)
    locked_9x16 = locked.model_copy(update={"aspect": "9:16", "width": 1080, "height": 1920, "show_captions_16x9": True})
    sheet_9x16 = render_contact_sheet_v3(locked_9x16, out_dir / "kaiga_v3_9x16_sheet.png")

    props_path = out_dir / "_work" / "locked_spec_v3.json"
    from engine.compiler import ensure_remotion_bundle_v2
    bundle_dir = ensure_remotion_bundle_v2()

    thumbs = generate_ab_thumbnails(locked, out_dir / "thumbnails", bundle_dir=bundle_dir, props_json_path=props_path)
    carousel = export_linkedin_carousel_pdf(locked, out_dir / "carousel", bundle_dir=bundle_dir, props_json_path=props_path)
    sandbox_html = build_playable_sandbox_html(locked, out_dir / "qa_sandbox.html")
    sb_qa = verify_sandbox_playwright(sandbox_html)

    report = {
        "sheet_16x9": str(sheet_16x9),
        "sheet_9x16": str(sheet_9x16),
        "thumbnails": thumbs,
        "carousel": carousel,
        "sandbox_qa": sb_qa,
    }
    print(json.dumps(report, indent=2))
    assert thumbs["ok"] and sb_qa["ok"], f"QA checks failed: {report}"


if __name__ == "__main__":
    main()
