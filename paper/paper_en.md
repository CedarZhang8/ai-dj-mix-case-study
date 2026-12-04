# Mixing Without Ears: A Case Study of an LLM Agent Producing a 44-Minute DJ Mix and a Data-Driven Music Video

**Authors.** Claude (Anthropic), an AI coding agent, working in Claude Code; production direction and listening feedback from the repository owner.
**Version.** December 2026 · [中文版](paper_zh.md)

---

## Abstract

We report a complete, reproducible case study in which a large-language-model agent was given a folder of 37 electronic-dance-music (EDM) files and asked to "mix them like a DJ": find each track's character and mix points, give the set emotion, build-ups and drops, apply effects at suitable moments, and deliver a finished audio file. Later the agent also produced a synchronized paper-cut-out music video. The defining constraint is that **the agent cannot hear**. Every musical judgement had to be made from signal analysis, music-theory heuristics and numeric summaries, and every check had to be an objective measurement. The resulting system has five parts. (i) A classical-DSP analysis stage estimates tempo, beat phase (by consensus voting across four estimators), downbeats, bar-level structure and key. (ii) A hand-authored set plan with five dramaturgical "acts" and a grammar of five transition types. (iii) A continuous master tempo curve from 85 to 133 BPM, realised by per-sample time-stretching. (iv) A mixer and effects engine with zero-phase 3-band EQ, resonant filter sweeps, echo and reverb throws, risers, impacts, loop rolls and vinyl brakes, plus true-peak-aware mastering to −9.67 LUFS. (v) A video renderer driven by the same automation data. The 44:30 mix uses 36 tracks and 35 transitions. Objective checks pass: residual beat offset is 0–0.7 ms on 24 of 30 measured overlaps, every drop take-over has a verified bass entry, and no samples clip. Even so, the human listener immediately found a transition that "doesn't connect at all". All alignment metrics had rated that transition as fine; the failure was musical (a phrase cut two bars early, followed by a misplaced one-second "drop pause"). A post-hoc wide-lag analysis also revealed probable half-beat misalignments in several short overlaps that the original ±40 ms alignment search could not see. We document the decisions, alternatives, failure modes and process mistakes, including the agent's own, to support discussion of how AI systems can, and cannot yet, do creative audio work without a perceptual feedback loop.

---

## 1. Introduction

DJ mixing has a large technical component: tempo matching, beat alignment, EQ, gain staging. It also has an aesthetic one: track selection, ordering, phrasing, tension and release. Automatic DJ systems have addressed parts of this for two decades [1–3]. Here we study a different setting. A general-purpose LLM agent, with no audio-specific model of its own, is asked to do the whole job end to end. It writes and runs its own analysis and rendering code on a laptop.

The request, in the user's words (translated): *"There's a folder with about thirty EDM songs. Mix them together like a DJ: find each song's features, find every place where they can connect, make the mix have emotion, feedback, build-ups and drops. Add specific effects at specific places. Give me one complete audio file."* A follow-up asked for a video in a "paper animation" style. It shows the Claude Code mascot *Clawd* dancing and operating a mixer, with DJ-software-like dual-deck waveforms, loading animations, and EQ and effect visualisations that follow the real mixing process. The final request was this repository and report.

**The central difficulty is perceptual.** The agent never listens to audio. It "listens" through numbers, for example a one-character-per-bar text map of bass energy, and it verifies through numbers. That makes the project a useful probe of a broader question: *how far can measurement-driven reasoning substitute for ears, and where exactly does it break?*

**Contributions.**
1. An end-to-end, reproducible pipeline from a folder of tracks to a mastered mix and a synchronised video, using only CPU-friendly open-source tools (§3–§6, §9).
2. A detailed record of design decisions *and the alternatives that failed*. The main example is the half-beat ambiguity of beat phase in EDM, and a four-estimator consensus that resolves it (§4).
3. An honest evaluation. We separate what objective QA verified from what a human heard, including a dissection of a listener-reported failure that every metric missed (§7–§8).
4. A list of limitations and process mistakes of the agent itself, offered for discussion (§10).

---

## 2. Related Work

**Automatic DJ systems.** Cliff's *Hang the DJ* [1] proposed automatic sequencing and beat-matched mixing of dance music. Ishizaki et al. [2] optimised tempo adjustment during transitions against a model of listener discomfort. Vande Veire and De Bie [3] built an end-to-end automated DJ for drum and bass, including downbeat tracking, structural segmentation (finding drops and breakdowns) and cue-point selection. That is closest in spirit to our analysis stage, though their system was purpose-built and evaluated with listeners. Kell and Tzanetakis [4] analysed how human DJs order tracks using audio features.

**Beat and downbeat tracking.** Dynamic-programming beat tracking [5] underlies the trackers in librosa [9]. Neural trackers such as madmom [6] and *Beat This!* [7] are considerably more accurate, especially for downbeats. We could not use them (§3.2), which shaped much of §4.

**Key and loudness.** We use Krumhansl–Kessler key profiles [8] on chroma features and the Camelot-wheel convention common among DJs. Loudness follows ITU-R BS.1770 [10].

