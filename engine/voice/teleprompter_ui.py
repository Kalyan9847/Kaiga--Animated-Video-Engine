"""Lightweight local browser teleprompter & lossless WAV recorder for Mode A human voice capture."""

from __future__ import annotations

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

TELEPROMPTER_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Kaiga v3 — Local Beat Teleprompter</title>
<style>
  body { margin: 0; font-family: "Segoe UI", sans-serif; background: #F6F3EB; color: #1B1620; }
  header { padding: 16px 28px; border-bottom: 4px solid #1B1620; background: #EAE3D2; display: flex; justify-content: space-between; align-items: center; }
  h1 { margin: 0; font-size: 20px; letter-spacing: 1px; }
  .badge { background: #FF003C; color: #FCFBF7; padding: 4px 10px; font-weight: 800; border: 2px solid #1B1620; }
  main { max-width: 920px; margin: 24px auto; padding: 0 20px; }
  .card { background: #FCFBF7; border: 3px solid #1B1620; box-shadow: 6px 6px 0 #C9C0AE; padding: 24px; margin-bottom: 20px; }
  .script { font-size: 28px; line-height: 1.45; font-weight: 600; margin: 18px 0; }
  .meta { font-size: 13px; text-transform: uppercase; letter-spacing: 1px; color: #555; }
  .controls { display: flex; gap: 12px; flex-wrap: wrap; align-items: center; }
  button { padding: 10px 18px; font-weight: 800; border: 3px solid #1B1620; cursor: pointer; background: #EAE3D2; color: #1B1620; }
  button.primary { background: #FF003C; color: #FCFBF7; }
  button.ok { background: #0F766E; color: #FCFBF7; }
  #meterWrap { width: 220px; height: 18px; border: 2px solid #1B1620; background: #EAE3D2; }
  #meterBar { height: 100%; width: 0%; background: #0F766E; transition: width 40ms linear; }
  .status { margin-top: 12px; font-weight: 700; }
</style>
</head>
<body>
<header>
  <h1>絵画 KAIGA STUDIO — MODE A TELEPROMPTER</h1>
  <span class="badge">100% LOCAL · 48kHz WAV</span>
</header>
<main>
  <div class="card">
    <div class="meta" id="beatMeta">Loading beats...</div>
    <div class="script" id="beatText"></div>
    <div class="controls">
      <button id="prevBtn">◀ Prev</button>
      <button id="recBtn" class="primary">● Record Take</button>
      <button id="stopBtn" disabled>■ Stop & Save WAV</button>
      <button id="nextBtn">Next ▶</button>
      <div id="meterWrap"><div id="meterBar"></div></div>
    </div>
    <div class="status" id="statusMsg">Ready. Click Record Take and speak naturally.</div>
  </div>
</main>
<script>
let beats = [];
let idx = 0;
let mediaStream = null;
let audioCtx = null;
let processor = null;
let recordedChunks = [];

function renderBeat() {
  if (!beats.length) return;
  const b = beats[idx];
  document.getElementById('beatMeta').textContent = `Beat ${idx + 1}/${beats.length} · ${b.role} · Target pace: ${b.target_pace}`;
  document.getElementById('beatText').textContent = b.narration.replace(/\\[\\[([^\\|\\]]+)\\|[^\\]]+\\]\\]/g, '$1');
}

function encodeWav(samples, sampleRate) {
  const buf = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buf);
  const writeStr = (o, s) => { for (let i = 0; i < s.length; i++) view.setUint8(o + i, s.charCodeAt(i)); };
  writeStr(0, 'RIFF'); view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, 'WAVE'); writeStr(12, 'fmt '); view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true); view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  writeStr(36, 'data'); view.setUint32(40, samples.length * 2, true);
  let offset = 44;
  for (let i = 0; i < samples.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
  }
  return new Blob([buf], { type: 'audio/wav' });
}

document.getElementById('prevBtn').onclick = () => { if (idx > 0) { idx--; renderBeat(); } };
document.getElementById('nextBtn').onclick = () => { if (idx < beats.length - 1) { idx++; renderBeat(); } };

document.getElementById('recBtn').onclick = async () => {
  mediaStream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  audioCtx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 48000 });
  const src = audioCtx.createMediaStreamSource(mediaStream);
  processor = audioCtx.createScriptProcessor(4096, 1, 1);
  recordedChunks = [];
  processor.onaudioprocess = (e) => {
    const ch = e.inputBuffer.getChannelData(0);
    recordedChunks.push(new Float32Array(ch));
    let sum = 0; for (let i = 0; i < ch.length; i++) sum += ch[i] * ch[i];
    const rms = Math.sqrt(sum / ch.length);
    document.getElementById('meterBar').style.width = `${Math.min(100, rms * 320)}%`;
  };
  src.connect(processor);
  processor.connect(audioCtx.destination);
  document.getElementById('recBtn').disabled = true;
  document.getElementById('stopBtn').disabled = false;
  document.getElementById('statusMsg').textContent = 'Recording lossless 48kHz audio...';
};

document.getElementById('stopBtn').onclick = async () => {
  if (processor) processor.disconnect();
  if (mediaStream) mediaStream.getTracks().forEach(t => t.stop());
  const sr = audioCtx ? audioCtx.sampleRate : 48000;
  if (audioCtx) await audioCtx.close();
  const totalLen = recordedChunks.reduce((acc, a) => acc + a.length, 0);
  const merged = new Float32Array(totalLen);
  let pos = 0; for (const c of recordedChunks) { merged.set(c, pos); pos += c.length; }
  const wavBlob = encodeWav(merged, sr);
  const b = beats[idx] || { beat_id: 0 };
  const resp = await fetch(`/api/upload_take?beat_id=${b.beat_id}`, { method: 'POST', body: wavBlob });
  const info = await resp.json();
  document.getElementById('recBtn').disabled = false;
  document.getElementById('stopBtn').disabled = true;
  document.getElementById('statusMsg').textContent = `Saved: ${info.saved_path}`;
};

fetch('/api/beats').then(r => r.json()).then(d => { beats = d.beats || []; renderBeat(); });
</script>
</body>
</html>
"""


def run_teleprompter_server(
    beats: list[dict],
    out_dir: Path,
    *,
    port: int = 8765,
    open_browser: bool = True,
) -> None:
    """Starts the local Kaiga Mode A teleprompter & WAV recorder UI."""
    out_dir.mkdir(parents=True, exist_ok=True)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/beats":
                payload = json.dumps({"beats": beats}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(TELEPROMPTER_HTML.encode("utf-8"))

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/upload_take":
                length = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(length)
                qs = parsed.query or ""
                bid = "0"
                for part in qs.split("&"):
                    if part.startswith("beat_id="):
                        bid = part.split("=", 1)[1]
                fname = f"take_beat_{int(bid):02d}.wav" if bid.isdigit() and int(bid) > 0 else "take_full.wav"
                dest = out_dir / fname
                dest.write_bytes(body)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True, "saved_path": str(dest)}).encode("utf-8"))
                return
            self.send_response(404)
            self.end_headers()

    srv = HTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"Kaiga Mode A Teleprompter running at {url} -> saving WAVs to {out_dir}")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()
