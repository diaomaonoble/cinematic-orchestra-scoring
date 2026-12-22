"""Hybrid Studio Symphonic Orchestra Renderer.

Combines:
- VSCO-2-CE studio SFZ samples rendered via sfizz_render
- MuseScore_General.sf2 (HQ) rendered via FluidSynth
- Empirical RMS level calibration + 3D concert-hall seating panning
- Physically-modeled 3D Symphony Hall stereo convolution reverb (shoebox early
  reflections + 3-band velvet-noise diffuse late tail)
- Per-bus studio EQ & dynamics glue via Spotify's pedalboard

Run `python orchestra_engine.py --check` to verify local tool & soundbank paths.
"""
from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, sosfilt
from pedalboard import (
    Compressor,
    HighShelfFilter,
    HighpassFilter,
    LowShelfFilter,
    LowpassFilter,
    PeakFilter,
    Pedalboard,
)

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from smf import Part, write_mid  # noqa: E402

BELOW_NORMAL = 0x00004000
TARGET_RMS = 0.020


def resolve_audio_env() -> dict[str, Path | None]:
    """Auto-discover local audio tools (env vars override defaults)."""
    candidates: list[Path] = []
    if os.environ.get("AGY_AUDIO_TOOLS"):
        candidates.append(Path(os.environ["AGY_AUDIO_TOOLS"]))
    home = Path.home()
    candidates.extend([
        home / "audio_tools",
        home / "Desktop" / "Claude" / "historical mateialiism" / "agy_opt" / "audio_tools",
        Path.home() / "audio_tools",
        Path.cwd() / "audio_tools",
    ])
    audio_tools = next((p for p in candidates if p.is_dir()), candidates[0])

    # sfizz_render
    sfizz_cands = [
        Path(os.environ["AGY_SFIZZ"]) if os.environ.get("AGY_SFIZZ") else None,
        audio_tools / "sfizz" / "bin" / "Release" / "sfizz_render.exe",
        audio_tools / "sfizz" / "bin" / "sfizz_render.exe",
        audio_tools / "sfizz" / "bin" / "sfizz_render",
        Path(shutil.which("sfizz_render")) if shutil.which("sfizz_render") else None,
    ]
    sfizz = next((p for p in sfizz_cands if p and p.is_file()), None)

    # FluidSynth
    fs_cands = [
        Path(os.environ["AGY_FLUIDSYNTH"]) if os.environ.get("AGY_FLUIDSYNTH") else None,
        Path(shutil.which("fluidsynth")) if shutil.which("fluidsynth") else None,
        audio_tools / "fluidsynth" / "bin" / "fluidsynth.exe",
        Path.home() / "audio_tools" / "fluidsynth" / "bin" / "fluidsynth.exe",
    ]
    fluidsynth = next((p for p in fs_cands if p and p.is_file()), None)

    vsco = audio_tools / "VSCO-2-CE"
    ms_sf2 = audio_tools / "MuseScore_General.sf2"

    return {
        "audio_tools": audio_tools if audio_tools.is_dir() else None,
        "sfizz": sfizz,
        "vsco": vsco if vsco.is_dir() else None,
        "fluidsynth": fluidsynth,
        "ms_sf2": ms_sf2 if ms_sf2.is_file() else None,
    }