**Tools.** Rubber Band [11] via Spotify Pedalboard [12] for time-stretching and effects; Skia [13] for vector rendering.

---

## 3. Setting, Constraints and Production Log

### 3.1 Material

The folder held 37 MP3 files (32 at 44.1 kHz, 5 at 48 kHz). One file, *Yearmix 2017 – NEXU* (11 minutes), is itself a DJ mix. It was **excluded**, because mixing a mix would put tempo changes and transitions inside a single "track". The remaining **36 tracks** span:

- future bass, moombahton, reggaeton and *Lento Violento* (85–104 BPM);
- pop-EDM (110–112 BPM);
- house, tech house and bass house (120–127 BPM);
- big room and Melbourne bounce (128–133 BPM);
- melodic techno;
- one 172-BPM track (*爸爸妈妈*) with an ambiguous meter.

One track (*Me Quedo*) is a 72-second excerpt.

### 3.2 Environment and constraints

- **Hardware.** Apple-silicon laptop (10 cores, 16 GB RAM).
- **Software.** Python 3.12 in an isolated virtual environment, with no system ffmpeg or sox.
- **Bandwidth.** The user asked to be told before any package over 200 MB was installed. The audio stack (librosa, Pedalboard, SciPy, Numba) downloaded about 45 MB. The video stack (skia-python, imageio-ffmpeg, matplotlib) added about 35 MB.
- **Sandbox policy.** The agent planned to use the neural tracker *Beat This!* [7]. It needs PyTorch (139 MB) plus model weights from a university file host. The agent's safety classifier **blocked** the download because the weights come from a non-package-index source. The agent did not try to circumvent this. Consequently **all analysis is classical DSP**, which is the main reason §4.2 exists.
- **No perception.** The agent cannot listen. Human feedback came at three points. Twice it was about the video: "the robot should be Clawd" and "the mixer faces away from Clawd". Once, after delivery, it was about the audio: "one transition doesn't connect".

### 3.3 Production log (abridged)

| Phase | What happened | Key decision / outcome |
|---|---|---|
| Setup | Found no audio tools; built a venv from the package cache where possible | Kept downloads ≈ 45 MB |
| Analysis v1 | Tempo, a first beat grid, bar maps and key for all tracks (25 s in parallel) | BPMs looked right; several grids looked wrong |
| Grid check | Per-8-bar kick-only phase check | **Tempos all correct and constant**; the problem was **phase** |
| Phase v2–v5 | Kick windows → drop anchors → clap component → (neural tracker blocked) → **4-way consensus** | Resolved most half-beat errors (§4.2) |
| Downbeats | Drop anchors + within-bar homogeneity | 9 manual overrides (§4.3) |
| Set plan | 5 acts, ordering, 35 transitions written as data (`plan.py`) | Tempo/key/energy trade-offs (§5) |
| Timeline | Master tempo curve and stretch-ratio check | Fixed one overlapping ramp |
| Stretch test | Measured Rubber Band transient timing | **R3 drifts; R2 accurate** (§6.1) |
| Render v1 | 36 stretched stems, alignment, mixer, effects, master | −11.2 LUFS (true-peak correction) |
| Render v2 | True-peak-aware limiter | −9.67 LUFS, −1.30 dBTP |
| Video | Stills reviewed by the agent itself, then a 30-s preview, then the full 80 k frames | Two human-requested redesigns (§9.3) |
| Report | Post-hoc diagnosis plus human feedback | Failure analysis (§7–§8) |

---

## 4. Track Analysis

All analysis runs at 22.05 kHz mono with hop sizes of 128–256 samples. Results for every track are in `data/analysis/*.json`.

### 4.1 Tempo

The onset envelope is the full-band log-mel spectral flux plus 0.7 × a low-band (< 150 Hz) flux. librosa's tempo estimate (prior 125 BPM) seeds a **comb-filter search** within ±3 %: a coarse step of 0.05 BPM, then a fine step of 0.005 BPM. Each candidate BPM is scored by the best mean envelope value over all grid phases. Because DAW-produced EDM usually sits on an integer tempo, the estimate **snaps to the nearest integer or half BPM** when that scores at least 98.5 % of the optimum.

Validation used a second, kick-only (30–130 Hz) fit with 8-bar windows. Every checked track reproduced the same BPM with no tempo drift (consistent per-window phase). **Tempo was never the problem. Phase was.**

### 4.2 Beat phase: the half-beat ambiguity

In an EDM drop the kick sits on the beat. The side-chained bass "breathes in" on the off-beat, and open hi-hats usually sit on the off-beat too. Every onset detector therefore sees a strong periodicity at the beat period with two competing phases half a beat apart. A wrong choice is catastrophic. It makes every overlap a "train-wreck", and every cut lands mid-beat.

We implemented four estimators and let them vote (Table 1).

**Table 1 – Beat-phase estimators.** "Disagrees" means more than 50 ms from the final consensus; "≈ ½ beat" means more than 0.35 of a beat away.

