"""Procedural sound effects and mixing tools (adapted from lemo-opuscar/core/audio/sfx.py).

Every synthesis function returns mono float32 @ SR (48000 Hz).
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, sosfilt

SR = 48000
_rng = np.random.default_rng(7)


def seed_rng(seed: int = 7) -> None:
    global _rng
    _rng = np.random.default_rng(seed)


def t_(d: float) -> np.ndarray:
    return np.arange(int(round(d * SR))) / SR


def env_exp(d: float, tau: float) -> np.ndarray:
    return np.exp(-t_(d) / max(tau, 1e-5))


def bp(x: np.ndarray, lo: float, hi: float, o: int = 2) -> np.ndarray:
    lo_c = max(15.0, min(lo, SR * 0.48))
    hi_c = max(lo_c + 10.0, min(hi, SR * 0.49))
    return sosfilt(butter(o, [lo_c, hi_c], "band", fs=SR, output="sos"), x).astype(np.float32)


def lp(x: np.ndarray, f: float, o: int = 2) -> np.ndarray:
    fc = max(20.0, min(f, SR * 0.49))
    return sosfilt(butter(o, fc, "low", fs=SR, output="sos"), x).astype(np.float32)


def hp(x: np.ndarray, f: float, o: int = 2) -> np.ndarray:
    fc = max(15.0, min(f, SR * 0.49))
    return sosfilt(butter(o, fc, "high", fs=SR, output="sos"), x).astype(np.float32)


def noise(d: float) -> np.ndarray:
    return _rng.standard_normal(int(round(d * SR))).astype(np.float32)


def norm(x: np.ndarray, p: float = 1.0) -> np.ndarray:
    m = float(np.abs(x).max()) if len(x) else 0.0
    return (x * (p / m)).astype(np.float32) if m > 1e-9 else x.astype(np.float32)


def brown(d: float) -> np.ndarray:
    w = np.cumsum(noise(d))
    if len(w) > 1:
        w -= np.linspace(w[0], w[-1], len(w))
    return norm(hp(w, 20.0))


def click(pitch: float = 1.0, v: float = 1.0) -> np.ndarray:
    d = 0.06
    tt = t_(d)
    tr = hp(noise(d), 2500) * env_exp(d, 0.0015)
    res = sum(
        a * np.sin(2 * np.pi * f * pitch * tt + _rng.random() * 6) * env_exp(d, tau)
        for f, a, tau in [(2900, 0.6, 0.012), (4600, 0.4, 0.008), (1500, 0.35, 0.018)]
    )
    body = np.sin(2 * np.pi * 190 * pitch * tt) * env_exp(d, 0.01) * 0.5
    return norm(tr * 0.8 + res + body) * v


def clack(pitch: float = 1.0, v: float = 1.0) -> np.ndarray:
    d = 0.09
    tt = t_(d)
    p = pitch * (0.85 + _rng.random() * 0.3)
    x = hp(noise(d), 1200) * env_exp(d, 0.004) + sum(
        a * np.sin(2 * np.pi * f * p * tt) * env_exp(d, tau)
        for f, a, tau in [(1200, 0.6, 0.02), (2300, 0.5, 0.012), (380, 0.5, 0.03)]
    )
    return norm(x) * v


def crash(v: float = 1.0) -> np.ndarray:
    d = 0.9
    out = np.zeros(int(d * SR), dtype=np.float32)
    for k in range(18):
        s = int((k / 18) ** 1.4 * 0.6 * SR)
        c = clack(0.8 + _rng.random() * 0.6, 0.4 + _rng.random() * 0.6)
        out[s : s + len(c)] += c[: len(out) - s]
    out[: int(0.2 * SR)] += lp(noise(0.2), 400) * env_exp(0.2, 0.05) * 0.8
    return norm(out) * v


def whoosh(d: float = 0.35, v: float = 1.0) -> np.ndarray:
    n = noise(d)
    tt = t_(d)
    out = np.zeros_like(n)
    for i in range(0, len(n), 480):
        hi = min(len(n), i + 480)
        f = 550.0 + 2500.0 * np.sin(np.pi * i / max(1, len(n)))
        seg = bp(n[max(0, i - 2000) : hi], f * 0.7, f * 1.3)[-(hi - i) :]
        out[i:hi] = seg
    return norm(out * (np.sin(np.pi * tt / max(d, 1e-4)) ** 2)) * v


def thump(v: float = 1.0, f: float = 70.0) -> np.ndarray:
    d = 0.35
    tt = t_(d)
    return norm(
        np.sin(2 * np.pi * f * tt * (1 - 0.3 * tt)) * env_exp(d, 0.07)
        + lp(noise(d), 300) * env_exp(d, 0.02) * 0.5
    ) * v


def ding(v: float = 1.0, base_hz: float = 1318.0) -> np.ndarray:
    d = 1.4
    tt = t_(d)
    x = sum(
        a * np.sin(2 * np.pi * base_hz * r * tt) * env_exp(d, tau)
        for r, a, tau in [(1.0, 1.0, 0.55), (2.0, 0.5, 0.32), (3.0, 0.28, 0.18), (1.5, 0.25, 0.42)]
    )
    return norm(x) * v


def pop(v: float = 1.0, start_hz: float = 420.0, end_hz: float = 1480.0) -> np.ndarray:
    d = 0.14
    tt = t_(d)
    f = start_hz + (end_hz - start_hz) * (tt / d)
    return norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(d, 0.042)) * v


def paper_slide(v: float = 1.0) -> np.ndarray:
    d = 0.26
    tt = t_(d)
    body = bp(noise(d), 1400, 5200) * np.sin(np.pi * tt / d) ** 1.4
    crisp = hp(noise(d), 4500) * env_exp(d, 0.06) * 0.45
    return norm(body + crisp) * v


def alarm_tick(v: float = 1.0) -> np.ndarray:
    d = 0.42
    tt = t_(d)
    t1 = np.sin(2 * np.pi * 1760 * tt) * ((tt < 0.08) | ((tt > 0.13) & (tt < 0.21))) * env_exp(d, 0.16)
    click_part = click(1.3, 0.5)
    out = t1 * 0.7
    out[: len(click_part)] += click_part * 0.4
    return norm(out) * v


def liquid_pour(v: float = 1.0) -> np.ndarray:
    d = 0.75
    tt = t_(d)
    base = bp(noise(d), 600, 2600) * np.sin(np.pi * tt / d) * 0.55
    bubbles = np.zeros_like(tt)
    for k in range(14):
        s = int((k / 14.0) * (d - 0.1) * SR)
        b_len = int(0.055 * SR)
        bt = np.arange(b_len) / SR
        f0 = 420.0 + k * 55.0
        b = np.sin(2 * np.pi * np.cumsum(f0 + 550.0 * bt / 0.055) / SR) * np.exp(-bt / 0.018)
        bubbles[s : s + b_len] += b[: len(bubbles) - s]
    return norm(base + bubbles * 0.85) * v


def heartbeat(v: float = 1.0) -> np.ndarray:
    b1 = thump(1.0, 56.0)
    b2 = np.pad(thump(0.75, 48.0), (int(0.22 * SR), 0))[: len(b1)]
    return norm(b1 + b2) * v


def sparkle_chime(v: float = 1.0) -> np.ndarray:
    d = 0.9
    out = np.zeros(int(d * SR), dtype=np.float32)
    notes = [1046.5, 1318.5, 1568.0, 2093.0]
    for i, hz in enumerate(notes):
        s = int(i * 0.07 * SR)
        seg = ding(0.75, hz)[: len(out) - s]
        out[s : s + len(seg)] += seg * (0.9 ** i)
    return norm(out) * v


def riser_swell(d: float = 1.2, v: float = 1.0) -> np.ndarray:
    tt = t_(d)
    sweep_f = 120.0 + 1800.0 * (tt / d) ** 2.1
    tone = np.sin(2 * np.pi * np.cumsum(sweep_f) / SR) * 0.45
    air = bp(noise(d), 500, 4200) * (tt / d) ** 1.8
    return norm((tone + air) * np.minimum(1.0, (d - tt) / 0.04)) * v


def compress(x: np.ndarray, thr: float = 0.25, ratio: float = 3.5, att: float = 0.004, rel: float = 0.08) -> np.ndarray:
    env = np.zeros_like(x)
    a, r = np.exp(-1 / (att * SR)), np.exp(-1 / (rel * SR))
    e = 0.0
    ax = np.abs(x)
    for i in range(len(x)):
        c = float(ax[i])
        e = a * e + (1 - a) * c if c > e else r * e + (1 - r) * c
        env[i] = e
    g = np.where(env > thr, (thr + (env - thr) / ratio) / np.maximum(env, 1e-9), 1.0)
    return (x * g).astype(np.float32)


def limit(x: np.ndarray, ceil: float = 0.9, look: float = 0.005) -> np.ndarray:
    n = max(1, int(look * SR))
    pk = np.abs(x)
    m = maximum_filter1d(pk, size=2 * n + 1)
    g = np.minimum(1.0, ceil / np.maximum(m, 1e-9))
    g = uniform_filter1d(g, size=n)
    return (x * g).astype(np.float32)


def add(buf: np.ndarray, x: np.ndarray, at: float, gain: float = 1.0, pan: float = 0.0) -> None:
    s = int(round(at * SR))
    if s >= len(buf) or s + len(x) <= 0:
        return
    if s < 0:
        x = x[-s:]
        s = 0
    e = min(len(buf), s + len(x))
    theta = (pan + 1.0) * np.pi / 4.0
    l, r = float(np.cos(theta)), float(np.sin(theta))
    seg = x[: e - s] * gain * 1.414
    buf[s:e, 0] += seg * l
    buf[s:e, 1] += seg * r
