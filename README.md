# Cinematic Orchestra Scoring (Python Zero-DAW Pipeline)

<!-- DIRECT_DOWNLOAD_START -->
## 📦 官方免 Git 直链下载（国内朋友可直接下载压缩包，带防篡改 SHA-256 校验）

- **Release 发布页**：https://github.com/diaomaonoble/cinematic-orchestra-scoring/releases/tag/v1.0.0
- **压缩包直链（28 KB）**：https://github.com/diaomaonoble/cinematic-orchestra-scoring/releases/download/v1.0.0/Cinematic-Orchestra-Scoring-v1.0.0.zip
- **校验文件直链**：https://github.com/diaomaonoble/cinematic-orchestra-scoring/releases/download/v1.0.0/CHECKSUMS.sha256
- **整包 SHA-256**：`B2013F02E43389AB5B59D776CCD6B744C7C5A26F9BF0466B4B983D872CC01302`

> **免折腾提示**：不需要会用 `git`！直接点上方压缩包直链下载（若网络访问 GitHub 较慢，可开代理或用常用下载器拉取），**落盘后先核对 SHA-256 严格等于 `B2013F02E43389AB5B59D776CCD6B744C7C5A26F9BF0466B4B983D872CC01302`** 再解压；然后把整个解压目录交给你的本机 AI（Claude Code / Antigravity / Cursor / Codex / Hermes / Trae）并复制下方提示词即可全自动跑通！
<!-- DIRECT_DOWNLOAD_END -->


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

## ⭐ 支持与交流

如果这个工具帮你省下了时间，欢迎顺手点一下右上角的 **⭐ Star** 收藏防走丢，也让更多有需要的朋友看到！  
遇到问题或有改进想法，欢迎直接提 [Issue](https://github.com/diaomaonoble/cinematic-orchestra-scoring/issues) 或 PR。

## License
MIT
