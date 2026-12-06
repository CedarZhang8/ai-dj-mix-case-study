"""Generate the COMEON figures used in the repo-level paper/ (needs the rendered mix, timeline and, for some figures, the songs)."""
import os, sys, json, glob, re, subprocess, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import soundfile as sf
from scipy import signal

ROOT = config.ROOT
FIG = os.path.join(ROOT, "..", "..", "paper", "figures", "comeon")   # repo-level paper/figures/comeon
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.family": ["Arial Unicode MS", "DejaVu Sans"], "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150, "savefig.bbox": "tight"})
DECK = ["#D97757", "#3F8F8A"]
ACT_C = ["#F4A259", "#7B5EA7", "#E94F9B", "#7FB2CF", "#F2C14E"]
ACTS = [("I Golden Hour", 0), ("II Twilight", 8), ("III Club", 11), ("IV Heaven", 18), ("V Final Peak", 22)]

tl = json.load(open(config.TIMELINE))
meta = json.load(open(config.RENDER_META))
from plan import T as PLAN_T, ORDER
import engine as E
PRE = E.PRE
ids = [t["id"] for t in tl["tracks"]]


def take_time(k):
    tid = ids[k]
    if k == 0:
        return PRE
    m = E.Map(E.TRK[tid], meta["shift"][tid])
    return float(m.t(PLAN_T[k - 1]["b"])) + PRE


TAKES = [take_time(k) for k in range(len(ids))]
ACT_T = [TAKES[k] if k else 0.0 for _, k in ACTS]
mix, SR = sf.read(config.MIX_WAV, dtype="float32", always_2d=True)
DUR = len(mix) / SR


def shade_acts(ax, ymax=None):
    for i, (name, k) in enumerate(ACTS):
        t0 = ACT_T[i] / 60
        t1 = (ACT_T[i + 1] if i + 1 < len(ACTS) else DUR) / 60
        ax.axvspan(t0, t1, color=ACT_C[i], alpha=0.12, lw=0)
        ax.text(t0 + 0.2, 1.0, name, transform=ax.get_xaxis_transform(), va="top", fontsize=8, color="#444")


# ---------------------------------------------------------------- 1 tempo curve
def fig_tempo():
    grid = np.array(tl["grid"]); tg = np.array(tl["tgrid"])
    kpx = np.array([k[0] for k in tl["kp"]]); kpy = np.array([k[1] for k in tl["kp"]])
    M = np.linspace(grid[0], grid[-1], 3000)
    t = (np.interp(M, grid, tg) + PRE) / 60
    bpm = np.interp(M, kpx, kpy)
    fig, ax = plt.subplots(figsize=(11, 4))
    shade_acts(ax)
    ax.plot(t, bpm, color="#2E2A28", lw=1.8, label="master tempo")
    jf = tl["jump"]["tB0"] + PRE
    ax.plot([t[-1], jf / 60, jf / 60, DUR / 60], [bpm[-1], bpm[-1], 172, 172], color="#C8323A", lw=1.8, ls="--",
            label="finale jump (no beat-matching)")
    for k, tr in enumerate(tl["tracks"]):
        y = 80 + (k % 2) * 3
        ax.plot([(tr["t"][0] + PRE) / 60, (tr["t"][1] + PRE) / 60], [y, y], color=DECK[k % 2], lw=5, solid_capstyle="butt")
        ax.scatter([tr["bpm"] if False else None], [None])
        ax.plot([(TAKES[k]) / 60], [tr["bpm"]], "o", ms=3.5, color=DECK[k % 2])
    ax.set_xlabel("mix time (min)"); ax.set_ylabel("BPM")
    ax.set_ylim(76, 176); ax.set_xlim(0, DUR / 60)
    ax.legend(loc="center left", fontsize=8, frameon=False)
    ax.set_title("Fig. 1  Master tempo curve; dots = each track's native BPM at its take-over; bars = deck A/B play windows", fontsize=10)
    fig.savefig(os.path.join(FIG, "fig1_tempo_curve.png")); plt.close(fig)


