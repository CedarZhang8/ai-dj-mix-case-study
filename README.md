# COMEON MIX — an AI agent mixes 36 EDM tracks without ears
# COMEON MIX —— 一个听不见声音的 AI 智能体，混了 36 首 EDM

![drop moment](paper/figures/still_drop.jpg)

**English** · An LLM coding agent (Claude, in Claude Code) was handed a folder of EDM tracks and asked to *mix them like a DJ*: find each track's character and mix points, give the set emotion, build-ups and drops, add effects, and deliver one audio file. Later it also made a paper-cut-out music video in which the Claude Code mascot **Clawd** plays the set on a dual-deck DJ interface. The agent **cannot hear**. Every decision was made from signal analysis and every check was a measurement. This repository holds the full pipeline and a **bilingual, academic-style case study**. The study covers the plans, technical decisions, the methods that failed, an objective evaluation, and an honest dissection of what still went wrong.

**中文** · 一个大语言模型编程智能体（Claude，运行在 Claude Code 中）拿到一个 EDM 文件夹，被要求"像 DJ 那样把它们 mix 起来"：找每首歌的特点和衔接点，让 set 有情绪、有 build-up、有 drop，加上效果器，最后交付一个完整音频。之后它又制作了一段纸片动画音乐视频，由 Claude Code 吉祥物 **Clawd** 在双 Deck DJ 界面上"打碟"。智能体**听不见声音**：所有决策都来自信号分析，所有检查都是测量。本仓库包含完整流水线，以及一份**中英双语的学术风格案例研究**。报告涵盖制作计划、技术决策、失败过的方法、客观评估，以及对仍然存在的问题的如实剖析。

📄 **Paper / 论文**: [English](paper/paper_en.md) · [中文](paper/paper_zh.md)

---

## Results at a glance / 成果概览

| | |
|---|---|
| Tracks / 曲目 | 36 (one 11-min DJ mix in the folder was excluded / 排除了文件夹里一段 11 分钟的现成 mix) |
| Length / 时长 | 44:30 audio · 44:37 video (3 s title + 4 s outro / 3 秒片头 + 4 秒片尾) |
| Tempo / 速度 | continuous ride 85 → 133 BPM, finale jump to 172 / 连续推速 85→133，压轴跳到 172 |
| Transitions / 过渡 | 35: 26 drop-swap, 4 EQ blend, 3 reverb wash, 1 echo-out, 1 tempo jump |
| Effects / 效果器 | 29 HPF sweeps, 28 echo/reverb throws, 23 impacts, 16 risers, 3 loop rolls, 3 drop pauses, 1 vinyl brake |
| Alignment / 对齐 | 24/30 overlaps with 0–0.7 ms residual; post-hoc analysis found probable half-beat errors in ~6 short overlaps / 事后分析发现约 6 段短重叠可能错位半拍 |
| Master / 母带 | −9.67 LUFS integrated, −1.30 dBTP, 0 clipped samples |
| Video / 视频 | 1920×1080 @ 30 fps, ≈ 80,300 frames, A/V offset 0.0 ms at 3 checkpoints |
| Human verdict / 人耳评价 | one transition "doesn't connect at all" (28:07) — invisible to every metric / 一处"完全没衔接好"，所有指标都没发现 |

<table><tr>
<td><img src="paper/figures/fig1_tempo_curve.png" width="420"></td>
<td><img src="paper/figures/fig9_failure_case.png" width="420"></td>
</tr><tr>
<td><img src="paper/figures/still_transition.jpg" width="420"></td>
<td><img src="paper/figures/still_heaven.jpg" width="420"></td>
</tr></table>

---

## Pipeline / 流水线

```mermaid
flowchart LR
  A[songs/*.mp3] --> B[analyze.py<br/>tempo, first grid, bar maps]
  B --> C[analyze2.py<br/>4-way beat-phase consensus<br/>downbeats, key]
  C --> D[plan.py<br/>5 acts, 35 transitions as data]
  D --> E[timeline.py<br/>master tempo curve]
  E --> F[engine.py<br/>R2 time-stretch · x-corr alignment<br/>3-band EQ · filters · FX · mastering]
  F --> G[(comeon_mix.wav / .mp3)]
  F --> H[verify.py · diag.py<br/>objective QA]
  G --> I[viz_data.py<br/>per-frame automation, VU, spectrum]
  I --> J[render_video.py<br/>skia paper scene + DJ UI]
  J --> K[(comeon_mix_video.mp4)]
```

## Repository map / 目录

