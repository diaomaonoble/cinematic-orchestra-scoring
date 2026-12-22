"""Zero-dependency millisecond-accurate Standard MIDI File (SMF) writer.

All timestamps and durations are in seconds:
  division = 1000 ticks/beat, tempo = 1,000,000 us/beat -> 1 tick = 1 ms.
This lets scores express exact picture-locked timestamps, smooth accelerando,
and rubato without tempo-map rounding drift.
"""
import struct


def _vlq(n: int) -> bytes:
    n = int(max(0, n))
    b = [n & 0x7F]
    n >>= 7
    while n:
        b.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(b))


class Part:
    """Single instrument track on one MIDI channel."""

    def __init__(self, name: str, program: int = 0, bank: int = 0,
                 ch: int | None = None, pan: int = 64, vol: int = 100):
        self.name = name
        self.program = int(program)
        self.bank = int(bank)
        self.ch = ch
        self.pan = int(pan)
        self.vol = int(vol)
        self.notes: list[tuple[float, float, int, int]] = []  # (t, dur, pitch, vel)
        self.cc: list[tuple[float, int, int]] = []            # (t, cc_num, val)

    def note(self, t: float, dur: float, pitch: int | None, vel: int = 90) -> None:
        if pitch is None or dur <= 0:
            return
        self.notes.append((float(t), float(dur), int(pitch), int(max(1, min(127, vel)))))

    def chord(self, t: float, dur: float, pitches, vel: int = 80) -> None:
        for p in pitches:
            self.note(t, dur, p, vel)

    def expr(self, t0: float, t1: float, v0: float, v1: float,
             step: float = 0.05, cc: int = 11) -> None:
        """Linear MIDI CC ramp (default CC11 Expression) from t0 to t1."""
        if t1 <= t0:
            self.cc.append((float(t0), int(cc), int(round(max(0, min(127, v1))))))
            return
        n = max(1, int((t1 - t0) / step))
        for i in range(n + 1):
            frac = i / n
            val = int(round(v0 + (v1 - v0) * frac))
            self.cc.append((t0 + (t1 - t0) * frac, int(cc), max(0, min(127, val))))


def assign_channels(parts: list[Part]) -> None:
    """Assign MIDI channels (reserving ch 9 for drums; max 15 melodic parts per SMF)."""
    c = 0
    for p in parts:
        if p.ch == 9:
            continue
        if c == 9:
            c += 1
        assert c < 16, "Too many parts for a single 16-channel MIDI file"
        p.ch = c
        c += 1


def write_mid(path, parts: list[Part]) -> None:
    """Write a format-1 SMF where 1 tick == 1 millisecond."""
    tracks = []
    # Track 0: tempo meta-event (1,000,000 us/quarter = 60 BPM -> 1 tick = 1 ms)
    tempo = b"\x00\xff\x51\x03" + (1000000).to_bytes(3, "big")
    tracks.append(tempo + b"\x00\xff\x2f\x00")

    for p in parts:
        ch = 0 if p.ch is None else int(p.ch)
        ev: list[tuple[int, int, bytes]] = [
            (0, 0, bytes([0xB0 | ch, 0, p.bank if ch != 9 else 0])),
            (0, 0, bytes([0xB0 | ch, 32, 0])),
            (0, 1, bytes([0xC0 | ch, p.program])),
            (0, 2, bytes([0xB0 | ch, 10, p.pan])),
            (0, 2, bytes([0xB0 | ch, 7, p.vol])),
            (0, 2, bytes([0xB0 | ch, 11, 127])),
        ]
        for t, c, v in p.cc:
            ev.append((max(0, int(round(t * 1000))), 3, bytes([0xB0 | ch, int(c), max(0, min(127, int(v)))])))
        for t, d, n, v in p.notes:
            a = max(0, int(round(t * 1000)))
            b = max(a + 1, int(round((t + d) * 1000)))
            ev.append((a, 5, bytes([0x90 | ch, int(n), int(v)])))
            ev.append((b, 4, bytes([0x80 | ch, int(n), 0])))
        ev.sort(key=lambda e: (e[0], e[1]))

        out = bytearray()
        last = 0
        for tk, _, data in ev:
            out += _vlq(tk - last) + data
            last = tk
        out += b"\x00\xff\x2f\x00"
        tracks.append(bytes(out))

    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), 1000))
        for tr in tracks:
            f.write(b"MTrk" + struct.pack(">I", len(tr)) + tr)
