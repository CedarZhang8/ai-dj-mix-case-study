# How an AI does a DJ mix — two case studies
# AI 如何做 DJ 混音 —— 两次混音的案例研究

<table><tr>
<td><img src="paper/figures/roit/still_chop.jpg" width="420"><br><sub>ROIT: the chop panel appears while the chop happens (placeholder poster)</sub></td>
<td><img src="paper/figures/comeon/still_drop.jpg" width="420"><br><sub>COMEON: Clawd on a two-deck UI</sub></td>
</tr></table>

**English** · An LLM coding agent (Claude, in Claude Code) made two complete DJ mixes from folders of songs. It **cannot hear**: every musical decision came from programs that turn audio into things it can read, and every check was a measurement. This repository holds both pipelines and a long bilingual paper organised around three questions:

1. **Seeing**: how does a program make music observable (tempo, beats, downbeats, stems, word timing, chroma, loudness, band shares), and how does the agent read and use those observables?
2. **Operating**: how are DJ techniques (double drops, loop rolls, stems, pitch play, slip brakes, chopping, echo and freeze, beat jumps, scratches) turned into computations?
3. **Verifying**: how does the agent confirm that a mix and its effects really changed the audio, and changed it correctly, and what can measurement not see?

A fourth part records the **human loop**: seven rounds of listening feedback on ROIT, and which of about 40 comments measurement could have caught (about 8).

**中文** · 一个大语言模型编程智能体（Claude，运行在 Claude Code 中）从歌曲文件夹出发，完成了两份完整的 DJ 混音。它**听不见声音**：所有音乐决策都来自把音频变成可读对象的程序，所有检查都是测量。本仓库包含两条流水线和一篇围绕三个问题展开的中英双语长文：

1. **看见**：程序如何让音乐可观测（速度、拍、强拍、分轨、逐词时间、色度、响度、频段占比），智能体如何读、如何用这些对象？
2. **操作**：DJ 技巧（双重高潮、循环倍减、分轨叠混、音调弹奏、滑音刹车、切音拼贴、回声与冻结、跳拍、搓碟）如何变成计算？
3. **验证**：智能体如何确认混音和效果真的、正确地改变了音频？测量又看不见什么？

第四部分记录**人耳闭环**：ROIT 的七轮试听反馈，以及约 40 条意见中测量本可以发现的那约 8 条。

📄 **Paper / 论文**: [English](paper/paper_en.md) · [中文](paper/paper_zh.md) · ROIT round-by-round record / 逐轮记录: [ITERATIONS.md](cases/roit/ITERATIONS.md)

---

## The two cases / 两个案例

| | COMEON | ROIT |
|---|---|---|
| Material / 素材 | 36 EDM tracks, 85–172 BPM | 13 *League of Legends* / *VALORANT* songs (orchestral, rock, electronic, K-pop, rap, metal), 61.5–175 BPM, with .lrc lyrics |
| Length / 时长 | 44:30, 35 transitions | 19:21, 14 transitions, 49 effect events |
| Engine / 引擎 | tracks + master tempo curve + transition grammar | unlimited-deck clip engine: any beat range of any song, any ratio (1, 3:2, 1:2), any stem mix, any automation |
| Analysis / 分析 | classic DSP | classic DSP + Demucs stems + Whisper word timing |
| Verification / 验证 | alignment, bass entry, silence, true peak | + per-band jump check with source baselines, whole-set spectral review, drop impact |
| Master / 母带 | −9.67 LUFS, −1.30 dBTP | −9.6 LUFS, −1.07 dBTP |
| Listening feedback / 人耳反馈 | 1 comment after delivery | 7 rounds, ~40 comments, 8 versions |
| Video / 视频 | paper-cutout Clawd + two-deck UI | poster + small Clawd + panels that appear with each effect |

<table><tr>
<td><img src="paper/figures/roit/fig_r1_feedback_matrix.png" width="420"><br><sub>What the listener said after each ROIT version</sub></td>
<td><img src="paper/figures/roit/fig_r5_filter_snap.png" width="420"><br><sub>A filter snap-back the jump check measured (+64 dB sub step), v3 vs v8</sub></td>
</tr><tr>
<td><img src="paper/figures/roit/fig_r3_burn_dfy.png" width="420"><br><sub>The hardest transition, solved in v8: dotted echo + freeze + low-pass fade-in</sub></td>
<td><img src="paper/figures/comeon/fig9_failure_case.png" width="420"><br><sub>COMEON's failure case: every metric passed</sub></td>
</tr></table>

