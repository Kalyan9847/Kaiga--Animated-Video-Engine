"""Physically modelled plucked strings (extended Karplus-Strong waveguide) + modal synthesis (vendored from lemo-opuscar/core/audio/pluck.py)."""

from __future__ import annotations

import re
import numpy as np
from numba import njit
from scipy.signal import butter, sosfilt
from engine.audio.sfx import SR

_rng = np.random.default_rng(11)


def midi(p) -> float:
    if isinstance(p, (int, float, np.integer, np.floating)):
        return float(p)
    m = re.fullmatch(r"\s*([A-Ga-g])([#sb]*)(-?\d+)\s*", str(p))
    if not m:
        raise ValueError(f"cannot parse pitch {p!r}")
    return float(
        12 * (int(m.group(3)) + 1)
        + {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[m.group(1).upper()]
        + m.group(2).count("#")
        + m.group(2).count("s")
        - m.group(2).count("b")
    )


def _hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


@njit(cache=True, fastmath=True)
def _loop(exc, D, g, p, ap, nap, buzz, thr):
    n = len(exc)
    M = 1
    while M < int(D.max()) + 16:
        M *= 2
    buf = np.zeros(M)
    out = np.zeros(n)
    w = 0
    lp = 0.0
    st_x = np.zeros(8)
    st_y = np.zeros(8)
    for i in range(n):
        d = D[i]
        r = w - d
        ri = int(np.floor(r))
        fr = r - ri
        x0 = buf[(ri - 1) & (M - 1)]
        x1 = buf[ri & (M - 1)]
        x2 = buf[(ri + 1) & (M - 1)]
        x3 = buf[(ri + 2) & (M - 1)]
        c0 = -fr * (fr - 1) * (fr - 2) / 6
        c1 = (fr + 1) * (fr - 1) * (fr - 2) / 2
        c2 = -(fr + 1) * fr * (fr - 2) / 2
        c3 = (fr + 1) * fr * (fr - 1) / 6
        v = c0 * x0 + c1 * x1 + c2 * x2 + c3 * x3
        lp = (1 - p) * v + p * lp
        s = g * lp
        for k in range(nap):
            y = ap * s + st_x[k] - ap * st_y[k]
            st_x[k] = s
            st_y[k] = y
            s = y
        if buzz > 0 and s > thr:
            s = thr + (s - thr) * (1 - buzz) + buzz * thr * np.tanh((s - thr) / (thr + 1e-9)) * 0.3
        o = exc[i] + s
        buf[w & (M - 1)] = o
        out[i] = o
        w += 1
    return out


def _ap_delay(a, f):
    wv = 2 * np.pi * f / SR
    ph = np.angle((a + np.exp(-1j * wv)) / (1 + a * np.exp(-1j * wv)))
    return -np.unwrap(np.atleast_1d(ph)) / wv


def _lp_delay(p, f):
    wv = 2 * np.pi * f / SR
    return -np.angle((1 - p) / (1 - p * np.exp(-1j * wv))) / wv


def _body(x, modes, mix):
    if not modes:
        return x
    y = np.zeros_like(x)
    for f, q, a in modes:
        if f >= SR / 2 * 0.95:
            continue
        bw = f / q
        lo, hi = max(20, f - bw / 2), min(SR / 2 * 0.98, f + bw / 2)
        y += a * sosfilt(butter(1, [lo, hi], "band", fs=SR, output="sos"), x)
    return x * (1 - mix) + y * mix * 2.5


PRESETS = {
    "guqin": dict(t60=7.0, damp=0.45, pos=0.13, exc="finger", nap=1, ap=-0.05, bright=0.35, body=[(95, 5, 1), (210, 6, 0.8), (420, 6, 0.5), (820, 5, 0.35), (1500, 4, 0.2)], bmix=0.55, noise=0.02, slide_noise=0.5),
    "pipa": dict(t60=2.8, damp=0.18, pos=0.09, exc="pick", nap=2, ap=-0.12, bright=0.8, body=[(190, 7, 1), (420, 7, 0.8), (900, 6, 0.6), (1900, 5, 0.4), (3300, 4, 0.25)], bmix=0.45, noise=0.05),
    "shamisen": dict(t60=1.4, damp=0.12, pos=0.06, exc="bachi", nap=2, ap=-0.1, bright=0.95, buzz=0.6, thr=0.18, body=[(260, 3, 1), (620, 3, 0.8), (1300, 3, 0.6), (2800, 3, 0.5)], bmix=0.5, noise=0.08, skin=0.6),
    "koto": dict(t60=3.5, damp=0.3, pos=0.22, exc="pick", nap=1, ap=-0.06, bright=0.55, body=[(140, 6, 1), (300, 6, 0.8), (640, 5, 0.5), (1300, 4, 0.3)], bmix=0.5, noise=0.03),
    "banjo": dict(t60=1.1, damp=0.1, pos=0.1, exc="pick", nap=3, ap=-0.2, bright=0.9, body=[(380, 4, 1), (850, 4, 0.8), (1700, 4, 0.7), (3100, 3, 0.5)], bmix=0.6, noise=0.04, skin=0.25),
    "acoustic_guitar": dict(t60=4.5, damp=0.3, pos=0.13, exc="pick", nap=2, ap=-0.15, bright=0.6, body=[(98, 8, 1), (204, 8, 0.9), (390, 6, 0.6), (560, 6, 0.5), (1050, 4, 0.3), (2400, 3, 0.15)], bmix=0.5, noise=0.03),
    "nylon_guitar": dict(t60=3.5, damp=0.45, pos=0.15, exc="finger", nap=1, ap=-0.05, bright=0.4, body=[(98, 8, 1), (200, 8, 0.9), (390, 6, 0.6), (560, 6, 0.4)], bmix=0.5, noise=0.02),
    "upright_bass_pizz": dict(t60=1.8, damp=0.55, pos=0.28, exc="finger", nap=1, ap=-0.03, bright=0.25, body=[(62, 5, 1), (105, 6, 0.9), (190, 5, 0.6), (400, 4, 0.3)], bmix=0.55, noise=0.02, thump=0.35),
    "harp": dict(t60=6.0, damp=0.4, pos=0.45, exc="finger", nap=1, ap=-0.03, bright=0.35, body=[(180, 5, 1), (380, 5, 0.7), (800, 4, 0.4)], bmix=0.4, noise=0.01),
    "kalimba": dict(modal=True),
    "music_box": dict(modal=True),
}


def _excite(kind, N, vel, pos, bright, noise):
    n = max(4, int(N))
    k = max(1, int(round(pos * n)))
    tri = np.concatenate([np.linspace(0, 1, k, endpoint=False), np.linspace(1, 0, n - k)])
    e = tri - tri.mean()
    if kind in ("pick", "bachi"):
        e = e + (0.4 if kind == "pick" else 0.7) * np.diff(np.concatenate([[0], tri])) * n / 6
    e = e + noise * _rng.standard_normal(n) * (1 + vel)
    fc = float(np.clip(700 + 15000 * bright * vel**1.3, 400, SR / 2 * 0.9))
    e = sosfilt(butter(2, fc, "low", fs=SR, output="sos"), np.concatenate([e, np.zeros(n)]))[:n]
    d = int(round(pos * n))
    e2 = e.copy()
    if d > 0:
        e2[d:] -= e[:-d] * 0.6
    return e2 / (np.abs(e2).max() + 1e-9)


def _pitch_curve(m, n, bend=None, vib=None, glide=None):
    t = np.arange(n) / SR
    c = np.full(n, float(m))
    if bend:
        bt, bv = zip(*sorted(bend))
        c += np.interp(t, bt, bv)
    if glide:
        tgt, gt = midi(glide[0]), glide[1]
        c += (tgt - m) * np.clip(t / max(gt, 1e-3), 0, 1) ** 1.5
    if vib:
        rate, depth = vib[0], vib[1]
        st = vib[2] if len(vib) > 2 else 0.3
        ramp = np.clip((t - st) / 0.4, 0, 1)
        c += depth * ramp * np.sin(2 * np.pi * rate * np.maximum(t - st, 0))
    return c


def _string(pr, m, dur, vel, harmonic=False, bend=None, vib=None, glide=None, trem=None, **kw):
    q = dict(pr)
    q.update({k: v for k, v in kw.items() if k in q or k in ("t60", "damp", "pos", "bright", "buzz", "thr", "bmix", "noise")})
    f0 = _hz(m)
    n = int((dur + min(q["t60"], 4)) * SR) if dur is not None else int(q["t60"] * SR)
    pc = _pitch_curve(m, n, bend, vib, glide)
    f = _hz(pc)
    damp = q["damp"]
    ap, nap = q["ap"], q["nap"]
    if harmonic:
        damp = min(0.85, damp + 0.3)
        q["pos"] = 0.5
        q["bright"] = 0.15
        nap = 0
        q["noise"] = 0
    t60 = q["t60"] * (1.8 if harmonic else 1) * (220 / max(f0, 30)) ** 0.35
    g = 10 ** (-3 / (t60 * f0))
    comp = _lp_delay(damp, f) + (nap * _ap_delay(ap, f) if nap else 0)
    D = np.maximum(SR / f - comp, 4.0)
    N0 = SR / f0
    exc = np.zeros(n)
    hits = [0.0] if not trem else list(np.arange(0, dur, 1 / trem))
    for i, th in enumerate(hits):
        v = vel * (1 if i == 0 else 0.75 + 0.2 * _rng.random())
        e = _excite(q["exc"], N0, v, q["pos"] * (1 + 0.15 * (_rng.random() - 0.5) * (i > 0)), q["bright"], q["noise"]) * v
        s = int(th * SR)
        exc[s : s + len(e)] += e[: max(0, n - s)]
    y = _loop(exc, D, g, damp, ap, nap, q.get("buzz", 0.0) * (0 if harmonic else 1), q.get("thr", 1.0))
    if harmonic:
        y = sosfilt(butter(2, f0 * 0.7, "high", fs=SR, output="sos"), y)
    if q.get("skin"):
        L = int(0.03 * SR)
        nz = _rng.standard_normal(L) * np.exp(-np.arange(L) / (0.006 * SR))
        y[:L] += q["skin"] * vel * sosfilt(butter(2, [300, 2500], "band", fs=SR, output="sos"), nz) * 3
    if q.get("thump"):
        L = int(0.06 * SR)
        tt = np.arange(L) / SR
        y[:L] += q["thump"] * vel * np.sin(2 * np.pi * 70 * tt) * np.exp(-tt / 0.015)
    if q.get("slide_noise") and (bend or glide or vib):
        sp = np.abs(np.gradient(pc)) * SR
        nz = sosfilt(butter(2, [900, 4500], "band", fs=SR, output="sos"), _rng.standard_normal(n))
        env = np.convolve(np.minimum(sp / 8, 1), np.ones(480) / 480, "same")
        y += q["slide_noise"] * 0.04 * vel * nz * env * np.exp(-np.arange(n) / (SR * t60 * 0.6))
    y = _body(y, q["body"], q["bmix"])
    if dur is not None:
        dn = int(dur * SR)
        if dn < n:
            rel = kw.get("release", 0.25 if not harmonic else 0.8)
            tt = np.arange(n - dn) / SR
            y[dn:] *= np.exp(-6.9 * tt / max(rel, 0.01))
            y = y[: dn + int(rel * SR)]
    return y


def _modal(kind, m, dur, vel, **kw):
    f0 = _hz(m)
    rng = _rng
    if kind == "kalimba":
        parts = [(1.0, 1.0, 1.0), (5.93, 0.22 * vel + 0.05, 0.16), (16.6, 0.06 * vel, 0.05), (2.0, 0.04, 0.5)]
        T = kw.get("t60", 2.6 * (330 / max(f0, 80)) ** 0.4)
        click_bp = (2000, 7000)
        click_a = 0.15
        bodyf = [(260, 4, 1), (520, 4, 0.5)]
        bmix = 0.25
    else:
        parts = [(1.0, 1.0, 1.0), (1.003, 0.35, 0.9), (6.27, 0.3 * vel + 0.08, 0.22), (17.55, 0.12 * vel, 0.07), (3.0, 0.05, 0.3)]
        T = kw.get("t60", 1.8 * (880 / max(f0, 200)) ** 0.5)
        click_bp = (3000, 12000)
        click_a = 0.25
        bodyf = [(600, 3, 1), (1400, 3, 0.6)]
        bmix = 0.2
    dn = int(((dur or T) + (T * 0.6 if dur else 0)) * SR)
    if dur is None:
        dn = min(dn, int(T * 1.6 * SR))
    t = np.arange(dn) / SR
    y = np.zeros(dn)
    for r, a, tf in parts:
        fr = f0 * r
        if fr > SR / 2 * 0.9:
            continue
        ph = rng.random() * 2 * np.pi
        y += a * np.sin(2 * np.pi * fr * t + ph) * np.exp(-6.9 * t / (T * tf))
    L = int(0.012 * SR)
    nz = rng.standard_normal(L) * np.exp(-np.arange(L) / (0.0015 * SR))
    y[:L] += click_a * vel * sosfilt(butter(2, click_bp, "band", fs=SR, output="sos"), nz) * 4
    y[:64] *= np.linspace(0, 1, 64)
    y = _body(y, bodyf, bmix)
    if dur is not None:
        d0 = int(dur * SR)
        if d0 < len(y):
            rel = kw.get("release", T * 0.5)
            tt = np.arange(len(y) - d0) / SR
            y[d0:] *= np.exp(-6.9 * tt / max(rel, 0.01))
    return y


def pluck(preset: str, pitch, dur: float | None = None, vel: float = 0.8, **kw) -> np.ndarray:
    if preset not in PRESETS:
        raise KeyError(f"unknown preset {preset!r}; available: {list(PRESETS)}")
    m = midi(pitch)
    vel = float(np.clip(vel, 0.01, 1.0))
    pr = PRESETS[preset]
    y = _modal(preset, m, dur, vel, **kw) if pr.get("modal") else _string(pr, m, dur, vel, **kw)
    y = sosfilt(butter(1, 25, "high", fs=SR, output="sos"), y)
    k = min(len(y), 960)
    y[-k:] *= np.linspace(1, 0, k)
    w = int(0.1 * SR)
    r = (
        np.sqrt(np.convolve(y[: int(1.5 * SR)] ** 2, np.ones(w) / w, "valid").max() + 1e-12)
        if len(y) > w
        else np.abs(y).max() + 1e-9
    )
    y = y * (0.1 / r) * (vel / 0.8) ** 1.2
    pk = np.abs(y).max()
    if pk > 0.9:
        y *= 0.9 / pk
    return y.astype(np.float32)


def strum(preset: str, pitches, dur: float, vel: float = 0.8, spread: float = 0.025, up: bool = False, **kw) -> np.ndarray:
    ps = list(pitches)[::-1] if up else list(pitches)
    xs = [pluck(preset, p, dur, vel * (1 - 0.05 * i), **kw) for i, p in enumerate(ps)]
    n = max(len(x) + int(i * spread * SR) for i, x in enumerate(xs))
    out = np.zeros(n, np.float32)
    for i, x in enumerate(xs):
        s = int(i * spread * SR)
        out[s : s + len(x)] += x
    return out * np.float32(1 / np.sqrt(len(xs)))
