<div align="center">

# 🎬 Kinetic Manga Engine "Kaiga" (絵画) v3

**A 100% free-forever, 100% faceless, 100% copyright-safe 2.5D Papercraft Manga & Living Data Studio.**  
*Turns any Frontier AI's `VideoSpecV3` (via MCP or JSON) or your own voice memo into a 16:9 Video (up to 12 min), 9:16 Funnel Shorts, a LinkedIn PDF Carousel, 3 A/B Thumbnails, and an Episode Summary Poster PNG.*

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Remotion 4](https://img.shields.io/badge/Remotion-4.0-0B84F3?style=for-the-badge&logo=react&logoColor=white)](https://www.remotion.dev/)
[![Kokoro-82M](https://img.shields.io/badge/TTS-Kokoro--82M_ONNX-FF6F00?style=for-the-badge)](https://huggingface.co/hexgrad/Kokoro-82M)
[![MCP v3](https://img.shields.io/badge/MCP-Stdio_%26_Streamable_HTTP-7C3AED?style=for-the-badge)](#connect-chatgpt--codex--antigravity-mcp-v3)
[![Local First](https://img.shields.io/badge/100%25_Local-Zero_API_Cost-00C853?style=for-the-badge)](#quick-start)

</div>

---

## ✨ What's New in Kaiga v3

- **Neo-Kamishibai 2.5D Papercraft Aesthetic:** Kozo paper (`#F6F3EB`), sumi ink (`#1B1620`), and vermilion spot ink (`#FF003C`) across **10 dynamic scenes** (`kamishibai_thesis`, `manga_multi_panel`, `papercraft_chart`, `paper_architecture`, `papercraft_stress_test`, `origami_geo_map`, `archival_excerpt`, `ink_code_terminal`, `shadowbox_3d_diorama`, `playable_bridge_cta`) with continuous parallax, 12fps boil on twos, and an animated corner **Manga Narrator Inset Stamp**.
- **Short-Form & Long-Form (up to 12 min / 720s):** Supports responsive `16:9` (1920×1080), `9:16` (1080×1920), and `1:1` (1080×1080) layouts with safe zones.
- **Dual-Mode $0 Voice & 30fps Prosody Sync:**
  - **Mode B (`kokoro_mode_b`):** Expressive local Kokoro-82M ONNX blends (`48 kHz`) with frame-accurate word/viseme timings.
  - **Mode A (`human_mode_a`):** Your own real voice cleaned and mastered via **DeepFilterNet3** + **Spotify Pedalboard** and aligned via **`faster-whisper`** (`base.en`), plus a local Beat Teleprompter (`run_v3.py record`).
- **3 Deliverables per Episode (`--bundle-all`):**
  1. **Videos (`.mp4`):** Main `16:9` MP4 (`+ _nobgm.mp4` with `--dual-audio`) + auto-extracted `9:16` Vertical Funnel Shorts (`shorts/*.mp4`).
  2. **PDF (`.pdf`):** Multi-slide Business-Manga LinkedIn/X Carousel (`carousel/*_carousel.pdf`).
  3. **Images (`.png`):** Episode Summary Poster (`*_summary_poster.png`), 3 A/B Thumbnails with squint-contrast audit (`thumbnails/thumb_*.png`), and individual Carousel Slide PNGs (`carousel/carousel_slides/slide_*.png`).
  *(Optional Playable HTML Sandbox is off by default; enable via `include_sandbox=true` / `companion_sandbox_enabled: true`.)*
- **100% Copyright-Safe Provenance Firewall:** Rejects external scraped image URLs; grounds data via SEC EDGAR, FRED, World Bank, arXiv, GitHub, Natural Earth 110m GeoJSON, user CSVs, deterministic simulations, or Frontier AI-extracted citations (`ai_researched_public_data`).

---

## ⚡ Quick Start

### Prerequisites
- **Python 3.12+** (venv in `km/`)
- **Node.js 20+** (dependencies in `studio/`)
- **FFmpeg** on `PATH` (uses `h264_nvenc` when available, `libx264` fallback)

### CLI Examples (`run_v3.py`)

```powershell
# 1. Compile a full bundle from a VideoSpecV3 JSON (Kokoro Mode B)
& "km/Scripts/python.exe" run_v3.py build `
  --spec output/my_episode.json `
  --voice-mode kokoro_mode_b `
  --bundle-all `
  --dual-audio `
  --out output/my_episode

# 2. Voice-Memo-First Mode (Mode A: raw recording -> DeepFilterNet3 + Pedalboard + Whisper -> full bundle)
& "km/Scripts/python.exe" run_v3.py from-memo `
  --voice-audio assets/tts/my_voice.m4a `
  --topic "India YouTube Payout Rails" `
  --niche custom_open `
  --bundle-all `
  --out output/kaiga_memo_test

# 3. Record your own voice beat-by-beat with the local Beat Teleprompter
& "km/Scripts/python.exe" run_v3.py record --spec output/my_episode.json
```

---

## 🔌 Connect ChatGPT / Codex / Antigravity (MCP v3)

Kaiga's MCP server (`kme_mcp/server.py`) lets any Frontier AI act as the **sole researcher, data extractor, and editorial director** (zero local LLMs used).

- **Local `stdio` (Codex / Work mode in ChatGPT Windows app, Antigravity, Claude Code, Cursor):**
  Add to `%USERPROFILE%\.codex\config.toml`:
  ```toml
  [mcp_servers.kaiga]
  command = "D:/Unique Projects/Kinetic Manga Engine/km/Scripts/python.exe"
  args = ["D:/Unique Projects/Kinetic Manga Engine/kme_mcp/server.py"]
  startup_timeout_sec = 120
  tool_timeout_sec = 1800

  [mcp_servers.kaiga.env]
  NUMBA_CACHE_DIR = "D:/Unique Projects/Kinetic Manga Engine/TEMP/numba_cache"
  ```
- **Streamable HTTP (`/mcp`) for ChatGPT Developer Mode (with HTTPS tunnel):**
  ```powershell
  & "km/Scripts/python.exe" kme_mcp/server.py --transport streamable-http --port 8766 --tunneled
  ```

See [`KAIGA_V3_GUIDE.md`](KAIGA_V3_GUIDE.md) for full setup details and [`KAIGA_CHATGPT_PROMPT.md`](KAIGA_CHATGPT_PROMPT.md) for a ready-to-paste ChatGPT director prompt.

---

## 🧪 Verification & Tests

```powershell
# Run full v2 + v3 test suite
& "km/Scripts/pytest.exe" tests/ -v

# Typecheck Remotion Studio TypeScript
cd studio; npx tsc --noEmit
```

*(Legacy v2 CLI `run.py` remains available for backward compatibility.)*
