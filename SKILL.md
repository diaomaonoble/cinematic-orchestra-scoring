---
name: cinematic-orchestra-scoring
description: >-
  Use this skill when composing, orchestrating, picture-locking, mixing,
  mastering, or auditing cinematic symphonic music for videos, documentaries,
  animations, or motion graphics using Python MIDI synthesis (VSCO-2-CE SFZ via
  sfizz + MuseScore_General SF2 via FluidSynth + 3D concert hall convolution +
  Spotify pedalboard mastering). Activate whenever the user asks to score a
  video, fix musical phrasing/tempo-to-picture sync, refine film mix dynamics,
  or perform release-grade audio QA.
---

# Cinematic Orchestra Scoring & Picture-Locked Mastering

End-to-end pipeline for turning a video cut and emotional script into a studio-grade, picture-locked symphonic soundtrack (`-14.5 LUFS`, `-1.0 dBFS` true peak, wide cinema dynamic range) without relying on DAW GUIs.

## Architecture Overview

1. **Score & Cue Sheet (`smf.py`)**: Write frame-accurate MIDI parts in pure Python (`1 tick = 1 ms`) alongside a JSON cue sheet (`cues`, `hits`, `silences`, `quiet`).
2. **Hybrid Studio Rendering ([orchestra_engine.py](./scripts/orchestra_engine.py))**:
   - **VSCO-2-CE SFZ** (`sfizz_render.exe`) for acoustic strings, brass, woodwinds, harp, organ, marimba, timpani, and tubular bells.
   - **MuseScore_General.sf2** (`fluidsynth`) for grand piano, celesta, choir, taiko, kit, pan flute, atmospheric pads, and subtle high-register string shimmer.
   - Empirical RMS calibration, 3D orchestral seating pan, per-bus `pedalboard` EQ/glue, and 3-band velvet-noise 3D Symphony Hall convolution IR.
3. **Cinema Mixing & Mastering ([mix_master_template.py](./scripts/mix_master_template.py))**: K-weighted BS.1770 short-term loudness riding, pre-hit breath dips, direct-stem narrative SFX routing, post-reverb dead-silence enforcement, and 4× oversampled true-peak brickwall limiting.
4. **Mandatory Ear + Waveform QA ([audio_qa.py](./scripts/audio_qa.py))**: Automated waveform forensics + MP3 slice export for human/agent listening before muxing.

## Step-by-Step Workflow

### 1. Environment Check
Before writing score code, verify that `sfizz_render`, `fluidsynth`, `VSCO-2-CE`, `MuseScore_General.sf2`, and Python audio packages (`numpy`, `scipy`, `soundfile`, `pedalboard`) resolve cleanly:

```bash
python scripts/orchestra_engine.py --check
```

If tools live in a custom folder, set `AGY_AUDIO_TOOLS` (folder containing `VSCO-2-CE/`, `MuseScore_General.sf2`, `sfizz/`) and/or `AGY_FLUIDSYNTH` (path to `fluidsynth` binary). See [Orchestration & Setup Guide](./references/orchestration_guide.md) for bootstrap instructions.

### 2. Spotting Session (Picture-Lock Before Writing a Single Note)
Map the video cut into a structured cue sheet (`cues.json`) **before** composing:
- **`cues`**: Chapter boundaries `[start_s, end_s]`, mood, key, tempo, and target loudness (`TGT` curve, e.g. `-22.5 LUFS` whisper → `-11.6 LUFS` climax for ~10–11 dB cinema dynamic range).
- **`hits`**: Exact visual impact timestamps (seconds) requiring a 60 ms pre-hit breath dip (`-5.0 dB`).
- **`silences`**: Exact `[start_s, end_s]` windows for directorial dead silence (1.0–1.8 s before major emotional eruptions or post-climax black holds).
- **`quiet`** / **`protect_windows`**: Intimate solo/SFX windows excluded from automatic K-weighted gain riding.

### 3. Compose & Orchestrate with `smf.py`
Use [smf.py](./scripts/smf.py) (`Part`, `note`, `chord`, `expr`) with the 38-instrument roster in [orchestration_guide.md](./references/orchestration_guide.md). Follow these **mandatory directorial rules**:

