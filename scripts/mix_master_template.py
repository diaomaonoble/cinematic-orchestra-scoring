"""Cinema Dynamic Mixing & Mastering Pipeline (Reusable Template).

Features:
- Picture-locked cues.json support (`hits`, `silences`, `quiet`)
- Pre-hit musical breath dip (-5.0 dB over 60 ms)
- Optional SFX bus + dedicated direct-stem narrative SFX routing (bypasses -11 dB SFX bus)
- K-weighted BS.1770 short-term loudness riding along a chapter target curve (`tgt_curve`)
- Post-reverb AND post-limiter strict dead-silence enforcement with anti-click ramps
- Studio mastering EQ + gentle glue compressor + 4x oversampled true-peak brickwall limiter
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import fftconvolve, lfilter, resample_poly
from pedalboard import (
    Compressor,
    HighShelfFilter,
    HighpassFilter,
    LowShelfFilter,
    PeakFilter,
    Pedalboard,
)

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from orchestra_engine import build_concert_hall_ir  # noqa: E402


def mute_buf(buf: np.ndarray, a: float, b: float, sr: int = 48000, ramp: float = 0.05) -> None:
    """In-place anti-click mute over [a, b] seconds."""
    i = max(0, int(a * sr))
    j = min(len(buf), int(b * sr))
    r = min(int(ramp * sr), max(0, (j - i) // 3))
    if j <= i:
        return
    if r > 0:
        buf[i:i + r] *= np.linspace(1.0, 0.0, r, dtype=buf.dtype)[:, None]
        buf[i + r:j - r] = 0.0
        buf[j - r:j] *= np.linspace(0.0, 1.0, r, dtype=buf.dtype)[:, None]
    else:
        buf[i:j] = 0.0


def kweight(x: np.ndarray) -> np.ndarray:
    """ITU-R BS.1770-4 K-weighting pre-filter (48 kHz coefficients)."""
    b1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]
    a1 = [1.0, -1.69065929318241, 0.73248077421585]
    b2 = [1.0, -2.0, 1.0]
    a2 = [1.0, -1.99004745483398, 0.99007225036621]
    return lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0)


def short_term_lufs(x: np.ndarray, sr: int = 48000, win: float = 3.0, hop: float = 0.1):
    k = kweight(x)
    p = (k ** 2).sum(1)
    w = int(win * sr)
    h = int(hop * sr)
    c = np.concatenate([[0.0], np.cumsum(p)])
    centers = np.arange(0, len(x), h)
    a = np.clip(centers - w // 2, 0, len(x))
    b = np.clip(centers + w // 2, 0, len(x))
    ms = (c[b] - c[a]) / np.maximum(1, b - a)
    return centers / sr, -0.691 + 10.0 * np.log10(ms + 1e-12)


def integrated_lufs(x: np.ndarray, sr: int = 48000) -> float:
    _, s = short_term_lufs(x, sr=sr, win=0.4, hop=0.1)
    s = s[s > -70.0]
    if not len(s):
        return -70.0
    rel_gate = 10.0 * np.log10(np.mean(10.0 ** (s / 10.0))) - 10.0
    s = s[s > rel_gate]
    if not len(s):
        return -70.0
    return float(10.0 * np.log10(np.mean(10.0 ** (s / 10.0))))


def gated_rel_db(x: np.ndarray, sr: int = 48000, blk: float = 0.4) -> float:
    b = int(blk * sr)
    k = len(x) // b
    if k == 0:
        return -40.0
    p = (x[:k * b] ** 2).sum(1).reshape(k, b).mean(1)
    L = 10.0 * np.log10(p + 1e-12)
    L = L[L > -60.0]
    return float(10.0 * np.log10(np.mean(10.0 ** (L / 10.0)))) if len(L) else -40.0


def tp_limit(x: np.ndarray, sr: int = 48000, ceil_db: float = -1.0,
             look: float = 0.005, rel: float = 0.08) -> np.ndarray:
    """4x oversampled true-peak lookahead brickwall limiter."""
    os4 = resample_poly(x.astype(np.float64), 4, 1, axis=0)
    pk = np.max(np.abs(os4), axis=1).reshape(len(x), 4).max(1)
    ceil = 10.0 ** (ceil_db / 20.0)
    need = np.minimum(1.0, ceil / np.maximum(pk, 1e-9))
    w = int(look * sr)
    held = minimum_filter1d(need, size=2 * w + 1, mode="constant", cval=1.0)
    alpha = float(np.exp(-1.0 / (rel * sr)))
    g_out = np.empty_like(held)
    cur = 1.0
    for i in range(len(held)):
        cur = held[i] if held[i] < cur else cur * alpha + held[i] * (1.0 - alpha)
        g_out[i] = cur
    return (x * g_out[:, None]).astype(np.float32)


def mix_and_master(
    music: np.ndarray,
    out_wav: str | Path,
    sr: int = 48000,
    cues: dict | None = None,
    sfx_bus: np.ndarray | None = None,
    direct_stems: list[np.ndarray] | None = None,
    tgt_curve: list[tuple[float, float]] | None = None,
    protect_windows: list[tuple[float, float]] | None = None,
    sfx_rel_db: float = -11.0,
    target_lufs: float = -14.5,
    ceil_db: float = -1.0,
) -> dict[str, float]:
    """Full cinema dynamic mix, loudness riding, silence guarding, and 4x TP mastering."""
    cues = cues or {}
    N = len(music)
    mus = music.astype(np.float32).copy()
    if mus.ndim == 1:
        mus = np.stack([mus, mus], axis=1)

    silences = cues.get("silences", [])

    # 1. Pre-hit musical breath dip (-5.0 dB over ~60 ms before major visual hits)
    for h in cues.get("hits", []):
        a = max(0, int((h - 0.068) * sr))
        b = min(N, int((h - 0.006) * sr))
        r = int(0.016 * sr)
        if b - a <= r:
            continue
        dip = float(10.0 ** (-5.0 / 20.0))
        env = np.ones(N, dtype=np.float32)
        env[a:b] = dip
        if a - r >= 0:
            env[a - r:a] = np.linspace(1.0, dip, r, dtype=np.float32)
        env[b - r // 2:b] = np.linspace(dip, 1.0, r // 2, dtype=np.float32)
        mus *= env[:, None]

    # 2. Optional SFX bus with light room reverb + post-reverb silence guard
    premix = mus.astype(np.float64)
    if sfx_bus is not None:
        sfx = sfx_bus[:N].astype(np.float32).copy()
        if sfx.ndim == 1:
            sfx = np.stack([sfx, sfx], axis=1)
        for a, b in silences:
            mute_buf(sfx, a, b, sr=sr, ramp=0.05)
        sfx_board = Pedalboard([
            HighpassFilter(cutoff_frequency_hz=75.0),
            PeakFilter(cutoff_frequency_hz=3500.0, gain_db=-2.2, q=1.2),
        ])
        sfx_all = sfx_board(sfx.T, sr).T.astype(np.float32)
        ir_room = build_concert_hall_ir(sr=sr, t60=1.0, seed=99)[: int(0.8 * sr)]
        sfx_rv = np.stack([fftconvolve(sfx_all[:, i], ir_room[:, i])[:N] for i in range(2)], axis=1).astype(np.float32)
        sfx_all = sfx_all + sfx_rv * np.float32(0.14)
        for a, b in silences:
            mute_buf(sfx_all, a, b, sr=sr, ramp=0.05)
        Lm, Ls = gated_rel_db(mus, sr=sr), gated_rel_db(sfx, sr=sr)
        g_sfx = float(10.0 ** ((Lm + sfx_rel_db - Ls) / 20.0))
        premix += sfx_all * np.float64(g_sfx)

    # 3. Direct stems (critical narrative SFX bypassing SFX bus attenuation)
    for stem in (direct_stems or []):
        st = stem[:N].astype(np.float64)
        if st.ndim == 1:
            st = np.stack([st, st], axis=1)
        premix[: len(st)] += st

    # 4. K-weighted short-term loudness riding along chapter target curve
    if tgt_curve:
        tt, ss = short_term_lufs(premix, sr=sr)
        tg = np.interp(tt, [t for t, _ in tgt_curve], [v for _, v in tgt_curve])
        live = ss > -56.0
        for a, b in silences:
            live &= ~((tt > a - 1.5) & (tt < b + 1.5))
        for a, b in cues.get("quiet", []):
            live &= ~((tt > a - 0.5) & (tt < b + 0.3))
        for a, b in (protect_windows or []):
            live &= ~((tt > a) & (tt < b))
        g = np.where(live, tg - ss, 0.0)
        g = np.clip(g, -9.0, 10.0)
        g = uniform_filter1d(g, 24, mode="nearest")
        gain = 10.0 ** (np.interp(np.arange(N) / sr, tt, g) / 20.0)
        z = (premix * gain[:, None]).astype(np.float32)
    else:
        z = premix.astype(np.float32)

    # 5. Pre-mastering silence guard
    for a, b in silences:
        mute_buf(z, a, b, sr=sr, ramp=0.06)

    # 6. Studio mastering EQ + glue + integrated LUFS trim + 4x TP limiter
    master_board = Pedalboard([
        HighpassFilter(cutoff_frequency_hz=28.0),
        LowShelfFilter(cutoff_frequency_hz=110.0, gain_db=0.9, q=0.7),
        PeakFilter(cutoff_frequency_hz=3100.0, gain_db=-0.8, q=1.1),
        HighShelfFilter(cutoff_frequency_hz=9500.0, gain_db=1.1, q=0.7),
        Compressor(threshold_db=-14.5, ratio=1.6, attack_ms=40.0, release_ms=240.0),
    ])
    z = master_board(z.T, sr).T.astype(np.float32)
    z *= np.float32(10.0 ** ((target_lufs - integrated_lufs(z, sr=sr)) / 20.0))
    z = tp_limit(z, sr=sr, ceil_db=ceil_db)

    # 7. Final post-limiter dead-silence guard (inner core of each silence window)
    for a, b in silences:
        pad = min(0.08, max(0.02, (b - a) * 0.1))
        mute_buf(z, a + pad, b - pad * 0.5, sr=sr, ramp=0.02)

    L = integrated_lufs(z, sr=sr)
    tp = 20.0 * np.log10(float(np.max(np.abs(resample_poly(z.astype(np.float64), 4, 1, axis=0)))) + 1e-12)
    _, st = short_term_lufs(z, sr=sr)
    valid = st[st > -40.0]
    dyn = float(np.percentile(valid, 95) - np.percentile(valid, 10)) if len(valid) else 0.0

    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), z, sr, subtype="PCM_24")
    print(f"[Master] {out_wav} | LUFS={L:.2f} | TP={tp:.2f} dBFS | DynRange(P95-P10)={dyn:.1f} dB", flush=True)
    return {"lufs": L, "true_peak_db": tp, "dyn_range_db": dyn}


def main() -> int:
    ap = argparse.ArgumentParser(description="Cinema dynamic mix & mastering CLI")
    ap.add_argument("--music", required=True, help="Input orchestral WAV (48 kHz)")
    ap.add_argument("--out", required=True, help="Output 24-bit mastered WAV")
    ap.add_argument("--sfx", help="Optional background SFX WAV")
    ap.add_argument("--cues", help="Optional cues.json with hits/silences/quiet/tgt_curve")
    ap.add_argument("--lufs", type=float, default=-14.5, help="Target integrated LUFS (default -14.5)")
    args = ap.parse_args()

    music, sr = sf.read(args.music, dtype="float32")
    sfx = sf.read(args.sfx, dtype="float32")[0] if args.sfx else None
    cues = json.load(open(args.cues, encoding="utf-8")) if args.cues else {}
    tgt_curve = [tuple(p) for p in cues.get("tgt_curve", [])] or None
    mix_and_master(music, args.out, sr=sr, cues=cues, sfx_bus=sfx, tgt_curve=tgt_curve, target_lufs=args.lufs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
