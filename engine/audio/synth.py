"""Rich studio-grade DSP instrument synthesis + convolution reverb + mastering @ 48000 Hz.

Zero paid APIs, zero sample downloads required — pairs with engine/audio/pluck.py
for composing warm, varied, multi-genre original BGM tracks locally.
"""

from __future__ import annotations

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt
from engine.audio.pluck import midi
from engine.audio.sfx import SR, bp, hp, lp

_rng = np.random.default_rng(42)


def _hz(pitch) -> float:
    return 440.0 * (2.0 ** ((midi(pitch) - 69.0) / 12.0))


def _adsr(n: int, attack: float, decay: float, sustain: float, release_n: int) -> np.ndarray:
    env = np.full(n, sustain, dtype=np.float32)
    a_n = min(n, max(1, int(attack * SR)))
    d_n = min(max(0, n - a_n), max(1, int(decay * SR)))
    env[:a_n] = np.linspace(0.0, 1.0, a_n, dtype=np.float32)
    if d_n > 0:
        env[a_n : a_n + d_n] = np.linspace(1.0, sustain, d_n, dtype=np.float32)
    if release_n > 0 and release_n < n:
        env[-release_n:] *= np.linspace(1.0, 0.0, release_n, dtype=np.float32) ** 1.4
    return env


def synth_note(inst: str, pitch, dur: float, vel: float = 0.75) -> np.ndarray:
    """Synthesizes expressive musical instruments (mono float32 @ 48kHz)."""
    f0 = _hz(pitch)
    vel = float(np.clip(vel, 0.05, 1.0))

    if inst == "rhodes":
        rel = 0.35
        n = int((dur + rel) * SR)
        t = np.arange(n, dtype=np.float32) / SR
        bell = np.sin(2 * np.pi * f0 * 4.0 * t) * np.exp(-t / 0.07) * 0.28 * vel
        tine = np.sin(2 * np.pi * f0 * 2.0 * t) * np.exp(-t / 0.55) * 0.22
        body = np.sin(2 * np.pi * f0 * t + bell * 0.35) * np.exp(-t / 2.8)
        trem = 0.88 + 0.12 * np.sin(2 * np.pi * 4.2 * t)
        sig = (body + tine + bell) * trem
        sig *= _adsr(n, 0.008, 0.25, 0.72, int(rel * SR))
        return lp(sig, min(SR * 0.45, 3200 + 3800 * vel)) * 0.42 * vel

    if inst == "warm_pad":
        rel = 0.75
        n = int((dur + rel) * SR)
        t = np.arange(n, dtype=np.float32) / SR
        sig = np.zeros(n, dtype=np.float32)
        for det in (-0.007, -0.002, 0.0025, 0.008):
            fd = f0 * (1.0 + det)
            saw = 2.0 * ((fd * t) % 1.0) - 1.0
            sig += saw * 0.25
        sig += np.sin(2 * np.pi * f0 * 0.5 * t) * 0.25
        sig = lp(sig, 950.0 + 900.0 * vel)
        sig *= _adsr(n, 0.28, 0.5, 0.8, int(rel * SR))
        return sig * 0.34 * vel

    if inst == "analog_arp":
        rel = 0.14
        n = int((dur + rel) * SR)
        t = np.arange(n, dtype=np.float32) / SR
        saw = 2.0 * ((f0 * t) % 1.0) - 1.0
        sq = np.sign(np.sin(2 * np.pi * f0 * 1.002 * t)) * 0.35
        raw = saw * 0.7 + sq
        bright = lp(raw, min(SR * 0.45, 3800.0 * vel + 900.0))
        warm = lp(raw, 720.0)
        flt_env = np.exp(-t / 0.14)
        sig = bright * flt_env + warm * (1.0 - flt_env)
        sig *= _adsr(n, 0.005, 0.12, 0.38, int(rel * SR))
        return (sig * 0.32 * vel).astype(np.float32)

    if inst == "sub_bass":
        rel = 0.08
        n = int((dur + rel) * SR)
        t = np.arange(n, dtype=np.float32) / SR
        # Give 2nd/3rd harmonics per lemo-opuscar TECHNIQUE.md §5 so bass speaks on phone speakers!
        sig = (
            np.sin(2 * np.pi * f0 * t) * 0.78
            + np.sin(2 * np.pi * f0 * 2.0 * t) * 0.24
            + np.sin(2 * np.pi * f0 * 3.0 * t) * 0.10
        )
        sig = lp(sig, 380.0 + 420.0 * vel)
        sig *= _adsr(n, 0.01, 0.08, 0.82, int(rel * SR))
        return sig * 0.55 * vel

    if inst == "fm_lead":
        rel = 0.12
        n = int((dur + rel) * SR)
        t = np.arange(n, dtype=np.float32) / SR
        mod_idx = 2.4 * np.exp(-t / 0.18) + 0.5
        mod = mod_idx * np.sin(2 * np.pi * (f0 * 2.0) * t)
        sig = np.sin(2 * np.pi * f0 * t + mod) + 0.25 * np.sign(np.sin(2 * np.pi * f0 * t))
        sig = lp(sig, 4500.0)
        sig *= _adsr(n, 0.005, 0.10, 0.55, int(rel * SR))
        return sig * 0.28 * vel

    if inst == "brass_stab":
        rel = 0.16
        n = int((dur + rel) * SR)
        t = np.arange(n, dtype=np.float32) / SR
        raw = np.zeros(n, dtype=np.float32)
        for det in (-0.006, 0.0, 0.0065):
            fd = f0 * (1.0 + det)
            raw += (2.0 * ((fd * t) % 1.0) - 1.0) * 0.33
        bright = lp(raw, min(SR * 0.45, 3600.0 * vel + 800.0))
        warm = lp(raw, 620.0)
        flt_env = np.exp(-t / 0.18)
        sig = bright * flt_env + warm * (1.0 - flt_env)
        sig *= _adsr(n, 0.018, 0.12, 0.7, int(rel * SR))
        return (sig * 0.36 * vel).astype(np.float32)

    if inst == "marimba":
        rel = 0.22
        n = int((dur + rel) * SR)
        t = np.arange(n, dtype=np.float32) / SR
        sig = (
            np.sin(2 * np.pi * f0 * t) * np.exp(-t / 0.32)
            + 0.35 * np.sin(2 * np.pi * (f0 * 3.98) * t) * np.exp(-t / 0.08)
        )
        return (sig * _adsr(n, 0.003, 0.12, 0.2, int(rel * SR)) * 0.45 * vel).astype(np.float32)

    if inst == "cello_bow":
        rel = 0.45
        n = int((dur + rel) * SR)
        t = np.arange(n, dtype=np.float32) / SR
        vib = 1.0 + 0.004 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t / 0.4, 0, 1)
        ph = np.cumsum(f0 * vib / SR)
        saw = 2.0 * (ph % 1.0) - 1.0
        sig = bp(saw, max(60.0, f0 * 0.7), min(SR * 0.45, f0 * 8.0))
        sig *= _adsr(n, 0.16, 0.25, 0.82, int(rel * SR))
        return sig * 0.40 * vel

    raise KeyError(f"Unknown synth instrument: {inst!r}")


