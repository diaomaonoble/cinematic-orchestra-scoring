"""Automated Cinema Audio Forensics & MP3 Slice Exporter.

Usage:
  # Full forensic QA report + optional silence-window check:
  python audio_qa.py path/to/final_master.wav --cues path/to/cues.json

  # Export a short MP3 slice for direct ear inspection:
  python audio_qa.py path/to/final_master.wav --slice 50.0 65.0 --slice-out qa_clock.mp3
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from mix_master_template import integrated_lufs, short_term_lufs  # noqa: E402


def find_silent_runs(x: np.ndarray, sr: int, thresh_db: float = -65.0, min_dur: float = 0.8):
    """Detect contiguous windows where RMS < thresh_db for >= min_dur seconds."""
    win = int(0.1 * sr)
    n_blk = len(x) // win
    if n_blk == 0:
        return []
    blocks = x[: n_blk * win].reshape(n_blk, win, -1)
    rms = np.sqrt(np.mean(blocks ** 2, axis=(1, 2)))
    silent = 20.0 * np.log10(rms + 1e-12) < thresh_db
    runs = []
    start = None
    for i, is_sil in enumerate(silent):
        if is_sil and start is None:
            start = i
        elif not is_sil and start is not None:
            dur = (i - start) * 0.1
            if dur >= min_dur:
                runs.append((round(start * 0.1, 2), round(i * 0.1, 2), round(dur, 2)))
            start = None
    if start is not None:
        dur = (n_blk - start) * 0.1
        if dur >= min_dur:
            runs.append((round(start * 0.1, 2), round(n_blk * 0.1, 2), round(dur, 2)))
    return runs


def run_qa(wav_path: Path, cues_path: Path | None = None) -> int:
    x, sr = sf.read(str(wav_path), dtype="float32")
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    dur = len(x) / sr

    lufs = integrated_lufs(x, sr=sr)
    os4 = resample_poly(x.astype(np.float64), 4, 1, axis=0)
    tp_db = 20.0 * np.log10(float(np.max(np.abs(os4))) + 1e-12)
    pk_l = 20.0 * np.log10(float(np.max(np.abs(x[:, 0]))) + 1e-12)
    pk_r = 20.0 * np.log10(float(np.max(np.abs(x[:, 1]))) + 1e-12)
    hard_clips = int(np.sum(np.abs(x) >= 0.9995))
    dc_l = float(np.mean(x[:, 0]))
    dc_r = float(np.mean(x[:, 1]))
    # True click/pop detector: isolated 2nd-difference impulse far above local 5 ms RMS
    # (avoids false positives on legitimate loud high-frequency cymbal/percussion transients)
    d2 = np.abs(np.diff(x, n=2, axis=0))
    win_c = max(1, int(0.005 * sr))
    cs = np.concatenate([np.zeros((1, x.shape[1]), dtype=np.float64), np.cumsum(x.astype(np.float64) ** 2, axis=0)], axis=0)
    idx = np.arange(1, len(x) - 1)
    lo = np.clip(idx - win_c, 0, len(x))
    hi = np.clip(idx + win_c, 0, len(x))
    loc_rms = np.sqrt(np.maximum(0.0, (cs[hi] - cs[lo]) / np.maximum(1, (hi - lo)[:, None])))
    click_mask = (d2 > 0.45) & (d2 > 18.0 * (loc_rms + 1e-4))
    click_count = int(np.sum(click_mask))

    _, st = short_term_lufs(x, sr=sr)
    valid = st[st > -40.0]
    dyn = float(np.percentile(valid, 95) - np.percentile(valid, 10)) if len(valid) else 0.0
    sil_runs = find_silent_runs(x, sr)

    print(f"=== Cinema Audio QA: {wav_path.name} ===")
    print(f"  Duration      : {dur:.2f}s ({int(dur // 60)}m{dur % 60:05.2f}s) @ {sr} Hz, {x.shape[1]}ch")
    print(f"  Integrated    : {lufs:.2f} LUFS (target -14.5 ± 0.5)")
    print(f"  True Peak 4x  : {tp_db:.2f} dBFS (ceiling <= -0.95)")
    print(f"  Sample Peaks  : L={pk_l:.2f} dBFS | R={pk_r:.2f} dBFS")
    print(f"  Dynamic Range : {dyn:.1f} dB (P95 - P10)")
    print(f"  Hard Clips    : {hard_clips}")
    print(f"  DC Offset     : L={dc_l:+.6f} | R={dc_r:+.6f}")
    print(f"  Click Spikes  : {click_count}")
    print(f"  Silent Runs   : {sil_runs}")

    issues: list[str] = []
    if abs(lufs - (-14.5)) > 0.8:
        issues.append(f"Integrated loudness {lufs:.2f} LUFS outside -14.5 ± 0.8")
    if tp_db > -0.90:
        issues.append(f"True Peak {tp_db:.2f} dBFS exceeds -0.90 ceiling")
    if hard_clips > 0:
        issues.append(f"Detected {hard_clips} hard clipped samples")
    if max(abs(dc_l), abs(dc_r)) > 0.002:
        issues.append(f"Excessive DC offset ({dc_l:+.5f}, {dc_r:+.5f})")
    if click_count > 0:
        issues.append(f"Detected {click_count} isolated click/pop discontinuities")

    if cues_path and cues_path.is_file():
        cues = json.load(open(cues_path, encoding="utf-8"))
        for a, b in cues.get("silences", []):
            pad = min(0.15, (b - a) * 0.2)
            seg = x[int((a + pad) * sr): int((b - pad) * sr)]
            if len(seg):
                rms_db = 20.0 * np.log10(float(np.sqrt(np.mean(seg ** 2))) + 1e-12)
                print(f"  Cue Silence [{a:.2f}s - {b:.2f}s] core RMS = {rms_db:.1f} dBFS")
                if rms_db > -55.0:
                    issues.append(f"Silence window [{a:.2f}-{b:.2f}s] not quiet ({rms_db:.1f} dBFS)")

    if issues:
        print("FAIL:")
        for it in issues:
            print(f"  - {it}")
        return 1
    print("PASS: All automated audio QA checks clean.")
    return 0


def export_slice(src: Path, t0: float, t1: float, out_mp3: Path) -> int:
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-ss", f"{t0:.3f}", "-to", f"{t1:.3f}",
        "-i", str(src), "-vn", "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"[QA Slice] Exported {t0:.2f}s - {t1:.2f}s -> {out_mp3}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Cinema audio QA & preview slice exporter")
    ap.add_argument("audio", help="Path to WAV/MP4/MP3 audio file")
    ap.add_argument("--cues", help="Optional cues.json to verify declared silence windows")
    ap.add_argument("--slice", nargs=2, type=float, metavar=("START_S", "END_S"),
                    help="Export an MP3 slice for ear verification")
    ap.add_argument("--slice-out", help="Output path for --slice (default qa_slice.mp3)")
    args = ap.parse_args()

    src = Path(args.audio)
    if args.slice:
        out_mp3 = Path(args.slice_out or f"qa_{args.slice[0]:.0f}_{args.slice[1]:.0f}.mp3")
        return export_slice(src, args.slice[0], args.slice[1], out_mp3)
    return run_qa(src, Path(args.cues) if args.cues else None)


if __name__ == "__main__":
    raise SystemExit(main())