- **Strict Motif Fidelity (Zero Syllable Stutter)**: When quoting or varying a well-known melody, verify every note 1-to-1 against its lyrics/syllables. Never accidentally double notes or leave stray pickup notes dangling at phrase ends (`strip_end_pick=True`). Change harmony, instrumentation, register, or orchestration freely—never distort recognizable melodic contour.
- **True Picture-Locked Accelerando / Rubato**: When visuals speed up (e.g., an accelerating clock), drive a genuine musical `accelerando` (smoothly shortening beat duration `dt`) whose peak aligns to the **exact frame** the animation locks or cuts. Never let music keep accelerating after the visual has stopped.
- **Coherent Emotional Arc (No Rollercoaster)**: Avoid jarring tempo cliffs (e.g., sudden sluggish drops) or colliding duets across hard scene cuts. Cleanly fade or mute the prior mood before entering a contrasting world.
- **Director's Silences**: Leave 1.0–1.8 s of true black silence before huge eruptions (e.g., solo bugle charge) or intimate transitions (cosmos → black silence → solo sound cue → solo piano).
- **Respect Sample-Zone Safety Limits**: Never push SFZ/GM flute or choir `ooh` into shrill top octaves (`> C6`) or ultra-low CC11 fadeouts where breathiness turns hoarse/raspy. Consult the safety table in [orchestration_guide.md](./references/orchestration_guide.md).

### 4. Render Hybrid Symphony
Import `render_orchestra` from [orchestra_engine.py](./scripts/orchestra_engine.py):

```python
from orchestra_engine import render_orchestra
import soundfile as sf

mix = render_orchestra(parts_dict, out_dir="build", end_s=duration_s, sr=48000, workers=6)
sf.write("build/music.wav", mix, 48000, subtype="PCM_24")
```

### 5. Mix, Route Direct Stems, & Master
Use [mix_master_template.py](./scripts/mix_master_template.py) (either imported via `mix_and_master(...)` or customized per project):
- **Direct-Stem Routing for Critical Narrative SFX**: Route crucial quiet/emotional cues (e.g., a baby cry, a whisper, a clock tick) as a **dedicated direct stem** bypassing the general `-11 dB` background SFX bus attenuation, and exclude its window from K-weighted gain riding.
- **Post-Reverb Silence Guard**: Always enforce silence windows **both** before mixing AND **after** reverb convolution and mastering compression (with 40–120 ms anti-click ramps), otherwise reverb tails bleed through dramatic black holds.
- **Watch Synthetic SFX Noise**: Audit legacy/synthesized SFX tracks (e.g., white-noise whooshes) against delicate string passages—duck or filter harsh broadband SFX (`-18 dB`) so strings remain silky.
- **Release Target**: `-14.5 LUFS` integrated, `-1.0 dBFS` 4× oversampled true peak, 24-bit 48 kHz WAV master (mux to video as AAC `320k`, `48 kHz`).

### 6. Mandatory Ear + Waveform QA Before Final Mux
Never ship a master without passing **both** automated forensics and ear inspection:

```bash
# 1. Automated forensics + silence-window verification
python scripts/audio_qa.py build/final_master.wav --cues build/cues.json

# 2. Export short MP3 slices for every new or edited cue, then listen via read_file
python scripts/audio_qa.py build/final_master.wav --slice 50.0 65.0 --slice-out build/qa_clock.mp3
```

**Pass Criteria**:
- Integrated loudness within `-14.5 ± 0.5 LUFS`; True Peak `<= -0.95 dBFS`; `0` hard clips; DC offset `< 0.001`.
- Zero unintended dead-silence gaps outside `cues.json["silences"]` and zero click/pop sample discontinuities (`> 0.35` single-sample jump).
- Every declared silence window averages `< -60 dBFS`.
- Every modified transition, motif quotation, and delicate ending listened to directly via MP3 slice to catch hoarseness, stuttering notes, or buried SFX.