# Instrument routing:
#   (engine, spec, range_lo, range_hi, emp_rms, musical_gain, pan [-1..+1], bus, rev_send)
# engine='sfz': spec = filename in VSCO-2-CE
# engine='sf2': spec = (program, bank, is_drum) in MuseScore_General.sf2
SPEC: dict[str, tuple] = {
    # Strings (VSCO-2-CE)
    "vln":       ("sfz", "ViolinEnsSusVib.sfz",        55, 86, 0.00863, 0.96, -0.45, "str",   0.32),
    "vlsus":     ("sfz", "ViolinEnsSusVib.sfz",        55, 86, 0.00863, 0.90, -0.35, "str",   0.38),
    "vla":       ("sfz", "ViolaEnsSusVib.sfz",         48, 84, 0.02577, 0.88, -0.15, "str",   0.34),
    "vc":        ("sfz", "CelloEnsSusVib.sfz",         36, 77, 0.03712, 0.98,  0.30, "str",   0.30),
    "cb":        ("sfz", "ContrabassSusVB.sfz",        24, 60, 0.00914, 1.02,  0.50, "str",   0.22),
    "svn":       ("sfz", "SViolinVib.sfz",             55, 96, 0.01393, 1.15, -0.22, "solo",  0.26),
    "pizz_hi":   ("sfz", "ViolinEnsPizz.sfz",          55, 86, 0.00419, 0.64, -0.28, "str",   0.26),
    "pizz_lo":   ("sfz", "CelloEnsPizz.sfz",           36, 67, 0.00642, 0.80,  0.28, "str",   0.24),
    "trem_hi":   ("sfz", "ViolinEnsTrem.sfz",          55, 86, 0.01004, 0.85, -0.32, "str",   0.36),
    "trem_lo":   ("sfz", "CelloEnsTrem.sfz",           36, 72, 0.04236, 0.85,  0.26, "str",   0.34),
    "vln_ms":    ("sf2", (48, 0, False),               48, 96, 0.03307, 0.42, -0.38, "str",   0.42),

    # Brass (VSCO-2-CE)
    "hn":        ("sfz", "FHornSus.sfz",               36, 77, 0.02013, 1.14, -0.30, "brass", 0.34),
    "hn1":       ("sfz", "FHornSus.sfz",               36, 77, 0.02013, 1.12, -0.18, "brass", 0.30),
    "tpt":       ("sfz", "TrumpetSusVib.sfz",          52, 84, 0.00946, 1.10,  0.22, "brass", 0.32),
    "tpt2":      ("sfz", "TrumpetSus.sfz",             52, 84, 0.03166, 0.96,  0.14, "brass", 0.30),
    "mtp":       ("sfz", "TrumpetStraightMuteSus.sfz", 58, 84, 0.01535, 0.95,  0.20, "brass", 0.28),
    "tbn":       ("sfz", "TromboneSus.sfz",            34, 65, 0.00893, 1.10,  0.38, "brass", 0.34),
    "tuba":      ("sfz", "TubaSus.sfz",                29, 62, 0.01745, 1.05,  0.48, "brass", 0.26),

    # Woodwinds (VSCO-2-CE + Pan Flute SF2)
    "fl":        ("sfz", "FluteExpVib.sfz",            60, 96, 0.00912, 0.92, -0.14, "wind",  0.30),
    "ob":        ("sfz", "OboeSusVib.sfz",             58, 89, 0.01055, 0.98,  0.14, "wind",  0.28),
    "cl":        ("sfz", "ClarinetSus.sfz",            50, 90, 0.01313, 0.95, -0.20, "wind",  0.30),
    "bsn":       ("sfz", "BassoonVib.sfz",             36, 72, 0.01968, 0.92,  0.22, "wind",  0.28),
    "pan":       ("sf2", (75, 0, False),               55, 88, 0.03449, 0.88, -0.08, "wind",  0.34),

    # Keys / Plucked / Mallet
    "pno":       ("sf2", (0, 0, False),                21, 108, 0.01165, 1.08,  0.00, "keys",  0.32),
    "cel":       ("sf2", (8, 0, False),                60, 108, 0.01127, 0.78,  0.18, "keys",  0.38),
    "glk":       ("sfz", "Glockenspiel.sfz",           67, 96,  0.00129, 0.42, -0.22, "keys",  0.36),
    "harp":      ("sfz", "Harp.sfz",                   28, 101, 0.00568, 0.92, -0.52, "keys",  0.38),
    "org":       ("sfz", "OrganLoud.sfz",              36, 96,  0.01023, 0.98,  0.00, "keys",  0.46),
    "mar":       ("sfz", "Marimba.sfz",                48, 96,  0.00433, 0.78, -0.18, "keys",  0.28),
    "kal":       ("sf2", (108, 0, False),              48, 88,  0.00816, 0.65,  0.25, "keys",  0.32),

    # Choir (MuseScore_General HQ)
    "ch":        ("sf2", (52, 0, False),               45, 84,  0.02197, 0.88,  0.00, "choir", 0.48),
    "ooh":       ("sf2", (53, 0, False),               45, 84,  0.02703, 0.76,  0.00, "choir", 0.52),

    # Percussion
    "bell":      ("sfz", "TubularBells.sfz",           60, 79,  0.01593, 0.82, -0.12, "perc",  0.44),
    "timp":      ("sfz", "Timpani.sfz",                36, 60,  0.00349, 0.90, -0.15, "perc",  0.30),
    "timp_roll": ("sfz", "TimpaniRolls.sfz",           36, 60,  0.00680, 0.95, -0.15, "perc",  0.32),
    "kit":       ("sf2", (48, 0, True),                27, 87,  0.02211, 0.82,  0.00, "perc",  0.28),
    "taiko":     ("sf2", (116, 0, False),              30, 60,  0.01765, 0.88,  0.12, "perc",  0.32),

    # Atmospheric Synth (MuseScore_General HQ, warm & subtle)
    "pad":       ("sf2", (89, 0, False),               36, 84,  0.01397, 0.50,  0.00, "synth", 0.45),
    "sweep":     ("sf2", (95, 0, False),               36, 84,  0.02234, 0.42,  0.00, "synth", 0.45),
    "arp":       ("sf2", (46, 0, False),               36, 96,  0.02005, 0.46,  0.15, "synth", 0.36),
}