## Main findings / 主要发现

- **The engineering can be very precise**: drum alignment within 0–8 ms in overlaps, true peak ≤ −1.07 dBTP, no clipping. **工程层面可以做到很高精度。**
- **A per-band jump check, with each jump attributed to a rendered clip and compared against the source, reproduced 4 of the 6 problems the listener reported in ROIT v3**, and found more (a −62 dB sub drop at a beat jump). After it was introduced, "sudden / jumpy" complaints nearly stopped. **逐频段跳变检查复现了 v3 的 6 条意见中的 4 条，此后"突然""跳跃"类批评几乎消失。**
- **But measurement covers a small share of what a listener hears.** Felt tempo, lyric meaning, male/female vocal splices and steps in mood were the bulk of later feedback. The hardest transition failed six rounds in a row; its final position was found by the listener. **但测量只覆盖人耳意见的一小部分。** 最难的衔接连续 6 轮没有通过，最终位置是听众指出的。
- **The division of labour that worked**: the agent sees, operates and measures until a version is clean by measurement; the ear judges whether it is musically right. The interface is a timestamped tracklist. **有效的分工：智能体负责看见、操作和测量；人耳负责音乐判断；接口是一份带时间戳的曲目单。**

---

## Pipelines / 流水线

**COMEON**

```mermaid
flowchart LR
  A[songs/*.mp3] --> B[analyze.py<br/>tempo, first grid, bar maps]
  B --> C[analyze2.py<br/>4-way beat-phase consensus<br/>downbeats, key]
  C --> D[plan.py<br/>5 acts, 35 transitions as data]
  D --> E[timeline.py<br/>master tempo curve]
  E --> F[engine.py<br/>R2 stretch · x-corr alignment<br/>3-band EQ · filters · FX · master]
  F --> G[(comeon_mix.wav)]
  F --> H[verify.py · diag.py]
  G --> I[viz_data.py → render_video.py]
```

**ROIT**

```mermaid
flowchart LR
  A[songs/*.mp3 + .lrc] --> L[lrc.py<br/>timed lyrics]
  A --> S[stems.py<br/>Demucs htdemucs_ft]
  S --> W[words.py<br/>Whisper on the vocal stem]
  S --> G[tempo_scan.py · grid.py<br/>drum-stem grids, downbeat votes]
  G --> V[beatview.py<br/>manual audit]
  V --> P[setlist.py<br/>clips + events as data]
  W --> P
  P --> R[render.py<br/>parallel per-clip render → sum → master]
  R --> M[(roit_mix.wav)]
  R --> Q[seamcheck.py · specreview.py · qa.py<br/>jumps, spectrum, drops, alignment]
  Q -->|listen, comment, revise| P
  M --> X[roit_viz.py → roit_video.py]
```

## Repository map / 目录

```
paper/
  paper_en.md, paper_zh.md     the paper (25 sections, 4 parts) / 论文
  figures/comeon/, figures/roit/
cases/comeon/
  src/          analysis, plan.py (the set), engine, QA, video; research/ = exploratory scripts
  data/         per-track analysis (36 JSON), db_override.json (manual downbeat decisions)
  results/      tracklist, render / QA logs, alignment diagnosis
  run_pipeline.sh
cases/roit/
  src/          lrc, stems, words, tempo_scan, grid, beatview, harm, loudness   (seeing / 看见)
                mix.py (clip engine), setlist.py (v8 set), render.py           (operating / 操作)
                qa.py, seamcheck.py, specreview.py                             (verifying / 验证)
                tracklist.py, roit_viz.py, roit_video.py, vid_*.py             (tracklist and video)
                make_figures.py; history/setlist_v1..v7.py (every earlier version)
  data/         audited beat grids (13), tempo scan, loudness table, grid_override.json
  results/      render_log_v8.json, tracklist_v8.txt, qa/ (seamcheck v4–v8, specreview v6–v8),
                spectrogram_v8/ (whole-set spectrogram rows)
  ITERATIONS.md every round of feedback, in the listener's words, with diagnosis and change
  run_pipeline.sh
requirements.txt, requirements-roit.txt
```

## Reproduce / 复现

Audio is not included; you need the same songs. 仓库不含音频，需要自备同样的歌曲。

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

**COMEON** (about 3 min per render on a 10-core laptop, video about 15 min):

```bash
MIX_SONGS_DIR=/path/to/comeon_songs bash cases/comeon/run_pipeline.sh
```