```
src/
  config.py           paths (env-overridable) / 路径配置（可用环境变量覆盖）
  analyze.py          pass 1: tempo + first beat grid + bar maps + key
  analyze2.py         pass 2: consensus beat phase, downbeats (uses data/db_override.json)
  plan.py             the set: order, home tempi, 35 transitions, per-track FX  ← hand-authored
  timeline.py         master tempo curve, placement, stretch-ratio checks
  engine.py           renderer: stretch → align → mixer/FX → master
  verify.py, diag.py  objective QA; post-hoc wide-lag alignment diagnosis
  viz_data.py         precompute everything the video needs
  render_video.py     video renderer (stills / preview clip / full, parallel segments + audio mux)
  vid_common.py, vid_scene.py, vid_clawd.py, vid_ui.py   paper-style drawing modules
  verify_video.py     stream/duration/AV-offset check
  make_figures.py     all figures in paper/
  research/           exploratory scripts kept for transparency (grid checks, groove folds, estimators)
data/analysis/        per-track analysis results (36 JSON) / 每首歌的分析结果
data/db_override.json manual downbeat decisions (paper §4.3)
results/              tracklist, render/QA logs, alignment metadata, diagnosis
paper/                paper_en.md, paper_zh.md, figures/
```

## Reproduce / 复现

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
mkdir songs && cp /path/to/your/tracks/*.mp3 songs/      # audio is NOT included / 不含音频
python src/analyze.py        # pass 1
python src/analyze2.py       # pass 2 (writes data/analysis/)
python src/timeline.py
python src/engine.py         # -> output/comeon_mix.wav, .mp3  (≈3 min on a 10-core laptop)
python src/verify.py output
python src/viz_data.py
python src/render_video.py still 131 1326.6          # preview frames -> work/stills/
python src/render_video.py full output/comeon_mix_video.mp4   # ≈15 min, 8 processes
```

Or run everything with `./run_pipeline.sh`. Paths default to `songs/`, `work/` and `output/` and can be overridden with `MIX_SONGS_DIR`, `MIX_WORK_DIR` and `MIX_OUT_DIR`.

**Important:** `plan.py` is hand-written for *these* 36 tracks. Bar numbers refer to each track's own analysed bar grid. To mix your own music, run the analysis, read the bar maps in `data/analysis/*.json` (the `barmap` field) and write your own plan. That is exactly what the agent did (paper §4.4, §5).

**重要：** `plan.py` 是针对*这 36 首歌*手写的，小节号指的是每首歌自己的分析网格。要混你自己的歌，请先跑分析，阅读 `data/analysis/*.json` 里的小节图（`barmap` 字段），再写你自己的方案。智能体当初也是这样做的（论文 4.4、第 5 节）。

## What is not in this repo / 本仓库不包含

- **No audio.** The source tracks, the rendered mix and the video contain copyrighted music by their respective artists, and the video is 1.4 GB. Only derived analysis data (tempo, key, bar-level energy) and code are published.
- **不含任何音频**：原曲、混音成品和视频都包含各自艺人的版权音乐，视频也有 1.4GB。仓库只发布代码和派生的分析数据（速度、调性、小节能量）。

## Known issues / 已知问题

Details are in the paper, §7, §8 and §10.

- 28:07 *In My Arms → Sorcerer*: the phrase is cut 2 bars early, then 0.94 s of silence. Listeners hear it as a "brake". 乐句提前两小节截断，随后 0.94 秒静音，听起来像"刹车"。
- 12:49 *Cold Signal → TAKE MY LOVE* and a few other short overlaps: probable half-beat misalignment. 可能整体错位半拍。
- 2:04 *Weekend → Warm up*: two bass lines overlap for about 4 bars because the `swap` parameter was ignored for swap-type transitions (engine bug). 引擎缺陷导致两条低音重叠约 4 小节。
- Classical DSP only. A neural beat tracker was blocked in the agent's sandbox. 只用了经典 DSP（神经网络节拍跟踪器的下载被沙箱拦截）。

## Credits / 致谢

- Made by **Claude** (Anthropic) in Claude Code, directed and listened to by the repository owner. 由 Claude 制作，仓库所有者负责方向与试听。
- **Clawd** is the Claude Code mascot, drawn here as paper-cut fan art. Clawd 是 Claude Code 的吉祥物，本项目为同人风格绘制。
- All songs belong to their respective artists and labels. 所有歌曲版权归各自艺人与厂牌所有。
- Built with librosa, Pedalboard / Rubber Band, NumPy / SciPy / Numba, skia-python, imageio-ffmpeg and matplotlib.

Code is released under the MIT License (see `LICENSE`). 代码以 MIT 许可证发布。