def clamp_oct(m: int, lo: int, hi: int) -> int:
    while m < lo:
        m += 12
    while m > hi:
        m -= 12
    return max(lo, min(hi, m))


def build_concert_hall_ir(sr: int = 48000, t60: float = 2.15, seed: int = 1871) -> np.ndarray:
    """Physically-inspired 3D Symphony Hall stereo impulse response.

    - 12 asymmetric shoebox early reflection taps (13-81 ms)
    - Velvet-noise sparse diffuse late tail (~2180 impulses/sec, zero metallic ringing)
    - 3-band frequency-dependent RT60 decay + 7.2 kHz air absorption + 35 ms bloom
    """
    rng = np.random.default_rng(seed)
    L = int((t60 * 1.35 + 0.05) * sr)
    ir = np.zeros((L, 2), dtype=np.float64)

    er_taps = [
        (0.013, 0.48, 0.32), (0.017, 0.28, 0.46), (0.021, 0.40, 0.38),
        (0.026, 0.34, 0.24), (0.031, 0.22, 0.35), (0.037, 0.30, 0.28),
        (0.043, 0.25, 0.20), (0.049, 0.19, 0.26), (0.056, 0.21, 0.18),
        (0.064, 0.16, 0.19), (0.072, 0.15, 0.14), (0.081, 0.12, 0.13),
    ]
    for td, gl, gr in er_taps:
        idx = int(td * sr)
        ir[idx, 0] += gl * (1 if rng.random() > 0.3 else -1)
        ir[idx + int(rng.integers(-8, 9)), 1] += gr * (1 if rng.random() > 0.3 else -1)

    pre = int(0.026 * sr)
    tail_len = L - pre
    t = np.arange(tail_len) / sr
    dense = np.zeros((tail_len, 2), dtype=np.float64)
    grid = 22
    for ch in range(2):
        n_cells = tail_len // grid
        offs = rng.integers(0, grid, size=n_cells)
        signs = rng.choice([-1.0, 1.0], size=n_cells)
        idxs = np.arange(n_cells) * grid + offs
        dense[idxs, ch] = signs

    sos_lo = butter(2, 320, "low", fs=sr, output="sos")
    sos_mid = butter(2, [320, 2600], "bandpass", fs=sr, output="sos")
    sos_hi = butter(2, 2600, "high", fs=sr, output="sos")

    b_lo = sosfilt(sos_lo, dense, axis=0) * np.exp(-6.91 * t / (t60 * 1.18))[:, None]
    b_mid = sosfilt(sos_mid, dense, axis=0) * np.exp(-6.91 * t / t60)[:, None]
    b_hi = sosfilt(sos_hi, dense, axis=0) * np.exp(-6.91 * t / (t60 * 0.58))[:, None]
    sos_air = butter(2, 7200, "low", fs=sr, output="sos")
    tail = sosfilt(sos_air, 0.88 * b_lo + 1.00 * b_mid + 0.62 * b_hi, axis=0)

    atk = int(0.035 * sr)
    tail[:atk] *= np.sin(np.linspace(0, np.pi / 2, atk))[:, None]
    ir[pre:pre + tail_len] += tail * 0.35

    sos_hp = butter(2, 55, "high", fs=sr, output="sos")
    ir = sosfilt(sos_hp, ir, axis=0)
    energy = np.sqrt(np.mean((ir ** 2).sum(0)))
    return (ir / max(energy, 1e-9)).astype(np.float32)


