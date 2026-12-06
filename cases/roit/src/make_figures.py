"""Figures for the ROIT part of the paper -> <repo>/paper/figures/roit/.
fig_r1 needs nothing; fig_r2 / fig_r4 need data/ only; fig_r3 needs output/roit_mix.wav; fig_r5 also needs a v3
render (ROIT_V3_WAV / ROIT_V3_LOG) because it compares two versions."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import config

FIG = os.path.join(config.ROOT, "..", "..", "paper", "figures", "roit")
os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "font.sans-serif": ["Arial Unicode MS", "PingFang SC", "DejaVu Sans"]})

# ------------------------------------------------------------------ the listening rounds (see cases/roit/ITERATIONS.md)
ROWS = ["Warriors → RISE (opening)", "RISE: bridge / beat jump", "RISE → Way Too Long", "Way Too Long → Legends",
        "Legends + Burn (double drop)", "Burn → Die For You", "Die For You → Ticking (chop)", "Ticking → If The Sun",
        "If The Sun → GODS (combo 1)", "GODS → Know My Name (brake)", "Know My Name → Fire Again (scratch)",
        "Fire Again → Last Shot", "Megamix (Last Shot)", "Finale → Worlds theme"]
# verdict after hearing version k: x = criticised, s = suggestion / adjust, g = praised, . = not mentioned, A = approved
VERDICT = {
    1: "x.x...x.x.s.xx",
    2: ".xx..xxxx.gxxx",
    3: ".xxx.x.xx.....",
    4: "..sgsxgs......",
    5: "..s.xxgx...x..",
    6: ".....x........",
    7: ".....s........",
    8: "AAAAAAAAAAAAAA",
}


def fig_r1():
    col = {"x": "#D9483B", "s": "#E6B84F", "g": "#5BA36B", ".": "#EEE8DF", "A": "#9CCB9F"}
    fig, ax = plt.subplots(figsize=(9.2, 6.2))
    for v, row in VERDICT.items():
        for i, ch in enumerate(row):
            ax.add_patch(Rectangle((v - 0.45, i - 0.42), 0.9, 0.84, color=col[ch], lw=0))
            if ch in "xsg":
                ax.text(v, i, {"x": "✗", "s": "~", "g": "✓"}[ch], ha="center", va="center", color="white", fontsize=11, weight="bold")
    ax.set_xlim(0.4, 8.6); ax.set_ylim(len(ROWS) + 0.4, -0.5)
    ax.set_yticks(range(len(ROWS))); ax.set_yticklabels(ROWS)
    ax.set_xticks(range(1, 9)); ax.set_xticklabels([f"v{v}" for v in range(1, 9)])
    ax.set_xlabel("version the listener heard")
    n = {v: sum(c in "xs" for c in r) for v, r in VERDICT.items()}
    for v in range(1, 9):
        ax.text(v, len(ROWS) - 0.05, (f"{n[v]} note" + ("s" if n[v] != 1 else "")) if v < 8 else "approved", ha="center", va="top", fontsize=8.5, color="#555")
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker="s", ls="", color=col[k], markersize=10, label=l) for k, l in
         (("x", "criticised"), ("s", "suggestion / adjust"), ("g", "praised"), (".", "not mentioned"), ("A", "approved"))]
    ax.legend(handles=h, loc="lower center", bbox_to_anchor=(0.45, -0.22), ncol=5, frameon=False, fontsize=9)
    ax.set_title("ROIT: what the listener said after each version", loc="left")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_r1_feedback_matrix.png"), dpi=150); plt.close(fig)


def fig_r2():
    import setlist as S, mix
    ck = S.CLOCK
    T = np.linspace(0, float(ck.t(S.W2.mb(183.5))), 3000)
    mb = ck.mbt(T)
    bpm = np.array([ck.beat(m) for m in mb])
    bpm = 60 / bpm
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True, gridspec_kw=dict(height_ratios=[2, 1.4]))
    a1.plot(T / 60, bpm, color="#2E2A28", lw=2, label="master clock (fast frame)")
    log = json.load(open(os.path.join(config.ROOT, "results", "render_log_v8.json")))
    objs = [o for _, o in S.ITEMS]
    ytr = {}
    for d in log["items"]:
        o = objs[d["i"]]
        if not isinstance(o, mix.Clip) or isinstance(o, mix.FreeClip) or d["label"].startswith(("megamix", "pitch", "Way Too Long lead")):
            continue
        t0, t1 = d["start"] / mix.SR / 60, (d["start"] + d["n"]) / mix.SR / 60
        tt = np.linspace(t0, t1, 50)
        felt = np.interp(tt * 60, T, bpm) / o.r
        c = {1.0: "#3F8F8A", 1.5: "#D97757", 0.75: "#7B5EA7"}.get(round(o.r, 2), "#999")
        a1.plot(tt, felt, color=c, lw=1.2, alpha=0.8)
        y = ytr.setdefault(o.tid, len(ytr))
        a2.add_patch(Rectangle((t0, y - 0.35), t1 - t0, 0.7, color=c))
    a1.set_ylabel("BPM"); a1.set_ylim(55, 185)
    from matplotlib.lines import Line2D
    a1.legend(handles=[Line2D([], [], color="#2E2A28", lw=2, label="master clock"),
                       Line2D([], [], color="#3F8F8A", label="track at r = 1"),
                       Line2D([], [], color="#D97757", label="track at r = 1.5 (3:2, felt tempo = master / 1.5)"),
                       Line2D([], [], color="#7B5EA7", label="track at r = 0.75 (Worlds, 175 BPM)")],
              loc="upper left", fontsize=8, frameon=False, ncol=2)
    a2.set_yticks(list(ytr.values())); a2.set_yticklabels(list(ytr.keys()), fontsize=8)
    a2.set_xlabel("mix time (min)"); a2.set_ylim(len(ytr) - 0.5, -0.5)
    a1.set_title("ROIT v8: one master clock, every track at its own beat ratio", loc="left")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_r2_tempo_ratios.png"), dpi=150); plt.close(fig)


def spec_panel(ax, y, sr, t0, t1, off=0.0):
    import librosa
    seg = y[int(t0 * sr):int(t1 * sr)]
    S_ = librosa.feature.melspectrogram(y=librosa.resample(seg, orig_sr=sr, target_sr=22050), sr=22050, n_fft=2048,
                                        hop_length=512, n_mels=96, fmax=11025)
    D = librosa.power_to_db(S_, ref=np.max)
    ax.imshow(D, origin="lower", aspect="auto", cmap="magma", vmin=-70, vmax=0, extent=[t0 - off, t1 - off, 0, 96])
    hz = librosa.mel_frequencies(n_mels=96, fmax=11025)
    ticks = [60, 250, 1000, 4000, 10000]
    ax.set_yticks([np.argmin(abs(hz - h)) for h in ticks]); ax.set_yticklabels([str(h) for h in ticks])
    ax.set_ylabel("Hz")


def fig_r3():
    import soundfile as sf, mix
    wav = os.path.join(config.OUT_DIR, "roit_mix.wav")
    if not os.path.exists(wav):
        print("fig_r3 skipped (needs output/roit_mix.wav)"); return
    log = json.load(open(os.path.join(config.ROOT, "results", "render_log_v8.json")))
    y, sr = sf.read(wav, dtype="float32"); y = y.mean(1)
    t0, t1 = 466, 500
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.4), sharex=True, gridspec_kw=dict(height_ratios=[2.2, 1]))
    spec_panel(a1, y, sr, t0, t1)
    yy = np.vstack([y, y])
    t, L = mix.short_term_lufs(yy[:, int(t0 * sr):int(t1 * sr)], win=0.4, hop=0.1)
    a2.plot(t0 + t, L, color="#2E2A28"); a2.set_ylabel("LUFS (0.4 s)"); a2.set_ylim(-30, -5)
    marks = [(474.1, "Burn: drumless 'Down, down…'\ninto a dotted echo"), (477.1, "freeze of the\nlast 'down'"),
             (477.5, "DFY drums from −16 dB,\nlow-pass opening"), (482.4, "DFY voice\n(after the echoes)"),
             (492.7, "DFY drop")]
    for k, (x, lab) in enumerate(marks):
        for a in (a1, a2):
            a.axvline(x, color="white" if a is a1 else "#D9483B", lw=1, ls="--")
        a1.text(x + 0.2, [90, 66, 42, 90, 90][k], lab, color="white", fontsize=7.5, va="top",
                bbox=dict(facecolor="black", alpha=0.35, lw=0, pad=1.5))
    a2.set_xlabel("mix time (s)")
    a1.set_title("ROIT v8: Burn It All Down → Die For You (approved after six rounds)", loc="left")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_r3_burn_dfy.png"), dpi=150); plt.close(fig)


def fig_r4():
    import setlist as S
    ck = S.CLOCK
    t0 = float(ck.t(S.CH))
    fig, ax = plt.subplots(figsize=(10, 2.6))
    for k, (iv, col, lab) in enumerate(((S.GT, "#FF4655", "Ticking Away: mids + vocals"), (S.GD, "#8E2A35", "Die For You: mids + vocals"))):
        for a, b in iv:
            ax.add_patch(Rectangle((float(ck.t(a)) - t0, 1 - k - 0.35), float(ck.t(b)) - float(ck.t(a)), 0.7, color=col, lw=0))
        ax.text(-0.15, 1 - k, lab, ha="right", va="center", fontsize=9)
    d1 = float(ck.t(S.CH + 24)) - t0
    ax.add_patch(Rectangle((0, -1.35), float(ck.t(S.D.mb(51.75))) - t0, 0.7, color="#555", lw=0))
    ax.text(-0.15, -1, "Die For You: drums + bass", ha="right", va="center", fontsize=9)
    for b in range(5):
        x = float(ck.t(S.CH + 6 * b)) - t0
        ax.axvline(x, color="#999", lw=0.8)
        if b < 4:
            ax.text(x + 0.05, 1.55, ["half-bar swaps", "1-beat swaps", "1/2-beat swaps", "1/4 → 1/8 beat, last beat Ticking"][b], fontsize=8)
    ax.set_xlim(0, d1); ax.set_ylim(-1.6, 1.9); ax.set_yticks([])
    ax.set_xlabel("seconds from the start of the chop (4 bars of the slow tracks, 142.5 master BPM)")
    ax.set_title("ROIT: the accelerating chop (praised from v2 on)", loc="left")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_r4_chop.png"), dpi=150); plt.close(fig)


def fig_r5():
    """seam check view of the 'filter snaps back' complaint: low bands around the start of the Legends remix, v3 vs v8."""
    import soundfile as sf
    from scipy import signal
    v3, l3 = os.environ.get("ROIT_V3_WAV"), os.environ.get("ROIT_V3_LOG")
    wav8 = os.path.join(config.OUT_DIR, "roit_mix.wav")
    if not (v3 and l3 and os.path.exists(v3) and os.path.exists(wav8)):
        print("fig_r5 skipped (needs ROIT_V3_WAV, ROIT_V3_LOG and output/roit_mix.wav)"); return
    ev = lambda logp: [t for t, e in json.load(open(logp))["events"] if e.startswith("Remix")][0]
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.2), sharey=True)
    for ax, (wav, logp, name) in zip(axs, ((v3, l3, "v3: high-pass snaps 700 → 20 Hz at the bar line"),
                                           (wav8, os.path.join(config.ROOT, "results", "render_log_v8.json"), "v4–v8: opens over 8 bars (log-frequency)"))):
        tc = ev(logp)
        y, sr = sf.read(wav, dtype="float32", start=int((tc - 10) * 44100), stop=int((tc + 10) * 44100)); y = y.mean(1)
        for lo, hi, col, lab in ((30, 100, "#7B5EA7", "sub 30–100 Hz"), (100, 300, "#D97757", "low 100–300 Hz")):
            z = signal.sosfilt(signal.butter(4, [lo, hi], "band", fs=sr, output="sos"), y)
            hop = 1024
            e = 10 * np.log10(np.convolve(z ** 2, np.ones(4096) / 4096, "same")[::hop] + 1e-10)
            ax.plot(np.arange(len(e)) * hop / sr - 10, e, color=col, label=lab)
        ax.axvline(0, color="#333", ls="--", lw=1)
        ax.set_title(name, fontsize=9, loc="left"); ax.set_xlabel("s from the start of the Legends remix")
    axs[0].set_ylabel("band level (dB)"); axs[0].legend(fontsize=8, frameon=False)
    fig.suptitle("What the seam check measures: the same moment before and after the fix", x=0.02, ha="left", fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_r5_filter_snap.png"), dpi=150); plt.close(fig)


if __name__ == "__main__":
    fig_r1(); fig_r2(); fig_r3(); fig_r4(); fig_r5()
    print("figures ->", os.path.abspath(FIG))