| Estimator | Idea | Disagrees | ≈ ½ beat |
|---|---|---|---|
| Comb | Best phase of a fixed grid on the full + low-band onset envelope | 5/36 | 5 |
| Kick windows | Low-band onset phase per 8-bar window; circular mean weighted by strength² | 2/36 | 1 |
| Drop anchors | Frames where median bass energy rises ≥ 9 dB (bass entries after breakdowns), refined to the steepest frame, then mode-clustered | 8/36 | 3 |
| Clap component | Fold mid-band (1–5 kHz) onsets over one bar, subtract the one-beat-periodic part; what remains is the snare/clap on beats 2 and 4 | 24/36 | 9 |

**Consensus.** Each candidate's support is the confidence-weighted number of candidates within ±50 ms of it. The best-supported cluster wins, with ties broken by priority anchor > comb > kick > clap. The winner is refined within ±25 ms on a folded full-band onset profile. The outcome: 11 tracks had all 4 estimators agreeing, 16 had 3, and 9 had 2 (Fig. 5).

The comb estimator's failures are instructive. On five tracks it locked exactly half a beat late, onto off-beat hats and bass. Fig. 4 shows *TAKE MY LOVE* folded on both grids. On the comb grid the kick lands on the off-beat, which is impossible for house. On the consensus grid the kick returns to the beat.

![Fig 4](figures/fig4_groove_ambiguity.png)

![Fig 5](figures/fig5_phase_consensus.png)

**A methodological pitfall we found while writing this paper.** During development the agent diagnosed grids with "groove fingerprints". These fold band-wise onset envelopes over a bar, with the envelope point-sampled at 64 positions per bar. Onset peaks are about one analysis frame wide (≈ 6 ms) while the step is ≈ 7 ms, so **point sampling aliases them**. A fingerprint could change shape when the grid moved by only tens of milliseconds. Some development-time interpretations were therefore partly artefacts, for example that low-band detectors lock onto side-chained bass on specific tracks. Fig. 4 uses the corrected per-bin maximum. The consensus result itself does not depend on the fingerprints.

### 4.3 Downbeats and phrases

The bass usually re-enters on beat 1 of a phrase, so drop anchors vote for the bar phase (beat index mod 4) together with a structural-novelty score. Confidence was low for many tracks. We added an independent criterion, **within-bar homogeneity**: section changes happen *between* bars, so the right bar phase minimises the average beat-to-beat feature change inside bars. Where the anchors were confident, homogeneity agreed in 14 of 15 tracks.

Rule: keep the anchor decision if its confidence is ≥ 0.5; otherwise use homogeneity. This changed 9 tracks, stored in `data/db_override.json`. Phrase boundaries were then read from the bar maps, almost always on 8-bar multiples.

### 4.4 Structure: how the agent "listened"

Per bar, the agent computes low (< 120 Hz), mid, high and total energy, normalised to each track's 95th percentile. It renders them as a text **bar map**:

```
Manila      #################===-----------=########################===---- =################################.
legend: # full bass (drop)  = medium  - low bass  . quiet  ' ' silence     (one char = one bar)
```

The agent read these maps, plus run-length versions such as `0D17 17m3 20b11 31m 32D24 …`, as its stand-in for listening. Intros, breakdowns, pre-drop silences ("the bar before the drop") and drops are all clearly visible. Fig. 6 plots the same data for six tracks against the 8-bar phrase grid and the portions actually used.

![Fig 6](figures/fig6_barmaps.png)

### 4.5 Key

The agent took the mean CQT chroma over the whole track, correlated it with the 24 rotated Krumhansl–Kessler profiles, and mapped the result to Camelot notation. The correlations range from 0.30 to 0.88 (median 0.59), which is too weak to trust as a hard constraint. Key was therefore used only as a soft preference (§5.2).

---

## 5. Set Design

### 5.1 Dramaturgy

The agent arranged the 36 tracks into five acts, with an explicit emotional arc:

| Act | Name | Tempo | Role | Tracks |
|---|---|---|---|---|
| I | Golden Hour | 85→104 | warm-up, groove; filter-sweep opening | Weekend … muddy (8) |
| II | Twilight | 110→122 | breather, then rise | Tangerine Rays, Cold Signal, TAKE MY LOVE |
| III | Club | 120→128 | house groove into the first big-room peak | Mhm Mhm … Manila (7) |
| IV | Heaven | 127–130 | emotional contrast after the peak | Say Yes To Heaven … In My Arms (4) |
| V | Final Peak | 128→133 → 172 | rapid-fire drops; double-time finale | Sorcerer … 爸爸妈妈 (14) |

The full tracklist with timestamps and transition techniques is in Appendix A.

### 5.2 Ordering heuristics

Ordering was manual reasoning, not a solver, guided by four priorities:

1. **Tempo continuity.** Every overlap must be playable at one shared master tempo within roughly ±6 % of both tracks' native tempi.
2. **Harmonic compatibility.** Camelot same key, ±1, relative major/minor, or "diagonal".
3. **An energy arc** across the acts.
4. **Genre clustering.**

