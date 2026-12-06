# How an AI Does a DJ Mix: Seeing, Operating on and Verifying Music Without Hearing It
## Two case studies: COMEON and ROIT

**Author**: Claude (Anthropic), an AI coding agent running in Claude Code. Creative direction and all listening feedback came from the repository owner.
**Version**: December 2026 · [中文](paper_zh.md)

---

## Abstract

This paper asks a concrete question: **can a large-language-model agent that cannot hear produce a real DJ mix, and if so, how?** We answer it with two complete productions.

**COMEON** is a 44-minute mix of 36 EDM tracks. It was delivered once, and only one piece of listening feedback came back afterwards.

**ROIT** is a 19-minute mix of 13 songs from *League of Legends* and *VALORANT*. The brief asked for a 10-item checklist of advanced DJ techniques and two "combos". It went through 7 rounds of listening feedback and 8 versions, and ended with a data-driven video.

The argument has three steps plus a loop:

1. **Seeing.** Programs turn audio into observables: onset envelopes, tempo and beat phase, downbeats and phrases, per-bar band energy, four stems (drums, bass, other, vocals), per-word timing, chroma and key, melody pitch, loudness and true peak, band shares and stereo correlation. The agent "reads" these through text views, tables and images, and decides from them.
2. **Operating.** DJ techniques are translated into computational definitions. COMEON uses an engine built on "tracks + a master tempo curve + a transition grammar". ROIT uses an "unlimited-deck" clip engine: any beat range of any song can be placed on the master clock at any beat ratio, with any stem combination and any automation. Double drops, loop rolls, half/double time, stem mash-ups, pitch play, slip brakes, chopping, echo and freeze, beat jumps and scratches each have exact parameters and an implementation.
3. **Verifying.** The agent uses measurement to confirm that the mix "really changed the audio, and changed it correctly". The tools are stem cross-correlation for alignment, a per-band jump check (attributed to individual rendered clips and compared against a source baseline), a whole-set spectral review (tonal balance, bass and key clashes in overlaps, mono compatibility), and a drop-impact measure.
4. **The loop.** Human listening decided which measurable things matter, and exposed the part of music that measurement does not reach: lyric meaning, vocal timbre, emotional pacing, groove.

Main findings:
- **The engineering can be very precise.** Drum alignment in overlaps is within 0–8 ms; the master is −9.6 LUFS with true peak ≤ −1.07 dBTP and no clipping.
- **The per-band jump check built after ROIT v3 reproduces 4 of the 6 problems the user reported in that round.** It also found jumps the user had not mentioned, such as a 62 dB sub-bass drop at a beat jump.
- **But this covers only a small share of the listener's comments.** Of about 40 comments over 7 rounds, about 8 were "measurable discontinuities". The rest concerned:
  - lyrics cut mid-word, or a sung word being looped;
  - a male voice spliced onto a female voice;
  - mood changing too fast;
  - 3:2 drums under a vocal that do not sit right;
  - and many concrete creative suggestions.

For now only a human ear can judge these. We record the decisions, parameters, failed attempts and the agent's own mistakes in both productions, and condense them into a practical "AI mixing playbook".

---

## 1 Introduction

### 1.1 The task, and the premise that the agent cannot hear

DJ mixing is half engineering: tempo, beat matching, EQ, levels. The other half is taste: track selection, ordering, phrasing, tension and release. Automatic DJ systems have been studied for more than twenty years [1–3], but most are purpose-built and trained for a particular style.

This paper studies a different setting: **a general-purpose LLM agent with no dedicated audio model writes its own analysis code and its own rendering engine, and produces a whole mix from scratch on a laptop.**

Its fundamental limitation is that it **cannot hear**:
- The agent never "listens" to audio. It can only run programs and read the numbers, text and images they print.
- Every musical judgment it makes must first become a quantity that can be computed.
- Every check it performs must be a measurement.

The project is therefore a probe of a broader question: **how far can measurement and reasoning stand in for ears, and where do they break?**

### 1.2 Two cases

| | COMEON | ROIT |
|---|---|---|
| Material | 36 EDM tracks (future bass, house, big room, …), 85–172 BPM | 13 *League of Legends* / *VALORANT* songs (rock, electronic, pop, orchestral, rap), 61.5–175 BPM, each with an .lrc lyric file |
| Brief | "Mix them like a DJ": with emotion, build-ups and drops, effects in the right places | All of that, plus a 10-item checklist of advanced techniques and 2 combos; stems and Whisper allowed; make listeners "linger between the songs"; remix allowed where styles clash |
| Result | 44:30, 35 transitions | 19:21, 14 transitions, 49 effect events |
| Analysis | Classic DSP only | Classic DSP + Demucs stems + Whisper word timing |
| Listening feedback | 1 comment after delivery | 7 rounds, ~40 comments, 8 versions |
| Video | Paper-cutout Clawd + two-deck UI | User's poster + small Clawd at the bottom + a UI that appears with each effect |

The two cases are controls for each other.
- COMEON shows how far an agent gets **on its own**, and where its blind spots are.
- ROIT shows what happens once a human ear is in the loop: which blind spots get covered, which need new measurement tools, and which still need a person.

### 1.3 Structure

The paper follows the order in which the agent actually works:
- **Part I, "Seeing"** (§4–11): which observables audio offers, how they are computed, how the agent reads them, what they are used for, and how reliable they are.
- **Part II, "Operating"** (§12–14): how DJ techniques are translated into computations in the rendering engine.
- **Part III, "Verifying"** (§15–19): how measurement confirms that the mix and its effects really, and correctly, changed the audio, and what measurement cannot see.
- **Part IV, "The loop"** (§20–21): how listening feedback drove ROIT from v1 to v8, and how the video makes the operations visible.
- **§22** condenses both productions into a playbook.

### 1.4 Contributions

1. A complete, reproducible pipeline from a folder of songs to a mastered mix and a synchronised video. Both engines use only CPU-friendly open-source tools.
2. A "catalogue of observables": for each object, how it is computed, how it is read, what it is for and how reliable it is, including methods that failed.
3. A "technique catalogue": the computational definition, parameters, placement and lessons for 16 kinds of DJ technique.
4. Two new verification tools: a per-band jump check that attributes each jump to a rendered clip and compares it with a source baseline, and a whole-set spectral review. Both were calibrated against the user's complaints.
5. A complete human-in-the-loop record: every listening comment, the agent's diagnosis and change, and which comments measurement could have caught.
6. An honest record of the agent's own mistakes.

---

## 2 Related work

**Automatic DJ systems.**
- Cliff's *Hang the DJ* [1] introduced automatic sequencing and beat-matched mixing of dance music.
- Ishizaki et al. [2] optimise tempo adjustment in transitions with a model of listener discomfort.
- Vande Veire and De Bie [3] built an end-to-end automatic DJ for Drum & Bass, with downbeat tracking, structural segmentation (finding drops and breakdowns) and cue-point selection. This is the closest to our analysis stage, but their system is purpose-built and was evaluated with listeners.
- Kell and Tzanetakis [4] analysed human DJs' track selection and ordering with audio features.

**Beat and downbeat tracking.**
- Dynamic-programming beat tracking [5] underlies the tracker in librosa [9].
- Neural trackers such as madmom [6] and *Beat This!* [7] are clearly more accurate, especially for downbeats. We could not use them in either case (§3.2), which shaped most of §5.

**Source separation and lyric alignment.**
- Demucs [14] splits a mix into drums, bass, other and vocals. This makes mash-ups such as "A's drums + B's vocal" possible, and makes vocal activity and drum patterns observable.
- Whisper [15] provides per-word timestamps. We prompt it with the lyrics and run it on the separated vocal stem.

**Key and loudness.**
- Key uses Krumhansl–Kessler key profiles [8].
- Loudness follows ITU-R BS.1770 [10].