# ---------------------------------------------------------------- 2 loudness
def fig_loudness():
    p = E.kweight_power(mix.T)
    win, hop = int(3 * SR), int(1 * SR)
    cs = np.concatenate([[0], np.cumsum(p.astype(np.float64))])
    idx = np.arange(0, len(p) - win, hop)
    L = -0.691 + 10 * np.log10((cs[idx + win] - cs[idx]) / win + 1e-12)
    fig, ax = plt.subplots(figsize=(11, 3.4))
    shade_acts(ax)
    ax.plot((idx + win / 2) / SR / 60, L, color="#2E2A28", lw=0.9)
    for k in range(1, len(TAKES)):
        ax.axvline(TAKES[k] / 60, color="#999", lw=0.5, alpha=0.6)
    ax.set_ylim(-30, -4); ax.set_xlim(0, DUR / 60)
    ax.set_xlabel("mix time (min)"); ax.set_ylabel("short-term loudness (LUFS, 3 s)")
    ax.set_title("Fig. 2  Loudness of the final master (integrated −9.67 LUFS, true peak −1.30 dBTP); grey lines = take-overs", fontsize=10)
    fig.savefig(os.path.join(FIG, "fig2_loudness.png")); plt.close(fig)


# ---------------------------------------------------------------- 3 time-stretch drift (synthetic)
def fig_stretch():
    from pedalboard import time_stretch
    from scipy.ndimage import uniform_filter1d
    sr = 44100; n = sr * 30
    rng = np.random.default_rng(0)
    x = np.zeros((2, n), np.float32)
    clicks = np.arange(0.25, 29.8, 0.5)
    tt = np.arange(int(0.15 * sr)) / sr
    kick = (np.sin(2 * np.pi * (55 + 120 * np.exp(-tt * 40)) * tt) * np.exp(-tt * 25)
            + 0.3 * rng.standard_normal(len(tt)) * np.exp(-tt * 200)).astype(np.float32)
    for c in clicks:
        i = int(c * sr); x[:, i:i + len(kick)] += kick * 0.7
    x += (0.05 * np.sin(2 * np.pi * 220 * np.arange(n) / sr)).astype(np.float32)
    def onset_err(y, exp_t):
        env = uniform_filter1d(np.abs(y[0]), 64); out = []
        for e in exp_t:
            lo = int((e - 0.06) * sr); seg = env[lo:lo + int(0.12 * sr)]
            out.append(((lo + np.argmax(seg > 0.5 * seg.max())) / sr - e) * 1000)
        return np.array(out)
    env0 = uniform_filter1d(np.abs(x[0]), 64); c = clicks[5]; lo = int((c - 0.06) * sr)
    seg = env0[lo:lo + int(0.12 * sr)]; ref = ((lo + np.argmax(seg > 0.5 * seg.max())) / sr - c) * 1000
    fig, ax = plt.subplots(figsize=(8, 3.6))
    r = 1.03
    for hq, lab, col in ((True, "Rubber Band R3 (high_quality=True), ratio 1.03", "#C8323A"),
                         (False, "Rubber Band R2 (high_quality=False), ratio 1.03", "#3F8F8A")):
        e = onset_err(time_stretch(x, sr, stretch_factor=r, high_quality=hq), clicks[2:-3] / r) - ref
        ax.plot(clicks[2:-3] / r, e, "o-", ms=3, lw=1, color=col, label=lab)
    ri = np.ones(n); a, b = int(10 * sr), int(20 * sr); ri[a:b] = np.linspace(1.0, 1.05, b - a); ri[b:] = 1.05
    cum = np.concatenate([[0], np.cumsum(1 / ri)]) / sr
    exp_t = np.interp(clicks[2:-3] * sr, np.arange(n + 1), cum)
    e = onset_err(time_stretch(x, sr, stretch_factor=ri, high_quality=False), exp_t) - ref
    ax.plot(exp_t, e, "s-", ms=2.5, lw=1, color="#7B5EA7", label="R2, per-sample ratio ramp 1.00→1.05 (used)")
    ax.axhspan(-5, 5, color="#999", alpha=0.12, lw=0)
    ax.set_xlabel("output time (s)"); ax.set_ylabel("kick onset error (ms)")
    ax.legend(fontsize=8, frameon=False, loc="lower left")
    ax.set_title("Fig. 3  Transient timing after time-stretching (synthetic kick train)", fontsize=10)
    fig.savefig(os.path.join(FIG, "fig3_stretch_drift.png")); plt.close(fig)


# ---------------------------------------------------------------- 4 groove fold (on/off-beat ambiguity)
def binned_fold(on, fps, t0, P, mask_lvl, thr, steps=64):
    """Average over bars of the per-bin MAX onset (binning, not point sampling: onset peaks are ~1 frame wide
    and point sampling at 64 steps/bar aliases them)."""
    acc, cnt = np.zeros(steps), 0
    t = np.arange(len(on)) / fps
    nb = int((t[-1] - t0) / (4 * P))
    for b in range(nb):
        a_, b_ = t0 + b * 4 * P, t0 + (b + 1) * 4 * P
        i0, i1 = int(a_ * fps), int(b_ * fps)
        if mask_lvl[i0:i1].mean() < thr:
            continue
        idx = np.clip(((t[i0:i1] - a_) / (4 * P) * steps).astype(int), 0, steps - 1)
        m = np.zeros(steps)
        np.maximum.at(m, idx, on[i0:i1])
        acc += m; cnt += 1
    return acc / max(cnt, 1)


