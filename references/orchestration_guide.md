# Orchestration, Acoustics & Environment Reference

Detailed technical reference for `cinematic-orchestra-scoring`. Only read this when selecting instruments, tuning mixes, diagnosing timbral artifacts, or bootstrapping tools on a new machine.

---

## 1. Instrument Roster (`SPEC` in `orchestra_engine.py`)

All instruments are empirically calibrated to `TARGET_RMS = 0.020 @ vel=90`, placed on a realistic 3D concert stage (`pan` in `[-1.0 L .. +1.0 R]`), and routed to studio `pedalboard` buses.

### Strings (`str` / `solo` buses)
| Key | Engine | Patch | Safe Pitch Range | Pan | Bus | Notes |
|---|---|---|---|---:|---|---|
| `vln` | SFZ | `ViolinEnsSusVib.sfz` | G3–D6 (55–86) | `-0.45` | `str` | Auto-layers subtle `vln_ms` velvet shimmer |
| `vlsus` | SFZ | `ViolinEnsSusVib.sfz` | G3–D6 (55–86) | `-0.35` | `str` | Softer sustained inner violins |
| `vla` | SFZ | `ViolaEnsSusVib.sfz` | C3–C6 (48–84) | `-0.15` | `str` | Warm mid-register harmonic glue |
| `vc` | SFZ | `CelloEnsSusVib.sfz` | C2–F5 (36–77) | `+0.30` | `str` | Noble lyrical melody & warm bass |
| `cb` | SFZ | `ContrabassSusVB.sfz` | C1–C4 (24–60) | `+0.50` | `str` | Deep orchestral foundation |
| `svn` | SFZ | `SViolinVib.sfz` | G3–C7 (55–96) | `-0.22` | `solo` | Expressive solo violin |
| `pizz` | SFZ | Auto-split `pizz_hi` (≥G3) / `pizz_lo` (<G3) | C2–D6 (36–86) | `∓0.28` | `str` | Crisp orchestral pizzicato |
| `trem` | SFZ | Auto-split `trem_hi` (≥G3) / `trem_lo` (<G3) | C2–D6 (36–86) | `∓0.30` | `str` | Suspense / crisis tremolo |

### Brass (`brass` bus)
| Key | Engine | Patch | Safe Pitch Range | Pan | Notes |
|---|---|---|---|---:|---|
| `hn` / `hn1` | SFZ | `FHornSus.sfz` | C2–F5 (36–77) | `-0.30` / `-0.18` | Heroic warmth, dual horn lines |
| `tpt` | SFZ | `TrumpetSusVib.sfz` | E3–C6 (52–84) | `+0.22` | Expressive solo bugle / lead trumpet |
| `tpt2` | SFZ | `TrumpetSus.sfz` | E3–C6 (52–84) | `+0.14` | Straight ensemble support |
| `mtp` | SFZ | `TrumpetStraightMuteSus.sfz` | A#3–C6 (58–84) | `+0.20` | Tense, eerie, ironic commentary |
| `tbn` | SFZ | `TromboneSus.sfz` | A#1–F4 (34–65) | `+0.38` | Monumental low-mid weight |
| `tuba` | SFZ | `TubaSus.sfz` | F1–D4 (29–62) | `+0.48` | Tectonic brass sub-foundation |

### Woodwinds (`wind` bus)
| Key | Engine | Patch | Safe Pitch Range | Pan | Notes |
|---|---|---|---|---:|---|
| `fl` | SFZ | `FluteExpVib.sfz` | C4–C7 (60–96) | `-0.14` | **Keep ≤ C6 (84)** for smooth tone |
| `ob` | SFZ | `OboeSusVib.sfz` | A#3–F6 (58–89) | `+0.14` | Poignant, pastoral, tragic solo |
| `cl` | SFZ | `ClarinetSus.sfz` | D3–F#6 (50–90) | `-0.20` | Warm narrative woodwind |
| `bsn` | SFZ | `BassoonVib.sfz` | C2–C5 (36–72) | `+0.22` | Dark brooding bass woodwind |
| `pan` | SF2 | GM 75 Pan Flute | G3–E6 (55–88) | `-0.08` | **Avoid high register & low CC11** |

### Keys, Plucked, Choir, Percussion & Pads
| Key | Engine | Patch | Range | Pan | Bus |
|---|---|---|---|---:|---|
| `pno` | SF2 | GM 0 Grand Piano | 21–108 | `0.00` | `keys` |
| `cel` | SF2 | GM 8 Celesta | 60–108 | `+0.18` | `keys` |
| `glk` | SFZ | `Glockenspiel.sfz` | 67–96 | `-0.22` | `keys` |
| `harp` | SFZ | `Harp.sfz` | 28–101 | `-0.52` | `keys` |
| `org` | SFZ | `OrganLoud.sfz` | 36–96 | `0.00` | `keys` |
| `mar` | SFZ | `Marimba.sfz` | 48–96 | `-0.18` | `keys` |
| `kal` | SF2 | GM 108 Kalimba | 48–88 | `+0.25` | `keys` |
| `ch` | SF2 | GM 52 Choir Aahs | 45–84 | `0.00` | `choir` |
| `ooh` | SF2 | GM 53 Voice Oohs | 45–84 | `0.00` | `choir` |
| `bell` | SFZ | `TubularBells.sfz` | 60–79 | `-0.12` | `perc` |
| `timp` | SFZ | `Timpani.sfz` | 36–60 | `-0.15` | `perc` |
| `timp_roll` | SFZ | `TimpaniRolls.sfz` | 36–60 | `-0.15` | `perc` |
| `kit` | SF2 | GM Drum Kit (ch 9) | 27–87 | `0.00` | `perc` |
| `taiko` | SF2 | GM 116 Taiko Drum | 30–60 | `+0.12` | `perc` |
| `pad` / `sweep` / `arp` | SF2 | GM 89 / 95 / 46 | 36–84 | `0.00` | `synth` |

