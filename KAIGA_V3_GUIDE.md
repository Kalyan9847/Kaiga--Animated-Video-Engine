# Kinetic Manga Engine "Kaiga" (絵画) v3 — Studio & MCP Guide

Kaiga v3 upgrades the repository into a **100% free-forever, 100% faceless, 100% copyright-safe 2.5D Papercraft Manga & Living Data Studio**, preserving your Neo-Kamishibai kozo-paper palette (`#F6F3EB`, `#1B1620`, `#FF003C`) across both **short-form (`9:16`)** and **long-form up to 12 minutes (`16:9`)**.

## Quick Commands

### 1. Render a Full Episode Bundle (`16:9` + `9:16` Shorts + 3 Thumbnails + LinkedIn PDF + Playable HTML Sandbox)
```powershell
& "km/Scripts/python.exe" run_v3.py build `
  --spec my_episode_v3.json `
  --voice-mode kokoro_mode_b `
  --bundle-all `
  --out output/my_episode/
```

### 2. Switch Any Episode to Mode A (Your Own Real Voice — Zero Cloning Artifacts)
```powershell
# Optional: record directly using the built-in local Beat Teleprompter
& "km/Scripts/python.exe" run_v3.py record --spec my_episode_v3.json

# Or drop any phone/mic recording (.m4a / .wav / .mp3) -> DeepFilterNet3 + Pedalboard -> 30fps Prosody Sync
& "km/Scripts/python.exe" run_v3.py build `
  --spec my_episode_v3.json `
  --voice-mode human_mode_a `
  --voice-audio assets/tts/my_voice.m4a `
  --bundle-all `
  --out output/my_episode_real_voice/
```

### 3. Voice-Memo-First Mode (For You or B2B Clients)
```powershell
& "km/Scripts/python.exe" run_v3.py from-memo `
  --voice-audio client_memo.m4a `
  --niche b2b_client_studio `
  --brand profiles/brands/client_b2b_template.json `
  --data-csv client_metrics.csv `
  --bundle-all `
  --out output/client_deliverable/
```

### 4. Local LLM Auto-Director (Ollama `mimo-v2.6:latest` or Groq `openai/gpt-oss-120b`)
```powershell
# Local Ollama (requires `ollama serve`)
& "km/Scripts/python.exe" run_v3.py build --topic "Why SaaS Churn Collapses Cash Runway" --sec-ticker NVDA --duration 300 --backend ollama --model mimo-v2.6:latest --bundle-all

# Groq API (when GROQ_API_KEY is set)
& "km/Scripts/python.exe" run_v3.py build --topic "Why SaaS Churn Collapses Cash Runway" --backend groq --model openai/gpt-oss-120b --bundle-all
```

## Connect ChatGPT Windows Desktop App / Codex / Antigravity as Frontier Brain

### Option A — Unified ChatGPT Desktop App (**Codex / Work Mode**) or Codex CLI (Recommended, Zero Tunnels)
OpenAI's Windows desktop app (Codex / Work mode) and Codex CLI read local `stdio` MCP servers from `%USERPROFILE%\.codex\config.toml` (e.g. `C:\Users\<YourName>\.codex\config.toml`). Add:

```toml
[mcp_servers.kaiga]
command = "D:/Unique Projects/Kinetic Manga Engine/km/Scripts/python.exe"
args = ["D:/Unique Projects/Kinetic Manga Engine/kme_mcp/server.py"]
startup_timeout_sec = 30
tool_timeout_sec = 600
```

Then open `d:\Unique Projects\Kinetic Manga Engine` inside the Codex/Work workspace tab in the desktop app and ask it to direct and compile an episode via Kaiga's MCP tools.

### Option B — Standard **Chat** Tab inside ChatGPT Desktop App or `chatgpt.com` (Developer Mode HTTPS Tunnel)
ChatGPT's standard **Chat** surface requires a public HTTPS **Streamable HTTP** endpoint (`/mcp`) rather than a local `stdio` subprocess (requires Developer Mode on an eligible paid plan):

1. Start Kaiga's Streamable HTTP server in PowerShell:
   ```powershell
   & "km/Scripts/python.exe" kme_mcp/server.py --transport streamable-http --port 8766 --tunneled
   ```
2. Expose port `8766` with an HTTPS tunnel (e.g. Cloudflare Quick Tunnel or ngrok) in a second terminal:
   ```powershell
   cloudflared tunnel --url http://127.0.0.1:8766
   ```
3. In ChatGPT Desktop / Web: open **Settings -> Apps / Connectors -> Advanced -> Developer Mode** (enable it), click **Create / Add custom MCP server**, and enter the `https://...` tunnel URL ending with `/mcp` (Authentication: None).

### Option C — Zero-Setup Copy-Paste (Works on Any ChatGPT Account, Including Free)
If your ChatGPT plan does not show Developer Mode or Codex, ask ChatGPT to author a cohesive `VideoSpecV3` JSON following [kaiga_kozo_classic.json](profiles/brands/kaiga_kozo_classic.json) + `kme://v3/schema` (via `engine/schema_v3.py`), save it as `output/my_episode.json`, and run:
```powershell
& "km/Scripts/python.exe" run_v3.py build --spec output/my_episode.json --bundle-all --out output/my_episode/
```

### Other MCP Clients (Antigravity / Claude Code / Cursor)
```json
{
  "mcpServers": {
    "kinetic-manga-engine-kaiga": {
      "command": "D:\\Unique Projects\\Kinetic Manga Engine\\km\\Scripts\\python.exe",
      "args": ["D:\\Unique Projects\\Kinetic Manga Engine\\kme_mcp\\server.py"]
    }
  }
}
```
Exposed v3 MCP Resources: `kme://v3/niches`, `kme://v3/brands`, `kme://v3/schema`  
Exposed v3 MCP Tools: `fetch_public_domain_data`, `get_simulation_template`, `master_voice_mode_a`, `validate_and_save_v3_spec`, `plan_v3_from_voice_memo`, `compile_v3_episode`, `audit_v3_provenance_qc`.
