"""Minimal example: write a frame-accurate MIDI part using smf.py (runs without external audio tools)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from smf import Part, assign_channels, write_mid  # noqa: E402


def build_demo_parts() -> list[Part]:
    piano = Part("piano", program=0)
    # Simple C-minor cinematic motif: note(t, dur, pitch, vel)
    melody = [(0.5, 0.9, 60, 64), (1.5, 0.9, 63, 68), (2.5, 1.4, 67, 72), (4.0, 2.0, 72, 78)]
    for t_s, dur_s, pitch, vel in melody:
        piano.note(t_s, dur_s, pitch, vel)

    strings = Part("strings_low", program=48)
    strings.chord(0.5, 5.5, [48, 55, 60], 58)
    parts = [piano, strings]
    assign_channels(parts)
    return parts


if __name__ == "__main__":
    parts = build_demo_parts()
    out = Path(__file__).resolve().parent / "demo_piano.mid"
    write_mid(str(out), parts)
    print(f"Wrote sample MIDI: {out} ({out.stat().st_size} bytes)")
