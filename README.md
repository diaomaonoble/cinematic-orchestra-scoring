# Cinematic Orchestra Scoring (Python Zero-DAW Pipeline)

> **Zero DAW. Zero \$1,000 VSTs. Score, mix, 3D-hall master, and loudness-QA a picture-locked symphonic film soundtrack in pure Python.**  
> **不用 DAW、不买天价音源！纯 Python 一键生成毫秒对帧的电影级交响配乐：开源交响音源 + 3D 音乐厅卷积混响 + `-14.5 LUFS` 影院母带 + 波形/试听双质检。**

## Pipeline Architecture

```text
Video Cut + Emotional Script
        │
        ▼
  1. Spotting Sheet (cues.json: chapters, hit points, director's silences)
        │
        ▼
  2. Pure-Python Frame-Accurate MIDI Composer (scripts/smf.py, 1 tick = 1 ms)
        │
        ▼
  3. Hybrid Symphonic Renderer (scripts/orchestra_engine.py)
     ├── VSCO-2-CE SFZ via sfizz_render (strings, brass, woodwinds, harp, timpani...)
     ├── MuseScore_General.sf2 via FluidSynth (grand piano, celesta, choir, taiko...)
     └── RMS calibration + 3D seating pan + per-bus Pedalboard EQ + 3D Symphony Hall IR
        │
        ▼
  4. Cinema Mix & Master (scripts/mix_master_template.py)
     ├── BS.1770 K-weighted loudness riding + 60ms pre-hit breath dips
     ├── Direct-stem narrative SFX routing + post-reverb dead-silence guard
     └── 4x oversampled true-peak limiter (-14.5 LUFS, -1.0 dBFS peak)
        │
        ▼
  5. Mandatory Waveform + Ear QA (scripts/audio_qa.py)
     └── Loudness, true peak, clip/click/DC-offset audit + MP3 QA slice export
```

## Quick Start

```bash
git clone https://github.com/diaomaonoble/cinematic-orchestra-scoring.git
cd cinematic-orchestra-scoring
pip install -r requirements.txt

# Check external synthesis tools (sfizz_render, fluidsynth, VSCO-2-CE, MuseScore_General.sf2)
python scripts/orchestra_engine.py --check

# Quick zero-tool MIDI smoke test
python examples/demo_score.py
```

### External Open-Source Sound Assets (Free / CC0 / MIT)
Install once into `~/audio_tools` (or set `AGY_AUDIO_TOOLS` and `AGY_FLUIDSYNTH`):
- **sfizz** (`sfizz_render`): https://github.com/sfztools/sfizz/releases
- **VSCO-2 Community Edition (CC0)**: https://github.com/sgossner/VSCO-2-CE
- **FluidSynth**: https://github.com/FluidSynth/fluidsynth/releases
- **MuseScore_General.sf2 (MIT)**: https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/

Full setup & 38-instrument safety limits table: see [references/orchestration_guide.md](./references/orchestration_guide.md).

> **让 AI 全自动给你的视频配乐？** 直接复制 [PROMPTS_FOR_AI.md](./PROMPTS_FOR_AI.md) 里的提示词即可。

## License
MIT