def drum_hit(kind: str, vel: float = 0.8) -> np.ndarray:
    """Synthesizes tight punchy drum/percussion hits (mono float32 @ 48kHz)."""
    vel = float(np.clip(vel, 0.05, 1.0))

    if kind == "kick":
        d = 0.28
        t = np.arange(int(d * SR), dtype=np.float32) / SR
        freq = 48.0 + 115.0 * np.exp(-t / 0.025)
        body = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / 0.09)
        click = lp(_rng.standard_normal(len(t)).astype(np.float32), 2400.0) * np.exp(-t / 0.006) * 0.35
        return ((body + click) * 0.75 * vel).astype(np.float32)

    if kind == "snare":
        d = 0.22
        t = np.arange(int(d * SR), dtype=np.float32) / SR
        tone = np.sin(2 * np.pi * 185.0 * (1 - 0.2 * t) * t) * np.exp(-t / 0.045) * 0.45
        wires = bp(_rng.standard_normal(len(t)).astype(np.float32), 1400.0, 6500.0) * np.exp(-t / 0.085) * 0.65
        return ((tone + wires) * 0.55 * vel).astype(np.float32)

    if kind == "rim":
        d = 0.08
        t = np.arange(int(d * SR), dtype=np.float32) / SR
        sig = np.sin(2 * np.pi * 880.0 * t) * np.exp(-t / 0.012) + hp(_rng.standard_normal(len(t)).astype(np.float32), 2000.0) * np.exp(-t / 0.005) * 0.4
        return (sig * 0.45 * vel).astype(np.float32)

    if kind == "hat":
        d = 0.09
        t = np.arange(int(d * SR), dtype=np.float32) / SR
        nz = hp(_rng.standard_normal(len(t)).astype(np.float32), 6800.0) * np.exp(-t / 0.028)
        return (nz * 0.32 * vel).astype(np.float32)

    if kind == "shaker":
        d = 0.11
        t = np.arange(int(d * SR), dtype=np.float32) / SR
        nz = bp(_rng.standard_normal(len(t)).astype(np.float32), 3800.0, 9500.0) * np.sin(np.pi * t / d) ** 1.6
        return (nz * 0.25 * vel).astype(np.float32)

    if kind == "clap":
        d = 0.18
        t = np.arange(int(d * SR), dtype=np.float32) / SR
        nz = bp(_rng.standard_normal(len(t)).astype(np.float32), 900.0, 4200.0)
        burst = np.zeros_like(t)
        for off in (0.0, 0.011, 0.022):
            s = int(off * SR)
            burst[s:] += np.exp(-(t[s:] - off) / 0.055)
        return (nz * burst * 0.32 * vel).astype(np.float32)

    raise KeyError(f"Unknown drum kind: {kind!r}")


def apply_room_reverb(stereo: np.ndarray, *, size: float = 0.38, mix: float = 0.16) -> np.ndarray:
    """Applies subtle stereo convolution room reverb without washing out transients."""
    if mix <= 0.0 or len(stereo) == 0:
        return stereo
    rt60 = 0.35 + size * 1.4
    ir_len = int(rt60 * SR)
    t = np.arange(ir_len, dtype=np.float32) / SR
    decay = np.exp(-6.9 * t / rt60)
    rng = np.random.default_rng(19)
    ir_l = lp(rng.standard_normal(ir_len).astype(np.float32) * decay, 4200.0)
    ir_r = lp(rng.standard_normal(ir_len).astype(np.float32) * decay, 4200.0)
    ir_l /= np.sqrt(np.sum(ir_l**2) + 1e-9)
    ir_r /= np.sqrt(np.sum(ir_r**2) + 1e-9)

    wet_l = fftconvolve(stereo[:, 0], ir_l, mode="full")[: len(stereo)]
    wet_r = fftconvolve(stereo[:, 1], ir_r, mode="full")[: len(stereo)]
    wet = np.stack([wet_l, wet_r], axis=1)
    return ((1.0 - mix) * stereo + mix * wet).astype(np.float32)