def fig_groove(track="TAKE MY LOVE"):
    import librosa
    from pedalboard.io import AudioFile
    f2 = [f for f in glob.glob(os.path.join(config.ANALYSIS2, "*.json")) if track in f][0]
    d2 = json.load(open(f2))
    with AudioFile(os.path.join(config.SONGS_DIR, d2["file"])) as a:
        sr0 = a.samplerate; y = a.read(a.frames).mean(0)
    y = librosa.resample(y, orig_sr=sr0, target_sr=22050)
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=128)) ** 2
    f = librosa.fft_frequencies(sr=22050, n_fft=1024); fps = 22050 / 128
    P = 60 / d2["bpm"]
    lowlvl = 10 * np.log10(S[(f >= 30) & (f < 150)].sum(0) + 1e-10)
    thr = np.percentile(lowlvl, 60)
    bands = [(30, 150, "low 30–150 Hz (kick + bass)", "#E8725A"), (1000, 5000, "mid 1–5 kHz (clap / snare)", "#3F8F8A"),
             (6000, 11000, "high 6–11 kHz (hats)", "#7B5EA7")]
    ons = []
    for lo, hi, _, _ in bands:
        e = 10 * np.log10(S[(f >= lo) & (f < hi)].sum(0) + 1e-10)
        ons.append(np.maximum(0, np.diff(e, prepend=e[0])))
    comb_ph = d2["cands"]["comb"][0]
    fig, axes = plt.subplots(2, 1, figsize=(8, 5.6), sharex=True)
    grids = [(comb_ph, f"(a) grid from the full-band comb estimator (phase {comb_ph*1000:.0f} ms)"),
             (d2["phase"], f"(b) pass-2 consensus grid (phase {d2['phase']*1000:.0f} ms; kick, anchor and clap estimators agree)")]
    for ax, (t0, ttl) in zip(axes, grids):
        for on, (lo, hi, lab, col) in zip(ons, bands):
            acc = binned_fold(on, fps, t0, P, lowlvl, thr)
            ax.plot(np.arange(64) / 16, acc / acc.max(), lw=1.5, color=col, label=lab)
        for b in range(4):
            ax.axvline(b, color="#2E2A28", lw=0.8, alpha=0.5); ax.axvline(b + 0.5, color="#2E2A28", lw=0.6, ls=":", alpha=0.5)
        ax.set_title(ttl, fontsize=9, loc="left"); ax.set_ylabel("onset (norm.)")
    off = ((comb_ph - d2["phase"] + P / 2) % P - P / 2)
    axes[0].legend(fontsize=7, frameon=False, loc="upper right", ncol=3)
    axes[1].set_xlabel("position in bar (beats); solid = beats, dotted = off-beats")
    fig.suptitle(f"Fig. 4  '{d2['name'].split(' - ')[0]}' folded on two candidate grids {abs(off)*1000:.0f} ms "
                 f"({abs(off)/P:.2f} beat) apart.\n(a) puts the kick on the off-beat; (b) puts kick on the beat and hats off-beat",
                 fontsize=9)
    fig.savefig(os.path.join(FIG, "fig4_groove_ambiguity.png")); plt.close(fig)


# ---------------------------------------------------------------- 5 phase consensus
def fig_consensus():
    rows = []
    for f in sorted(glob.glob(os.path.join(config.ANALYSIS2, "*.json"))):
        d = json.load(open(f))
        P = 60 / d["bpm"]
        off = {k: ((v[0] - d["phase"] + P / 2) % P - P / 2) * 1000 for k, v in d["cands"].items()}
        rows.append((d["name"].split(" - ")[0][:26], off, d["agree"], P * 1000))
    rows.sort(key=lambda r: -r[2])
    fig, ax = plt.subplots(figsize=(9, 9))
    mk = {"comb": ("o", "#2E2A28"), "kick": ("s", "#E8725A"), "anchor": ("^", "#3F8F8A"), "clap": ("D", "#7B5EA7")}
    for i, (nm, off, ag, Pms) in enumerate(rows):
        ax.axhline(i, color="#ddd", lw=0.5)
        ax.plot([-Pms / 2, Pms / 2], [i, i], color="#eee", lw=6, solid_capstyle="butt")
        for k, v in off.items():
            m, c = mk[k]
            ax.plot(v, i, m, color=c, ms=5, alpha=0.85, label=k if i == 0 else None)
    ax.axvspan(-50, 50, color="#5BBF6A", alpha=0.12, lw=0)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([f"{r[0]}  ({r[2]}/4)" for r in rows], fontsize=7)
    ax.set_xlabel("candidate phase − consensus phase (ms); grey band = ±half beat; green = ±50 ms agreement window")
    ax.invert_yaxis(); ax.legend(fontsize=8, frameon=False, loc="lower right", title="estimator")
    ax.set_title("Fig. 5  Four beat-phase estimators per track and the consensus choice", fontsize=10)
    fig.savefig(os.path.join(FIG, "fig5_phase_consensus.png")); plt.close(fig)