def apply_pan(stereo: np.ndarray, pan: float) -> np.ndarray:
    """Constant-power orchestral seating pan with 35% natural stereo cross-bleed."""
    if abs(pan) < 1e-4:
        return stereo
    angle = (pan + 1.0) * (math.pi / 4.0)
    gl = math.cos(angle) * math.sqrt(2.0)
    gr = math.sin(angle) * math.sqrt(2.0)
    out = stereo.copy()
    L, R = stereo[:, 0], stereo[:, 1]
    out[:, 0] = L * (0.35 + 0.65 * gl) + R * (0.12 * max(0.0, -pan))
    out[:, 1] = R * (0.35 + 0.65 * gr) + L * (0.12 * max(0.0, pan))
    return out


def make_bus_boards() -> dict[str, Pedalboard]:
    """Studio EQ & gentle dynamics glue per orchestral bus."""
    return {
        "str": Pedalboard([
            HighpassFilter(cutoff_frequency_hz=36.0),
            PeakFilter(cutoff_frequency_hz=230.0, gain_db=1.6, q=0.9),
            PeakFilter(cutoff_frequency_hz=2800.0, gain_db=-1.2, q=1.4),
            HighShelfFilter(cutoff_frequency_hz=8500.0, gain_db=1.8, q=0.7),
            Compressor(threshold_db=-18.0, ratio=1.8, attack_ms=25.0, release_ms=180.0),
        ]),
        "solo": Pedalboard([
            HighpassFilter(cutoff_frequency_hz=120.0),
            PeakFilter(cutoff_frequency_hz=420.0, gain_db=1.8, q=1.0),
            PeakFilter(cutoff_frequency_hz=3400.0, gain_db=-2.2, q=1.8),
            HighShelfFilter(cutoff_frequency_hz=9000.0, gain_db=1.5, q=0.7),
            Compressor(threshold_db=-20.0, ratio=2.0, attack_ms=18.0, release_ms=140.0),
        ]),
        "brass": Pedalboard([
            HighpassFilter(cutoff_frequency_hz=42.0),
            PeakFilter(cutoff_frequency_hz=320.0, gain_db=1.8, q=0.8),
            PeakFilter(cutoff_frequency_hz=3200.0, gain_db=-2.4, q=1.5),
            LowpassFilter(cutoff_frequency_hz=12500.0),
            Compressor(threshold_db=-16.0, ratio=2.2, attack_ms=15.0, release_ms=160.0),
        ]),
        "wind": Pedalboard([
            HighpassFilter(cutoff_frequency_hz=80.0),
            PeakFilter(cutoff_frequency_hz=500.0, gain_db=1.2, q=0.9),
            HighShelfFilter(cutoff_frequency_hz=8000.0, gain_db=1.2, q=0.7),
        ]),
        "keys": Pedalboard([
            HighpassFilter(cutoff_frequency_hz=32.0),
            PeakFilter(cutoff_frequency_hz=200.0, gain_db=1.4, q=0.8),
            HighShelfFilter(cutoff_frequency_hz=7500.0, gain_db=1.0, q=0.7),
        ]),
        "choir": Pedalboard([
            HighpassFilter(cutoff_frequency_hz=105.0),
            PeakFilter(cutoff_frequency_hz=650.0, gain_db=1.5, q=0.9),
            PeakFilter(cutoff_frequency_hz=3000.0, gain_db=-2.5, q=1.2),
            LowpassFilter(cutoff_frequency_hz=9500.0),
        ]),
        "perc": Pedalboard([
            HighpassFilter(cutoff_frequency_hz=28.0),
            LowShelfFilter(cutoff_frequency_hz=90.0, gain_db=1.5, q=0.7),
            PeakFilter(cutoff_frequency_hz=4500.0, gain_db=-1.0, q=1.2),
        ]),
        "synth": Pedalboard([
            HighpassFilter(cutoff_frequency_hz=60.0),
            LowpassFilter(cutoff_frequency_hz=3400.0),
        ]),
    }