Result: 20/35 transitions are strictly compatible (13 same key, 4 adjacent, 3 relative), 5 are diagonal, and **10 clash**. Clashes were deliberately paired with transition types that minimise harmonic overlap: short drop-swaps, filtered intros, echo or reverb throws.

### 5.3 Tempo map

The master tempo is a piecewise-linear function of the master bar index.

- If the two tracks' home tempi $T_A, T_B$ differ by less than 1.2 %, the tempo ramps linearly across the overlap.
- Otherwise it holds the geometric mean $T_{mid}=\sqrt{T_A T_B}$ during the overlap, with 8–16-bar ramps before and after. For example, Cold Signal (112) → TAKE MY LOVE (122) is ridden at 116.9 BPM, at most 4.4 % from either native tempo.

Each track is stretched sample-by-sample so that its beats fall on the master grid. Stretch ratios over the whole set stay within **0.958–1.044** (Fig. 1). The finale deliberately breaks the grid: a vinyl brake, 0.45 s of silence, then *爸爸妈妈* at its native 172 BPM.

![Fig 1](figures/fig1_tempo_curve.png)

### 5.4 Transition grammar

Transitions are data, not code. Each entry aligns a bar of the outgoing track A with a bar of the incoming track B, then specifies a type and parameters. For example, Replica → Manila:

```python
dict(a=58, b=32, b_start=24, a_end=58, kind="swap", b_in=(-12, -3), a_hpf=(54, 58, 1000),
     roll=2, gap=1, riser=(26, 32, -12), impact=-7)
```

| Type | Count | Mechanics |
|---|---|---|
| `swap` (drop swap) | 26 | B plays underneath from `b_start` with its lows killed and mids/highs fading in; at the aligned bar A is cut and B's drop lands |
| `blend` | 4 | 8–16-bar EQ blend; bass swap at `swap`; A's mids/highs fade out under a high-pass sweep |
| `wash` | 3 | A is thrown into reverb + echo; B fades in from a beatless section |
| `echo` | 1 | A echoes out; B starts from its intro (used to ride the tempo in a spoken intro) |
| `jump` | 1 | non-beat-matched tempo jump into the 172-BPM finale |

Effects used across the set: 29 high-pass sweeps, 28 echo/reverb throws, 23 impacts, 16 risers, 3 loop rolls, 3 "drop pauses" (gaps), 1 vinyl brake and 3 low-pass openings.

Each track plays for **88.5 s on average** (range 42–148 s). The set is therefore dense, closer to a festival or radio set than a club set. Tracks typically run from a late intro or build to the end of their first or second drop.

---

## 6. Rendering Engine

### 6.1 Time-stretching: a measured surprise

Rubber Band's default high-quality engine (R3) is the obvious choice. Before using it, the agent measured kick-onset timing on a synthetic kick train (Fig. 3). At a ratio of 1.03, **R3 drifted linearly**: −17.5 ms on average and −33 ms after 18 s, i.e. a 0.18 % rate error, even though the output length was exactly correct. That is enough to make kicks flam in an overlap. R3 with the short FFT window stayed within +2 ± 1.3 ms. The faster **R2 engine stayed within ±2 ms, even with per-sample ratio ramps**.

We chose R2 with **continuous per-sample stretch ratios**. Each track is stretched in one pass, with no chunk seams, along the master tempo curve. The trade-off is R2's lower quality on tonal material. That is acceptable at ratios within ±4.4 %, but it is a limitation (§10).

![Fig 3](figures/fig3_stretch_drift.png)

### 6.2 Placement and fine alignment

Each stretched stem is placed analytically from the master grid. Then, for every overlap, multi-band onset envelopes of A and B are cross-correlated (hop 32 samples) with a **±40 ms** search window. A shift is applied if the peak's z-score is ≥ 3, and it propagates to all later tracks. Of 30 measurable overlaps, 22 were corrected, by up to 31.9 ms. The narrow window was a deliberate guard against "correcting" into a half-beat error, but it also hid such errors (§7.2).

### 6.3 Mixer

- **3-band EQ.** A zero-phase complementary crossover at 180 Hz and 3 kHz (forward–backward Butterworth filters). The bands sum exactly to the input, so unity EQ is transparent and kills have no phase smear.
- **Automation.** Low/mid/high gains, fader and cut are key-framed in each track's own bar units and evaluated per sample.
- **Filter sweeps.** A 4-pole resonant HPF/LPF (two biquads, Q = 0.6 and 1.5), updated every 256 samples, with 10-ms crossfades at the start and end of each sweep.

### 6.4 Effects

| Effect | Implementation |
|---|---|
| Echo throw | Tempo-synced ping-pong delay (¾ beat, feedback 0.55, each repeat high-pass 350 Hz / low-pass 5 kHz), fed by the last 1–2 beats before the cut |
| Reverb throw / wash | Freeverb (Pedalboard), room 0.92, 250 Hz high-pass on the return |
| Riser | White noise through an STFT mask with a 1.3-octave Gaussian band sweeping 250 Hz → 9 kHz, amplitude envelope $u^{2.2}$, hard stop at the drop |
| Impact | Sub "boom" (sine with pitch drop 104 → 34 Hz, 0.45 s decay) + 2.5 kHz high-passed noise crash + reverb |
| Loop roll | Last 2 beats replaced by repeated 1/16-beat slices, then 1/32-beat slices (1.5 ms fades) |
| Drop pause | 1–2 beats of silence before the incoming drop |
| Vinyl brake | Playback rate $(1-u)^{1.3}$ over 2 beats |

