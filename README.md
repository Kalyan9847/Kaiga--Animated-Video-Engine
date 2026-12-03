<div align="center">

# 🎬 Kinetic Manga Engine

**A local, zero-cost, deterministic Python + Remotion 4 + React Three Fiber + Rapier engine that turns a single topic prompt into a 1080×1920 (9:16), 24fps H.264 MP4 animated short in Neo-Kamishibai "Paper-Cut Manga" style.**

*Zero Blender. Zero cloud APIs. Zero user-supplied character images.*

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Remotion 4](https://img.shields.io/badge/Remotion-4.0-0B84F3?style=for-the-badge&logo=react&logoColor=white)](https://www.remotion.dev/)
[![React Three Fiber](https://img.shields.io/badge/React_Three_Fiber-v9-000000?style=for-the-badge&logo=threedotjs&logoColor=white)](https://docs.pmnd.rs/react-three-fiber)
[![Kokoro-82M](https://img.shields.io/badge/TTS-Kokoro--82M_ONNX-FF6F00?style=for-the-badge)](https://huggingface.co/hexgrad/Kokoro-82M)
[![Local First](https://img.shields.io/badge/100%25_Local-Zero_Cost-00C853?style=for-the-badge)](#quick-start)

[Output Showcase](#-output-showcase) • [How It Works](#-how-the-engine-actually-works) • [Quick Start](#-quick-start) • [CLI Reference](#-cli-reference) • [Verification](#-verification--tests)

</div>

---

## ✨ What Is Kinetic Manga Engine?

**Kinetic Manga Engine** is an end-to-end automated video synthesis pipeline designed for vertical short-form storytelling (YouTube Shorts, TikTok, Reels). Give it a topic prompt—such as *"What if you could stop time for 10 seconds?"*—and it autonomously writes a beat-by-beat script, synthesizes expressive neural voiceover, directs camera choreography, resolves 2D/3D props, simulates deterministic physics, and renders a broadcast-ready **1080×1920 @ 24fps MP4** on your local GPU.

---

## 🎥 Output Showcase

The engine produces **1080×1920 (9:16), 24fps H.264 MP4** videos in the **Neo-Kamishibai ("Paper-Cut Manga")** visual style.

### Reference Outputs

| Olympic Showcase (`olympic.mp4`) | Standard Pipeline Output (`output.mp4`) |
| :---: | :---: |
| <video src="https://github.com/Kalyan9847/Kaiga---Animated-Video-Engine/raw/main/output/olympic.mp4" controls width="320"></video> | <video src="https://github.com/Kalyan9847/Kaiga---Animated-Video-Engine/raw/main/output/output.mp4" controls width="320"></video> |
| Dynamic camera choreography, paper-cut props, and beat-synced katakana impact frames. | End-to-end deterministic story-to-video generation from a single prompt. |

### What the Output Looks & Sounds Like

Every generated MP4 combines deterministic 2.5D rendering with frame-accurate audio mastering:

- **Visual Aesthetic (Neo-Kamishibai):**
  - Warm `#F7F1E3` kozo-paper 4-plane parallax diorama stage with `#141418` sumi-ink outlines and `#FF003C` spot-accent highlights.
  - Modular 2D anime standee character animated at **12fps on twos** for authentic anime cadence, with optional 3D `Seed-san.vrm` opening hook.
  - **24fps** camera moves (whip pans, dolly zooms, Dutch tilts, shakes) and pre-baked deterministic **Rapier 3D** physics for falling/colliding props.
  - **Manga Overlays:** Beat-locked katakana SFX slams (`ドン!`, `ズバッ!`, etc.), speed lines, impact flashes, and word-level kinetic subtitles.
- **Audio Mastering:**
  - **Offline Neural Narration:** Synthesized locally via Kokoro-82M ONNX with exact frame-locked lip-sync visemes (`aa`, `ih`, `ou`, `ee`, `oh`).
  - **Sidechain-Ducked BGM:** Looping background music automatically ducked by `-14dB` whenever narration is active.
  - **Beat-Locked SFX:** Crisp sound effects (`slash`, `whip`, `impact_bass`, etc.) aligned to the exact `impact_word_frame` of each beat.

---

## ⚙️ How the Engine Actually Works

The engine separates **Runtime Intelligence** (a small local LLM acting strictly as a JSON Director) from **Build-Time Determinism** (React, Three.js, Rapier, and FFmpeg code):

1. **Micro-Call 1 — Script & Character Palette (`planner/llm_planner.py`)**  
   Your local Ollama model (default: `nemotron-3-nano:4b`) generates **10–12 short story beats**, each containing `narration`, an `impact_word`, and an `emotion`. In the same pass, it selects the character's color palette, hair style, and outfit style.

2. **Offline Kokoro-82M TTS & Timing Lock (`planner/audio_lock.py`)**  
   Each beat's narration is synthesized locally using `kokoro-onnx` (`kokoro-v1.0.onnx` + `voices-v1.0.bin`). The engine measures the exact audio duration and locks:
   - `start_frame` and `end_frame` at 24fps
   - `impact_word_frame` for visual/SFX hits
   - Word-level caption timestamps for kinetic subtitles
   - Lip-sync viseme sequences (`aa`, `ih`, `ou`, `ee`, `oh`)

3. **Micro-Call 2 — Shot & Asset Picker (`planner/llm_planner.py`)**  
   With timing locked, the LLM acts as a constrained **JSON Director**, choosing from fixed menus per beat:
   - **6 Shot Recipe Cards**
   - **8 Camera Moves**
   - **6 Character Poses**
   - **4 Physics Presets**
   - **8 SFX Cues**
   - A 1–2 word `prop_query` for visual props

4. **Guardrails & Fuzzy Asset Resolution (`planner/guardrails.py`, `planner/asset_matcher.py`)**  
   Before any frame is rendered, deterministic guardrails sanitize the plan:
   - Enforces anti-repeat pacing across consecutive beats
   - Validates eye-vs-skin color contrast ($\Delta E \ge 28$)
   - Fuzzy-matches every `prop_query` via `rapidfuzz` against `assets/catalog.json` (204 MIT Fluent Emoji Flat SVGs + 21 CC0 Quaternius 3D GLBs)

5. **Deterministic 2.5D GPU Render (`studio/`)**  
   Remotion 4 (`@remotion/three`, React 19, `@react-three/fiber` v9, `@dimforge/rapier3d-compat`, `@pixiv/three-vrm`) renders the complete **1080×1920 @ 24fps** frame sequence on your GPU (`--gl=angle`) with zero non-deterministic physics drift.

6. **FFmpeg Audio Mux (`capture/audio_mux.py`)**  
   FFmpeg mixes the Kokoro-82M narration track, `-14dB` sidechain-ducked BGM stem, and beat-locked SFX cues into the final H.264 MP4.

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.12+** (with `uv` or `venv` in `km/`)
- **Node.js 20+** (tested on `v24.13.0`)
- **FFmpeg** available on `PATH`
- **Ollama** running locally with `nemotron-3-nano:4b` (or `Qwen3.5-9B`)

### First-Time Setup

```powershell
# 1. Install Python dependencies
uv pip install --python "km/Scripts/python.exe" kokoro-onnx rapidfuzz soundfile playwright
& "km/Scripts/playwright.exe" install chromium

# 2. Fetch starter assets & build catalog.json
& "km/Scripts/python.exe" scripts/fetch_assets.py
& "km/Scripts/python.exe" scripts/index_assets.py

# 3. Install Studio dependencies & Remotion browser
cd studio
npm install
.\node_modules\.bin\remotion.cmd browser ensure
cd ..
```

### Generate a Video

```powershell
& "km/Scripts/python.exe" run.py `
  --topic "What if you could stop time for 10 seconds?" `
  --duration 60 `
  --out "output/output.mp4"
```

---

## 🛠️ CLI Reference

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--topic` | *(required)* | Topic or story prompt |
| `--duration` | `60` | Target duration in seconds |
| `--out` | `output/output.mp4` | Output MP4 file path |
| `--model` | `nemotron-3-nano:4b` | Local Ollama model tag |
| `--backend` | `ollama` | LLM backend (`ollama` or `openai_compat`) |
| `--accent` | `#FF003C` | Spot accent hex color |
| `--voice` | `af_heart` | Kokoro-82M voice ID |
| `--use-3d-vrm-hook` | `false` | Use `Seed-san.vrm` on the opening hook shot |

---

## 🧪 Verification & Tests

```powershell
# Run unit tests
& "km/Scripts/pytest.exe" tests/test_pipeline.py -v

# Run Playwright WebGL & 6-card QC verification
& "km/Scripts/python.exe" scripts/qa_verify.py
```

---

## 📄 Attribution & Licenses

All bundled assets (Fluent Emoji Flat SVGs, Quaternius 3D GLBs, `Seed-san.vrm`, SFX, BGM, and Kokoro-82M weights) are tracked with their respective licenses in [`assets/ATTRIBUTION.md`](assets/ATTRIBUTION.md).
