# Kinetic Manga Engine

A local, zero-cost, deterministic **Python + Remotion 4 + React Three Fiber + Rapier** engine that turns a topic prompt into a **1080×1920 (9:16), 24fps H.264 MP4** animated short in **Neo-Kamishibai "Paper-Cut Manga"** style—with **zero Blender** and **zero user-supplied character images**.

---

## How It Works

The engine separates **Build Time** (deterministic React/Three.js/GLSL/FFmpeg code) from **Runtime** (a small local LLM acting strictly as a JSON Director):

1. **Micro-Call 1 — Script & Character Palette (`planner/llm_planner.py`):**  
   Your local Ollama model (default: `nemotron-3-nano:4b`) writes 10–12 short beats (`narration`, `impact_word`, `emotion`) and selects the character's palette, hair style, and outfit style.
2. **Offline Kokoro-82M TTS & Timing Lock (`planner/audio_lock.py`):**  
   Synthesizes each beat locally via `kokoro-onnx` (`kokoro-v1.0.onnx` + `voices-v1.0.bin`) and locks exact 24fps `start_frame`, `end_frame`, `impact_word_frame`, word-level caption timestamps, and lip-sync visemes (`aa`, `ih`, `ou`, `ee`, `oh`).
3. **Micro-Call 2 — Shot & Asset Picker (`planner/llm_planner.py`):**  
   The LLM selects from fixed menus per beat: 6 Shot Recipe Cards, 8 Camera Moves, 6 Poses, 4 Physics Presets, 8 SFX Cues, and a 1–2 word `prop_query`.
4. **Guardrails & Asset Resolution (`planner/guardrails.py`, `planner/asset_matcher.py`):**  
   Enforces anti-repeat pacing, eye-vs-skin contrast ($\Delta E \ge 28$), and fuzzy-matches `prop_query` via `rapidfuzz` against `assets/catalog.json`.
5. **Deterministic 2.5D Render (`studio/`):**  
   Remotion 4 (`@remotion/three`, React 19, `@react-three/fiber` v9, `@dimforge/rapier3d-compat`, `@pixiv/three-vrm`) renders the 1080×1920 @ 24fps frame sequence on your GPU (`--gl=angle`).
6. **FFmpeg Audio Mux (`capture/audio_mux.py`):**  
   Combines narration, `-14dB` sidechain-ducked BGM, and beat-locked SFX into the final MP4.

---

## Project Structure

```text
Kinetic Manga Engine/
├── run.py                      # Single-command CLI entrypoint
├── pyproject.toml              # Python project metadata
├── assets/
│   ├── catalog.json            # Semantic index of all local assets
│   ├── ATTRIBUTION.md          # License & credit ledger
│   ├── svg_props/              # 204 MIT Microsoft Fluent Emoji Flat SVGs
│   ├── glb_props/              # 21 CC0 Quaternius 3D props & animals
│   ├── vrm_optional/           # Seed-san.vrm (VRM Public License 1.0)
│   ├── bgm/                    # 3 looping BGM stems (action, moody, explainer)
│   ├── sfx/                    # 8 CC0/Mixkit SFX cues (slash, whip, impact_bass, etc.)
│   └── tts/                    # Kokoro-82M v1.0 ONNX + voices-v1.0.bin
├── planner/
│   ├── schema.py               # Strict Pydantic v2 schemas & enums
│   ├── llm_planner.py          # 2-pass Ollama / OpenAI-compat planner
│   ├── guardrails.py           # Pacing, contrast, and palette sanitizer
│   ├── asset_matcher.py        # rapidfuzz resolver for catalog.json
│   └── audio_lock.py           # Beat-by-beat Kokoro-82M timing lock
├── studio/
│   ├── remotion.config.ts      # Chromium ANGLE GPU renderer config
│   ├── src/
│   │   ├── Root.tsx            # Dynamic 1080x1920 @ 24fps composition
│   │   ├── styles/StyleBible.ts # Locked Style A: Neo-Kamishibai tokens
│   │   ├── characters/
│   │   │   ├── Anime2DRig.tsx  # Primary 2D modular anime standee (12fps on twos)
│   │   │   └── VRMRuntimeRig.tsx # Optional 3D VRM runtime loader
│   │   ├── stage/
│   │   │   ├── PaperStage.tsx  # 4-plane kozo-paper 3D diorama
│   │   │   ├── PropLayer.tsx   # Cut-paper SVG & cel/PBR 3D GLB props
│   │   │   ├── PhysicsStage.tsx # Pre-baked deterministic Rapier physics
│   │   │   ├── CameraRig.tsx   # 8 shot-director 24fps camera moves
│   │   │   ├── FXLayer.tsx     # Whip-pan streaks, slash arc, impact flash, speed lines
│   │   │   └── MangaOverlay.tsx # Katakana SFX slams & word-locked subtitles
│   │   └── shot_cards/         # 6 reusable Remotion Shot Recipe Cards
├── capture/
│   └── audio_mux.py            # FFmpeg sidechain BGM ducking & SFX mixer
├── scripts/
│   ├── fetch_assets.py         # Downloads starter SVGs, GLBs, VRM, SFX & BGM
│   ├── index_assets.py         # Builds assets/catalog.json & syncs studio/public/
│   ├── stress_test_llm.py      # 5x small-LLM determinism test
│   └── qa_verify.py            # Playwright WebGL & 6-card QC verification
└── tests/
    └── test_pipeline.py        # Pytest unit test suite
```

---

## Quick Start

### Prerequisites
- **Python 3.12+** (with `uv` or `venv` in `km/`)
- **Node.js 20+** (tested on `v24.13.0`)
- **FFmpeg** on `PATH`
- **Ollama** running locally with `nemotron-3-nano:4b` (or `Qwen3.5-9B`)

### Setup (First Time)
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
  --out "output/time_stop.mp4"
```

### Common CLI Options
| Flag | Default | Description |
| :--- | :--- | :--- |
| `--topic` | *(required)* | Topic or story prompt |
| `--duration` | `60` | Target duration in seconds |
| `--out` | `output/output.mp4` | Output MP4 path |
| `--model` | `nemotron-3-nano:4b` | Local Ollama model tag |
| `--backend` | `ollama` | `ollama` or `openai_compat` |
| `--accent` | `#FF003C` | Spot accent hex color |
| `--voice` | `af_heart` | Kokoro-82M voice ID |
| `--use-3d-vrm-hook` | `false` | Use `Seed-san.vrm` on the opening hook shot |

---

## Verification & Tests

```powershell
# Run unit tests
& "km/Scripts/pytest.exe" tests/test_pipeline.py -v

# Run Playwright WebGL QA
& "km/Scripts/python.exe" scripts/qa_verify.py
```