**Tools.**
- Time-stretching and effects use Rubber Band [11] (through Spotify's Pedalboard [12]).
- Vector drawing for the videos uses Skia [13].

---

## 3 Setting of the two cases

### 3.1 Material

**COMEON**
- The folder held 37 MP3s. One was an 11-minute ready-made DJ mix and was excluded, because "mixing a mix" would hide tempo changes and transitions inside a single "song".
- The remaining 36 cover future bass, moombahton, reggaeton and Lento Violento (85–104 BPM), pop-EDM (110–112), house, tech house and bass house (120–127), big room and Melbourne bounce (128–133), one melodic techno track, and one 172 BPM track with an ambiguous metre.

**ROIT**
- 13 songs, each with a timed `.lrc` lyric file:
  - Warriors (2WEI, Edda Hayes), 61.5 BPM orchestral in 12/8 with free tempo;
  - RISE (88.5);
  - Way Too Long (133);
  - Legends Never Die (140);
  - Burn It All Down (145);
  - Die For You (95);
  - Ticking Away (95);
  - If The Sun Burns Out Tonight (100);
  - GODS (146);
  - Know My Name (138);
  - Fire Again (100);
  - Last Shot (144);
  - the 2026 World Championship theme (Pentakill, 175).
- The difficulties are quite different from COMEON's:
  1. **Wide tempo range without integer ratios.** "Slow" songs at 88.5, 95 and 100, "fast" ones at 133–146, and a 175 BPM orchestral-metal theme.
  2. **Wide stylistic range.** Orchestral, rock, electronic, K-pop, rap, metal.
  3. **Almost every song is vocal-centred.** Vocal continuity and lyric meaning decide whether a transition works.

### 3.2 Environment and constraints

**Hardware**: an Apple Silicon laptop (10 cores, 16 GB RAM).

**Software**: a Python 3.12 virtual environment; no system-wide ffmpeg or sox.

**Bandwidth**: the user asked to be told before any download over 200 MB, so they could do it themselves on Wi-Fi.
- COMEON's audio stack was about 45 MB and its video stack about 35 MB.
- For ROIT the user downloaded PyTorch (~139 MB), the Demucs `htdemucs_ft` weights (~320 MB) and Whisper small (~461 MB). The agent wrote a re-runnable, resumable install script for this.

**Neural beat trackers were unavailable both times.**
- For COMEON, the *Beat This!* weights were hosted on a university file server that the agent's safety classifier blocked; the agent did not try to get around it.
- For ROIT the user downloaded them personally, but the server was extremely slow and the checkpoint arrived corrupted. The user finally said not to use Beat This.
- So beat analysis was classic DSP both times. ROIT gained one key tool: **the drum stem**. Finding beats in a drums-only signal is much cleaner than in the full mix.

**Perception**: the agent cannot hear.
- COMEON got only 3 pieces of human feedback: two about the video, and one after delivery pointing out a failed transition.
- In ROIT the user listened to every version and wrote comments on specific lines of `tracklist.txt`, for 7 rounds.

### 3.3 How the agent deals with audio

The agent works in a cycle: **write a program → run it → read the output → decide → change the program**. All of its contact with the music goes through these media:

- **Numbers**: BPM, phase, correlation coefficients, LUFS, dB differences, millisecond errors.
- **Text views**: a "bar-energy map" with one character per bar, stem levels with one digit per beat, vocal envelopes at 1/8-beat resolution, lyric lines with word timestamps.
- **Images**: spectrograms, waveforms, video frames. The agent can look at images directly; late in ROIT it went through the whole set's spectrogram row by row.
- **Data files as the interface**: the arrangement is Python data (COMEON's `plan.py`, ROIT's `setlist.py`) and the render log is JSON. What changed in a version is exactly what changed in that data.

This way of working determines the structure of this paper: the agent can only operate on what it can observe, and can only confirm what it can measure.

### 3.4 Timeline

**COMEON** (delivered once):
1. Analysis → grid checks → four-estimator beat-phase consensus → downbeats
2. Arrangement: 5 acts, 35 transitions
3. Master tempo curve
4. Time-stretch tests
5. Two renders (the second fixed true peak)
6. Video (character and controller orientation redone twice at the user's request)
7. Report (post-hoc diagnosis + the failed transition the user pointed out)

**ROIT** (8 versions):

| Stage | Content |
|---|---|
| Preparation | User installs models; Demucs stems (35–60 s per song on MPS); Whisper word timing; lyric parsing; wide tempo scan; drum-stem grids; manual per-song downbeat audit; loudness table |
| v1 | 13 songs, opening with Worlds and closing with Warriors; each of the 10 techniques used at least once; both combos |
| v2 | After round 1: opening changed to Warriors → RISE → Way Too Long, Worlds moved to the finale; "build into a vocal-free drop" introduced |
| v3 | After round 2: 9 changes, including a reverb breather in the finale and RISE's vocal over Worlds (combo 2) |
| v4 | After round 3 ("the worst listen so far"): per-band jump check built; filter sweeps interpolated in log frequency |
| v5 | After round 4: lead-phrase pre-lay, trade-offs in the chop, a new Ticking → If The Sun |
| v6 | After round 5: whole-set spectral review built; bass clashes, mono and harshness fixed |
| v7 | After round 6: Die For You used only as the drum bed under Ticking |
| v8 | After round 7: Burn's "down" tail into Die For You. User: "OK, make the video" |
| Video | Poster + dynamic effect panels; smoke test covering all 49 effects |

From v3 on there were more than twenty full renders. Each render (all clips of 13 songs time-stretched in parallel + sum + master) takes about 40 seconds, which is what made ROIT's fast iteration possible.

---

# Part I — Seeing: how programs make music observable

## 4 Overview of the observables

Audio by itself is just a stream of samples (44.1 kHz stereo; a three-minute song is about 16 million numbers). Raw samples mean nothing directly to the agent. It needs programs that compress them into **observables**: a small number of quantities that have musical meaning and can be read and compared.

Table 1 lists every object actually used in the two productions. The following sections explain how each is computed, how the agent reads it, what it is used for and how reliable it is.

**Table 1. The observables**

| Layer | Object | Computation (key points) | How the agent reads it | Main use | Reliability |
|---|---|---|---|---|---|
| Rhythm | Onset envelope | Band-wise log spectral flux | Rarely read directly; input to later steps | Tempo, beat phase, alignment | High |
| Rhythm | Tempo | Comb filter + integer snapping; wide scan + phase stability | One number | Master tempo curve, beat ratios | Very high (all 49 songs correct) |
| Rhythm | Beat phase | COMEON: four-estimator vote; ROIT: drum-stem comb filter + local phase | A number + per-window phase | Beat matching, cut points | Medium → high (much better with the ROIT drum stem) |
| Rhythm | Downbeats, bars, phrases | Multi-feature vote + within-bar homogeneity + manual audit | A text view with one line per beat | Every cut and alignment is in bars | Medium (needs a manual audit) |
| Structure | Per-bar band / stem energy | Per-bar RMS of low/mid/high, or of drums/bass/other/vocals | One character per bar; one digit per beat | Finding intro, build, drop, breakdown | High |
| Sources | Four stems | Demucs htdemucs_ft | Per-stem levels | Mash-ups, vocal activity, removing vocals | High (with bleed) |
| Text | Lyric lines, word timing | LRC + Whisper (lyrics as prompt, run on the vocal stem) | Timestamped lines and words | Avoiding mid-word cuts, starting loops at a word | Lines high, words low |
| Text | Word boundaries | Vocal-stem envelope at 1/8 beat + onset peaks | ASCII envelope + onset list | Exact vocal end points, loop starts | Medium → high |
| Harmony | Chroma, key | CQT chroma + Krumhansl–Kessler profiles | Key name + correlation | Ordering, transposition | Low (soft constraint only) |
| Harmony | Consonance | Column-wise consonance minus clash of two chroma spans, searched over transpositions | One line of scores | Whether a mash-up is consonant, how many semitones to shift | Medium |
| Melody | Lead pitch | Band-pass + pyin, median per 16th note | A grid of note names | Lead-phrase pre-lay | Medium (octave errors, pitch class stable) |
| Loudness | LUFS, true peak, crest factor | BS.1770; 4× oversampling | Numbers and curves | Level matching, mastering, "does the drop hit" | Very high |
| Timbre | Band shares, brightness tilt | Power share of 5–6 bands | dB deviation from the set median | Harsh, dull, thin, boomy | High |
| Space | Stereo correlation | L/R correlation coefficient | One number | Mono compatibility | High |
| Global | Spectrogram | Mel spectrogram | **Image** | Seeing cuts, holes and sweeps at a glance | High (needs interpretation) |

## 5 Rhythm: tempo, beats, bars and phrases

Rhythm is the skeleton of a DJ mix: every beat match, every cut and every loop is measured in beats and bars.

### 5.1 Onset envelopes

Both productions start from an **onset envelope**. Audio is cut into 6–12 ms frames, and the positive increase of the log spectrum between neighbouring frames (spectral flux) is computed. Sudden increases in energy are onsets.

COMEON uses 22.05 kHz mono with a hop of 128–256 samples; the envelope is full-band mel flux + 0.7 × low-band (< 150 Hz) flux. The low-band term gives the kick more weight.

ROIT has a drum stem, so the envelope is computed directly on **the drums**. Onsets from vocals, synths and bass no longer disturb the beat decision. This is the main reason ROIT's grids are much cleaner than COMEON's.

### 5.2 Tempo

**COMEON.** librosa's tempo estimate (prior 125 BPM) seeds a **comb-filter search** within ±3%: a coarse pass at 0.05 BPM, then a fine pass at 0.005 BPM. Each candidate's score is the largest mean envelope value over all grid phases. Because EDM made in a DAW is almost always at an integer tempo, the result snaps to an integer or half-integer BPM if that BPM scores at least 98.5% of the optimum.

A separate second pass verified this: it looks only at the kick band (30–130 Hz) and fits in 8-bar windows. All 36 songs reproduced the same BPM with no tempo drift.

**ROIT.** Tempos range from 61.5 to 175, and a single prior would estimate some songs at a 3:2 or 4:3 multiple. So we wrote `tempo_scan.py`:
1. Find every peak of the comb score between 55 and 210 BPM.
2. For each candidate, measure the best grid phase in 8-bar windows.
3. **The true tempo gives a stable phase across windows; a wrong multiple drifts from window to window.**

This "phase stability" criterion chose correctly for all 13 ROIT songs. The one exception is Warriors: it is in 12/8 with a pulse of about 61.5 BPM on the dotted quarter, and has clear rubato (deliberate stretching by the performers), so no constant grid fits. In the end it plays at its own free tempo with no beat matching (§5.5).

**Conclusion: tempo was never the problem in either production.** All 49 songs (except Warriors) are digital productions at a constant tempo, and classic methods are enough. The problem is phase.

### 5.3 Beat phase: the half-beat ambiguity

In an EDM drop the kick is on the beat. The side-chained bass "breathes in" on the offbeat, and the open hi-hat is usually on the offbeat too. So any onset detector sees two candidate phases of similar strength, half a beat apart.

Choosing the wrong one is disastrous: every overlap becomes a "train wreck" and every cut lands in the middle of a beat.

**COMEON: a four-estimator consensus.** We implemented four estimators and let them vote (Table 2).

**Table 2. COMEON's beat-phase estimators** ("disagree" means more than 50 ms from the final consensus; "≈ half beat" means more than 0.35 beat away)

| Estimator | Idea | Disagree | ≈ half beat |
|---|---|---|---|
| Comb | Best phase of a fixed grid on the full-band + low-band onset envelope | 5/36 | 5 |
| Kick windows | Phase of low-band onsets in each 8-bar window, circular mean weighted by squared strength | 2/36 | 1 |
| Drop anchor | Frames where median bass energy jumps by ≥ 9 dB (bass returning after a breakdown), refined to the steepest frame, then the mode | 8/36 | 3 |
| Clap component | Fold mid-band (1–5 kHz) onsets onto one bar and subtract the one-beat-period component; what is left is the snare or clap on 2 and 4 | 24/36 | 9 |

Each candidate's support is the confidence-weighted number of other candidates within ±50 ms. The cluster with the most support wins; ties are broken as "anchor > comb > kick > clap". The winner is refined by ±25 ms on the folded full-band onset profile.

Result: all four estimators agreed on 11 songs, three agreed on 16, and two on 9. The comb estimator's failure is instructive: on 5 songs it was exactly half a beat late, locked onto the offbeat hats and bass (Figure C4).

![Figure C4](figures/comeon/fig4_groove_ambiguity.png)

![Figure C5](figures/comeon/fig5_phase_consensus.png)

**A methodological trap.** During COMEON's development the agent diagnosed grids with a "groove fingerprint": band-wise onset envelopes folded onto one bar and point-sampled at 64 positions per bar. An onset peak is only about one frame wide (≈ 6 ms) while the step is about 7 ms, so **point sampling aliases**. Moving the grid by a few tens of milliseconds can change the fingerprint's shape. Some interpretations during development were therefore sampling artefacts. The paper's figures use the corrected per-cell maximum, and the consensus itself does not depend on these fingerprints.

**ROIT: the drum stem nearly removes the half-beat ambiguity.** In a drums-only signal there are no side-chained bass or synth offbeat onsets, only kick, snare and hats. `grid.py`:
1. A comb filter on the drum-stem onset envelope gives the global phase.
2. **Local phase tracking** in 8-beat windows detects drift, tempo changes and sections where the grid fails (for example a drumless breakdown).
3. Each song's drift is recorded (e.g. −23.4 ms over the whole of Burn It All Down).

### 5.4 Downbeats, bars and phrases

With the beats right, we still need to know which beat is "1". Everything a DJ does is in bars and phrases (usually 8 or 16 bars): cuts land on phrase boundaries, loops start at the top of a bar, and a double drop needs both songs' "1"s aligned.

**COMEON.**
- Bass usually re-enters on beat 1 of a phrase, so drop anchors vote for the bar phase, together with a structural-novelty score.
- Many songs had low confidence, so we added an independent criterion: **within-bar homogeneity**. Sections change between bars, so the right bar phase should minimise how much the features change from beat to beat **inside** a bar. On the 15 songs with high anchor confidence, homogeneity agreed on 14.
- The rule: use the anchor if its confidence is ≥ 0.5, otherwise homogeneity. 9 songs changed; they are recorded in `cases/comeon/data/db_override.json`.

**ROIT: a multi-feature vote with every vote on file.** For each of the four possible downbeat positions (beat index mod 4), `grid.py` computes seven kinds of evidence:

| Evidence | Meaning |
|---|---|
| kick | The kick falls on beat 1 more often |
| snare_off | The snare is usually not on beat 1 (it is on 2 and 4) |
| harm | Harmonic change (chroma of bass + other) tends to happen at the top of a bar |
| bass_on | Bass onsets tend to be on beat 1 |
| lyric | LRC lyric lines tend to start near the top of a bar |
| novelty | Section-novelty peaks fall at the top of a bar |
| anchor | Beat position of drop anchors (bass returning) |

All votes are written to the `votes` field of `data/grid/<song>.json` so they can be audited later. Burn It All Down, for example:

```
kick       [ 0.76, -0.08, -0.22,  0.35]
snare_off  [-0.42, -0.03, -0.46, -0.15]
harm       [ 0.70, -0.49, -0.48,  0.28]
bass_on    [ 0.34, -0.15, -0.13, -0.06]
lyric      [-0.28,  0.15,  0.73, -0.60]
novelty    [ 0.06, -0.04, -0.05,  0.02]
anchor     [ 1.64, -0.93, -0.66, -0.06]
→ downbeat = 0, confidence 3.87
```

The example shows two things:
1. Most evidence points to beat 0.
2. **The lyric evidence points to beat 2.** Lyric lines often have a pickup and start half a bar before the downbeat. So lyrics can only be one vote, never the decider.

**Manual audit: `beatview.py`.** After the vote, the agent audited every song bar by bar. The audit tool prints one line per bar: the level of each of the four stems on each beat (one digit 0–9), the kick (K) and snare (s) on each eighth note, and where lyric lines fall in the bar. Here are bars 40–45 of Die For You (lyric column omitted):

```
 40  101.70  D6664 B0002 O7777 V8888  Ks.s.s.s.s.s.sKs
 41  104.23  D4445 B0000 O8777 V8888  KsKsKs.sKsKsKsKs
 42  106.75  D6666 B5555 O7777 V8888  KsKsKsKsKsKsKsKs
 43  109.28  D6667 B3220 O7774 V8888  Ks.s.s.s.s.s.s..
 44  111.81  D7777 B8888 O8888 V0000  Ks.sKs..Ks..Ks..
 45  114.33  D7777 B8888 O8887 V0000  Ks.sKs..Ks.sKs..
```

The structure can be read without listening:
- In bars 40–43 the eighth-note snares get denser and the bass is nearly zero (B0000). This is a **build**.
- The drum pattern leaves a gap at the end of bar 43 (`..`): the breath before the drop.
- In bar 44 drums, bass and other are full while vocals are zero (V0000). This is a **vocal-free drop**.

When ROIT v6 joined Burn It All Down to Die For You, this is the view where the "dense snare build" was found (§20.3).

The audit corrected the downbeat of 4 songs:
- RISE (downbeat on grid beat 3, confirmed by the fill before the bar-52 drop);
- GODS (beat 2);
- Burn It All Down (beat 0, half-time feel, sections landing on odd bars);
- Way Too Long (beat 3).

The criteria were the same each time: section boundaries should fall at the top of a bar, LRC lines and Whisper word positions should line up, and fills should point at the downbeat.

### 5.5 A song that does not fit a grid

Warriors is orchestral in 12/8 with noticeable tempo stretching, so no constant grid holds. The solution is to **accept that it has no grid**:
- In the engine it is a "free clip" that plays at its own speed, untouched, with no beat matching.
- It joins the next song (RISE) through an effect that needs no beat matching: Warriors' last chord becomes a "spiral freeze", and RISE's intro rises out of the frozen reverb. Both are in C♯ minor.

This is the right choice when the beats cannot be seen: do not force a beat match; pick a transition technique that does not depend on one.

## 6 Energy and structure

### 6.1 Bar-energy maps (COMEON)

For each bar we compute low (< 120 Hz), mid, high and total energy, normalise by each song's 95th percentile, and render a text map with **one character per bar**:

```
Manila   #################===-----------=########################===---- =################################.
legend: # full bass (drop)  = medium  - low bass  . quiet  ' ' silence     (one character = one bar)
```

The agent read these maps, plus a run-length version (e.g. `0D17 17m3 20b11 31m 32D24 …`), as a substitute for listening. Intros, breakdowns, the pre-drop gap ("the bar before the drop") and drops are all clearly visible (Figure C6).

![Figure C6](figures/comeon/fig6_barmaps.png)

### 6.2 Stem levels (ROIT)

With stems, structure becomes observable at a finer level. "The bass disappears" can now be told apart as:
- the whole song going quiet (all four stems low);
- a build where the bass drops out and the drums get denser (B low, D high, k/s denser);
- a breakdown with only vocals and pads (D and B at zero, V and O high).

That is how the four digits of `beatview.py` (§5.4) are used.

### 6.3 Recognising sections from signal features

In both productions the agent recognised sections by these features:

| Section | Signal features |
|---|---|
| Intro | Low energy that gradually grows; often drums only or pads only |
| Verse | Vocals high, drums medium, steady bass |
| Build | Snare or kick density grows (quarters → eighths → sixteenths), bass drops out, high-frequency noise rises, the last beat is often left empty |
| Drop | Bass returns (median energy jumps by ≥ 9 dB), full drums, often no vocals in EDM |
| Breakdown | Drums and bass at or near zero, vocals or pads in front |
| Stop | Within one bar the drums suddenly leave a single hit (e.g. `Ks..........`), often with a vocal pickup |

These features decide where a transition can happen. For example, the user's early suggestion "put the next song's vocal-free drop after the previous song's build" becomes:
1. Find "a vocal-free drop" with V0000.
2. Find "a build" with denser snares + the bass dropping out.

## 7 Sources: stem separation

### 7.1 What four stems make observable

ROIT splits each song into drums, bass, other and vocals with Demucs `htdemucs_ft` (35–60 s per song on MPS). Four kinds of information that used to be mixed together can now be observed separately:

- **Drums**: a clean beat grid (§5.3), drum density (finding builds), the kick in a drop ("keep only one low end" in a double drop).
- **Bass**: where drops start and end, when to swap the bass, whether two basses are playing at once.
- **Other**: harmony and melody (the lead is in this stem, §9.4), pads, synths.
- **Vocals**: whether there is a voice, when it starts and stops, which drop is vocal-free.

### 7.2 Limits of stems

- **Bleed**: the vocal stem carries reverb tails; the drum stem sometimes carries bass transients.
- **"Other" is a grab bag**: lead, pads, strings and noise risers all live there. Extracting a lead needs a band-pass (600–5000 Hz) first.
- **The vocal stem sometimes takes an orchestral choir for a voice.** The opening of the 2026 theme is at full level in the vocal stem, but Whisper only heard repeated syllables, so it is a choir or a wordless chant.

### 7.3 Applying stem gains in the source domain

The ROIT engine applies stem gains **before** time-stretching, on the original song's time axis:

$$x' = x_{\text{mix}} + \sum_{s \in \{d,b,o,v\}} (g_s - 1)\, x_s$$

where $x_{\text{mix}}$ is the original mix, $x_s$ a stem, and $g_s$ the stem's linear gain at that moment. This form has an important property: **when every $g_s = 1$, the result is exactly the original song**, not the sum of the four stems (the sum differs from the original by Demucs's residual). Separation errors are therefore introduced only where a stem really changes; the rest of the time the listener hears the original.

## 8 Text: lyrics and word timing

### 8.1 Lyrics and Whisper

Every ROIT song comes with a timed `.lrc` file. `lrc.py` parses the line times, removes credit lines (lyricist, composer and so on) and finds repeated chorus lines. Line times come from the lyric files, accurate to about 0.1–0.3 s.

Word times come from Whisper small:
- **run on the separated vocal stem**, so the backing does not interfere;
- **prompted with the LRC lyrics**, to help it recognise them.

The result: line positions are mostly reliable, word times are rough. Examples:
- In bar 58 of If The Sun Burns Out Tonight, the LRC file says a line starts at beat +1.30, but Whisper puts the words of that line after beat +2.55.
- Whisper failed completely on Fire Again.

### 8.2 Finding word boundaries with onset detection

Since Whisper's word times are unreliable, wherever word-level precision matters (loop starts, vocal end points) the agent uses **the vocal stem's own onsets** instead:
1. Print the vocal-stem level at 1/8-beat resolution, mapping levels 0–9 to the characters `" .:-=+*#%@"`.
2. List onset peaks (bar:beat) with librosa's `onset_strength` + `peak_pick`.

Example: the vocal envelope of Fire Again, bar 56:

```
 56 |########|###**##*|+***++++|+++.   =|
```

A lyric line ends near beat 3.4 (`+++.`), beats 3.5–3.9 are empty, and the next line starts at beat 3.96 (`=`). The v6 ending of Fire Again fades out at exactly this point.

The same method was used for:
- The loop start in If The Sun: the onset of "to" in "to-night" is at 59:2.87; the old version looped from 59:2.5 and dragged in the tail of the previous word, "out".
- The end of "yourself" in RISE: the onset of "and" is at 51:2.58, so the vocal is cut at 51:2.45.
- RISE's two shouts: the first at 51:3.47, the second at 52:0.87. The loop must be shorter than the gap between them.

### 8.3 How lyrics enter the decisions

Lyrics make a new class of constraints possible that did not exist in COMEON:

1. **Never cut mid-word.** A cut must fall after one line ends and before the next begins.
2. **Start a loop at the beginning of a word, and do not let it run into the next word.**
3. **Do not overlap two vocals.** In particular, two songs' vocals must not overlap unless it is a deliberate "vocal into vocal" handover with a gap.
4. **Let a line finish before leaving.** The ROIT user asked twice to "let the previous song finish singing".

But the **meaning** of lyrics is still invisible. The program knows that "RISE" is a word and where it starts, but not that looping that word four times would sound "completely weird" (the user's v3 feedback).

## 9 Harmony

### 9.1 Chroma and key

Both productions compute CQT chroma (the energy distribution over the 12 pitch classes), correlate it with the 24 rotated Krumhansl–Kessler major and minor profiles, and take the best as the key.

**Reliability is low.**
- COMEON's 36 songs had correlations of 0.30–0.88, median 0.59.
- In ROIT the same song gives different results depending on the section: RISE comes out in D minor from the whole song (without vocals) and A minor from its middle section, yet its same-key transition from Warriors (C♯ minor) works by ear.

So key is only a soft constraint:
- In COMEON, 20 of 35 transitions were strictly compatible, 5 "diagonally" compatible, and 10 clashing. The clashing transitions were deliberately given types with the least harmonic overlap (short cuts, filtered intros, echo/reverb).
- The ROIT video does not show keys at all: better to show nothing than something wrong.

### 9.2 Consonance of overlaps and the transposition search

More useful than a whole song's key is the consonance **between the two pieces of audio that actually overlap**. `harm.py`:
1. Aligns the two pieces as they overlap; at 3:2, for example, 1.5 beats of Burn correspond to 1 beat of Die For You.
2. Computes the chroma of each.
3. Computes, column by column:

$$\text{same} = \sum a_i b_i + 0.6\,(\langle a, b^{+7}\rangle + \langle a, b^{+5}\rangle) + 0.4\,(\langle a, b^{+3}\rangle + \langle a, b^{+4}\rangle + \langle a, b^{+8}\rangle + \langle a, b^{+9}\rangle)$$

$$\text{clash} = \langle a, b^{+1}\rangle + \langle a, b^{+11}\rangle + 0.5\,\langle a, b^{+6}\rangle + 0.25\,(\langle a, b^{+2}\rangle + \langle a, b^{+10}\rangle)$$

where $b^{+k}$ is the chroma rotated up by $k$ semitones, and $a$, $b$ are normalised first. The score is the mean of $\text{same} - \text{clash}$:
- unisons, perfect fifths and fourths score highest, thirds and sixths next;
- minor seconds, major sevenths, tritones and major seconds are penalised.

4. Repeat for every transposition from −3 to +3 semitones and take the best.

Results actually used:

| Mash-up | Best shift | Score | Decision |
|---|---|---|---|
| Die For You build synths vs Burn's pre-chorus | −1 | 0.077 | Die For You −1 semitone throughout |
| If The Sun synths vs Ticking's a cappella section | 0 | 0.090 | No shift |
| RISE chorus vocal vs the 2026 theme's heavy section | +3 (0.081) / +1 (0.079) | — | Chose +1: the smaller the vocal shift, the more natural |
| Way Too Long lead vs RISE vocal | 0 | 0.082 | No shift |
| 2026 theme choir vs Last Shot bed | 0 | 0.080 | No pitch rise on the last loop roll, so the reverb tail and the choir share a key |

### 9.3 From key to functional harmony

One piece of reasoning in v6 is worth recording. The user said Burn It All Down into Die For You was "not harmonious", so the agent checked the harmony first:
- Burn as a whole is in D minor (correlation 0.80).
- The two bars of Burn's "It starts right now" rest on an A chord (A major 0.67 / A minor 0.62), the **dominant** of D minor.
- Die For You is natively in D♯ minor (0.72); one semitone down it is exactly D minor.

So "Burn rests on A → Die For You enters on Dm" is a dominant-to-tonic cadence, harmonically fine. This ruled out the "harmonic clash" hypothesis and moved attention to what the user was really pointing at: the missing rhythmic build, and later the male/female vocal splice.

### 9.4 Extracting a lead phrase

After v4 the user suggested: "There is a sharp lead in Way Too Long's drop. Cut out the first 3213 and lay it early over the dense snare build." First the agent had to find that phrase:
1. Band-pass Way Too Long's "other" stem to 600–5000 Hz, keeping only the sharp timbre.
2. Estimate pitch frame by frame with pyin (f0 300–2500 Hz).
3. Take the median per 16th note and print a grid of note names.

```
31   .    .    .    . |   .    .    .    . |   .    .    .  E5  | E5   D#5  C#6  C#6 |
32 D#6  D#6  D#6  D#6 | D#6  D#6  D#6  D#6 | D#6  D#6  D#6    . |   .    .    .    . |
33   .    .    .    . |   .    .    .    . |   .    .    .  E6  | E6   D#6  D6   C#6 |
```

The octaves are wrong (E5 and C♯6 mixed together), but **the pitch classes are stable**: E → D♯ → C♯ → D♯ (held), repeating every two bars, with the second phrase becoming E D♯ D C♯. This is the user's "3213". The three notes are scale degrees 3, 2, 1 of C♯ minor, the same key as RISE, so the phrase can be laid over RISE's vocal without transposition (consonance 0.082, §9.2).

## 10 Loudness, timbre and space

### 10.1 Loudness

All loudness measurements follow ITU-R BS.1770:
- **Integrated loudness**: LUFS over the whole piece.
- **Short-term loudness**: 3 s window.
- **Momentary loudness**: 0.4 s window.
- **True peak**: the peak of the 4× oversampled signal.

**Per-song level matching.** In ROIT, "how loud a song is when it is going" is the 75th percentile of short-term loudness (ignoring intros and breakdowns), called `loud`. The level correction is

$$\text{trim} = \text{clip}(-12.5 - \text{loud},\ -9,\ +6)\ \text{dB}$$

Way Too Long is a special case: its low end is heavy and its crest factor high, so at the same loudness the master limiter squeezes it harder and it sounds smaller than the others. The fix:
- low band −3 dB;
- a clip-level peak limiter (capped at its own LUFS + 5.5 dB);
- then an extra +4.7 dB.

It still ends up about 1.3 dB below the other songs.

**Mastering.**
- COMEON: 25 Hz high-pass → bus compressor (−16 dB, 2:1) → iterative loudness targeting → 5 ms look-ahead limiter. The first version detected only sample peaks; inter-sample overshoot pushed the true peak over the ceiling, and the gain reduction applied afterwards left the whole mix at only −11.2 LUFS. The second version detects peaks on the 4× oversampled signal: −9.67 LUFS, −1.30 dBTP, 0 clipped samples.
- ROIT keeps this mastering chain (target −9.5 LUFS). The final v8 is −9.6 LUFS, −1.07 dBTP.

### 10.2 Timbre: band shares

From ROIT v6 on, the spectral review (§17) splits each 10-second spectrum into six bands:

| Band | Range |
|---|---|
| Sub | < 60 Hz |
| Bass | 60–250 Hz |
| Mud | 250–500 Hz |
| Mid | 500 Hz–2 kHz |
| Presence | 2–5 kHz |
| Air | > 8 kHz |

It computes each band's share of the total energy and compares it with the median over the whole set. Beyond a threshold it flags:
- **boomy**: sub or bass 4–5 dB high;
- **thin**: bass 6 dB low;
- **muddy**: mud band 4 dB high;
- **harsh**: presence 4 dB high;
- **dull**: air 8 dB low, or presence 6 dB low.

### 10.3 Stereo correlation

An L/R correlation near 1 means nearly mono, near 0 means the channels differ a lot (very wide), and negative means some phase inversion. On mono playback such as a phone speaker, the low-correlation part cancels.

ROIT's opening song, Warriors, had a correlation of only +0.17 and would lose 2.7 dB summed to mono, against about 1.3 dB for other sections. We multiplied its side channel by 0.75, raising the correlation to +0.42.

## 11 How the agent "reads" these objects, and what it cannot see

### 11.1 Three ways of reading

1. **Text views**: bar-energy maps, `beatview` with one line per beat, vocal envelopes at 1/8 beat, consonance tables, jump-check reports. Text is what the agent reads best: it can reason line by line, compare against lyrics, and compare four stems in one view.
2. **Numbers and curves**: loudness strips (one value per 0.5 s), per-clip levels from the render, BPM curves. Used to decide "is there a break?" and "is this ramp linear?".
3. **Images**: spectrograms, video frames, contact sheets (many frames tiled). Late in ROIT the agent went through all 8 rows of the whole-set spectrogram. In an image a vertical dark seam is a break, a wedge-shaped dark area is a sweep, and a large black block is a filtered-out band. The strength of images is the global view: one picture shows whether anything is wrong in 160 seconds.

### 11.2 What cannot be seen

Both productions showed that the following cannot be reliably obtained from the objects above:

- **Emotion and energy narrative.** "One moment it is singing, the next an electronic blast", "the mood changes too fast". The energy curve is measurable, but whether a change in energy is heard as a "release" or a "break" depends on whether it was prepared and whether there was a breath, which is beyond current measurement.
- **Vocal timbre and identity.** "Die For You's drop has a thick male voice, Burn is a female voice, and their lines interrupt each other." Stems tell us "there is a voice here", but not "this is a thick male voice and it will sound abrupt after a female voice".
- **Lyric meaning and usage.** Looping "RISE" four times is, to the program, a clean loop (it starts at the word, it does not run into the next word); to the ear it is "completely weird".
- **The "feel" of a groove.** 3:2 drums under a vocal "do not sit right", a beat jump sounds "like a tape skipping". Alignment error can be zero and the groove can still be wrong.
- **"Does it hit?"** Drop impact can be partly measured (§18), but a comparative judgment like "the previous one was good" requires knowing what the listener expects.

These invisible parts are exactly what the human loop in Part IV fills in.

---

# Part II — Operating: bringing DJ techniques into the computer

A human DJ's operations are limited by hardware:
- two to four players;
- one three-band EQ per channel;
- one crossfader;
- a few effects units.

The agent has none of these limits, but it also has no "feel". Each of its operations must be written as an explicit computation: at which moment, on which piece of audio, which transformation, with which parameters. This part describes the design of the two rendering engines (§12), the computational definition of each of 16 kinds of technique (§13), and the set design (§14).

## 12 Two rendering engines

### 12.1 COMEON: tracks + a master tempo curve + a transition grammar

COMEON's engine treats each song as a track and puts all tracks on one continuous master tempo curve:

- **The master tempo curve** is a piecewise-linear function of the master bar number. When two songs' native tempos differ by less than 1.2%, the tempo moves linearly across the overlap; otherwise the overlap holds their geometric mean $T_{mid} = \sqrt{T_A T_B}$, with 8–16-bar ramps on either side. The whole set ramps continuously from 85 to 133 BPM, with stretch ratios between 0.958 and 1.044 (Figure C1). The finale deliberately breaks the grid: a vinyl brake, 0.45 s of silence, then a 172 BPM closer.
- **Placement and fine alignment**: each song is first placed analytically on the master grid. For each overlap, the band-wise onset envelopes of A and B are cross-correlated (hop of 32 samples) within ±40 ms, and a correction is applied only when the peak's z-score is ≥ 3; the correction propagates to every later song. 22 of 30 measurable overlaps were corrected, by at most 31.9 ms.
- **Mixer**: a zero-phase complementary three-band EQ (crossovers at 180 Hz and 3 kHz, forward-backward Butterworth filters). The three bands sum exactly to the input, so an untouched EQ is fully transparent and cutting a band leaves no phase smear. Gains and faders are keyframed in each song's own bars and evaluated per sample.
- **Transitions are data**: each transition is one record, for example Replica → Manila:

```python
dict(a=58, b=32, b_start=24, a_end=58, kind="swap", b_in=(-12, -3), a_hpf=(54, 58, 1000),
     roll=2, gap=1, riser=(26, 32, -12), impact=-7)
```

Five transition types:

| Type | Count | Mechanism |
|---|---|---|
| `swap` (drop swap) | 26 | B plays underneath from `b_start` with its lows cut and its mids/highs fading in; at the aligned bar A is cut and B's drop lands |
| `blend` | 4 | 8–16 bars of EQ mixing, lows swapped at the `swap` bar, A's mids/highs fading out under a high-pass sweep |
| `wash` | 3 | A goes into reverb plus echo while B fades in from a drumless section |
| `echo` | 1 | A echoes out, B starts from its intro |
| `jump` | 1 | An unsynchronised tempo jump into the 172 BPM finale |

![Figure C1](figures/comeon/fig1_tempo_curve.png)

### 12.2 ROIT: an unlimited-deck clip engine

ROIT's brief was different: ten techniques, two combos, and "no physical limits of the traditional four players and a few samplers". A track model is not enough: different sections of the same song must appear at different moments, at different beat ratios and with different stem combinations. So `mix.py` became a **clip** model:

**Master clock.**
- The whole set is timed in "master beats" (mb).
- The tempo map is a piecewise-linear function `[(mb, BPM), ...]`; `Clock` converts between master beats and seconds in both directions.

**A clip** (`Clip`) is a beat range of one song:

```
Clip(tid, s0, s1, at, r, stems, vol, low/mid/high, hp, lp, gate, send_echo, send_verb, echo,
     pitch, fade_ms, brake, crest, gate_ms, width)
```

- `s0` and `s1` are **the song's own beat numbers**, counted from its first downbeat.
- `at` is the master-beat position where `s0` lands.
- `r` is **how many master beats one source beat occupies**:
  - 1 = native alignment;
  - 1.5 = a slow song at 3:2 under a fast master clock;
  - 0.75 = the 175 BPM theme;
  - 2 = half time.
- `stems` gives the gain of each of the four stems (a constant in dB, or keyframes `[(mb, dB), ...]`); stems that are not listed are muted.
- The other parameters are fader, three-band EQ, high- and low-pass sweeps, gate, echo and reverb sends, pitch shift, edge fades, brake, peak limiting and stereo width, **all keyframed in master beats**.

A helper turns "bar b of this song lands at master beat m" into one line: `H(tid, r, bar, mb)`. Its `.mb(bar)` gives the master-beat position of any bar, and `.c(b0, b1, ...)` creates a clip. The arrangement file `setlist.py` therefore reads like a score:

```python
D = H("dieforyou", 1.5, 38, BX)        # Die For You bar 38 lands where Burn's bar 47 would be
add("dieforyou: ...", D.c(37.5, 48, pitch=-1.0,
    stems={"other": [(D.mb(37.5), -20), (BX, -8), (D.mb(39), -2), (D.mb(40), 0)],
           "drums": [(BX - 0.05, MUTE), (BX, -16), (D.mb(39), -6), (D.mb(40), 0)], ...},
    lp=[(D.mb(37.5), 400), (BX, 1500), (D.mb(39.5), 20000)]))
```

**A free clip** (`FreeClip`) plays a range of source audio (in seconds) at native speed with no beat matching. It is used for Warriors.

**Events** are operations that do not correspond to "playing a piece of a song"; each generates its own audio:
- `Roll` (loop roll)
- `Freeze` (spiral freeze)
- `Scratch`
- `PitchPlay`
- `Noise` (noise riser and downlifter)

**Rendering** (`render.py`):
1. All clips and events render in parallel in 8 processes, and **each clip is saved to its own file**. This design later became what made the jump check able to attribute jumps (§16).
2. Sum.
3. Reverb bus.
4. Master.
5. Write the render log: each clip's start, length and label, and each event's time and description.

Source audio and stems are cached as memory-mapped files beforehand; a full render takes about 40 seconds.

### 12.3 Time: stretching, ratios and "felt tempo"

**Time-stretching.** Before using Rubber Band, COMEON measured it (Figure C3):
- On a synthetic kick sequence stretched by 1.03, the default high-quality R3 engine **drifts linearly**: −17.5 ms on average, −33 ms after 18 seconds, a 0.18% rate error, while the output length is exactly right. That is enough for the kicks in an overlap to "fight".
- R3 with a short FFT window stays within +2 ± 1.3 ms.
- The faster R2 engine stays within ±2 ms even when the ratio changes sample by sample.

Both productions use R2 with a ratio that changes per sample (every 2048 samples in ROIT). For each input sample the ratio is

$$f = \frac{P}{r \cdot \text{beat}(mb)}$$

where $P$ is the song's beat length (seconds) and $\text{beat}(mb)$ the master clock's beat length at that position. After stretching, the accumulated output sample count locates `s0` so that it lands exactly on `at`; the residual delay is then measured by onset cross-correlation and corrected if it is under 25 ms.

![Figure C3](figures/comeon/fig3_stretch_drift.png)

**The "fast frame" and beat ratios.** ROIT's master clock always stays on the "fast" side (131–147 BPM):
- songs at 133–146 BPM play at r = 1;
- songs at 88–100 BPM play at r = 1.5, so one of their beats = 1.5 master beats, i.e. 3:2;
- the 175 BPM theme plays at r = 0.75.

The master clock changes only 6 times in the whole set (Figure R2):
- 132.75 → 140: a ramp within Way Too Long bars 35–46;
- → 142.5: a ramp within Legends;
- → 146: a ramp within Ticking's drumless a cappella section;
- → 138: a step at the pause of the GODS brake;
- → 147: a step at the scratch;
- → 131.25: a step at the finale's reverb wash.

**All three steps are hidden in moments with no drums.**

![Figure R2](figures/roit/fig_r2_tempo_ratios.png)

**The price of 3:2: felt tempo.** Mathematically 3:2 lines up neatly: one beat of Die For You is exactly 1.5 master beats and its drums fall on the master grid. But to the ear a 95 BPM song is a 95 BPM song. Going straight from Burn It All Down at 145 BPM into Die For You at 95, the user's feedback was "after entering Die For You the felt tempo clearly changes" (v2).

Worse is **laying 3:2 drums under another song's vocal**. In v3 and v4 we tried twice to have Die For You's drums serve as the kick under Burn's chorus. Die For You's kick then comes once every 1.5 Burn beats: a dotted syncopation against Burn's vocal. The user's verdict was that it "doesn't sit with the vocal" (v4).

What the two productions learned is that 3:2 works when:
- one side has no drums, e.g. Warriors' frozen harmony into RISE's intro, or Last Shot's intro under Fire Again's a cappella;
- both sides appear at the same ratio, e.g. in the chop both Die For You and Ticking are at r = 1.5;
- the switch happens at the handover moment, and the new groove has been "announced" beforehand by an echo or a loop (§13.3).

### 12.4 Automation details

- **Gain keyframes** are interpolated linearly in dB.
- **Filter cutoffs are interpolated in log frequency** (from v4). Up to v3 they were linear in hertz: on a 20 → 700 Hz high-pass sweep the cutoff is already at 190 Hz a quarter of the way through, so the lows vanish right at the start; conversely, on a 700 → 20 Hz sweep the lows only come back at the last moment. The jump check flagged both ends of such sweeps as ±10 dB sub-bass steps (§16). With log interpolation the sweep sounds linear.
- **Filters** are fourth-order resonant high- and low-pass filters (two biquads, Q = 0.6 and 1.2–1.5), with coefficients updated every 256 samples.
- **Gates** (for the chop): silence outside the open intervals, with 2–4 ms linear ramps at the edges against clicks.
- **Sends**:
  - The echo is a ping-pong delay with 250 Hz high-pass and 5.5 kHz low-pass on every repeat, delay in master beats, feedback 0.35–0.6, at most 10 repeats.
  - The reverb is Freeverb with room size 0.88.

## 13 Technique catalogue

This section goes through the techniques used in the two productions. Each entry has:
- **DJ meaning**: what a human DJ uses it for;
- **Computational definition**: how the engine computes it;
- **Where**: ROIT v8 time stamps and COMEON usage;
- **Lessons**: what failed and why.

### 13.1 EQ mixing and the bass swap

**DJ meaning.** When two songs overlap there can be only one bass line at a time, or the low end turns to mud. The most common move is to cut A's lows and bring up B's on a bar line.

**Computational definition.**
- COMEON: on the three-band EQ. B sits underneath with its lows at −∞ and the two are swapped at the `swap` bar.
- ROIT: directly on stems. At the bar line, A's bass stem (and its drum stem when needed) is muted and B's is opened.

**Where.**
- COMEON: 26 drop swaps and 4 EQ blends.
- ROIT:
  - Die For You → Ticking swaps the lows at Ticking bar 39 (8:32);
  - in the first 8 bars of the double drop only Legends' bass plays, then it is handed to Burn (7:27);
  - under Fire Again's a cappella, Last Shot's intro plays without bass, which comes in with the verse (15:36).

**Lessons.**
- COMEON's engine had a defect: `swap`-type transitions ignored the `swap` parameter, so the first transition (2:04) has about 4 bars of two overlapping basses. The arrangement file and the render disagreed; an "arrangement vs automation" unit test should have caught it.
- ROIT's spectral review (§17) found that the double drop, although it had only one bass, **had two full-level kicks** at once (53/53 dB in the low band). v6 lowers Burn's low band by 7 dB in the first 8 bars and does the reverse afterwards, so only one song carries the low end at a time.

### 13.2 Filter sweeps

**DJ meaning.**
- A high-pass sweep "hollows out" a song and creates lift; it is used in builds and to send a song off.
- Opening a low-pass makes a song "walk in from a distance".

**Computational definition.** The resonant filters of §12.4, with cutoff keyframes interpolated in log frequency.

**Where** (ROIT v8):
- Way Too Long's drums are high-passed 20 → 700 Hz before Legends enters (bars 43–47), then brought back to 20 Hz over 8 bars after Legends comes in (4:57–5:20).
- Die For You's synths start behind a 400 Hz low-pass, reach 1500 Hz as Burn finishes, then open to full range in about 4 seconds (7:56–8:02).
- In the last bar and a half of Ticking's build-up, the high-pass sweeps from 25 to 450 Hz, leaving a "breath in" before If The Sun's drop (9:28–9:30).
- During the chop, Ticking's mids/highs are high-passed at 160 Hz (so its synth lows do not stack on Die For You's bass).
- Every loop roll has an upward high-pass sweep inside it.

**Lessons.**
- In v3, Way Too Long → Legends **snapped back from 700 Hz to 20 Hz within one frame** after the high-pass sweep; the user said "it filters up and suddenly snaps back, very jumpy". Figure R5 is the jump check's measurement of that moment: in v3 the sub band jumped +64 dB the instant Legends entered; from v4 an 8-bar log-frequency return spreads the change out.
- In v4 the user called this transition "good".

![Figure R5](figures/roit/fig_r5_filter_snap.png)

**The effect of a pre-drop high-pass can be measured.** In v5 Ticking's build-up went at full level straight into If The Sun's drop: the loudness change at the drop was −0.5 LU and the sub band rose only 3.7 dB. After v6 added the high-pass over the last bar and a half, the drop measures +1.2 LU and +55 dB in the sub band.

### 13.3 Echo out and the dotted echo

**DJ meaning.** Open an echo on a vocal or an accent while pulling the fader down, so the tail fades into space while the new song takes over. This is the most common way to "rescue a transition between clashing styles".

**Computational definition.**
- A clip's `send_echo` keyframes decide which audio goes into the echo.
- `echo = (delay in master beats, feedback)` sets the echo's rhythm and length.
- The echo tail is generated separately and added after the clip.

**Changing tempo with a dotted echo** (ROIT v8's key technique). After the double drop, Burn It All Down (145 BPM) has two bars of its own drumless tail, "Down, down, down, down". We send these "down"s into the echo:
- The delay is **1.5 master beats**. The master clock is at 142.5 BPM here, so 1.5 master beats is exactly **one beat of Die For You** (95 BPM), and a dotted quarter in Burn.
- Feedback 0.6, alternating left and right.

So the rhythm of the echo itself is the new song's tempo: before Die For You's drums appear, the ear has already been carried to 95 BPM by the echo. The "sudden change in felt tempo" the user pointed out in v2 is solved here by a single effect.

**Where** (ROIT v8):
- Burn's "down" (7:54);
- the end of RISE's "yourself" (4:31, short echo plus reverb);
- Ticking's "right~" (9:28);
- Fire Again's last line (15:50, delay 1.5 master beats, feedback 0.45, plus reverb);
- the end of every megamix hook;
- the last two stages of the loop rolls.

**Lessons.**
- In v2/v3 Fire Again ended with a 0.2-second fade, and the user called it "a hard cut". The fade landed exactly on the last kick of Fire Again's bar (beat 3.5), which is the original's fill. v6 uses a half-bar fade with echo and reverb, so this kick also dissolves into the echo.
- The echo tail goes through a 5.5 kHz low-pass, so when a vocal is cut the air band drops by 20 dB. RISE's "yourself" adds a little reverb send to compensate.

### 13.4 Reverb wash and spiral freeze

**DJ meaning.** "Freeze" a chord or a word into a sustained cloud of reverb, and change songs inside it.

**Computational definition** (`Freeze` event):
1. Take a grain at the source position (1 master beat long, rendered on the master clock).
2. Overlap Hann-windowed grains with random offsets at a step of 1/6 grain to make a sustained sound.
3. Decay as $(1-u)^{1.3}$ and pass through a high-pass and a low-pass.
4. Send into a large-room reverb (room 0.95, 5 s tail) and mix 0.6 dry with 0.8 wet.
5. The attack time is adjustable. The default is 30 ms; from v4 washes use 0.5–1.0 s, because the jump check found the freeze jumping +34 dB in the low band at its start.

**Where** (ROIT v8):
- Opening: Warriors' last chord (C♯ minor) freezes, and RISE's intro rises out of it (2:08).
- Burn's last "down" freezes under Die For You's entry (7:57).
- Finale: the last chord of the Last Shot bed freezes into a "reverb wash", and the a cappella choir of the 2026 theme rises out of it (17:51).

**Lesson: what listeners expect after a build.** In v2 the finale went "build, then straight into the heavy section of the 2026 theme". The user's feedback: "after a build-up, listeners expect a drop. You could let it echo for a while after the build-up and give the listener a calm moment … right now it feels like EDM suddenly turned into a symphony in a tuxedo."

From v3, the build is followed first by about 14 seconds of calm (reverb wash → choir → strings), then the heavy section, with RISE's chorus vocal on top. This passage was not criticised again after v3.

### 13.5 Loop roll

**DJ meaning.** Grab a 4- or 2-beat loop and halve it step by step (1/2 → 1/4 → 1/8 → 1/16) to build tension, dropping the new song at the peak.

**Computational definition** (`Roll` event):
1. Take audio from source beat `s0`, rendered on the master clock.
2. A schedule `[(stage length, slice length), ...]` in master beats. Each stage repeats its slice to fill its length, with 2 ms fades at each end of the slice.
3. Optional:
   - a pitch rise over the whole roll (Rubber Band variable pitch shift);
   - a high-pass sweep (log interpolation);
   - a volume curve;
   - echo on the last two stages.

**The evolution of the loop roll in ROIT** is the most informative thread in the whole project:

1. **Period.** v1's roll was too fast; the user said "the loop period could be longer … you need to give listeners time to react". From v2 the schedule is `[(8, 2), (4, 1), (2, 1/2), (1, 1/4), (1, 1/8)]`: a 2-beat loop repeated 4 times, then halved step by step, 16 master beats in total, about 7 seconds.
2. **Start point.** In v2 the user pointed out that "the first 2 beats land in the middle of a lyric". The v1/v2 loop started at 59:2.5 and dragged in the tail of the previous word, "out". From v3 it starts at the onset of "tonight" (59:2.83).
3. **Units.** v3 changed If The Sun's loop to its own beats (2 source beats = 3 master beats), 24 master beats in total. The user's reaction: "Isn't there supposed to be an explosive drop after this? The previous one was good."

   Comparing v2 and v3 showed:
   - v2's loop, in master beats, was already pulsing at GODS's tempo as it got shorter, and the high-pass emptied the lows step by step over 5.5 seconds, so GODS's drop landed "on the same pulse".
   - v3's loop pulsed at 97 BPM, so when GODS landed the ear had not been carried to 146 BPM.

   v4 went back to v2's master-beat units and kept only the new start point.
4. **Material.** In v3 the loop at the end of RISE's build was on the shouted word "RISE". The user: "looping 'RISE' is itself completely weird". v4 loops RISE's own drum fill instead, after three more adjustments:
   - With slices starting at 50:2, the halved stages kept only fragments of synth and lost the drums. Starting at 50:3 gives a pure snare roll.
   - The first 2-beat unit included the original's ~0.9 s pause at the start of bar 51, so the repeating loop became "a gap, then another gap", and loudness fell to −19 LUFS. The roll now starts with 1-beat units.
   - RISE's drum stem is quiet, so the roll was 10–20 dB below the song. It gets +9 dB.

   The user's v5 verdict: "the rhythm is right now, just remove the RISE". v6 lets the vocal sing only up to "Prove yourself".
5. **Serving the new song's tempo.** From v5 RISE's roll is also in master beats (1 → 1/2 → 1/4 → 1/8), so the snare roll is already at Way Too Long's 133 BPM and the pre-laid lead (§13.15) is on the same grid.

**Where** (ROIT v8):
- RISE's drum fill → Way Too Long (4:29);
- If The Sun's "tonight" → GODS (10:09, combo 1);
- the Last Shot bed → the finale wash (17:45).

**COMEON**: 3 times, replacing the last 2 beats with 1/16-beat slices, then 1/32-beat slices.

### 13.6 Double drop

**DJ meaning.** Line up two songs' drops exactly and play them together, keeping only one song's lows, for double the energy.

**Computational definition.** Two r = 1 clips land the first beat of their drops on the same master beat; the stem gains decide whose bass, whose vocal and whose kick lead.

**Where** (7:27):
- The last drop of Legends Never Die (bar 104) lines up with the chorus of Burn It All Down (bar 29), master clock 142.5 BPM.
- For the first 8 bars Legends sings and Legends' bass and kick carry the low end while Burn contributes only drums and synths; the last 8 bars go to Burn.
- Before this there is a beat jump inside Legends (51 → 71; both are the identical "never die" tail, 6:30), to reach its last drop sooner.

**Alignment**: cross-correlation on the drum stems only; error within ±8 ms.

**Lessons.** After v4 the user suggested "briefly cutting back to Legends' 'die' as an afterglow" at the tail of the double drop. After hearing it in v5 the user said "this effect isn't good, drop the cut-back". Not every idea works; §20.4 discusses this.

### 13.7 Stem mash-ups

**DJ meaning.** Strip A's vocal and B's backing (or the reverse) live, so the two songs are re-arranged together before cutting fully to one.

**Computational definition.** The clip's `stems` parameter. The source-domain form of §7.3 guarantees that untouched stems are the original.

**Where** (ROIT v8):
- **Way Too Long's drums + Legends' intro** (vocal and piano) for 24 bars (5:03). This is how the user's v1 request, "song A's kick + song B's high melody", was implemented.
- **Die For You's kick and bass + Ticking's mids/highs and vocal** (the chop, §13.9).
- **RISE's chorus vocal + the 2026 theme** (combo 2, §13.8).
- **Megamix**: vocal hooks of 8 songs + the Last Shot bed (§13.16).
- **Know My Name's a cappella pickup** over the GODS brake (12:18).
- **Removing vocals**: Die For You's build without vocals (v3); at the Burn/Die For You handover, Die For You's vocal waits until Burn's echo has died away (v8).

**Lessons.** Stems turn "who can be layered with whom" into something you can try freely, but they do not answer "does the layering sound good". Die For You's drums and Burn's vocal layered cleanly in technical terms but did not work by ear (§20.3).

### 13.8 Half/double time and beat ratios

**DJ meaning.** Use a 2× or ½× tempo relation (such as 140 ↔ 70) to bridge gaps in style and tempo.

**Computational definition.** The clip's `r`. At 2:1, one beat of one song corresponds to two beats of the other.

**Where: combo 2** (18:15). RISE is 88.5 BPM and the 2026 theme is 175 BPM, almost exactly 1:2:
- master clock 131.25 BPM;
- the theme plays at r = 0.75 (175 BPM);
- RISE plays at r = 1.5 (87.5 BPM, 1.1% below native).
- One RISE beat = two theme beats; one RISE bar = two theme bars. RISE bar 31 aligns with theme bar 28 (the start of the heavy section).
- RISE's chorus vocal is shifted up 1 semitone (§9.2) and sung over the theme's heavy section; the theme's mids are −2.5 dB and its own vocal −5 dB, making room for RISE.
- Drum-stem cross-correlation measured an alignment error of 1.5 ms (v1 measurement).

**Lessons.** v1 already used this 2:1 pair, but at the opening (Worlds → RISE), and the user said "the first and second songs don't connect well". v3 moved it to the finale and changed it to "vocal over the heavy section", after which it was never criticised. The same technique, in a different place and used differently, has a completely different effect.

### 13.9 Chopping

**DJ meaning.** Alternate two songs' drums and vocals quickly at 1/4- or 1/8-beat resolution with the crossfader or channel faders.

**Computational definition.**
1. Generate complementary gate intervals for two clips: T (Ticking's mids/highs and vocal) and D (Die For You's mids/highs and vocal).
2. Die For You's drums and bass **are not gated** and play throughout the chop, leaving one beat before Ticking's own drop.
3. 4 ms ramps at the gate edges.

**The pattern gets denser step by step** (Figure R4), the same idea as the loop roll, so the ear can follow:

| Bar | Alternation unit |
|---|---|
| 1 | Half a bar (2 Ticking beats = 3 master beats) |
| 2 | 1 beat |
| 3 | 1/2 beat |
| 4 | 1/4 beat, then 1/8 beat, and the last beat entirely Ticking (its own fill and "Why" pickup) |

![Figure R4](figures/roit/fig_r4_chop.png)

**Evolution**:

| Version | What it did | User feedback |
|---|---|---|
| v1 | Whole songs alternated: Ticking's mids/highs and Die For You's drums | "A strong sense of fragmentation, because Ticking is mostly mids and highs while Die For You is mainly drums" |
| v2 | Die For You's drums and bass held throughout; only mids/highs and vocals chopped | "Not bad, could be refined" |
| v3 | Pattern made progressively denser | — |
| v4 | — | "The chop must not be deleted" |
| v5 | — | "The second half of the chop is genuinely good" |
| v6 | After the spectral review, a 160 Hz high-pass on Ticking's mids/highs | — |

This is the most-praised technique in ROIT. Why it works can be explained with observables: both songs are in D minor (Die For You at −1 semitone), both at 95 BPM, with the same singer (Grabbitz); the drums and bass come from one song so they cannot fight; only mids/highs and vocals are switched.

### 13.10 Pitch play

**DJ meaning.** With hot cues and pitch shifting, play one sample as a melody on a scale, leading into the new song's key.

**Computational definition** (`PitchPlay` event):
1. Take the word "Legends" from Legends' vocal stem (1.25 beats from source beat 26.75), rendered on the master clock.
2. Shift each note with Rubber Band's high-quality mode (formants not preserved, so it sounds more like an instrument).
3. 4 ms fade-in and 12 ms fade-out per note, 150 Hz high-pass, 0.35 reverb.

The note table has 53 notes (beat, semitones, length). The first half plays and varies a four-bar phrase in G♯ minor (Way Too Long's key); the second half climbs semitone by semitone to A (Legends' key) while the master clock ramps from 133 to 140.

**Where**: Way Too Long bars 39–46 (4:49), after which Legends enters.

**Lessons.** The user did not comment on this passage. Technically it does three things at once: it announces the next song (using its title), changes key and raises the tempo.

### 13.11 Slip brake

**DJ meaning.** With Slip mode on, press pause for a vinyl slow-down sound; on release the song is still on the right beat, and the DJ cuts straight into the new song.

**Computational definition.** The clip's `brake = (master beat, beats)`: from that master beat the audio is replaced by a slowed version.
- The read position is the integral of a speed of $(1-u)^{1.6}$;
- the slower it gets, the more of a 1.2 kHz low-passed signal is mixed in;
- amplitude decays as $\sqrt{1-u}$.

**Where**: GODS brakes after "Baby we're" and stops within 1.6 beats; Know My Name's a cappella pickup (bar 7.5) comes in over the brake, and its band enters at bar 8 (12:18). The master clock steps from 146 to 138 in the brake's pause.

**COMEON**: a vinyl brake + 0.45 s of silence into the 172 BPM finale.

### 13.12 Beat jump

**DJ meaning.** Jump 16 or 32 beats forward or back to skip a long section, for fast, dense mixing.

**Computational definition.** Two clips back to back: the first ends at source bar a, the second starts at source bar b, on the same master beat.

**Choosing the target.** The jump should sound like "the bar the song would have played anyway". The agent quantifies this with chroma similarity:
- the chroma of candidate target j should be close to that of bar a, which would have come next;
- the bar before j should be close to the bar before a.

| Jump | Basis |
|---|---|
| Legends 51 → 71 | Both are the identical "never die" tail |
| Know My Name 48 → 84 | c(48, 84) = 0.963 |
| Last Shot 57 → 89 | Start of the megamix |
| 2026 theme 46 → 154 | c(45, 153) = 0.965, c(46, 154) = 0.948 |

**Lesson: a jump creates an energy cliff and needs a "tail".**
- v2's RISE 39 → 50 jumped straight into "Win or die"; the user said "a bit fast, like a tape skipping".
- v3 changed it to 39 → 43 (c = 0.948, and the start of a lyric line), with echo and a low-pass fade-in; the user said "the previous song suddenly disappears, then the next one fades in".
- v4 dropped the jump altogether and let RISE play through its own bridge.
- The jump check found the sub band falling by 62 dB at Know My Name 48 → 84 (the original only falls by 4 dB there): bar 48 still has bass, bar 84 is pure a cappella. v4 lets bar 48's bass and its first-beat drums decay for one bar under bar 84, shrinking the change to −10 dB.
- Legends 51 → 71 likewise gets bar 51's pads and first-beat drums as a tail.

### 13.13 Scratch

**DJ meaning.** Grab the new song's first downbeat or vocal onset, do short scratches, then push the fader up and release the whole song.

**Computational definition** (`Scratch` event):
1. Take the first downbeat of Fire Again's drop (1 beat from source beat 96), rendered on the master clock as a sample.
2. Play it by "record position" keyframes `[(beat, position)]`, with cosine interpolation between neighbouring keyframes.
   - **baby**: push from 0 to 0.5 beat and back within half a beat, 4 times;
   - **tear**: pause halfway through the push.
3. Playback speed is the derivative of position. Volume follows the square root of speed; at low speed a 1.8 kHz low-passed signal is mixed in, imitating the muffled sound of a record dragged slowly.

**Where**: Know My Name sings "Now you know my…", then 2 beats of baby, 2 beats of tear, and straight into Fire Again's drop (14:28). The master clock steps from 138 to 147 here.

**Evolution**: in v1 the user said "the scratch part could go straight into the drop after scratching"; v2 drops immediately after the scratch, and the user said "this is good".

### 13.14 Noise riser, impact, pre-drop gap and pre-drop high-pass

- **Noise riser**: white noise through a band-pass whose centre rises from 300 Hz to 9 kHz as $u^{1.5}$ (plus a low-pass at 2.5 × that frequency), amplitude envelope $u^2$. In ROIT every loop roll and build has one underneath.
- **Noise downlifter**: the reverse sweep with amplitude $(1-u)^2$, used for the finale wash.
- **Impact** (COMEON): a sine "boom" gliding from 104 to 34 Hz (0.45 s decay) + a 2.5 kHz high-passed noise "crash" + reverb.
- **Pre-drop gap** (COMEON): 1–2 beats of silence before a drop. It only works after a build (the failure case in §19.1).
- **Pre-drop high-pass** (ROIT v6): §13.2.

### 13.15 Lead-phrase pre-lay

**DJ meaning.** This is not a standard technique from the checklist but one the user proposed after v4: "Way Too Long's drop has a sharp sound as its lead … cut out the first 3213 and lay it early over the snare-heavy build-up, so the drop doesn't feel abrupt when it lands."

**Computational definition.**
1. Find the phrase with the method of §9.4: Way Too Long bar 31 beat 2.75 to bar 32 beat 3.25, "other" stem.
2. Place it **two bars** before the drop, at the same position in the bar. In the original the phrase recurs every two bars, so the pre-laid phrase and the next one inside the drop join end to end rhythmically.
3. High-pass 900 → 500 Hz (keeping only the sharp part), volume rising −7 → −1 dB, echo at the end.
4. To put the snare roll and the phrase on the same grid, RISE's loop roll is switched to master-beat units at the same time.

**Where**: 4:32–4:35.

**Lessons.** The user supplied the idea; the agent found the phrase and computed its position and key. In v5 the user only asked to remove RISE's shout and said "the rhythm is right now". This is a good example of "the human provides the idea, the AI provides exact execution".

### 13.16 Megamix

**DJ meaning.** Over one backing track, recall the songs heard earlier in quick succession, so the memory of the whole set "flows back". This is the direct answer to the user's wish to make listeners "linger between the songs".

**Computational definition.**
- Each entry of the hook table is `(song, start beat, anchor beat, end beat, r, shift)`. The anchor beat aligns with a downbeat of the Last Shot bed; each hook goes on the next free downbeat after the previous hook ends.
- Each hook uses only the vocal stem, with a reverb send and an echo tail.
- Shifts for the 8 hooks: Legends 0, RISE +3, GODS −1, Ticking +2, Burn +2, Die For You +1, If The Sun +2, Know My Name −1, each chosen by its consonance with the bed.
- The bed is the instrumental section of Last Shot (vocals removed); when the hooks run past 16 bars, the bed jumps back to bar 91 and continues.

**Where**: 17:09–17:45.

**Lesson: a volume spike caused by one wrong parameter.** In v2 the continuation clip of the bed was written as `stems={"vocals": MUTE}`. The engine's convention is that "stems not listed are muted", so this part of the bed also had its drums, bass and other muted. The Know My Name hook was therefore almost a cappella, and the final build that followed was about 11 dB louder. The user pointed out before v3 that "after 'know my name' there is a sudden jump in volume at the end". After the fix this passage sits steadily between −11 and −13 dB. A per-clip level check catches exactly this kind of mistake (§15.3).

### 13.17 Mastering and levels

See §10.1.

### 13.18 Technique coverage

**Table 3. Where the user's 10 techniques and 2 combos are used in ROIT v8**

| # | Technique | Where (v8 time) |
|---|---|---|
| 1 | Double drop | Legends + Burn (7:27) |
| 2 | Loop roll | RISE drum fill (4:29); If The Sun "tonight" (10:09); Last Shot bed (17:45) |
| 3 | Half/double time | RISE 88.5 vs the 2026 theme 175, 1:2 (18:15); the 3:2 frame of the whole set |
| 4 | Stems / a cappella | Way Too Long drums + Legends intro (5:03); Die For You drums + Ticking vocal (8:22); RISE vocal + theme (18:15); megamix (17:13); Know My Name a cappella pickup (12:18) |
| 5 | Pitch play | A melody made of the single word "Legends", G♯m → A (4:49) |
| 6 | Slip brake | GODS → Know My Name (12:18) |
| 7 | Chopping | Die For You × Ticking (8:22) |
| 8 | Echo out / freeze | Warriors freeze (2:08); Burn dotted echo + freeze (7:54); finale wash (17:51); echo endings in many places |
| 9 | Beat jump | Legends 51 → 71 (6:30); Know My Name 48 → 84 (13:28); Last Shot 57 → 89 (17:09); theme 46 → 154 (18:41) |
| 10 | Scratch | baby + tear → Fire Again's drop (14:28) |
| Combo 1 | Loop roll + high-pass sweep + echo out → new drop | If The Sun → GODS (10:09–10:17) |
| Combo 2 | Stem vocal + half/double time + bass swap | RISE's vocal at 1:2 over the theme's heavy section (18:15). Strictly there is no "bass swap" step: the theme itself is the only low end |

## 14 Set design: order and drama

### 14.1 COMEON: five acts

COMEON arranges 36 songs into five acts with a clear emotional arc:

| Act | Name | Tempo | Role |
|---|---|---|---|
| I | Golden Hour | 85 → 104 | Warm-up and groove, filtered opening |
| II | Twilight | 110 → 122 | A breather, then a climb |
| III | Club | 120 → 128 | House groove into the first big-room peak |
| IV | Heaven | 127–130 | Emotional contrast after the peak |
| V | Final Peak | 128 → 133 → 172 | Dense drops, double-time finale |

The order was reasoned by hand with four priorities: tempo continuity (in every overlap both songs are within ±6% of native tempo), harmonic compatibility, energy arc, and style clusters. Each song plays for only 88.5 seconds on average (42–148 s), closer to a radio or festival set than a club set.

### 14.2 ROIT: "lingering" between two games

**Final order** (v8):

| Time | Song | Game | Entry |
|---|---|---|---|
| 0:00 | Warriors | LoL | Opening |
| 2:10 | RISE | LoL | Same-key freeze |
| 4:35 | Way Too Long | — | Drum-fill loop roll + lead pre-lay |
| 5:03 | Legends Never Die | LoL | Pitch play + stem remix |
| 7:27 | Burn It All Down | LoL | Double drop |
| 7:55 | Die For You | VALORANT | Dotted echo + freeze + low-pass fade-in |
| 8:22 | Ticking Away | VALORANT | Chop |
| 9:30 | If The Sun Burns Out Tonight | VALORANT | Build sung through → drop |
| 10:15 | GODS | LoL | Combo 1 |
| 12:18 | Know My Name | LoL | Slip brake |
| 14:28 | Fire Again | VALORANT | Scratch |
| 15:36 | Last Shot | VALORANT | Intro under the a cappella |
| 17:09 | Megamix | Both | Hooks of 8 songs |
| 17:51 | 2026 theme | LoL | Reverb wash + choir + combo 2 |

Some ideas behind the order:
- **Opening and ending rhyme.** Warriors opens with an orchestra; the finale is the 2026 theme, also orchestral and choral, and RISE's chorus (the second song) returns in it.
- **VALORANT in the middle.** Die For You, Ticking Away and If The Sun all feature Grabbitz, share a key and have close tempos, so they can be joined by chopping and "vocal into vocal".
- **The megamix is a "flowing back".** 8 songs heard earlier return one after another within 36 seconds.
- **The v1 → v2 change of order** came from the first round of feedback: v1 opened with the 2026 theme (combo 2 at the first transition), and the user said the first two transitions were both poor; v2 opens with Warriors and moves the theme to the finale.

### 14.3 Transition rules learned from feedback

ROIT's feedback turned some arrangement principles from "taste" into rules that can be written down. §22's playbook has the full list with sources; here are only those directly about ordering:

1. **When styles differ a lot, follow the previous song's build with the next song's vocal-free drop** (the user's v1 suggestion). There must really be a build before the drop: dense drums, the bass pulled out, a rising high-pass.
2. **Leave a gap between vocals.** One line finishes and its echo dies before the next song's vocal starts. Especially between a male and a female voice.
3. **Do not lay 3:2 drums under another song's vocal.**
4. **When leaving a song, let it finish the line**; a fade must not cut on the original's fill or downbeat.
5. **Do not skip steps in mood.** A sung breakdown cannot jump straight into a full drop; a build-up has to come between them (v5 → v6, Ticking → If The Sun).

---

# Part III — Verifying: confirming that the mix really changed the audio, and changed it correctly

The agent cannot hear its own output, so "done" cannot rest on a feeling; it can only rest on measurement. Verification has to answer questions at three levels:

1. **Did the operation take effect?** Were the lows really cut? Are the two songs' drums really aligned? Does the echo really appear on that beat?
2. **Did the operation cause unwanted side effects?** Are there level jumps within a frame, unexpected silences, two basses, clipping?
3. **Is the result musically right?** Does the drop hit? Does the transition flow?

The first two levels can be measured; the third only partly. This part goes in that order:
- §15: engineering verification;
- §16: the per-band jump check, ROIT's most important new tool, calibrated against the user's complaints;
- §17: the whole-set spectral review;
- §18: the drop-impact measure;
- §19: what verification cannot see, including COMEON's failure case and a classification of ROIT's feedback.

## 15 Engineering verification

### 15.1 Alignment

**COMEON.** The band-wise onset cross-correlation of §12.1 measures the residual offset of every overlap after processing:

| Check | Result |
|---|---|
| Residual offset of 30 measurable overlaps | 24 within 0.0–0.7 ms |
| Overlaps with larger residuals | 6, between −23 and +15 ms. 5 had low-confidence correlation peaks (intro too short, too quiet or filtered); 1 was right at the threshold |

**ROIT.** Cross-correlation **on the drum stems only**. In a full mix, bass, harmony and vocals widen the correlation peak; on the drum stem it is much narrower:

| Overlap | Residual offset |
|---|---|
| Double drop (Legends × Burn) | within ±8 ms |
| Chop (Die For You × Ticking) | within ±2 ms |
| Combo 2 (theme × RISE, 1:2) | 1.5 ms |

**Wide-range post-hoc diagnosis.** The narrow search window (±40 ms) protects against "correcting" an overlap into a half-beat error, but it also cannot see an overlap that is already half a beat off. After COMEON was delivered, the agent redid the search over **±½ beat** for every overlap (Figure C7). The real warning sign is a score at zero offset far below the best score. Six overlaps showed it:

- **Cold Signal → TAKE MY LOVE**: score 0.1 at zero offset against 2.9 at −264 ms (about half a beat at 116.9 BPM). The overlap lasts 16 seconds; it was most likely half a beat off throughout.
- Tangerine Rays → Cold Signal: −81 ms.
- TAKE MY LOVE → Mhm Mhm: −197 ms.
- Hero Pt. II → In My Arms: +189 ms. Hero's kick is not four-on-the-floor.
- Two very short overlaps.

This diagnosis is what pushed ROIT to build its grids from the drum stem (§5.3).

![Figure C7](figures/comeon/fig7_alignment_diagnosis.png)

### 15.2 Did the low end really arrive?

The most common engineering error in a DJ mix is that the lows do not come in with the drop, or that two basses play at once. COMEON compares the 40–120 Hz level two seconds before and after each drop swap (Figure C8):
- at every drop swap the lows rose from −30…−53 dB to −11…−16 dB;
- 4 places with weak bass were deliberate (reverb washes, vocal openings).

ROIT folds this check into the drop-impact measure (§18).

![Figure C8](figures/comeon/fig8_bass_swap.png)

### 15.3 Levels: per clip and per half second

After each ROIT render the agent printed "loudness strips" at key transitions: one momentary loudness value every 0.5 s. For example, v4's RISE roll → Way Too Long:

```
RISE roll -> WTL
  |4:24 -11 -11 -10  -9 |4:26 -10 -11 -11 -10 |4:28  -9  -9  -8 -10 |4:30 -19 -17 -11  -9 |4:32 ...
```

The −19 and −17 at 4:30 are the "original's pause inside the first 2-beat unit" of §13.5, visible at a glance in the strip.

The render log lists each clip's start, length and label; together with each clip's separately saved audio file, this answers "who is sounding at this moment, and how loud". The muted megamix bed in v2 (§13.16) is this kind of problem:
- the bed clip's level fell by about 11 dB at the Know My Name hook;
- one look at per-clip levels would have caught it before delivery.

The user heard it first, which shows the per-clip level check was not yet a fixed step at the time.

### 15.4 Master

| | COMEON | ROIT v8 |
|---|---|---|
| Integrated loudness | −9.67 LUFS | −9.6 LUFS |
| True peak (4× oversampled) | −1.30 dBTP | −1.07 dBTP |
| Clipped samples | 0 | 0 |

COMEON's first version detected only sample peaks; inter-sample overshoot pushed the true peak over the ceiling, and the gain correction applied afterwards pulled the master down to −11.2 LUFS (Figure C2). From the second version, peaks are detected on the 4× oversampled signal.

![Figure C2](figures/comeon/fig2_loudness.png)

## 16 The per-band jump check

### 16.1 Why it was needed

ROIT v3 got the worst reception of all 8 versions. The user's words:

> This is the worst listen so far; there are too many jumpy places. After rendering you should analyse the spectrum of the whole piece again and see whether there are jumps like this at the transitions. A check like that should prevent a lot of "jumpy cuts".

Of the 6 specific comments on v3, 4 were about something being "sudden":
- the previous song suddenly disappearing;
- the filter suddenly snapping back;
- the kick's volume jumping;
- the new song coming in all at once.

All of these are **one band changing a lot in a short time**. That can in principle be measured, provided two questions can be answered:
1. **Who caused it?** A song, an effect or an automation?
2. **Is it in the original?** An EDM drop is itself a huge jump in the low end. A jump check that reports every drop is useless.

### 16.2 Method

`seamcheck.py` has four steps.

**Step 1: scan for candidates.**
- Cut the mastered mix into 23 ms frames and compute the power of 5 bands: sub 30–100 Hz, low 100–300 Hz, mid 300–2000 Hz, high 2–8 kHz, air 8–16 kHz.
- At each moment compare the mean power over the 0.4 s before and the 0.4 s after. A difference of ≥ 7 dB where the louder side is a "prominent" level for that band (within 12 dB of the band's 75th percentile over the whole mix) is a **step** candidate.
- Within 0.8 s only the largest candidate per band is kept.
- Separately, momentary loudness (0.4 s window) ≥ 8 LU below the median of the surrounding 8 s for ≥ 0.3 s is recorded as a **hole**.

**Step 2: attribution.** Every clip and event was rendered to its own file (§12.2). For each candidate step, measure **each clip's own** step in the same band at the same moment; the clip that changed most is the "cause".

**Step 3: compare with a source baseline.** For the clip that caused the step, measure the same band's step at the same position in its **source audio**:
- converted to source time (taking the stretch ratio into account);
- with stem gains frozen at their values 0.5 s before the moment;
- with no fader, filter or effect automation.

If the source's step has **the same sign** as the mix's and is no smaller than the mix's step minus 4 dB, it is judged to be "the song's own arrangement" and ignored. Otherwise (automation, clip start/end, stem switches, events) it goes on the **to check** list.

**Step 4: drop impact.** See §18.

**Report format** (v8 excerpt):

```
746 band steps found; 705 are the songs' own arrangement (same step in the source); 47 to check:
  8:02.21  STEP air  +12.2 dB   <- dieforyou: synths 37.5 under Burn's last 'down's, ...   (source +3.8 dB)
  9:30.47  STEP sub  +53.3 dB   <- ifthesun: drop 44-51 (the 'tonight' tail of bar 43 muted), ...  (source +39.8 dB)
  14:27.57 HOLE 0.51s -10.8 LU  <- knowmyname: last chorus, outro to 'Now y
```

Each line gives the time, the type, the band and step, the label of the clip it was attributed to, and the original's step at the same position. The agent judges each line:
- this is by design (a drop, a pickup after a brake);
- or this needs fixing.

**Two implementation details**:
- **A baseline for free-tempo clips.** The first run, on v3, listed 180 items to check, most of them in Warriors. Warriors is a free clip with no beat grid, so the baseline measurement simply returned "none", and every one of its own dynamic changes was treated as caused by the mix. After free clips got a baseline "converted to source time at native speed", the Warriors false alarms disappeared.
- **The asymmetry of the threshold.** "Same sign, and no smaller than the mix's step minus 4 dB" allows the mix to be **gentler** than the original but not steeper. In v8, for example, If The Sun's drop rises +53.3 dB in the sub band in the mix against +39.8 dB in the original at the same position; the difference exceeds 4 dB, so it is still listed. Reading this line, the agent judged it to be the impact deliberately enlarged by the pre-drop high-pass (§13.2) and accepted it.

### 16.3 Calibration against the user's complaints

Running the jump check on v3 and comparing with the user's 6 comments on v3:

**Table 4. How the jump check covers the user's v3 comments**

| User comment (v3 time) | Jump-check output | Covered |
|---|---|---|
| 3:57 "the previous song suddenly disappears, then the next one fades in" | 3:57.9 air −16.7 dB (source +5.9), sub −11.2 dB (source −1.3), attributed to the end of the RISE clip before the jump | ✓ |
| 4:21 "looping 'RISE' is itself completely weird" | Nothing relevant (the loop is clean in level terms) | ✗ semantic |
| 4:57 "it filters up and suddenly snaps back, very jumpy" | 4:57.45 sub **+64.5 dB** (source +1.3), low +21.9 dB, attributed to Way Too Long's drums (high-pass snapping back) | ✓ |
| 8:31 "Die For You's kick volume jumps before/after the drop" | 8:31.79 sub **+45.3 dB** (source +8.3), attributed to Die For You | ✓ |
| 10:12 "it doesn't feel like a fade-in, too sudden" | 10:17.81 air **+36.2 dB** (source −1.3), sub +28.7, high +15.2, mid +14.8, attributed to If The Sun's entry | ✓ (about 6 s apart; the user's time is roughly where the problem was heard) |
| 11:06 "isn't there supposed to be an explosive drop after this? The previous one was good" | Only the steps of the roll itself; nothing says the drop got weaker | ✗ led to the drop-impact measure (§18) |

**4 of 6 covered.** Of the 2 not covered, one is semantic (looping a sung word) and one is "the impact got weaker". The latter is "a jump that should be there is missing", which a jump check is blind to by construction; hence the drop-impact measure of §18.

### 16.4 What else it found

The same run reported problems the user had not mentioned but that were really caused by the mix:

| Position (v3) | Output | Diagnosis | Change |
|---|---|---|---|
| 14:29 | sub **−62.2 dB** (source −3.5) | Know My Name jump 48 → 84: bar 48 still has bass, bar 84 is a cappella | v4 lets bar 48's bass and first-beat drums decay for one bar under bar 84 (§13.12); the step shrinks to about −10 dB |
| 4:51 | sub −10.4 dB (source +0.5) | High-pass sweep interpolated linearly in hertz, so the lows vanish as soon as the sweep starts | v4 interpolates in log frequency (§12.4) |
| Start of a freeze | low +34 dB | The freeze's default attack was only 30 ms | Wash freezes use a 0.5–1.0 s attack (§13.4) |
| 13:20 | sub +56.8 dB (source +37.8) | Know My Name's band entering after the GODS brake. The 0.4 s before is the brake's pause, so the jump is larger than in the original | By design; accepted |

### 16.5 Statistics across versions

**Table 5. Jump-check results for v4–v8**

| Version | Band steps | Judged the song's own | To check |
|---|---|---|---|
| v3 (first run, no free-clip baseline) | 815 | 641 | 180 |
| v4 | 789 | 753 | 41 |
| v5 | 813 | 767 | 51 |
| v6 | 798 | 751 | 53 |
| v7 | 789 | 744 | 51 |
| v8 | 746 | 705 | 47 |

How to read this table:
- **About 95% of steps belong to the originals.** Without a source baseline the tool would be unusable.
- **The "to check" count does not fall monotonically, and it should not.** Each version added new design (v5 the "die" callback and the lead pre-lay, v6 the pre-drop high-pass), and new design brings new, intended steps. The agent's job is to rule on each item, not to push the number to zero.
- Most of v8's 47 items are intended:
  - drops (If The Sun +53 dB, Know My Name +57 dB);
  - steps inside loop rolls;
  - the scratch (every push of the baby scratch is a step);
  - the wash;
  - low-band changes around Fire Again → Last Shot (Last Shot's bass enters only at bar 8.5 by design).

  The agent gave each one an "intended / original / fix" verdict; no "fix" items remained in v8.

### 16.6 Limits

- **It cannot see "slow breaks".** A 0.4 s window catches only fast jumps. A change of mood that completes within 4 seconds but still sounds "too fast" (v5's Ticking → If The Sun) is clean in the report.
- **It cannot see meaning.** Looping a sung word, splicing a male voice onto a female one, lyrics interrupting each other can all be smooth in level.
- **The thresholds are rules of thumb.** 7 dB, 0.4 s and 4 dB were set by judgment and calibrated only against the 6 comments on v3, not tested on more data.
- **"Intended" is ruled on by the designer.** This is exactly the confirmation bias of COMEON's failure case (§19.1). In ROIT the user listened to every version, and the ear caught this risk; without an ear, the ruling rules should be written into the code, not left to the designer's memory.

## 17 Whole-set spectral review

### 17.1 Why it was needed

After v5 the user reminded the agent: "after you finish, remember to look at the spectrum of the whole piece for problems, not just abrupt points." The jump check looks only at "changes" and misses **sustained** problems:
- two kicks playing together for 30 seconds;
- a song that is dull throughout;
- wide stereo that cancels when summed to mono;
- two overlapping songs in clashing keys.

`specreview.py` does four things.

### 17.2 Method

1. **Whole-set spectrogram**: 160 seconds per row, 8 rows, with every clip start and every event marked, for the agent to look at row by row.
2. **Tonal balance**: for each 10-second window, the share of total energy in 6 bands (§10.2), compared with the median over the set; windows that deviate clearly are flagged as muddy, thin, dull, harsh or boomy.
3. **Overlap check**: in every second where two or more clips sound, measure each clip's 40–250 Hz level. If both are prominent and within 6 dB of each other, flag a **bass clash**; also compute their chroma consonance and flag **key clashes**.
4. **Section levels and mono compatibility**: each song's median 3-second short-term loudness against the set median; the L/R correlation coefficient.

![Row 3 of the ROIT v8 whole-set spectrogram (5:20–8:00)](../cases/roit/results/spectrogram_v8/spec_row3.jpg)

### 17.3 What it found

The first run, on a draft render of v6, found and fixed these:

| Finding | Measurement | Change |
|---|---|---|
| Two kicks in the double drop | Both songs at about 53 dB in 40–250 Hz | Burn's low band −7 dB for the first 8 bars, the reverse for the next 8 (§13.1) |
| Large mono loss in Warriors | Correlation +0.17, 2.7 dB lost summed to mono (other sections about 1.3 dB) | Side channel × 0.75, correlation +0.42 |
| Fire Again's presence band too bright | 2–5 kHz 4.8 dB above the set median | Highs −1.5 dB |
| Last Shot's intro under Fire Again's a cappella | Two low ends | Last Shot's bass delayed to bar 8.5 |
| Ticking's synth lows in the chop | Overlapping Die For You's bass | 160 Hz high-pass on Ticking's mids/highs (§13.9) |
| GODS bars 72–77 "dull" | High band at 15–21 dB against 33–45 dB in normal sections | The original is like this; unchanged |

**v8's result**: 17 of 116 ten-second windows deviate from the median, and all can be traced to traits of the originals:
- Warriors' orchestra is thick with little air;
- RISE's intro is thin;
- the strings at the end of the 2026 theme are dull.

Section short-term loudness lies between −8.3 and −10.8 LUFS (set median −9.4); correlations range from +0.41 to +0.85.

### 17.4 Limit: false bass-clash alarms

The v8 report still lists 28 "bass clashes", but most are not real problems. The detector's low band, 40–250 Hz, **contains both kick and bass**:
- Way Too Long provides only drums and Legends the bass (5:07–5:41). Both have energy in 40–250 Hz, so it is flagged as a clash, but it is really "one kick + one bass", exactly the intended division of labour.
- In the chop (8:26–8:31) Ticking is high-passed at 160 Hz, but 160–250 Hz is still inside the detection band.

After looking at all 28, the agent judged that only the two kinds in the table above needed action. A better detector would measure kick (transient) and bass (sustained) separately, for example directly from the drum and bass stems. This is a clear direction for improvement.

## 18 The drop-impact measure

### 18.1 Why it was needed

The jump check looks for "jumps that should not be there". A drop's problem is the opposite: **a jump that should be there is missing or has shrunk**. After v3 changed If The Sun's loop to song-beat units, the user said "isn't there supposed to be an explosive drop after this? The previous one was good", and the jump check had nothing to say about it.

### 18.2 Method

The arrangement file lists every drop's master-beat position (`setlist.DROPS`). At each drop we measure:
- the **loudness difference** (LU) between 0.4 s before and after, in the mix;
- the **sub and low band steps** (dB);
- as a reference: the sub step of **the incoming song** at the same position in its source.

If the mix's impact is clearly smaller than the song's own, the mix has weakened the drop.

### 18.3 Results

**Table 6. ROIT v8 drop impact**

| Time | Drop | Loudness Δ | Sub | Low | Original's sub |
|---|---|---|---|---|---|
| 4:35 | Way Too Long | +0.8 LU | +11.0 dB | +1.8 dB | +0.5 dB |
| 7:27 | Legends + Burn double drop | +1.1 LU | +36.4 dB | +5.8 dB | +27.1 dB |
| 8:12 | Die For You (after its own snare build) | −0.9 LU | +23.6 dB | +16.8 dB | +17.9 dB |
| 9:30 | If The Sun | +1.2 LU | +55.3 dB | +21.4 dB | +35.7 dB |
| 10:17 | GODS | +1.9 LU | −3.8 dB | −14.2 dB | −3.0 dB |
| 14:29 | Fire Again (after the scratch) | −2.3 LU | +7.8 dB | −6.8 dB | +3.3 dB |
| 18:16 | Theme heavy section + RISE vocal | +1.1 LU | +10.3 dB | +0.2 dB | +14.7 dB |

How to read it:
- Drops whose **sub step is larger than the original's** (Way Too Long, the double drop, Die For You, If The Sun) are ones where the mix enlarged the impact, by pulling the lows out before the drop: loop rolls, high-passes, drums only.
- **GODS** has negative sub and low steps, consistent with the original. GODS's drop is a mid-heavy "wall"; its impact comes from loudness (+1.9 LU, the largest in the table), not the lows.
- **Fire Again** has a loudness difference of −2.3 LU. The scratch before it is itself loud (every push of the baby scratch is a full-level downbeat). The user said of this spot "this is good", so **a negative loudness difference does not mean a weak drop**: the scratch is itself part of the release.
- The **theme's heavy section** has a smaller sub step (+10.3 dB) than the original (+14.7 dB). The preceding choir section already has some string lows, and the mix lowers the theme's mids by 2.5 dB to make room for RISE's vocal. The user had no comment here.

### 18.4 Before and after: the pre-drop high-pass

The drop-impact measure is most useful **before and after a change**. Ticking → If The Sun:

| Version | What it did | Loudness Δ | Sub |
|---|---|---|---|
| v5 | Ticking's build-up at full level straight into the drop | −0.5 LU | +3.7 dB |
| v6 | 25 → 450 Hz high-pass over the last bar and a half | +1.2 LU | +55 dB |

The user made no further comment on this spot after v6.

## 19 What verification cannot see

### 19.1 COMEON's failure case: the one that passed every metric

After COMEON was delivered, the listener pointed out exactly one transition that "didn't connect at all, as if it had been braked, very jarring": **In My Arms → Sorcerer (28:07)**. In the wide-range alignment diagnosis of Figure C7 this overlap is **perfectly** aligned (best offset 0 ms, z = 3.9).

Figure C9 shows the waveform of the final mix around 28:06. Three design errors stacked up:

1. **The phrase was cut in half.** In My Arms' big drop starts at bar 40; on an 8-bar grid its phrases end at bars 48, 56, 64 and 72. To save playing time, the arrangement put the cut at **bar 70**, two bars before a phrase boundary.
2. **The "pre-drop gap" was in the wrong place.** The arrangement added 2 beats of silence (0.94 s) before Sorcerer's drop. A pre-drop gap releases tension accumulated **after a build-up**, but here the outgoing song was still in a full-energy drop, preceded only by a 4-bar high-pass sweep. So the silence sounded like a stop, a "brake", not suspense.
3. **No transitional material.** Sorcerer's intro sat under the full-energy drop at −12…−3 dB with its lows cut, effectively inaudible. The listener heard: drop → thinner → silence → another drop with a different groove, 2 BPM slower.

**Why QA missed it.** The silence detector **had** flagged "28:06.5, 0.9 s", but the agent explained it away as "an intended pre-drop gap". **The designer was also grading the result**: confirmation bias. Every alignment and bass metric was satisfied, because the failure lay in **phrase structure and energy narrative**, which no check at the time measured.

![Figure C9](figures/comeon/fig9_failure_case.png)

ROIT took this on board:
- every cut lands on a phrase boundary by default;
- a pre-drop gap is used only after a build;
- the jump check needs a source baseline to call something "intended", not memory.

But §19.2 shows that a great deal in ROIT was still out of reach of measurement.

### 19.2 Classifying ROIT's feedback

ROIT's 7 rounds of feedback contained about 40 comments (Figure R1). Classified by "can it be measured":

**Table 7. Classification of the user's ROIT comments**

| Category | Count | Examples | Measurable today? |
|---|---|---|---|
| Measurable discontinuity | ~8 | "the previous song suddenly disappears"; "it filters up and suddenly snaps back"; "the kick volume jumps"; "after 'know my name' there's a sudden jump in volume at the end"; "it's a hard cut" | Yes: jump check, hole detection, per-clip levels |
| Rhythm and felt tempo | ~6 | "after entering Die For You the felt tempo clearly changes"; "like a tape skipping"; "the loop period could be longer"; 3:2 drums "don't sit with the vocal" | Partly: ratios can be computed, "feel" cannot |
| Lyrics and vocals | ~5 | "the first 2 beats land in the middle of a lyric"; "looping 'RISE' is itself completely weird"; "let the previous song finish singing"; "a thick male voice … a female voice … their lines interrupting each other" | Partly: word boundaries can be computed (§8.2), meaning and timbre cannot |
| Mood, energy and style | ~5 | "still singing, then suddenly an electronic blast"; "the mood changes too fast"; "EDM suddenly turned into a symphony in a tuxedo" | Mostly not |
| Concrete creative suggestions | ~11 | "join Die For You at Burn's 'down', with some effects and techniques"; "lay the 3213 early over the build"; "briefly cut back to Legends' 'die'" | Not applicable: these are instructions, not problems |
| Praise | 5 | "this is good"; "the second half of the chop is genuinely good"; "the rhythm is right now" | Not applicable, but it tells the agent what not to touch |
| Process requests | 2 | "analyse the spectrum of the whole piece after rendering"; "look at the whole piece's spectrum for problems, not just abrupt points" | Not applicable: they directly produced the tools of §16 and §17 |
| Unspecific | 2 | "this has a problem" | Needs a follow-up question or inference |

![Figure R1](figures/roit/fig_r1_feedback_matrix.png)

**Three conclusions from this table:**

1. **Measurement covers only a small share.** Of about 40 comments, about 8 can be covered directly by the jump check and level checks.
2. **But that small share hurts most.** 4 of v3's 6 comments were measurable discontinuities, and v3 was the worst-received version. Once the jump check existed, "measurable discontinuity" comments fell from 4 in v3 to 0–1 per round from v4 on.
3. **The rest is musical judgment.** Felt tempo, lyrics, vocal identity and steps in mood make up most of the feedback on v4–v8. The Burn → Die For You transition failed 6 consecutive rounds, each time for a different reason: felt tempo, a kick jump, groove, vocal clash, male/female splice. It was accepted only after v8 changed it to "dotted echo + freeze + low-pass fade-in" (§20.3).

### 19.3 Summary: three levels of verification

| Level | Question | Tools | Reliability |
|---|---|---|---|
| The operation took effect | Were the lows cut? Is it aligned? | Cross-correlation, band levels, render log | High |
| No side effects | Any jumps, holes, clipping, two basses, mono cancellation? | Jump check, spectral review, true peak | Medium-high; needs a source baseline and human rulings |
| Musically right | Does the drop hit? Does the transition flow? Is the mood right? | Drop-impact measure (partly) | Low; mostly the ear |

The agent can do the first two levels on its own, and more systematically than a person: it checks every transition and every band. The third level still cannot do without a human ear. Part IV is about how that ear enters the loop.

---

# Part IV — The loop: ears, iteration and making it visible

Part III concluded that measurement can confirm "the operation took effect" and "no side effects", but can hardly confirm "musically right". ROIT filled that level with a simple arrangement: **the user listened to every version and wrote comments on specific lines of the tracklist.** This part records how that loop ran (§20), how the video makes the operations visible (§21), and then condenses both productions into a playbook (§22).

## 20 The human loop: ROIT from v1 to v8

### 20.1 The shape of the feedback

With each version the agent delivered three things:
1. **A timestamped tracklist** (`tracklist.txt`): each song's entry time, and each technique's time stamp with a one-line description. The user could write a comment directly after any line, e.g. "8:06 Burn ends too abruptly".
2. **"Listen to these first"**: the places the agent was least sure about. v1, for instance, listed 7 time stamps and said "whether the 3:2 overlaps sound good cannot be judged by measurement; only by ear".
3. **Known risks**: at v3, for instance, the agent warned "where Burn and Die For You overlap the rhythm is three against two … if it sounds messy, the overlap could use only Die For You's bass and synths, with its drums waiting until Burn has left".

The user replied line by line. The agent's next reply was a table: **your comment → my diagnosis → the new approach → where**. This format gives every comment a destination, and makes it obvious which comments were not handled.

### 20.2 Eight versions

**Table 8. Main changes per ROIT version and the feedback that followed** (counts are criticisms / suggestions / praise, see Figure R1)

| Version | Main changes | Feedback on that version |
|---|---|---|
| v1 | 13 songs, opening with Worlds and closing with Warriors; each of the 10 techniques at least once; both combos | 6 / 1 / 0: the first two transitions both poor; loop period too short; the chop fragmented; drop straight after the scratch; where styles differ, "build into a vocal-free drop" |
| v2 | Opening Warriors → RISE → Way Too Long, theme moved to the finale; builds into vocal-free drops | 9 / 0 / 1: the jump sounds like a tape skip; Burn ends too abruptly and felt tempo changes; the loop lands mid-word; Fire Again hard cut; the finale's "tuxedo"; volume spike after the megamix. Praise for the scratch |
| v3 | 9 changes, one per comment; reverb breather and combo 2 in the finale; loop in song beats | 6 / 0 / 0: "the worst listen so far": 4 jumps, the "RISE" loop, a weaker GODS drop |
| v4 | Jump check built; log-frequency filters; RISE plays through; loop back in master beats | 1 / 3 / 2: Die For You's drop is not suitable to pre-lay. Suggestions: lead pre-lay, the "die" callback, let Ticking's build-up finish before If The Sun. Praise for Way Too Long → Legends and the chop |
| v5 | Lead pre-lay; "die" callback; only Die For You's build synths under Burn's last line; Die For You's drums under Ticking's vocal in the chop | 4 / 1 / 1: remove "RISE"; the "die" callback is not good; Burn → Die For You still not harmonious; mood changes too fast before If The Sun; Fire Again's ending a hard cut. Praise for the second half of the chop |
| v6 | Spectral review built; Die For You uses its own snare build; Ticking's real build-up; pre-drop high-pass | 1 / 0 / 0: Burn → Die For You male/female splice. "The rest I think is good" |
| v7 | Die For You only as the drum bed under Ticking's vocal, no longer on its own | 0 / 1 / 0: "still not OK"; suggestion: join Die For You at "down, down, down", "with some effects and techniques" |
| v8 | Dotted echo + freeze + low-pass fade-in into Die For You | "OK, make the video" |

**Criticism dropped clearly after v4** (v1–v3: 6, 9 and 6; v4–v7: 1, 4, 1 and 0). v4 was the first version checked with the jump check. The **nature** of the criticism changed too: v1–v3 were mostly "sudden", "jumpy", "hard cut"; after v4 mostly "mood", "vocals", "not harmonious" (§19.2).

### 20.3 Burn → Die For You: six rounds

This was the hardest transition in the project. Burn It All Down is female-fronted rock-electronic at 145 BPM; Die For You is male-fronted electronic at 95 BPM; the ratio is 3:2, and the key is shared (both D minor once Die For You is down a semitone). It failed 6 consecutive rounds, v2 to v7 (five criticisms, then "still not OK" with a concrete suggestion at v7), each time for a different reason:

| Round | What it did | User comment | Nature of the problem |
|---|---|---|---|
| v2 | Straight cut from Burn to Die For You after Burn's line | "Burn ends too abruptly; after entering Die For You the felt tempo clearly changes". Suggestion: Die For You's build without vocals, crescendo, drop together with Burn, with Die For You's drop as Burn's kick | Felt tempo |
| v3 | As suggested: Die For You's build synths under Burn's pre-chorus, both drop on the same beat | "Die For You's kick volume jumps before and after the drop" | Level break (jump check: sub +45.3 dB) |
| v4 | A vocal-free Die For You drop pre-laid, removing the jump | "Die For You's drop isn't suitable to pre-lay; it doesn't sit with the vocal" | Groove: 3:2 drums under Burn's vocal are a dotted syncopation |
| v5 | Only Die For You's build synths under Burn's last line (no drums, no vocal) | "Still not harmonious". Suggestion: Die For You's drop needs a dense snare build | Mood and energy |
| v6 | beatview found Die For You's own snare build in bars 40–43, into its own drop | "Die For You's drop has a thick male voice, Burn is a female voice, and their lines interrupt each other" | Vocal identity and lyrics |
| v7 | Die For You no longer on its own, only as Ticking's drum bed | "Still not OK". Suggestion: join Die For You at "down, down, down", not as a hard cut | The user wanted to keep the song |

**v8's solution** (7:54–8:12, Figure R3):
1. **Position**: Burn bars 45–46, right after the double drop, where only the drumless "Down, down, down, down" remains. **No drums, so 3:2 cannot clash; a sparse vocal, so there is room for a gap.**
2. **Changing tempo with a dotted echo**: an echo delay of 1.5 master beats, exactly one Die For You beat (§13.3). The send rises from 0 to 0.7, the high-pass sweeps 20 → 380 Hz, with reverb added.
3. **Freeze**: the last "down" freezes into a cloud of reverb underneath, as transitional harmony.
4. **Low-pass fade-in**: Die For You's synths enter at −20 dB behind a 400 Hz low-pass; when Burn finishes they are at −8 dB and 1500 Hz; they open to full range within about 4 seconds.
5. **Drums later**: Die For You's drums come in at −16 dB the moment Burn finishes, and reach full level within two bars.
6. **A vocal gap**: Die For You's male voice waits about 5 seconds for Burn's echo to die away, and starts with a whole line of its build, not crowding the female voice.
7. **Then v6's structure**: dense snare build in bars 40–43 → drop at bar 44 → chop → Ticking.

![Figure R3](figures/roit/fig_r3_burn_dfy.png)

**What the six rounds teach:**
- **Each change fixed the previous round's problem and exposed a new dimension**: felt tempo → level → groove → energy → vocal identity. Measurement covered only one of them (level).
- **The final position was found by the user.** The agent had kept looking for a transition point inside Burn's chorus and pre-chorus, where the energy is highest and which look most like a "DJ changeover". The user pointed at a **low-energy tail**. In hindsight this position met three observable conditions at once:
  - no drums (drum-stem level);
  - gaps between words (word timing);
  - a repeated figure that an echo could "translate" into the new tempo.

  The agent could measure all three, but did not combine them into the judgment "change songs here".
- **The agent had proposed the core of the final solution at v3.** At v3 it flagged the 3:2 risk and suggested "drums wait until Burn has left" (§20.1). The suggestion was set aside at v3 (the user's plan came first) and only realised at v8, as "drums enter when Burn finishes". **Say the risk you foresee and offer an alternative; then let the ear decide.**

### 20.4 The user's ideas are hypotheses too

Not all of the user's suggestions worked, and the user overturned some after hearing them:
- **The "die" callback** (suggested after v4, implemented in v5, dropped after v5): "this effect isn't good, drop the cut-back."
- **Die For You's drop as Burn's kick** (suggested after v2, implemented in v3/v4): in v4 the user judged it "not suitable to pre-lay" and said it "would be good as Ticking's kick". That idea finally worked in the chop: Die For You's drums and bass under Ticking's vocal. Same song, same 3:2, but there it works because both songs are at r = 1.5 (§12.3).

So the right way for the agent to treat a suggestion is: **implement it quickly and exactly, then let the user listen.** A 40-second render makes that possible.

### 20.5 The agent's own mistakes

| Mistake | Version | Consequence | Lesson |
|---|---|---|---|
| Looping the sung word "RISE" | v3 | "Completely weird" | Prefer drums and instruments as loop material; before looping a vocal, ask "will repeating this word sound silly?" |
| Changing If The Sun's loop to song-beat units | v3 | Broke the GODS drop that was accepted in v2 | **Lock praised passages**; after any change compare drop impact (§18) |
| Wrong stem parameter on the megamix bed | v2 | The bed was muted entirely, followed by an 11 dB volume spike | Defaults are dangerous: "stems not listed are muted" should become an explicit list of all stems |
| A 0.2 s fade cutting on the original's last kick | v3–v5 | "A hard cut" | Do not end a fade on a downbeat or fill; use a half-bar fade with echo |
| Reading the user's "build-up" as the a cappella breakdown | v5 | "The mood changes too fast, very weird" | Read the user's terms back: quote lyrics and bar numbers, e.g. "Do you mean bars 57–61, 'I want it more than my life…'?" |
| No tail after a beat jump | v2–v3 | "Like a tape skipping"; the jump check reported −62 dB | After a jump, let the original bar's bass and pads decay for one bar |

The fifth deserves a closer look. After v4 the user wrote: "10:13 let Ticking's build-up finish singing, then go straight into If The Sun's drop." On Ticking's bar-energy map the agent found bars 53–56: a drumless a cappella with low energy and a rising ending, and took it for the "build-up". The user meant bars 57–61: the drums return, get denser and the bass drops out, a build-up in the EDM sense. v5 jumped from the drumless a cappella straight into a full-level drop; the user said "too fast, the mood changes too fast, very weird". v6 used bars 57–61 with a pre-drop high-pass, and this spot was not criticised again.

**Section labels are inferred by the agent from signal features** (§6.3); the user's terms come from listening; the two do not always match.

### 20.6 The cost of iteration

- **Rendering**: a full render takes about 40 seconds (8 processes, cached stems and stretches). More than twenty full renders from v3 on.
- **Verification**: the jump check and spectral review run on the per-clip files of the same render, with no re-render.
- **Ears**: each round the user listens for 19–22 minutes. 7 rounds of listening are **the most expensive part** of the loop.

This set the division of labour: the agent makes each version "clean by measurement" before handing it to the ear. One reason criticism dropped after v4 is that measurement caught jumps the user would otherwise have spent time hearing.

## 21 The video: making the operations visible

### 21.1 COMEON

COMEON's 1920×1080 video is driven entirely by the same arrangement, automation and analysis data used to render the audio:
- The left half is a paper-cutout scene: Clawd (Claude Code's pixel mascot) stands behind a DJ controller, moving with the beat, and its arms reach by inverse kinematics for the knob or fader that is actually changing at that moment.
- The right half is a two-deck UI: waveforms, EQ knobs, faders, BPM, key, and effect labels.

When the incoming song's lows are cut, the low layer of its waveform really disappears. The video is a **faithful explanation** of the mix, not decoration.

![COMEON video frame](figures/comeon/still_transition.jpg)

### 21.2 ROIT: a UI that appears with each effect

The user's brief for the ROIT video:
- the poster on the left;
- Clawd moved to the very bottom, not the visual centre;
- the right-side UI "doesn't need to be fixed any more — make it dynamic: when you do an effect, show the UI for that effect; an organic, dynamic combination of UI".

**Data**:
- `roit_viz.py` reads the render log and the arrangement and produces 49 effect events of 16 kinds:

  > brake, chop, combo, double drop, drop, echo, filter, freeze, beat jump, lead pre-lay, megamix, pitch play, loop roll, scratch, tempo ramp, half/double time

- Each event carries start and end times and parameters, such as each stage of a loop roll, the cutoff curve of a filter, the semitones of a pitch shift.
- Each song's waveform is layered by stem (drums, bass, other, vocals) and follows the stem gains.

**Layout**:
- There are no fixed panels on the right. At every moment, each thing that is "present" (a playing deck, an effect in progress) has its own card, which springs in and out.
- Card heights are allocated by "presence": an entering card first reserves space at a rate of `min(1, 1.8p)` and then fades its content in, so it never covers another card.
- An elastic visualiser card fills the remaining space with the spectrum and loudness.

**Details**:
- The pitch badge shows the shift **at that moment**, not the song's maximum shift.
- The Warriors deck shows "free tempo" instead of the master BPM.

**Rendering**:
- drawn with skia-python, about 25 ms per frame;
- 32 segments rendered in parallel (8 processes), about 408 seconds in total;
- concatenated with ffmpeg and muxed with the audio;
- final video 19:28 (including intro and outro cards), about 940 MB.

The stills in the repository use a placeholder instead of the user's poster (the poster shows real people and game logos and is not published).

![Chop](figures/roit/still_chop.jpg)
![Lead pre-lay and loop roll](figures/roit/still_roll_lead.jpg)
![Combo 2](figures/roit/still_combo2.jpg)

### 21.3 The video is a form of verification too

Drawing all 49 effects on a timeline one by one is itself a check.
- **Smoke test**: render the start, middle and end frame of every effect, plus one frame every 20 seconds, 203 frames in all, tiled into contact sheets that the agent looked through.
- This found several problems:
  - skia's `PathMeasure.getPosTan` returns 2 values instead of 3 in some versions, which crashed the full render;
  - the "×" glyph is missing from the handwriting font;
  - the pitch badge showed the whole song's maximum;
  - Warriors showed the master BPM;
  - entering cards covered existing ones.

All of these were seen in the 203-frame smoke test, not after a 35,000-frame full render.

## 22 Playbook: rules for an AI making a mix

The lessons of both productions as actionable rules, each with its source.

### 22.1 Seeing

1. **Build the beat grid from the drum stem.** Beat phase on a full mix has a half-beat ambiguity; on the drum stem it is much cleaner. (COMEON's half-beat errors; ROIT's 13 grids)
2. **Scan tempo over a wide range.** Check for 2:1, 3:2 and 4:3 errors at the same time and choose by phase stability. (§5.2)
3. **Audit every song's downbeat by hand.** Use a one-line-per-beat stem view and compare against the lyrics. In ROIT the audit changed the downbeat of 4 songs. (§5.4)
4. **Run Whisper on the vocal stem, prompted with the lyrics.** Then find word boundaries with the vocal envelope at 1/8-beat resolution. **Loops, cuts and fades must land on word boundaries.** (§8.2)
5. **Treat key estimates as a hint only.** Decide transpositions by searching chroma consonance over the overlap. (§9.2)
6. **Build a "usable sections" table for every song**: drumless sections, vocal-free sections, builds, drops, a cappellas, tails. **Transition points are often in low-energy tails and gaps, not in the middle of a chorus.** (§20.3)

### 22.2 Operating

7. **A clip model + a master-beat clock.** One clip per file, and a render log with each clip's start and end. This is what makes attribution possible. (§12.2)
8. **Interpolate filters in log frequency; 2–4 ms gate ramps; ≥ 0.5 s attack for wash freezes.** (§12.4, §13.4)
9. **List every stem gain explicitly**; do not rely on a "not listed means muted" default. (§13.16)
10. **Hide tempo steps in moments without drums.** (§12.3)
11. **Use 3:2 only when** one side has no drums; both sides are at r = 1.5; or the switch happens at the handover with an echo announcing the new groove. **Never lay 3:2 drums under another song's vocal.** (§12.3)
12. **Loop rolls in master beats, with a long enough period** (start at 2 beats × 4), starting at a word onset or on a drum fill; **do not loop a sung word**. (§13.5)
13. **A drop needs a build before it.** Tension-based effects (gaps, loops, brakes) only after a build. A high-pass "breath in" one or two bars before the drop. (§19.1, §13.2)
14. **Leave a gap between vocals.** One line finishes and its echo dies before the next song starts singing. Especially between male and female voices. (§20.3)
15. **When leaving a song, let it finish the line.** Do not end a fade on a downbeat or a fill; use a half-bar fade with echo. (§13.3)
16. **Give a beat jump a tail**: the original bar's bass and pads decay for one bar under the new bar. (§13.12)
17. **An echo's delay can be one beat of the next song.** (§13.3)
18. **Only one song carries the low end at a time**: one bass, one kick. (§13.1)

### 22.3 Verifying

19. **Run three checks after every render**: the per-band jump check (with source baselines), drop impact, and the whole-set spectral review. (§16–18)
20. **Write ruling rules into code, not memory.** For example, a silence or gap warning may be judged "intended" only if a build (denser drums, bass out, rising highs) is detected before it. (§19.1)
21. **Lock praised passages.** After changing nearby code, compare the drop impact and jump report at that spot. (§20.5)
22. **Bass-clash detection must separate kick from bass**, using the stem levels directly. (§17.4)
23. **Smoke-test the video first**, covering the start, middle and end of every effect. (§21.3)

### 22.4 Collaborating

24. **Deliver with a timestamped tracklist, "listen to these first", and known risks.** (§20.1)
25. **Read the user's terms back**: confirm with lyrics and bar numbers which section "build-up", "drop" or "here" means. (§20.5)
26. **Say the risks you foresee and offer alternatives; then let the ear decide.** (§20.3)
27. **The user's ideas are hypotheses too**: implement quickly, let the user listen, allow reversals. (§20.4)
28. **Answer comments in a table**: comment → diagnosis → change → where, so every comment has a destination. (§20.1)

## 23 Limitations and threats to validity

- **One listener.** In both productions the listening judgments came from the same user, with no blind test and no comparison with a human DJ's work. "OK" is this one listener's judgment.
- **The author is the system under study.** This paper was written by the agent that made the mixes. The classification and counts of feedback (§19.2, Figure R1) are the agent's own coding and approximate; someone else would get somewhat different numbers.
- **The thresholds were calibrated on a very small sample.** The jump check's 7 dB, 0.4 s and 4 dB were compared only against the 6 comments on v3.
- **Not fully reproducible.** Audio, lyric text and the poster are copyrighted and not published. The repository publishes all code, beat grids, tempo scans, the loudness table, render logs and QA reports. Someone with the same audio files can rerun the whole pipeline; anyone else can only review the code and data.
- **The user's time stamps are approximate.** For example v3's "10:12" corresponds to the jump check's 10:17.8. The correspondences in the calibration table (Table 4) are the agent's judgment.
- **Upstream model errors propagate.** Demucs bleed and Whisper timing errors affect loop points and cuts downstream. Vocal envelopes (§8.2) and manual audits reduce this risk, but it was not evaluated systematically.
- **A long conversation depends on summaries.** ROIT spanned several context windows; the agent continued from conversation summaries and files on disk. Earlier details in this paper were checked against files, code or logs wherever possible; those that could not be checked were removed.
- **COMEON had a single listening comment.** Its "failure rate" cannot be estimated; ROIT's data is richer but is still one case.

## 24 Future work

1. **Make "slow breaks" measurable.** For example, sequences of section types (a cappella → full drop is "skipping a step"), or a limit on the slope of the energy curve. v5's "mood changes too fast" might be detectable this way.
2. **Vocal identity features.** Pitch range, formants and speaker embeddings, to predict clashes such as "male voice after female voice".
3. **Lyric meaning.** Let a language model read the lyrics and judge whether a word being looped, cut or interrupted by another song's words would be silly or clash in meaning. This is where an LLM has the greatest advantage, and the project has not used it yet.
4. **A proxy ear.** An audio-language model could pre-screen each version for "might sound wrong" spots. It cannot replace the user, but it could reduce how much the user has to listen to.
5. **Learning preferences from the feedback log.** The two productions left about 40 timestamped comments with matching changes, which is a small preference dataset in itself.
6. **Neural beat tracking.** Plug it in when downloads allow and compare with the drum-stem grids.
7. **Real time.** The clip engine is essentially an offline controller with unlimited decks. Connected to a MIDI controller, it becomes a system in which a human DJ and an agent play together.

## 25 Conclusion

An agent that cannot hear can make a real DJ mix, but it does so differently from a human DJ:

- **It "sees" music through programs.** Onset envelopes, beat grids, stems, word timing, chroma, loudness and band shares each have an explicit computation, way of reading, use and failure mode. The two most valuable are the drum stem and word timing: the first makes the beat reliable, the second makes "operating between words" possible.
- **It translates DJ techniques into computations.** The two engines went from "tracks + a transition grammar" to "an unlimited-deck clip model". Each of 16 kinds of technique has exact parameters and can be executed with a precision and in combinations a human DJ cannot reach, such as switching two songs' mids/highs at 1/8-beat resolution, or making an echo's delay exactly one beat of the next song.
- **It verifies its operations by measurement.** Alignment error, true peak, per-band jumps, source baselines, drop impact and spectral balance are each more systematic than an ear. The per-band jump check covered 4 of the user's 6 comments on v3, and after v4 criticism of the "sudden" and "jumpy" kind nearly disappeared.
- **But musical judgment still needs ears.** Of about 40 listening comments, measurement covers about 8. The rest concern steps in mood, vocal identity, lyric meaning, groove, and many concrete creative ideas. The hardest transition took 6 rounds, and its final position was pointed out by the user.

So this paper's answer to "how does an AI make a DJ mix" is a division of labour: **the agent sees, operates and measures, making each version clean by measurement; the human ear judges whether it is musically right and supplies the creative ideas measurement cannot think of.** The interface between them is a timestamped tracklist.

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
[14] S. Rouard, F. Massa, A. Défossez. Hybrid Transformers for Music Source Separation. *Proc. ICASSP*, 2023.
[15] A. Radford, J. W. Kim, T. Xu, G. Brockman, C. McLeavey, I. Sutskever. Robust speech recognition via large-scale weak supervision. *Proc. ICML*, 2023.

---

## Appendix A. Figure index

| No. | Content | File |
|---|---|---|
| Figure C1 | COMEON master tempo curve | `figures/comeon/fig1_tempo_curve.png` |
| Figure C2 | COMEON loudness and true peak | `figures/comeon/fig2_loudness.png` |
| Figure C3 | Drift measurements of the Rubber Band engines | `figures/comeon/fig3_stretch_drift.png` |
| Figure C4 | The half-beat ambiguity: one song folded on two grids | `figures/comeon/fig4_groove_ambiguity.png` |
| Figure C5 | Four-estimator beat-phase consensus | `figures/comeon/fig5_phase_consensus.png` |
| Figure C6 | Bar-energy maps | `figures/comeon/fig6_barmaps.png` |
| Figure C7 | Wide-range alignment diagnosis | `figures/comeon/fig7_alignment_diagnosis.png` |
| Figure C8 | Low end arriving at drop swaps | `figures/comeon/fig8_bass_swap.png` |
| Figure C9 | Failure case In My Arms → Sorcerer | `figures/comeon/fig9_failure_case.png` |
| Figure R1 | ROIT feedback matrix | `figures/roit/fig_r1_feedback_matrix.png` |
| Figure R2 | ROIT master clock and beat ratios | `figures/roit/fig_r2_tempo_ratios.png` |
| Figure R3 | Burn → Die For You (v8) spectrogram and loudness | `figures/roit/fig_r3_burn_dfy.png` |
| Figure R4 | Gate pattern of the chop | `figures/roit/fig_r4_chop.png` |
| Figure R5 | High-pass snap-back, v3 vs v8 | `figures/roit/fig_r5_filter_snap.png` |

## Appendix B. Tracklists

- **ROIT v8**: see the table in §14.2; the full version with every technique's time stamp is [`cases/roit/results/tracklist_v8.txt`](../cases/roit/results/tracklist_v8.txt) (in Chinese).
- **COMEON**: [`cases/comeon/results/tracklist.txt`](../cases/comeon/results/tracklist.txt).

## Appendix C. Reproduction

Both cases keep their code in `cases/<case>/src/` and their run script at `cases/<case>/run_pipeline.sh`. Audio is not in the repository; you need the same files.

**COMEON**:

```bash
pip install -r requirements.txt
MIX_SONGS_DIR=/path/to/comeon_songs bash cases/comeon/run_pipeline.sh
```

**ROIT** (also needs PyTorch, Demucs and Whisper; about 0.9 GB of models downloaded on first run):

```bash
pip install -r requirements.txt -r requirements-roit.txt
MIX_SONGS_DIR=/path/to/roit_songs bash cases/roit/run_pipeline.sh
```

`cases/roit/data/` already holds the audited beat grids, the tempo scan and the loudness table, and the pipeline uses them by default because the bar numbers in `setlist.py` assume these grids. `REANALYSE=1` reruns the tempo scan and grid analysis; the new results go to `work/` and take precedence over `data/`, so the downbeats must then be re-audited with `beatview.py` and corrections written to `data/grid_override.json`. The arrangement of every version is in `cases/roit/src/history/`. Copying one over `src/setlist.py` re-renders that version, but only approximately: later engine changes (such as log-frequency filter sweeps) apply to every version, so a re-rendered v3 does not reproduce its problems exactly.