def _render_one(key: str, part: Part, out_dir: Path, sr: int, env: dict[str, Path | None]):
    eng, spec, lo, hi, *_ = SPEC[key]
    is_drum = eng == "sf2" and spec[2]
    p_clean = Part(
        key,
        0 if eng == "sfz" else spec[0],
        0 if eng == "sfz" else spec[1],
        9 if is_drum else 0,
        pan=64,
        vol=100,
    )
    p_clean.cc = list(part.cc)
    for t, d, m, v in part.notes:
        m2 = m if is_drum else clamp_oct(m, lo, hi)
        p_clean.notes.append((t, d, m2, int(max(1, min(127, v)))))
    if not p_clean.notes:
        return key, None

    mid = out_dir / f"{key}.mid"
    wav = out_dir / f"{key}.wav"
    write_mid(mid, [p_clean])
    flags = BELOW_NORMAL if os.name == "nt" else 0

    if eng == "sfz":
        if not env["sfizz"] or not env["vsco"]:
            raise FileNotFoundError("Missing sfizz_render or VSCO-2-CE. Set AGY_AUDIO_TOOLS or run --check.")
        sfz_path = str(env["vsco"] / spec)
        cmd = [
            str(env["sfizz"]), "--sfz", sfz_path, "--midi", str(mid), "--wav", str(wav),
            "-s", str(sr), "-q", "2", "-p", "128",
        ]
    else:
        if not env["fluidsynth"] or not env["ms_sf2"]:
            raise FileNotFoundError("Missing fluidsynth or MuseScore_General.sf2. Set AGY_FLUIDSYNTH / AGY_AUDIO_TOOLS.")
        cmd = [
            str(env["fluidsynth"]), "-ni", "-q", "-g", "0.5", "-r", str(sr),
            "-o", "synth.reverb.active=0", "-o", "synth.chorus.active=0",
            "-o", "synth.polyphony=512", "-o", "synth.cpu-cores=1",
            "-F", str(wav), "-T", "wav", "-O", "float", str(env["ms_sf2"]), str(mid),
        ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    return key, wav


def render_orchestra(
    parts_dict: dict[str, Part],
    out_dir: str | Path,
    end_s: float,
    sr: int = 48000,
    workers: int = 6,
    t60: float = 2.15,
    wet_gain: float = 0.46,
    hall_seed: int = 1871,
) -> np.ndarray:
    """Render all instrument parts, stage in 3D hall, process buses, return stereo float32."""
    env = resolve_audio_env()
    out_dir = Path(out_dir)
    stems_dir = out_dir / "stems_orchestra"
    stems_dir.mkdir(parents=True, exist_ok=True)

    jobs: dict[str, Part] = {}
    for name, p in parts_dict.items():
        if not p.notes:
            continue
        if name == "pizz":
            p_hi, p_lo = Part("pizz_hi", 45), Part("pizz_lo", 45)
            p_hi.cc, p_lo.cc = list(p.cc), list(p.cc)
            for n_ in p.notes:
                (p_hi if n_[2] >= 55 else p_lo).notes.append(n_)
            if p_hi.notes:
                jobs["pizz_hi"] = p_hi
            if p_lo.notes:
                jobs["pizz_lo"] = p_lo
        elif name == "trem":
            p_hi, p_lo = Part("trem_hi", 44), Part("trem_lo", 44)
            p_hi.cc, p_lo.cc = list(p.cc), list(p.cc)
            for n_ in p.notes:
                (p_hi if n_[2] >= 55 else p_lo).notes.append(n_)
            if p_hi.notes:
                jobs["trem_hi"] = p_hi
            if p_lo.notes:
                jobs["trem_lo"] = p_lo
        elif name in SPEC:
            jobs[name] = p
            if name == "vln":
                p_ms = Part("vln_ms", 48)
                p_ms.cc = list(p.cc)
                p_ms.notes = list(p.notes)
                jobs["vln_ms"] = p_ms

    print(f"[Orchestra] Rendering {len(jobs)} tracks ({workers} workers)...", flush=True)
    rendered: dict[str, Path] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_render_one, k, p, stems_dir, sr, env): k for k, p in jobs.items()}
        for f in as_completed(futs):
            k, w = f.result()
            if w is not None:
                rendered[k] = w
                print(f"  + {k:10s} ({len(jobs[k].notes):4d} notes) [{SPEC[k][0].upper()}]", flush=True)

    N = int((end_s + 2.5) * sr)
    bus_names = ("str", "solo", "brass", "wind", "keys", "choir", "perc", "synth")
    buses = {b: np.zeros((N, 2), dtype=np.float32) for b in bus_names}

    for k, w in rendered.items():
        _, _, _, _, emp_rms, mgain, pan, bus, _ = SPEC[k]
        y, r_sr = sf.read(str(w), dtype="float32")
        assert r_sr == sr, f"Sample rate mismatch: {r_sr} != {sr}"
        if y.ndim == 1:
            y = np.stack([y, y], axis=1)
        cal = (TARGET_RMS / emp_rms) * mgain
        y = apply_pan(y[:N] * np.float32(cal), pan)
        buses[bus][: len(y)] += y

    boards = make_bus_boards()
    dry_mix = np.zeros((N, 2), dtype=np.float32)
    wet_in = np.zeros((N, 2), dtype=np.float32)
    for b, buf in buses.items():
        if np.abs(buf).max() < 1e-6:
            continue
        proc = boards[b](buf.T, sr).T.astype(np.float32)
        dry_mix += proc
        wet_ratio = np.float32(0.32 if b != "choir" else 0.48)
        wet_in += proc * wet_ratio

    print(f"[Orchestra] Convolving 3D Symphony Hall IR (t60={t60:.2f}s)...", flush=True)
    ir = build_concert_hall_ir(sr=sr, t60=t60, seed=hall_seed)
    rv_l = fftconvolve(wet_in[:, 0], ir[:, 0])[:N]
    rv_r = fftconvolve(wet_in[:, 1], ir[:, 1])[:N]
    rv = np.stack([rv_l, rv_r], axis=1).astype(np.float32)

    hp = butter(2, 30, "high", fs=sr, output="sos")
    return sosfilt(hp, dry_mix + rv * np.float32(wet_gain), axis=0).astype(np.float32)


def main() -> int:
    parser = argparse.ArgumentParser(description="Hybrid Studio Orchestra Engine diagnostics")
    parser.add_argument("--check", action="store_true", help="Verify local binaries, soundbanks, and Python packages")
    args = parser.parse_args()
    if args.check:
        env = resolve_audio_env()
        ok = True
        print("=== Cinematic Orchestra Scoring Environment Check ===")
        for k, v in env.items():
            status = "OK" if v is not None else "MISSING"
            if v is None:
                ok = False
            print(f"  {k:12s}: [{status}] {v}")
        print(f"  instruments : {len(SPEC)} studio patches calibrated")
        return 0 if ok else 1
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
