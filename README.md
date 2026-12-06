<div align="center">

# 🎬 Kinetic Manga Engine v2

**A 100% local, zero-cost, AI-pluggable video factory that turns any prompt—or any AI's JSON spec—into a broadcast-ready 1080×1920 (9:16), 24fps H.264 short.**

*12 Hosts & Matched Voices • 7 Themes • 16 Environments • 10 Custom BGM Tracks • Built-in MCP Server*

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Remotion 4](https://img.shields.io/badge/Remotion-4.0-0B84F3?style=for-the-badge&logo=react&logoColor=white)](https://www.remotion.dev/)
[![React Three Fiber](https://img.shields.io/badge/React_Three_Fiber-v9-000000?style=for-the-badge&logo=threedotjs&logoColor=white)](https://docs.pmnd.rs/react-three-fiber)
[![Kokoro-82M](https://img.shields.io/badge/TTS-Kokoro--82M_ONNX-FF6F00?style=for-the-badge)](https://huggingface.co/hexgrad/Kokoro-82M)
[![MCP Ready](https://img.shields.io/badge/MCP-Stdio_Server-7C3AED?style=for-the-badge)](#plug-in-any-ai-mcp--adapter-mode)
[![Local First](https://img.shields.io/badge/100%25_Local-Zero_Cost-00C853?style=for-the-badge)](#quick-start)

[Why v2?](#-why-kinetic-manga-engine-v2) • [How It Works](#-how-it-works) • [Quick Start](#-quick-start) • [Plug In Any AI](#-plug-in-any-ai-mcp--adapter-mode) • [CLI Reference](#-cli-reference) • [Tests](#-verification--tests)

</div>

---

## 🚀 Why Kinetic Manga Engine v2?

Most automated video scripts look and sound like the exact same template on repeat. **Kinetic Manga Engine v2** is built as a **flexible, AI-pluggable rendering adapter** designed for original, high-retention, YouTube-compliant vertical videos:

- **Every Video Feels Fresh (Anti-Repeat Ledger):** Automatically rotates across **12 distinct articulated 2.5D hosts** paired with **gender-coherent Kokoro voice blends** (plus optional **Qwen3-TTS voice cloning**), **7 visual themes**, **16 dynamic procedural backgrounds**, and **10 original programmatic BGM tracks** with bar-aligned section offsets.
- **Real Character Motion:** Hierarchical 2-bone IK arms (`Articulated25DRig`), **12 contextual gestures**, **9 emotions**, **5 eye styles**, gaze tracking, natural blinking, and phoneme-locked lip-sync (`aa`, `ih`, `ou`, `ee`, `oh`).
- **Conversational Script & Linter:** Two-pass scriptwriter tuned for lightweight local LLMs (`nemotron-3-nano:4b` default or `phi4-mini:3.8b`) with `[[spoken|display]]` span alignment (`"sixty to ninety"` spoken -> `"60-90"` on screen), contraction polish, and zero leaked stage directions.
- **Broadcast-Calibrated Audio:** Local **48 kHz AAC** mastering, two-pass `-14 LUFS` loudness normalization, sidechain-ducked BGM, **25 SFX** cues, and optional `--dual-audio` (`*_nobgm.mp4` stem export).
- **Automated QC & Sidecars:** Every render outputs `.qc.json`, `.srt` captions, and `.CREDITS.md` attribution—checking resolution, loudness, black/flash frames, uniqueness, and brief coverage.

---

## ⚙️ How It Works

```text
  Topic + Brief (Ollama 4B)  ──┐
  External AI (--spec JSON)  ──┼──▶ VideoSpecV2 ──▶ TTS + 24fps Frame/Viseme Lock
  MCP Client (kme_mcp/server)──┘                        │
                                                        ▼
    MP4 + *_nobgm.mp4 + .srt + .qc.json ◀── 48kHz FFmpeg Mux ◀── Remotion 4 + R3F WebGL
```

1. **Cast & Theme Selection (`engine/characters/`, `engine/themes.py`, `engine/qa/uniqueness_ledger.py`)**  
   Picks a host persona, signature voice, visual theme, and BGM track/section tailored to your topic and channel profile (`human_glitches` or `general_open`), avoiding recent repeats logged in `output/.kme_history.json`.
2. **2-Pass Scriptwriter & Scene Stager (`engine/script/`)**  
   Drafts a multi-beat narrative arc, lints out robotic phrasing and stopwords, grounds props semantically against `assets/catalog.json` (**204** Fluent Emoji SVGs + **23** Quaternius 3D GLBs), and adds `MotionGraphicPrimitive` cards (`progress_meter`, `stat_counter`, `split_compare`, `timeline_bar`, `bullet_checklist`, `callout_card`).
3. **Audio & Frame Lock (`planner/audio_lock.py`)**  
   Synthesizes narration locally via **Kokoro-82M** or **Qwen3-TTS**, locking exact 24 fps beat boundaries, word highlight timings, and lip-sync visemes.
4. **Composable 2.5D GPU Render (`studio/`)**  
   Remotion 4 (`@remotion/three`, React 19, `@react-three/fiber` v9, `@dimforge/rapier3d-compat`) renders 1080×1920 frames via `--gl=angle`.
5. **48 kHz Mastering & QC Gate (`capture/audio_mux.py`, `engine/qa/qc_gate.py`)**  
   Muxes narration, calibrated SFX, and ducked BGM at `-14 LUFS`, then audits the final MP4.

---

## ⚡ Quick Start

### Prerequisites
- **Python 3.12+** (venv in `km/`)
- **Node.js 20+**
- **FFmpeg** on `PATH`
- **Ollama** running locally with `nemotron-3-nano:4b` (default) or `phi4-mini:3.8b`

### Generate Your First Video

```powershell
# Health / Habit Explainer (auto-rotates hosts, themes & BGM via human_glitches profile)
& "km/Scripts/python.exe" run.py `
  --topic "Why One Nostril Always Clogs at Night" `
  --brief "Hook: you lie down to sleep and one nostril blocks up. Science: the nasal cycle alternates blood flow every few hours, and lying sideways pools blood in the lower side. Fix: switch sides or elevate your head slightly." `
  --profile human_glitches `
  --dual-audio `
  --out "output/nasal_cycle.mp4"

# Open Topic Mode (switches visual style, host & music freely)
& "km/Scripts/python.exe" run.py `
  --topic "Why Suspension Bridges Sway in the Wind" `
  --profile general_open `
  --out "output/bridges_sway.mp4"
```

---

## 🔌 Plug In Any AI (MCP & Adapter Mode)

Use **any external AI** (Claude Desktop, Antigravity, Cortex, Cursor, etc.) as the director while this engine handles voice, animation, rendering, and mastering:

### Option A: Local MCP Server (`stdio`)
Add to your AI client's MCP configuration:

```json
{
  "mcpServers": {
    "kinetic-manga-engine": {
      "command": "D:\\Unique Projects\\Kinetic Manga Engine\\km\\Scripts\\python.exe",
      "args": ["D:\\Unique Projects\\Kinetic Manga Engine\\kme_mcp\\server.py"]
    }
  }
}
```

**Exposed Resources:** `kme://catalog/themes`, `kme://catalog/voices`, `kme://catalog/bgm`, `kme://catalog/environments`, `kme://catalog/props`  
**Exposed Tools:** `cast_persona_and_voice`, `draft_conversational_script`, `compose_scene_graph`, `source_sfx`, `compile_and_lock`, `render_contact_sheet`, `render_final_video`, `audit_video_qc`

### Option B: Direct JSON Adapter (`--spec`)
Have any AI output a `VideoSpecV2` JSON file and render it deterministically with zero local LLM calls:

```powershell
& "km/Scripts/python.exe" run.py --spec my_video_spec.json --dual-audio --out "output/custom_ai.mp4"
```

---

## 🛠️ CLI Reference

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--topic` | `""` | Topic or story prompt (optional when `--spec` is passed) |
| `--brief` / `--brief-file` | `None` | Key facts, structure, or markdown brief file |
| `--spec` | `None` | Path to a `VideoSpecV2` JSON file (Adapter Mode) |
| `--profile` | `None` | Channel profile (`human_glitches`, `general_open`, or custom JSON path) |
| `--theme` | `None` | Override theme (`editorial_cream`, `dark_chalkboard`, `neon_lab`, `watercolor_studio`, `retro_cel_80s`, `blueprint_tech`, `kamishibai_paper`) |
| `--persona` | `None` | Override host (`dr_milo`, `sora_host`, `prof_clara`, `leo_maker`, `nadia_lab`, `maya_cafe`, `devon_tech`, `kai_cosmos`, etc.) |
| `--bgm` | `None` | Override BGM track ID from `assets/bgm/bgm_manifest.json` |
| `--duration` | `45` | Target duration in seconds |
| `--model` | `nemotron-3-nano:4b` | Lightweight local Ollama model (`nemotron-3-nano:4b` or `phi4-mini:3.8b`) |
| `--backend` | `ollama` | LLM backend (`ollama` or `openai_compat`) |
| `--voice` | `None` | Kokoro voice ID or blend override (e.g. `am_michael:0.7,bm_daniel:0.3`) |
| `--tts-engine` | `kokoro` | TTS backend (`kokoro`, `qwen3`, `qwen3-tts`) |
| `--ref-audio` / `--ref-text` | `None` | Reference audio & transcript for Qwen3 voice cloning |
| `--dual-audio` | `false` | Export an extra `*_nobgm.mp4` (voice + SFX only) |
| `--preview-only` | `false` | Render a per-beat contact sheet PNG only |
| `--rebuild-bundle` | `false` | Force rebuild of `studio/build/` |
| `--out` | `output/short.mp4` | Output MP4 path |

---

## 🧪 Verification & Tests

```powershell
# Run full v1 + v2 unit & contract test suite
& "km/Scripts/pytest.exe" tests/ -v

# Run Playwright headless WebGL & console-error QA
& "km/Scripts/python.exe" scripts/qa_verify.py
```

---

## 📄 Attribution & Licenses

All bundled assets (Fluent Emoji Flat SVGs, Quaternius 3D GLBs, `Seed-san.vrm`, procedural SFX/BGM stems, and Kokoro-82M weights) are tracked in [`assets/ATTRIBUTION.md`](assets/ATTRIBUTION.md), and every rendered video generates a matching `*.CREDITS.md` ledger.