# ---------------------------------------------------------------- 6 bar maps
def fig_barmaps():
    pick = ["manila", "replica", "sayyes", "inmyarms", "sorcerer", "wtf"]
    an = {t["id"]: json.load(open(os.path.join(config.ANALYSIS2, t["name"] + ".json"))) for t in tl["tracks"] if t["id"] in pick}
    fig, axes = plt.subplots(len(pick), 1, figsize=(11, 7), sharex=True)
    for ax, tid in zip(axes, pick):
        d = an[tid]; lowv = np.array(d["bar_low"])
        k = ids.index(tid); tr = tl["tracks"][k]
        ax.bar(np.arange(len(lowv)), np.clip(lowv + 40, 0, None), width=1.0, color="#E8725A", alpha=0.8)
        s, e = tr["play"]
        ax.axvspan(s, e, color=DECK[k % 2], alpha=0.12)
        if k > 0:
            ax.axvline(PLAN_T[k - 1]["b"], color="#2E2A28", lw=1.5); ax.text(PLAN_T[k - 1]["b"] + 0.5, 36, "take-over", fontsize=7)
        if k < len(PLAN_T):
            ax.axvline(PLAN_T[k]["a_end"], color="#C8323A", lw=1.5, ls="--"); ax.text(PLAN_T[k]["a_end"] + 0.5, 36, "out", fontsize=7, color="#C8323A")
        for x in range(0, len(lowv), 8):
            ax.axvline(x, color="#999", lw=0.4, alpha=0.6)
        ax.set_ylim(0, 44); ax.set_yticks([])
        ax.set_ylabel(d["name"].split(" - ")[0][:18], rotation=0, ha="right", va="center", fontsize=8)
    axes[-1].set_xlabel("bar (grey lines every 8 bars = phrase grid)")
    fig.suptitle("Fig. 6  Bar-level bass energy ('bar maps'); shaded = portion used in the mix", fontsize=10)
    fig.savefig(os.path.join(FIG, "fig6_barmaps.png")); plt.close(fig)


# ---------------------------------------------------------------- 7 alignment diagnosis
def fig_alignment():
    diag = json.load(open(os.path.join(ROOT, "results", "diag.json")))
    st2 = {(a, b): (lag, sh, ap) for a, b, lag, sh, ap in meta["diag"]}
    lab, z0, zp, lags, applied = [], [], [], [], []
    for r in diag:
        if r["wide"][0] == "-":
            continue
        lab.append(f"{r['k']}. {r['A']}→{r['B']}")
        lags.append(float(r["wide"][0])); zp.append(float(r["wide"][1])); z0.append(float(r["wide"][2]))
    fig, ax = plt.subplots(figsize=(11, 4.2))
    x = np.arange(len(lab))
    ax.bar(x - 0.2, zp, 0.4, color="#9A918A", label="best score within ±½ beat")
    ax.bar(x + 0.2, z0, 0.4, color=["#C8323A" if (p - z > 1.5) else "#3F8F8A" for p, z in zip(zp, z0)],
           label="score at zero lag (red = much worse than best → likely misaligned)")
    for xi, l in zip(x, lags):
        ax.text(xi, max(zp) + 0.3, f"{l:+.0f}", ha="center", fontsize=6, rotation=90)
    ax.set_xticks(x); ax.set_xticklabels(lab, rotation=75, fontsize=7, ha="right")
    ax.set_ylabel("normalised x-corr score (z)")
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    ax.set_title("Fig. 7  Post-hoc wide-lag alignment check of every overlap (numbers = best lag in ms)", fontsize=10, pad=26)
    fig.savefig(os.path.join(FIG, "fig7_alignment_diagnosis.png")); plt.close(fig)