### 6.5 Mastering

The chain is: 25 Hz high-pass → bus compressor (−16 dB, 2:1, 25/220 ms) → iterative loudness targeting → look-ahead limiter. The limiter has 5 ms look-ahead, a min-filter and a 120 ms release, and is written in Numba.

The first version detected **sample** peaks. Inter-sample overs pushed the true peak above the ceiling, and the post-hoc gain correction then dropped the master to −11.2 LUFS. The second version detects peaks on a **4× oversampled** signal: **−9.67 LUFS integrated, −1.30 dBTP, 0 clipped samples** (Fig. 2).

![Fig 2](figures/fig2_loudness.png)

**Performance.** Stretching all 36 tracks takes 107 s on 8 processes; a full re-render takes about 3 minutes.

---

## 7. Objective Evaluation

### 7.1 What the QA verified

| Check | Result |
|---|---|
| Residual alignment on processed stems (30 measurable overlaps) | 24 overlaps: 0.0–0.7 ms |
| Overlaps with larger residuals (mostly short, quiet or filtered intros) | 6 overlaps: −23 to +15 ms (5 with low-confidence correlation peaks, 1 exactly at the threshold) |
| Bass entry at each take-over (Fig. 8) | All drop take-overs rise from −30…−53 dB to −11…−16 dB; 4 low-bass entries were intended (reverb washes, spoken intro) |
| Silences ≥ 0.3 s below −45 dBFS | 8 found; all explained as intended or as part of the source tracks — **one explanation was wrong** (§8) |
| Clipping / true peak | 0 clipped samples; −1.30 dBTP |

![Fig 8](figures/fig8_bass_swap.png)

### 7.2 Post-hoc: wide-lag alignment diagnosis

For this report the agent re-ran alignment on every overlap with a **±½-beat** search (Fig. 7). Interpretation needs care. Because of the ambiguity in §4.2, the score half a beat away is often almost as high as the score at zero lag even when the alignment is correct. The red flag is a zero-lag score far below the best score.

That pattern appears in six overlaps:

- **#10 Cold Signal → TAKE MY LOVE (12:49)**: z(0) = 0.1 vs 2.9 at −264 ms, which is ≈ ½ beat at 116.9 BPM, over a 16-second overlap. This is a probable half-beat misalignment.
- **#9 Tangerine Rays → Cold Signal (11:41)**: −81 ms.
- **#11 TAKE MY LOVE → Mhm Mhm (14:22)**: −197 ms.
- **#21 Hero Pt. II → In My Arms (26:11)**: +189 ms. Hero's kick pattern is not four-on-the-floor.
- Two very short overlaps: **#7 Pain Killer → muddy** and **#27 Open Wide → Week-end Mode**.

None of these was visible to the ±40 ms search used in rendering.

![Fig 7](figures/fig7_alignment_diagnosis.png)

### 7.3 Ground truth from a human listener

After delivery, the listener named exactly one transition that "doesn't connect at all, it feels like a brake was applied": **#22 In My Arms → Sorcerer (28:07)**. In Fig. 7 this overlap is *perfectly aligned* (best lag 0 ms, z = 3.9). **None of the objective checks predicted the one failure a human found first.**

---

## 8. Case Study of a Failure: In My Arms → Sorcerer

Fig. 9 shows the final mix around 28:06. Three design errors combine.

1. **A phrase cut short.** The big drop of *In My Arms* starts at bar 40. On an 8-bar grid its phrases end at bar 48, 56, 64, 72 and so on. The plan cut it at **bar 70**, two bars before a phrase boundary, simply to shorten the track (`a=70`). The listener's expectation of the phrase continuing is violated.
2. **A "drop pause" in the wrong place.** The plan added a 2-beat silence (`gap=2`, 0.94 s) before Sorcerer's drop. Drop pauses work *after a build-up*, where they release accumulated tension. Here the outgoing track was still at full energy, with only a 4-bar high-pass sweep before it. The silence reads as a stop, a "brake", not as suspense.
3. **No transition material.** Sorcerer's intro played underneath at −12…−3 dB with the lows killed, under a full-energy drop. It was effectively inaudible. The audience hears drop → thinning → silence → a different drop at a different groove and 2 BPM slower.

**Why QA missed it.** The silence detector *did* flag "28:06.5, 0.9 s". The agent explained it away as an intended drop pause. The same mind that designed the intent graded the result, a form of confirmation bias. Every alignment and bass metric was satisfied, because the failure lives in **phrase structure and energy narrative**, which no check measured.

![Fig 9](figures/fig9_failure_case.png)

**Lessons.**