**ROIT** needs PyTorch, Demucs and Whisper. **Large downloads**: the torch wheel is about 139 MB, and on first use Demucs `htdemucs_ft` downloads about 320 MB and Whisper small about 461 MB. ROIT 需要 PyTorch、Demucs 和 Whisper。**下载量较大**：torch 约 139 MB，首次运行时 Demucs 约 320 MB、Whisper small 约 461 MB。

```bash
pip install -r requirements-roit.txt
MIX_SONGS_DIR=/path/to/roit_songs bash cases/roit/run_pipeline.sh
```

- ROIT uses the audited grids in `cases/roit/data/` by default, because the bar numbers in `setlist.py` assume them. `REANALYSE=1` reruns the tempo scan and grid analysis; then re-audit downbeats with `python src/beatview.py <id>` and put corrections in `data/grid_override.json`. ROIT 默认使用 `data/` 里审计过的网格；`REANALYSE=1` 会重新分析，之后需要重新审计强拍。
- An earlier version can be re-rendered by copying `src/history/setlist_vN.py` over `src/setlist.py`. Later engine changes apply to every version, so this is approximate. 历史版本可以重渲染，但引擎的后续改动对所有版本生效，结果是近似的。
- The video uses the poster at `ROIT_POSTER` if set, otherwise a placeholder. 视频海报用 `ROIT_POSTER` 指定，否则用占位图。
- All paths can be overridden with `MIX_SONGS_DIR`, `MIX_WORK_DIR` and `MIX_OUT_DIR`.

**Both arrangements are hand-written for these songs.** `plan.py` and `setlist.py` refer to each song's own analysed bars. To mix your own music, run the analysis, read the bar maps / `beatview` output, and write your own arrangement — which is what the agent did. **两份编排都是针对这些歌手写的**，要混自己的歌，请先跑分析、读小节视图，再写自己的编排。

## What is not in this repo / 本仓库不包含

- **No audio, no videos**: source songs, rendered mixes and videos contain copyrighted music. 不含音频和视频（版权音乐）。
- **No lyric text or word timings**: `.lrc` files, `lyrics.json` and Whisper outputs stay local. The paper quotes only a few words where a technique depends on them. 不含歌词文本和逐词时间；论文只在技巧依赖时引用个别词。
- **No poster**: the ROIT video used the owner's poster (real people and game logos); the stills here use a placeholder. 不含海报；截图使用占位图。
- Published instead: all code, the audited beat grids, tempo scans, loudness tables, render logs, QA reports and spectrogram images. 公开的是全部代码、审计过的网格、速度扫描、响度表、渲染日志、质检报告和频谱图。

## Known issues / 已知问题

**COMEON** (paper §13.1, §15.1, §19.1)
- 28:07 *In My Arms → Sorcerer*: phrase cut 2 bars early, then 0.94 s of silence; heard as a "brake". 乐句提前截断加静音，听起来像刹车。
- 12:49 *Cold Signal → TAKE MY LOVE* and a few short overlaps: probable half-beat misalignment. 可能错位半拍。
- 2:04: two bass lines overlap for about 4 bars (the `swap` parameter was ignored for swap-type transitions). 引擎缺陷导致两条低音重叠约 4 小节。

**ROIT** (paper §16.6, §17.4, §23)
- The bass-clash detector counts kick and bass together in 40–250 Hz, so most of its v8 flags are false alarms ("one kick + one bass"). 低频冲突检测把底鼓和贝斯算在一起，误报多。
- Jump-check thresholds (7 dB, 0.4 s, 4 dB) were calibrated only against the six v3 comments. 阈值只用 v3 的 6 条意见校准过。
- Whisper word timing is rough and failed on Fire Again; word boundaries come from vocal-stem onsets instead. Whisper 逐词时间粗糙，词边界改用人声起音。
- All listening judgments come from one listener. 所有人耳判断都来自同一位听众。

## Credits / 致谢

- Made by **Claude** (Anthropic) in Claude Code; direction and every round of listening by the repository owner. 由 Claude 制作；方向与每一轮试听来自仓库所有者。
- **Clawd** is the Claude Code mascot, drawn here as fan art. Clawd 是 Claude Code 的吉祥物，本项目为同人绘制。
- All songs belong to their artists and labels; game names belong to their publishers. 歌曲版权归各自艺人与厂牌，游戏名称归各自发行商。
- Built with librosa, Pedalboard / Rubber Band, Demucs, Whisper, NumPy / SciPy / Numba, skia-python, imageio-ffmpeg and matplotlib.

Code is released under the MIT License (see `LICENSE`). 代码以 MIT 许可证发布。