# ---------------------------------------------------------------- 8 bass swap check
def fig_bass():
    rows = []
    for line in open(os.path.join(ROOT, "results", "qa_mix.log")):
        m = re.match(r"\s+(\d+):([\d.]+)\s+(\S+) -> (\S+)\s+(-?[\d.]+) \|\s+(-?[\d.]+)", line)
        if m:
            rows.append((f"{m.group(3)}→{m.group(4)}", float(m.group(5)), float(m.group(6))))
    fig, ax = plt.subplots(figsize=(11, 3.8))
    x = np.arange(len(rows))
    for i, (l, a, b) in enumerate(rows):
        ax.plot([i, i], [a, b], color="#C8323A" if b < -24 else "#3F8F8A", lw=2)
        ax.plot(i, a, "o", color="#9A918A", ms=4); ax.plot(i, b, "^", color="#2E2A28", ms=5)
    ax.set_xticks(x); ax.set_xticklabels([r[0] for r in rows], rotation=75, fontsize=7, ha="right")
    ax.set_ylabel("low band (<150 Hz) RMS, dB")
    ax.set_title("Fig. 8  Bass before (○, 1 bar) vs after (▲, 2 bars) each take-over; red = intentional low-bass entries", fontsize=10)
    fig.savefig(os.path.join(FIG, "fig8_bass_swap.png")); plt.close(fig)


# ---------------------------------------------------------------- 9 failure case
def fig_case():
    k = ids.index("sorcerer"); tA, tB = "inmyarms", "sorcerer"
    tr = PLAN_T[k - 1]
    mA = E.Map(E.TRK[tA], meta["shift"][tA])
    t_cut = float(mA.t(tr["a_end"])) + PRE
    t_phr = float(mA.t(72)) + PRE
    t_drop40 = float(mA.t(40)) + PRE
    t0, t1 = t_cut - 22, t_cut + 10
    seg = mix[int(t0 * SR):int(t1 * SR)].mean(axis=1)
    low = signal.sosfiltfilt(signal.butter(3, 150, "low", fs=SR, output="sos"), seg)
    hop = int(0.02 * SR)
    def env(s):
        n = len(s) // hop
        return 20 * np.log10(np.sqrt((s[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-6)
    tt = t0 + np.arange(len(seg) // hop) * hop / SR
    fig, ax = plt.subplots(figsize=(11, 3.8))
    ax.plot(tt - t_cut, env(seg), color="#2E2A28", lw=0.8, label="full band")
    ax.plot(tt - t_cut, env(low), color="#E8725A", lw=0.8, label="low band <150 Hz")
    for bar in range(60, 76):
        x = float(mA.t(bar)) + PRE - t_cut
        if t0 - t_cut < x < t1 - t_cut:
            ax.axvline(x, color="#999", lw=1.6 if bar % 8 == 0 else 0.4, alpha=0.7)
            ax.text(x, -4, str(bar), fontsize=6, ha="center", color="#666")
    ax.axvspan(-2 * 60 / 129, 0, color="#C8323A", alpha=0.18, label="2-beat 'drop pause' (gap)")
    ax.axvline(0, color="#C8323A", lw=2, label="actual cut (bar 70)")
    ax.axvline(t_phr - t_cut, color="#3F8F8A", lw=2, ls="--", label="8-bar phrase boundary (bar 72)")
    ax.set_ylim(-60, 0); ax.set_xlim(t0 - t_cut, t1 - t_cut)
    ax.set_xlabel("seconds relative to the cut (28:06)"); ax.set_ylabel("RMS (dBFS, 20 ms)")
    ax.legend(fontsize=7, frameon=False, loc="lower left", ncol=2)
    ax.set_title("Fig. 9  Failure case: 'In My Arms' drop is cut 2 bars before its phrase ends, then 0.94 s of silence, then 'Sorcerer'", fontsize=9.5)
    fig.savefig(os.path.join(FIG, "fig9_failure_case.png")); plt.close(fig)


# ---------------------------------------------------------------- 10 video stills
def fig_stills():
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    vid = os.path.join(config.OUT_DIR, config.MIX_NAME + "_video.mp4")
    if not os.path.exists(vid):
        print("no video, skip stills"); return
    for tv, name in ((1.5, "still_intro"), (131.0, "still_transition"), (1326.55, "still_drop"),
                     (1398.0, "still_heaven"), (2548.0, "still_finale")):
        subprocess.run([ff, "-y", "-loglevel", "error", "-ss", f"{tv}", "-i", vid, "-frames:v", "1", "-vf", "scale=1280:-1",
                        os.path.join(FIG, name + ".jpg")], check=True)


if __name__ == "__main__":
    which = sys.argv[1:] or ["tempo", "loudness", "stretch", "groove", "consensus", "barmaps", "alignment", "bass", "case", "stills"]
    for w in which:
        print("figure", w, flush=True)
        globals()["fig_" + w]()
