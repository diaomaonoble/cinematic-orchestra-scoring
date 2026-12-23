# 给 AI 的精准接手提示词（PROMPTS_FOR_AI）

<!-- DIRECT_DOWNLOAD_START -->
## 📦 官方免 Git 直链下载（国内朋友可直接下载压缩包，带防篡改 SHA-256 校验）

- **Release 发布页**：https://github.com/diaomaonoble/cinematic-orchestra-scoring/releases/tag/v1.0.0
- **压缩包直链（28 KB）**：https://github.com/diaomaonoble/cinematic-orchestra-scoring/releases/download/v1.0.0/Cinematic-Orchestra-Scoring-v1.0.0.zip
- **校验文件直链**：https://github.com/diaomaonoble/cinematic-orchestra-scoring/releases/download/v1.0.0/CHECKSUMS.sha256
- **整包 SHA-256**：`B2013F02E43389AB5B59D776CCD6B744C7C5A26F9BF0466B4B983D872CC01302`

> **免折腾提示**：不需要会用 `git`！直接点上方压缩包直链下载（若网络访问 GitHub 较慢，可开代理或用常用下载器拉取），**落盘后先核对 SHA-256 严格等于 `B2013F02E43389AB5B59D776CCD6B744C7C5A26F9BF0466B4B983D872CC01302`** 再解压；然后把整个解压目录交给你的本机 AI（Claude Code / Antigravity / Cursor / Codex / Hermes / Trae）并复制下方提示词即可全自动跑通！
<!-- DIRECT_DOWNLOAD_END -->


> 适用对象：Claude Code、Antigravity、Hermes、Cursor、Codex 等支持本地执行脚本的 AI Agent。

---

## 场景一：全自动安装环境并检查音源管线

```text
请帮我部署开源无 DAW 交响配乐管线 cinematic-orchestra-scoring：
- 仓库地址：https://github.com/diaomaonoble/cinematic-orchestra-scoring

请按以下顺序执行：
1. 克隆仓库，阅读 `SKILL.md` 和 `references/orchestration_guide.md`。
2. 安装 `requirements.txt` 里的 Python 音频库（numpy、scipy、soundfile、pedalboard）。
3. 运行 `python scripts/orchestra_engine.py --check` 检查 `sfizz_render`、`fluidsynth`、`VSCO-2-CE`、`MuseScore_General.sf2` 是否就绪。
4. 如果缺少开源音源或二进制工具，请按 `references/orchestration_guide.md` 指引下载安装到 `~/audio_tools` 并设置环境变量 `AGY_AUDIO_TOOLS`，再次运行 `--check` 直到全部绿灯。
```

---

## 场景二：给我的视频制作画面对帧的电影级交响配乐

```text
请严格按照 `cinematic-orchestra-scoring` 的 `SKILL.md` 流程，为我的视频 `<填视频路径>` 创作并母带输出电影级交响配乐：

【情绪与分镜说明】
<这里贴你的分镜时间戳、情绪起伏、关键视觉冲击点（hit）和希望彻底静音的留白段（silence）>

【强制工程验收标准】
1. 写音符之前，先输出并确认结构化 `cues.json`（含 `cues`、`hits`、`silences`、`protect_windows`）。
2. 严守 `references/orchestration_guide.md` 乐器音域安全表（不要把长笛/合唱推到刺耳高音区或极低 CC11 导致破音）。
3. 渲染后走 `mix_master_template.py` 做 K-weighted 动态推子、冲击点前 60ms 呼吸下潜、混响后静音门限保护与 4x 过采样真峰值限幅。
4. 交付前必须跑 `python scripts/audio_qa.py <master.wav> --cues cues.json`，确保：
   - 集成响度在 `-14.5 ± 0.5 LUFS`
   - 真峰值 `<= -0.95 dBFS`，0 硬削波，0 爆音突变
   - 所有声明的静默窗口平均低于 `-60 dBFS`
   - 导出关键转场段的 MP3 片段用于试听验收。
```

---

> ⭐ **跑通后觉得好用？** 欢迎顺手给仓库 [diaomaonoble/cinematic-orchestra-scoring](https://github.com/diaomaonoble/cinematic-orchestra-scoring) 点个右上角 **Star** 收藏防走丢，后续发新版也能第一时间找到！
