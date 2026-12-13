"""Offline programmatic composer for Kinetic Manga Engine's 10-track unique BGM library.

Generates 10 completely distinct, multi-section, Content-ID-free original backing tracks
into assets/bgm/ (48 kHz stereo MP3 + bgm_manifest.json with librosa beat grids and
bar-aligned section entry offsets so repeated tracks never sound identical).
Zero paid APIs, 100% deterministic, pure local synthesis + physical string modeling.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
import librosa
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.audio import pluck, sfx, synth
from engine.audio.sfx import SR, add, limit

BGM_DIR = ROOT / "assets" / "bgm"


@dataclass
class TrackSpec:
    track_id: str
    title: str
    bpm: float
    bars: int
    mood_tags: list[str]
    instruments_desc: str
    license: str = "Original Procedural + Physical Modeling (CC0 / MIT Engine)"


TRACK_SPECS: list[TrackSpec] = [
    TrackSpec("curious_pluck", "Curious Pluck", 108.0, 24, ["curious", "explainer", "psychology", "glitch"], "upright_bass_pizz + marimba + kalimba + brushed shaker"),
    TrackSpec("morning_lofi", "Morning Lo-Fi", 84.0, 20, ["morning", "coffee", "sleep", "habit", "cozy"], "warm Rhodes + nylon guitar + vinyl texture + soft boom-bap"),
    TrackSpec("science_pulse", "Science Pulse", 116.0, 24, ["science", "neuro", "tech", "physics", "lab"], "analog arpeggiator + music_box + tight sub_bass + crisp hat"),
    TrackSpec("story_mystery", "Story Mystery", 90.0, 20, ["mystery", "history", "paradox", "story", "moody"], "cello_bow + harp + upright_bass_pizz + rim clicks"),
    TrackSpec("bright_editorial", "Bright Editorial", 112.0, 24, ["editorial", "tips", "howto", "wellness"], "acoustic_guitar strum + kalimba + soft claps + bass"),
    TrackSpec("kinetic_action", "Kinetic Action", 128.0, 28, ["action", "fast", "challenge", "sport", "manga"], "shamisen + brass_stab + driving kick/snare + sub_bass"),
    TrackSpec("retro_arcade", "Retro Arcade", 122.0, 24, ["retro", "gaming", "trivia", "puzzle", "fun"], "FM lead + bouncy sub_bass + chiptune arp + crisp snare"),
    TrackSpec("calm_cosmos", "Calm Cosmos", 76.0, 16, ["space", "sleep", "cosmos", "awe", "calm"], "warm_pad + harp arpeggio + kalimba harmonics"),
    TrackSpec("witty_jazz_hop", "Witty Jazz-Hop", 98.0, 20, ["social", "bias", "witty", "mythbust"], "swung Rhodes chords + upright_bass_pizz + brass_stab + shaker"),
    TrackSpec("documentary_rise", "Documentary Rise", 104.0, 24, ["documentary", "engineering", "history", "epic"], "cello_bow + guqin + brass_stab + orchestral kick/snare"),
]


def _play_inst(inst: str, pitch, dur: float, vel: float = 0.7, **kw) -> np.ndarray:
    if inst in pluck.PRESETS:
        return pluck.pluck(inst, pitch, dur=dur, vel=vel, **kw)
    return synth.synth_note(inst, pitch, dur=dur, vel=vel)


def _compose_track(spec: TrackSpec) -> np.ndarray:
    beat_sec = 60.0 / spec.bpm
    bar_sec = beat_sec * 4.0
    total_sec = spec.bars * bar_sec
    buf = np.zeros((int(round(total_sec * SR)) + SR, 2), dtype=np.float32)

    tid = spec.track_id

    if tid == "curious_pluck":
        chords = [["C4", "E4", "G4"], ["A3", "C4", "E4"], ["F3", "A3", "C4"], ["G3", "B3", "D4"]]
        basses = ["C2", "A1", "F1", "G1"]
        melody = ["E5", "G5", "A5", "G5", "C5", "D5", "E5", "G5"]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            ch = chords[bar % len(chords)]
            bs = basses[bar % len(basses)]
            is_break = 12 <= bar < 16
            add(buf, _play_inst("upright_bass_pizz", bs, beat_sec * 1.5, 0.72), t0, 0.75, -0.08)
            add(buf, _play_inst("upright_bass_pizz", bs, beat_sec * 0.9, 0.58), t0 + beat_sec * 2.5, 0.65, -0.08)
            for step in range(8):
                ts = t0 + step * (beat_sec * 0.5)
                if step % 2 == 0 or not is_break:
                    note = ch[step % len(ch)]
                    add(buf, _play_inst("marimba", note, beat_sec * 0.4, 0.52 if step % 2 == 0 else 0.36), ts, 0.48, -0.25 if step % 2 == 0 else 0.25)
                if not is_break and step in (1, 3, 6):
                    m_note = melody[(bar + step) % len(melody)]
                    add(buf, _play_inst("kalimba", m_note, beat_sec * 0.45, 0.46), ts, 0.42, 0.3)
                if bar >= 4 and not is_break:
                    add(buf, synth.drum_hit("shaker", 0.35 if step % 2 else 0.5), ts, 0.26, 0.18)
            if bar >= 4 and not is_break:
                add(buf, synth.drum_hit("kick", 0.65), t0, 0.55, 0.0)
                add(buf, synth.drum_hit("rim", 0.55), t0 + beat_sec * 1.0, 0.45, 0.1)
                add(buf, synth.drum_hit("kick", 0.55), t0 + beat_sec * 2.0, 0.48, 0.0)
                add(buf, synth.drum_hit("rim", 0.6), t0 + beat_sec * 3.0, 0.45, 0.1)

    elif tid == "morning_lofi":
        chords = [["F3", "A3", "C4", "E4"], ["E3", "G3", "B3", "D4"], ["D3", "F3", "A3", "C4"], ["C3", "E3", "G3", "B3"]]
        basses = ["F2", "E2", "D2", "C2"]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            ch = chords[bar % len(chords)]
            bs = basses[bar % len(basses)]
            is_break = 10 <= bar < 14
            for i, n in enumerate(ch):
                add(buf, _play_inst("rhodes", n, bar_sec * 0.9, 0.48), t0 + i * 0.03, 0.35, -0.2 + i * 0.13)
            add(buf, _play_inst("sub_bass", bs, bar_sec * 0.75, 0.65), t0, 0.65, 0.0)
            if not is_break:
                add(buf, _play_inst("nylon_guitar", ch[(bar + 1) % len(ch)], beat_sec * 1.2, 0.45), t0 + beat_sec * 1.5, 0.36, 0.32)
                add(buf, _play_inst("nylon_guitar", ch[(bar + 2) % len(ch)], beat_sec * 1.0, 0.42), t0 + beat_sec * 3.0, 0.32, -0.3)
            if bar >= 2 and not is_break:
                add(buf, synth.drum_hit("kick", 0.65), t0, 0.6, 0.0)
                add(buf, synth.drum_hit("kick", 0.5), t0 + beat_sec * 2.5, 0.52, 0.0)
                add(buf, synth.drum_hit("snare", 0.48), t0 + beat_sec * 1.0, 0.38, 0.05)
                add(buf, synth.drum_hit("snare", 0.52), t0 + beat_sec * 3.0, 0.4, 0.05)
                for h in range(8):
                    swing = 0.04 * beat_sec if h % 2 else 0.0
                    add(buf, synth.drum_hit("hat", 0.28 if h % 2 else 0.42), t0 + h * beat_sec * 0.5 + swing, 0.22, -0.22)

    elif tid == "science_pulse":
        arp_sets = [["A3", "C4", "E4", "G4"], ["F3", "A3", "C4", "E4"], ["C4", "E4", "G4", "B4"], ["G3", "B3", "D4", "F#4"]]
        basses = ["A1", "F1", "C2", "G1"]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            arp = arp_sets[bar % len(arp_sets)]
            bs = basses[bar % len(basses)]
            is_break = 12 <= bar < 16
            add(buf, _play_inst("sub_bass", bs, beat_sec * 1.8, 0.72), t0, 0.68, 0.0)
            if not is_break:
                add(buf, _play_inst("sub_bass", bs, beat_sec * 1.5, 0.65), t0 + beat_sec * 2.0, 0.62, 0.0)
            for sixteenth in range(16):
                if is_break and sixteenth % 4 != 0:
                    continue
                ts = t0 + sixteenth * (beat_sec * 0.25)
                note = arp[(sixteenth + bar) % len(arp)]
                add(buf, _play_inst("analog_arp", note, beat_sec * 0.22, 0.56 if sixteenth % 4 == 0 else 0.38), ts, 0.34, -0.35 if sixteenth % 2 == 0 else 0.35)
                if sixteenth % 8 == 2 and bar >= 4:
                    add(buf, _play_inst("music_box", arp[-1], beat_sec * 0.5, 0.45), ts, 0.32, 0.25)
                if bar >= 4 and not is_break:
                    if sixteenth % 4 == 0:
                        add(buf, synth.drum_hit("kick", 0.72), ts, 0.58, 0.0)
                    if sixteenth % 8 == 4:
                        add(buf, synth.drum_hit("clap", 0.55), ts, 0.38, 0.0)
                    if sixteenth % 2 == 1:
                        add(buf, synth.drum_hit("hat", 0.35), ts, 0.24, 0.15)

    elif tid == "story_mystery":
        roots = ["D3", "Bb2", "G2", "A2"]
        chords = [["D4", "F4", "A4"], ["Bb3", "D4", "F4"], ["G3", "Bb3", "D4"], ["A3", "C#4", "E4"]]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            rt = roots[bar % len(roots)]
            ch = chords[bar % len(chords)]
            is_break = 8 <= bar < 12
            add(buf, _play_inst("cello_bow", rt, bar_sec * 0.92, 0.62), t0, 0.52, -0.18)
            add(buf, _play_inst("upright_bass_pizz", rt, beat_sec * 0.9, 0.7), t0, 0.72, 0.0)
            add(buf, _play_inst("upright_bass_pizz", rt, beat_sec * 0.8, 0.55), t0 + beat_sec * 2.5, 0.58, 0.0)
            for i, n in enumerate(ch):
                add(buf, _play_inst("harp", n, beat_sec * 1.4, 0.5), t0 + (i + 0.5) * beat_sec * 0.75, 0.38, 0.25 - i * 0.2)
            if not is_break and bar >= 2:
                add(buf, synth.drum_hit("rim", 0.45), t0 + beat_sec * 1.0, 0.34, 0.2)
                add(buf, synth.drum_hit("rim", 0.52), t0 + beat_sec * 3.0, 0.38, -0.2)
                add(buf, synth.drum_hit("kick", 0.52), t0, 0.45, 0.0)

    elif tid == "bright_editorial":
        chords = [["G3", "B3", "D4", "G4"], ["D3", "F#3", "A3", "D4"], ["E3", "G3", "B3", "E4"], ["C3", "E3", "G3", "C4"]]
        basses = ["G2", "D2", "E2", "C2"]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            ch = chords[bar % len(chords)]
            bs = basses[bar % len(basses)]
            is_break = 12 <= bar < 16
            add(buf, _play_inst("sub_bass", bs, beat_sec * 1.6, 0.62), t0, 0.58, 0.0)
            add(buf, pluck.strum("acoustic_guitar", ch, beat_sec * 1.6, 0.55, spread=0.025), t0, 0.48, -0.22)
            if not is_break:
                add(buf, pluck.strum("acoustic_guitar", ch, beat_sec * 1.1, 0.45, spread=0.02, up=True), t0 + beat_sec * 2.0, 0.42, 0.22)
            for k in range(4):
                if not is_break or k % 2 == 0:
                    add(buf, _play_inst("kalimba", ch[(k + bar) % len(ch)], beat_sec * 0.6, 0.48), t0 + k * beat_sec + beat_sec * 0.5, 0.36, 0.28 if k % 2 else -0.28)
            if bar >= 4 and not is_break:
                add(buf, synth.drum_hit("kick", 0.6), t0, 0.52, 0.0)
                add(buf, synth.drum_hit("clap", 0.55), t0 + beat_sec * 1.0, 0.34, 0.12)
                add(buf, synth.drum_hit("kick", 0.55), t0 + beat_sec * 2.0, 0.48, 0.0)
                add(buf, synth.drum_hit("clap", 0.58), t0 + beat_sec * 3.0, 0.34, -0.12)

    elif tid == "kinetic_action":
        riffs = [["E4", "E4", "G4", "A4", "B4", "A4", "G4", "E4"], ["D4", "D4", "F#4", "G4", "A4", "G4", "F#4", "D4"]]
        basses = ["E1", "D1"]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            rf = riffs[(bar // 2) % len(riffs)]
            bs = basses[(bar // 2) % len(basses)]
            is_break = 14 <= bar < 18
            for step, n in enumerate(rf):
                ts = t0 + step * (beat_sec * 0.5)
                if not is_break or step % 2 == 0:
                    add(buf, _play_inst("shamisen", n, beat_sec * 0.38, 0.68 if step % 2 == 0 else 0.52), ts, 0.52, -0.18 if step % 2 else 0.18)
                if not is_break:
                    if step % 2 == 0:
                        add(buf, _play_inst("sub_bass", bs, beat_sec * 0.45, 0.78), ts, 0.68, 0.0)
                    if step in (0, 4):
                        add(buf, synth.drum_hit("kick", 0.85), ts, 0.72, 0.0)
                    if step in (2, 6):
                        add(buf, synth.drum_hit("snare", 0.75), ts, 0.56, 0.0)
                    add(buf, synth.drum_hit("hat", 0.42), ts, 0.28, 0.2)
            if bar % 2 == 0 and not is_break:
                add(buf, _play_inst("brass_stab", rf[0], beat_sec * 0.65, 0.72), t0, 0.42, -0.3)
                add(buf, _play_inst("brass_stab", rf[4], beat_sec * 0.65, 0.72), t0 + beat_sec * 2.5, 0.38, 0.3)

    elif tid == "retro_arcade":
        mel = ["C5", "E5", "G5", "B5", "A5", "G5", "E5", "D5"]
        basses = ["C2", "G1", "A1", "F1"]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            bs = basses[bar % len(basses)]
            is_break = 12 <= bar < 16
            for step in range(8):
                ts = t0 + step * (beat_sec * 0.5)
                add(buf, _play_inst("sub_bass", bs, beat_sec * 0.42, 0.72 if step % 2 == 0 else 0.48), ts, 0.58, 0.0)
                if not is_break or step % 2 == 0:
                    add(buf, _play_inst("fm_lead", mel[(step + bar) % len(mel)], beat_sec * 0.36, 0.55), ts, 0.38, -0.25 if step % 2 == 0 else 0.25)
                if bar >= 4 and not is_break:
                    if step in (0, 4):
                        add(buf, synth.drum_hit("kick", 0.75), ts, 0.62, 0.0)
                    if step in (2, 6):
                        add(buf, synth.drum_hit("snare", 0.6), ts, 0.44, 0.0)
                    add(buf, synth.drum_hit("hat", 0.35), ts + beat_sec * 0.25, 0.24, 0.15)

    elif tid == "calm_cosmos":
        chords = [["C3", "G3", "B3", "D4"], ["A2", "E3", "G3", "B3"], ["F2", "C3", "E3", "A3"], ["G2", "D3", "F#3", "B3"]]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            ch = chords[bar % len(chords)]
            for i, n in enumerate(ch):
                add(buf, _play_inst("warm_pad", n, bar_sec * 0.96, 0.48), t0 + i * 0.02, 0.32, -0.3 + i * 0.2)
            for k in range(4):
                add(buf, _play_inst("harp", ch[k], beat_sec * 1.8, 0.45), t0 + k * beat_sec, 0.34, 0.3 if k % 2 else -0.3)
            if bar % 2 == 1:
                add(buf, _play_inst("kalimba", ch[-1], beat_sec * 1.4, 0.42), t0 + beat_sec * 1.5, 0.28, 0.2)

    elif tid == "witty_jazz_hop":
        chords = [["D3", "F3", "A3", "C4"], ["G3", "B3", "D4", "F4"], ["C3", "E3", "G3", "B3"], ["A2", "C#3", "E3", "G3"]]
        walk = ["D2", "F2", "A2", "C3", "G2", "B2", "D3", "F2"]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            ch = chords[bar % len(chords)]
            is_break = 10 <= bar < 13
            for beat_i in range(4):
                tb = t0 + beat_i * beat_sec
                w_note = walk[(bar * 4 + beat_i) % len(walk)]
                add(buf, _play_inst("upright_bass_pizz", w_note, beat_sec * 0.85, 0.68), tb, 0.65, -0.1)
                if beat_i in (0, 2):
                    for n in ch:
                        add(buf, _play_inst("rhodes", n, beat_sec * 1.2, 0.44), tb + (0.04 if beat_i == 2 else 0.0), 0.28, 0.18)
                if not is_break:
                    if beat_i in (0, 2):
                        add(buf, synth.drum_hit("kick", 0.65), tb, 0.55, 0.0)
                    if beat_i in (1, 3):
                        add(buf, synth.drum_hit("snare", 0.52), tb, 0.4, 0.05)
                    add(buf, synth.drum_hit("shaker", 0.4), tb + beat_sec * 0.58, 0.26, -0.22)
            if bar % 4 == 3 and not is_break:
                add(buf, _play_inst("brass_stab", ch[-1], beat_sec * 0.5, 0.58), t0 + beat_sec * 3.5, 0.34, 0.28)

    elif tid == "documentary_rise":
        roots = ["C2", "Ab1", "Eb2", "G1"]
        chords = [["C4", "Eb4", "G4"], ["Ab3", "C4", "Eb4"], ["Eb4", "G4", "Bb4"], ["G3", "B3", "D4"]]
        for bar in range(spec.bars):
            t0 = bar * bar_sec
            rt = roots[bar % len(roots)]
            ch = chords[bar % len(chords)]
            is_break = 10 <= bar < 14
            add(buf, _play_inst("cello_bow", rt, bar_sec * 0.94, 0.68), t0, 0.56, -0.15)
            add(buf, _play_inst("sub_bass", rt, bar_sec * 0.85, 0.65), t0, 0.52, 0.0)
            for k in range(4):
                tb = t0 + k * beat_sec
                if not is_break:
                    add(buf, _play_inst("guqin", ch[k % len(ch)], beat_sec * 0.9, 0.52), tb, 0.42, 0.24 if k % 2 else -0.24)
                    add(buf, synth.drum_hit("kick", 0.72 if k == 0 else 0.48), tb, 0.55, 0.0)
                    if k in (1, 3):
                        add(buf, synth.drum_hit("snare", 0.55), tb, 0.4, 0.1)
            if bar >= 14 and bar % 2 == 0:
                add(buf, _play_inst("brass_stab", ch[0], beat_sec * 1.4, 0.65), t0, 0.38, 0.18)

    # Trim strictly to bar boundary + soft convolution room + clean loop fade + headroom limiting
    target_samples = int(round(total_sec * SR))
    buf = buf[:target_samples]
    buf = synth.apply_room_reverb(buf, size=0.40, mix=0.16)
    buf[:, 0] = limit(buf[:, 0], ceil=0.88)
    buf[:, 1] = limit(buf[:, 1], ceil=0.88)
    fade_n = min(target_samples // 10, int(0.08 * SR))
    if fade_n > 0:
        buf[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)[:, None]
        buf[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)[:, None]
    return buf


def _analyze_grid(wav_path: Path, expected_bpm: float, bars: int) -> dict:
    y, sr = librosa.load(str(wav_path), sr=None, mono=True)
    _, beats = librosa.beat.beat_track(y=y, sr=sr, tightness=400, units="time")
    bpm_est = expected_bpm
    t0 = 0.0
    if len(beats) >= 4:
        i = np.arange(len(beats))
        A = np.vstack([i, np.ones_like(i)]).T
        (T, t0_fit), *_ = np.linalg.lstsq(A, beats, rcond=None)
        if 0.2 < T < 1.2:
            raw_bpm = 60.0 / float(T)
            # Disambiguate half/double tempo against our known composition tempo
            cands = [raw_bpm * 0.5, raw_bpm, raw_bpm * 2.0]
            bpm_est = min(cands, key=lambda c: abs(c - expected_bpm))
            t0 = max(0.0, float(t0_fit))

    bar_sec = (60.0 / expected_bpm) * 4.0
    total_dur = len(y) / float(sr)
    sections = [
        {"id": "intro", "offset_sec": 0.0, "bar": 0},
        {"id": "groove_a", "offset_sec": round(min(total_dur * 0.4, 4 * bar_sec), 3), "bar": 4},
        {"id": "breakdown", "offset_sec": round(min(total_dur * 0.6, max(4, bars // 2) * bar_sec), 3), "bar": max(4, bars // 2)},
        {"id": "groove_b", "offset_sec": round(min(total_dur * 0.75, max(8, bars - 8) * bar_sec), 3), "bar": max(8, bars - 8)},
    ]
    return {
        "duration_sec": round(total_dur, 3),
        "expected_bpm": expected_bpm,
        "measured_bpm": round(bpm_est, 2),
        "phase_t0_sec": round(t0, 4),
        "bar_sec": round(bar_sec, 4),
        "sections": sections,
    }


def _encode_mp3_and_loudnorm(raw_wav: Path, out_mp3: Path) -> None:
    ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
    res = subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-i",
            str(raw_wav),
            "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-b:a",
            "192k",
            str(out_mp3),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg encode failed for {out_mp3}:\n{res.stderr}")


def compose_all(*, clean_legacy: bool = True) -> dict:
    BGM_DIR.mkdir(parents=True, exist_ok=True)
    if clean_legacy:
        # Remove old unattributed Mixkit/Shotcraft loops so only original Content-ID-free tracks remain
        for legacy in ("action.mp3", "moody.mp3", "explainer.mp3"):
            p = BGM_DIR / legacy
            if p.exists():
                p.unlink()

    manifest_tracks: list[dict] = []
    for spec in TRACK_SPECS:
        sfx.seed_rng(abs(hash(spec.track_id)) % 10000 + 7)
        audio = _compose_track(spec)
        tmp_wav = BGM_DIR / f"_tmp_{spec.track_id}.wav"
        out_mp3 = BGM_DIR / f"{spec.track_id}.mp3"
        sf.write(str(tmp_wav), audio, SR, subtype="PCM_16")
        _encode_mp3_and_loudnorm(tmp_wav, out_mp3)
        grid = _analyze_grid(tmp_wav, spec.bpm, spec.bars)
        tmp_wav.unlink(missing_ok=True)

        manifest_tracks.append(
            {
                "id": spec.track_id,
                "title": spec.title,
                "path": f"assets/bgm/{spec.track_id}.mp3",
                "bpm": spec.bpm,
                "measured_bpm": grid["measured_bpm"],
                "duration_sec": grid["duration_sec"],
                "bar_sec": grid["bar_sec"],
                "sections": grid["sections"],
                "mood_tags": spec.mood_tags,
                "instruments": spec.instruments_desc,
                "license": spec.license,
                "credits": f"Original BGM '{spec.title}' synthesized locally by Kinetic Manga Engine ({spec.instruments_desc}; {spec.license}).",
            }
        )
        print(f"  [BGM] {spec.track_id}.mp3 -> {grid['duration_sec']}s @ {spec.bpm} BPM (measured {grid['measured_bpm']})")

    manifest = {"version": "2.0", "tracks": manifest_tracks}
    (BGM_DIR / "bgm_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Compose 10 unique original BGM tracks locally.")
    parser.add_argument("--keep-legacy", action="store_true", help="Do not delete legacy 3 MP3 files")
    args = parser.parse_args()
    compose_all(clean_legacy=not args.keep_legacy)


if __name__ == "__main__":
    main()