---

## 2. Sample-Zone Safety & Anti-Artifact Rules

Hard-won lessons from studio QA:

1. **Shrill/Raspy High Woodwinds (`fl`, `pan`)**: Pushing `fl` or `pan` above `C6` (MIDI `84`, e.g., transposing a `D5` line `+12` to `D6–B6`) excites harsh breath noise in SFZ/GM samples. For ethereal cosmic/delicate passages, prefer `vlsus` / `vln` + `cel` + `harp` or keep `fl` in `C5–A5` (`72–81`).
2. **Hoarse Low-CC Choir (`ooh`)**: Dropping `ooh` CC11 below ~`30` while holding sustained chords produces breathy/scratchy formant grit. Fade strings (`vlsus`, `vla`, `vc`) cleanly to zero instead, or layer `ch` at moderate velocity with a smooth volume envelope.
3. **Broadband Synthetic SFX Masking**: White-noise whooshes or wind SFX layered under quiet strings make the strings sound "hoarse" or "distorted." Always inspect SFX stems in isolation and duck broadband SFX by `-15` to `-20 dB` under delicate musical passages.
4. **Reverb Bleed Across Silences**: A 2.15 s symphony hall IR tail will spill into any subsequent dramatic silence unless the mix pipeline zeroes the master buffer **after** convolution and mastering compression (with 40–120 ms anti-click ramps).
5. **Buried Quiet Narrative SFX**: Global SFX buses typically sit `-11 dB` below music. Any storytelling sound effect that must stand alone or pierce softly (baby cry, whisper, key turn) must be extracted into a **direct stem** (`direct_stems`) calibrated to `-12` to `-8 dBFS` peak with its window excluded from automatic loudness riding.

---

## 3. Per-Bus EQ & 3D Symphony Hall Design

- **3D Seating Pan**: Uses 65% constant-power panning + 35% natural cross-bleed so stereo samples retain concert-stage realism without hard-panned headphone fatigue.
- **3D Symphony Hall IR (`build_concert_hall_ir`)**:
  - 12 asymmetric shoebox early reflection taps (`13–81 ms`).
  - Velvet-noise sparse late tail (`~2180 impulses/sec`, zero metallic comb-ringing vs Gaussian noise).
  - 3-band physically modeled RT60 (`low <320 Hz`: `1.18× t60`, `mid`: `1.00× t60`, `high >2.6 kHz`: `0.58× t60`, air rolloff `7.2 kHz`, `35 ms` bloom attack).
- **Per-Bus Pedalboard EQ Highlights**:
  - `str`: HPF `36 Hz`, `+1.6 dB @ 230 Hz` warmth, `-1.2 dB @ 2.8 kHz` anti-edge, `+1.8 dB @ 8.5 kHz` air.
  - `brass`: HPF `42 Hz`, `+1.8 dB @ 320 Hz` chest, `-2.4 dB @ 3.2 kHz` anti-glare, LPF `12.5 kHz`.
  - `choir`: HPF `105 Hz`, `+1.5 dB @ 650 Hz` formant, `-2.5 dB @ 3.0 kHz` anti-bite, LPF `9.5 kHz`.
  - `master`: HPF `28 Hz`, `+0.9 dB @ 110 Hz`, `-0.8 dB @ 3.1 kHz`, `+1.1 dB @ 9.5 kHz`, gentle `1.6:1` glue (`40 ms` attack / `240 ms` release), 4× oversampled true-peak brickwall limiter at `-1.0 dBFS`.

---

## 4. Environment & Tool Resolution

`orchestra_engine.py` auto-discovers binaries and soundbanks in priority order:

1. **Audio Tools Dir (`VSCO-2-CE/`, `MuseScore_General.sf2`, `sfizz/`)**:
   - Env var `AGY_AUDIO_TOOLS`
   - `~/audio_tools`
   - `<user_home>/Desktop/Claude/historical mateialiism/agy_opt/audio_tools` (existing workstation default)
   - `./audio_tools`
2. **FluidSynth (`fluidsynth.exe` / `fluidsynth`)**:
   - Env var `AGY_FLUIDSYNTH`
   - `PATH` (`shutil.which("fluidsynth")`)
   - `<AUDIO_TOOLS>/fluidsynth/...`
   - Known local Windows install path fallback.

### Bootstrapping on a Fresh Machine
- Python packages: `pip install numpy scipy soundfile pedalboard`
- `sfizz`: Download release binary (`sfizz_render`) from [sfztools/sfizz](https://github.com/sfztools/sfizz/releases)
- `VSCO-2-CE`: Download SFZ edition from [Versilian Studios Community Edition](https://github.com/sgossner/VSCO-2-CE)
- `FluidSynth` + `MuseScore_General.sf2`: Install FluidSynth (`winget` / `brew` / release zip) and MuseScore General HQ SoundFont (`~206 MB`)
- `ffmpeg`: Needed by `audio_qa.py --slice` for MP3 preview export and final video muxing (`-c:v copy -c:a aac -b:a 320k -ar 48000`).