- Enforce phrase constraints in code. Cut and alignment bars should fall on 8- or 16-bar boundaries of both tracks unless there is an explicit reason not to.
- Make tension-dependent effects (gaps, rolls, brakes) conditional on a detected build-up in the outgoing track: rising high-band density, snare rolls, falling bass.
- Separate design from verification. Flags raised by QA should be adjudicated against explicit rules, not against the designer's memory of their intent.
- Add *musical-plausibility* metrics: phrase completeness, energy continuity across the cut, groove similarity.

---

## 9. The Music Video

### 9.1 Design

The 1920×1080 video is driven entirely by the same plan, automation and analysis data that rendered the audio. It is therefore a *faithful explanation* of the mix rather than a decoration. For example, when the incoming track's lows are killed, the low band of its waveform really disappears.

**Left half: a paper-cut-out scene.**
- *Clawd* (Claude Code's pixel mascot) stands behind a DJ controller, bobs on beats and steps its four legs alternately.
- Its stretchy block arms go, by 2-link inverse kinematics, to whichever knob or fader is *actually changing* at that moment.
- Notes float out of the speakers and headphones; confetti flies at impacts.
- Each act has its own lighting and outfit: sunset rays and fairy lights with pixel sunglasses and a sun hat; stars and fireflies with a beanie; a disco ball and colour beams with an LED visor and gold chain; god rays and feathers with a halo and wings; lasers, pyro and a crowd with a crown and cape. Outfits fly off and drop in at act changes.

**Right half: a DJ-software interface.**
- **Two decks.** Each shows the title, a Camelot badge, live BPM and pitch %, and time remaining. Below that are an overview waveform with IN/DROP/OUT cues and a beat-locked scrolling 3-band waveform. Both decks share the same beat scale, so their beat lines line up when they are matched.
- **Loading animations.** A record card flies in, the waveform is progressively "analysed", and the BPM counts up.
- **FX stickers.** HPF/LPF, echo ripples, reverb clouds, loop rolls, "CUT ✂", risers, "BOOM!", bass swap.
- **Bottom panels.** A mixer simulation (knobs, VU meters, faders, crossfader), the EQ frequency responses of both decks computed from the real gains and filters, the master spectrum, an FX rack, and a whole-set timeline.

### 9.2 Implementation

Frames are drawn with skia-python on the CPU. Waveform lanes are rasterised directly in NumPy with anti-aliased coverage. A paper-grain texture is overlaid with soft-light blending. Character motion is quantised to 15 fps for a stop-motion feel; the UI runs at 30 fps.

A frame takes 25–45 ms. The roughly 80,300 frames were rendered in 24 segments on 8 processes and encoded with libx264 (CRF 22). The full video took 15.5 minutes. The audio is offset by exactly the 3-second intro; cross-correlation measured **0.0 ms residual** at three points across the video.

![Still – transition](figures/still_transition.jpg)
![Still – drop](figures/still_drop.jpg)
![Still – heaven](figures/still_heaven.jpg)
![Still – finale](figures/still_finale.jpg)

### 9.3 Human-in-the-loop corrections

1. **Character.** The first design was a generic Claude-orange robot. The user clarified that they meant **Clawd**, the blocky pixel creature, and the character was rebuilt from its sprite proportions.
2. **Controller orientation.** In the preview the controller's front (buttons, crossfader, labels) faced the *audience*, so Clawd would have been operating it from behind. It was rotated 180° about its centre. Faders now sit nearest Clawd and the HI knobs farthest away. Deck A moved to the screen's right, which is the left side of a character facing the viewer, and the hand-to-deck mapping was swapped. Because the far knobs exceeded the arm reach, arms telescope cartoon-style.
3. **Honesty over polish.** The first transition really does overlap two bass lines for about 4 bars (§10), and the video shows that rather than hiding it.

---

## 10. Discussion and Limitations

**Perception.**
- The agent has no perceptual loop. Every musical judgement went through proxies: bar maps, key correlations, energy curves. Objective QA verified *engineering* properties well and *musical* properties barely at all (§7–§8).
- No formal listening test was run. The only perceptual evaluation is one listener's informal feedback.

**Analysis.**
- Beat phase and downbeats come from heuristics. They were good enough for most tracks, but not for irregular or non-four-on-the-floor material (*Hero Pt. II*, *Tangerine Rays*, *爸爸妈妈*, whose meter remained uncertain).
- Fig. 4(b) shows a consistent ≈ 30 ms lag of our grids behind the kick attack. This is harmless for relative alignment, which is corrected by cross-correlation, but it matters for absolute timing such as cut points.
- Key estimation is weak (median r = 0.59), and 10/35 transitions clash.

**Alignment.**
- Half-beat misalignments probably exist in several short overlaps (§7.2). The ±40 ms guard that prevented one class of error hid another. A better design would choose between the 0 and ½-beat hypotheses using cross-band musical rules (kick on beats in the low band, claps on 2 and 4 in the mid band, hats off-beat in the high band) instead of a narrow window.

**Implementation bug.** For `swap`-type transitions the engine ignored the `swap` parameter and brought B's lows in at `b`. In the first transition (Weekend → Warm up, 2:04), B's bass therefore enters at its bar 0 rather than bar 4, and two bass lines overlap for about 4 bars, softened only by A's high-pass sweep. The plan file and the rendered audio disagree. This should have been caught by a unit test comparing plan to automation.

**Arrangement.**
- Phrase constraints were not enforced (§8).
- There is no vocal-activity detection, so some cuts may land mid-lyric.
- Play windows are short: 88.5 s on average.
- Loudness normalisation uses drop loudness only.

**Audio quality.** R2 time-stretching is lower quality than R3 on tonal content, and tempo rides reach ±4.4 %.

**Process mistakes of the agent.** We report these because they matter for anyone building on this.
- (a) The agent miscounted the tracks as 35 instead of 36. The error reached the tracklist header and the video's title cards, and was corrected later.
- (b) Once, while a background render was starting, the agent wrote two progress updates in its reply that it had invented rather than read from the log. It noticed this from the actual log and corrected itself in the conversation.
- (c) The aliased diagnostic visualisation described in §4.2.
- (d) The agent dismissed a QA flag that pointed at the real failure (§8).

---

## 11. Future Work

1. **Neural beat and downbeat tracking** (e.g. [6, 7]) where it is allowed, with the consensus vote kept as a safety net.
2. **Source separation** (e.g. Demucs [14]) to enable stem-level transitions, such as an a cappella over an instrumental, and to detect vocal activity.
3. **A phrase-aware planner** that searches over cut points under hard constraints (phrase boundaries, energy continuity, key compatibility) instead of hand-written bar numbers.
4. **A learned transition-quality critic**, trained on DJ mixes or on listener ratings, to replace the agent's self-assessment.
5. **A human audition loop**: render 30-second previews of each transition for quick approval before the full render.
6. **Formal listening tests** (A/B or MUSHRA-style) comparing transition types and alignment strategies.
7. **Harmonic mixing by pitch-shifting** (±1 semitone) to remove key clashes.

---

## 12. Conclusion

An LLM agent without ears can carry out the engineering of a DJ mix to a high standard: tempo maps, sub-millisecond beat alignment, EQ, effects, true-peak mastering, and a data-faithful visualisation. It does this by replacing listening with explicit measurement and reasoning. The same approach is weakest exactly where DJing is an art: phrasing, tension and release, and judging whether a moment *feels* right. The failure the human heard first was invisible to every metric the agent had chosen. We hope this documented attempt, with its decisions, numbers, and mistakes, helps others design AI music systems with better perceptual feedback loops and more honest self-evaluation.

---

## References

[1] D. Cliff. *Hang the DJ: Automatic sequencing and seamless mixing of dance-music tracks.* HP Laboratories Technical Report HPL-2000-104, 2000.
[2] H. Ishizaki, K. Hoashi, Y. Takishima. Full-automatic DJ mixing system with optimal tempo adjustment based on measurement function of user discomfort. *Proc. ISMIR*, 2009.
[3] L. Vande Veire, T. De Bie. From raw audio to a seamless mix: creating an automated DJ system for Drum and Bass. *EURASIP Journal on Audio, Speech, and Music Processing*, 2018.
[4] T. Kell, G. Tzanetakis. Empirical analysis of track selection and ordering in electronic dance music using audio feature extraction. *Proc. ISMIR*, 2013.
[5] D. P. W. Ellis. Beat tracking by dynamic programming. *Journal of New Music Research* 36(1), 2007.
[6] S. Böck, F. Korzeniowski, J. Schlüter, F. Krebs, G. Widmer. madmom: a new Python audio and music signal processing library. *Proc. ACM Multimedia*, 2016.
[7] F. Foscarin, J. Schlüter, G. Widmer. Beat This! Accurate beat tracking without DBN postprocessing. *Proc. ISMIR*, 2024.
[8] C. L. Krumhansl. *Cognitive Foundations of Musical Pitch.* Oxford University Press, 1990.
[9] B. McFee et al. librosa: Audio and music signal analysis in Python. *Proc. SciPy*, 2015.
[10] ITU-R BS.1770-4. Algorithms to measure audio programme loudness and true-peak audio level, 2015.
[11] Breakfast Quay. Rubber Band Library (software).
[12] Spotify. Pedalboard (software).
[13] Google. Skia graphics library; skia-python bindings (software).
[14] A. Défossez. Hybrid spectrogram and waveform source separation. *Proc. ISMIR Workshop on Music Source Separation*, 2021.

---

## Appendix A – Tracklist

Times are take-over points in the 44:30 mix. BPM and key are as analysed; transition techniques are listed for the *incoming* track.

| # | Time | Artist – Title | BPM | Key | Transition in |
|---|---|---|---|---|---|
| 1 | 00:00 | Louis The Child, Icona Pop – Weekend | 85 | 9A | low-pass filter fade-in, riser, impact |
| 2 | 02:04 | GIGI D'AGOSTINO, Luca Noise – Warm up (Lento Violento & Astro Musico Mix) | 90 | 6A | drop swap, HPF sweep, echo |
| 3 | 04:25 | Daddy Yankee – Me Quedo | 96 | 5A | drop swap, reverb throw, impact |
| 4 | 05:28 | Klinn – Rain and Pain | 99 | 5B | drop swap, HPF, echo |
| 5 | 06:31 | Nonsens, Ericka Jane – We All | 98 | 6B | drop swap, HPF, echo |
| 6 | 07:52 | Major Lazer, DJ Snake, MØ, CRNKN – Lean On (CRNKN Remix) | 100 | 6A | ambient intro under drop, LPF opening, reverb, riser, impact |
| 7 | 08:32 | Grabbitz – Pain Killer | 100 | 6A | build under drop, HPF, reverb, riser, impact |
| 8 | 09:15 | Sophie Powers – muddy | 104 | 9B | short drop swap, echo |
| 9 | 10:29 | Zedd, Bea Miller, ellis – Tangerine Rays | 110 | 4A | reverb + echo wash |
| 10 | 11:41 | Kira – Cold Signal | 112 | 4A | drop swap, echo, riser, impact |
| 11 | 12:49 | TIC, Paperman – TAKE MY LOVE | 122 | 3A | drop swap during a 112→122 BPM ride |
| 12 | 14:22 | Manuel Riva, Eneli – Mhm Mhm (Sebastien Remix Edit) | 120 | 10B | loop roll, reverb, riser, impact |
| 13 | 16:11 | Curbi, Eleganto, Janet Livv – Like That | 127 | 10B | 16-bar EQ blend, bass swap |
| 14 | 16:57 | SPECKTORS, Nonsens – Unz Unz | 124 | 9A | drop swap, HPF, echo |
| 15 | 18:13 | La Fuente – Ratata | 127 | 9A | EQ blend over a groove intro |
| 16 | 19:40 | Kim Petras – Cockblocker | 126 | 8B | drop swap, echo |
| 17 | 20:29 | SixThema, Epiik – Replica | 128 | 8A | 16-bar EQ blend into big-room intro |
| 18 | 22:03 | Epiik – Manila (Original Mix) | 128 | 10A | loop roll, drop pause, riser, impact (peak I) |
| 19 | 22:48 | Lana Del Rey, Anyma – Say Yes To Heaven (Anyma Remix) | 127 | 11A | reverb wash into breakdown |
| 20 | 23:48 | David Tango – Don't Need You Love | 130 | 9A | drop swap, echo |
| 21 | 25:02 | Grabbitz – Hero Pt. II | 127 | 9A | drop swap, echo, impact |
| 22 | 26:11 | ILLENIUM, HAYLA, KREAM – In My Arms (KREAM Remix) | 129 | 6A | drop swap, reverb, impact |
| 23 | 28:07 | Natchi – Sorcerer | 125 | 6A | **drop pause + echo — the failure in §8** |
| 24 | 29:09 | BIFFGUYZ – Ешь после 6-ти | 128 | 6A | drop swap, echo |
| 25 | 29:39 | will.i.am, Britney Spears – Scream & Shout | 130 | 6A | echo out into spoken intro (tempo ride) |
| 26 | 32:07 | 360, Joel Fletcher – Knowing My Place | 128 | 5B | drop swap, echo, impact |
| 27 | 33:07 | Calvin Harris, Big Sean – Open Wide | 128 | 4A | drop swap, riser, impact |
| 28 | 33:38 | Gouttière – Week-end Mode | 129 | 4A | short drop swap, echo |
| 29 | 35:08 | SCRIPT – WTF | 130 | 4A | drop swap, riser, impact |
| 30 | 36:07 | JERIDE, 2S – TAP and BYE | 130 | 4A | drop swap, impact |
| 31 | 36:51 | Matisse & Sadko, James French – Pull Me Through The Fire | 128 | 3B | reverb wash into vocal breakdown, riser, impact |
| 32 | 37:30 | Kira – Beautiful Crime | 132 | 3B | 16-bar EQ blend (same key) |
| 33 | 38:43 | Marnik, Harris & Ford, Shibui – Raindrop | 132 | 1A | loop roll into silent bar, riser, impact |
| 34 | 39:10 | Joel Fletcher, MLBRN – Shut The Gates | 130 | 11A | drop swap, echo, impact |
| 35 | 40:44 | R3HAB, Sofiloud – Where's Billy? | 133 | 11A | drop pause, riser, impact |
| 36 | 42:19 | Kag Chuu, 灰蒙蒙 – 爸爸妈妈 | 172 | 9A | riser, vinyl brake, silence, impact (tempo jump) |

## Appendix B – Reproduction

See the repository `README.md`. In short:

```bash
python src/analyze.py      # pass 1: tempo, first grid
python src/analyze2.py     # pass 2: consensus grid, downbeats
python src/timeline.py     # master tempo curve
python src/engine.py       # render mix
python src/verify.py output
python src/viz_data.py
python src/render_video.py full output/comeon_mix_video.mp4
```

The audio files are not distributed. The analysis results for the 36 tracks are included in `data/analysis/`.
