"""Whole-set spectral review (beyond seamcheck's jump detection).

  1. spectrogram of the whole mix in rows of 160 s with section / event markers  -> <out>/spec_rowN.png
  2. tonal balance per 10 s window: sub (<60), bass (60-250), mud (250-500), mid (500-2k), presence (2-5k), air (>8k)
     relative to the whole set; flags windows that stand out (boomy, thin, muddy, harsh, dull)
  3. overlaps: wherever two rendered items sound at once, the low band (40-250 Hz) of each - two basses within 6 dB of
     each other = bass clash - and the chroma consonance of the two (key clash)
  4. short-term loudness per section vs the set median, stereo correlation (mono safety)

usage: specreview.py mix.wav out_dir   (uses work/render/NNN.npy + work/render_log.json of the same render)"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, soundfile as sf, librosa
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import config, mix, harm

SR = mix.SR
B6 = [("sub", 25, 60), ("bass", 60, 250), ("mud", 250, 500), ("mid", 500, 2000), ("pres", 2000, 5000), ("air", 8000, 16000)]
mm = lambda t: "%d:%02d" % (t // 60, t % 60)


def band_db(x, bands, n_fft=8192):
    f = np.fft.rfftfreq(n_fft, 1 / SR)
    hop = n_fft // 2
    n = max(1, 1 + (len(x) - n_fft) // hop)
    acc = np.zeros(len(f))
    w = np.hanning(n_fft)
    for i in range(n):
        seg = x[i * hop:i * hop + n_fft]
        if len(seg) < n_fft:
            seg = np.pad(seg, (0, n_fft - len(seg)))
        acc += np.abs(np.fft.rfft(seg * w)) ** 2
    acc /= n
    return np.array([10 * np.log10(acc[(f >= lo) & (f < hi)].sum() + 1e-12) for _, lo, hi in bands])


def main(wav, out):
    os.makedirs(out, exist_ok=True)
    y, sr = sf.read(wav, dtype="float32"); assert sr == SR
    ym = y.mean(1)
    log = json.load(open(os.path.join(config.WORK_DIR, "render_log.json")))
    secs = log["sections"]; evs = log["events"]
    dur = len(ym) / SR
    # ---------------------------------------------------------------- 1 spectrogram rows
    S = librosa.feature.melspectrogram(y=librosa.resample(ym, orig_sr=SR, target_sr=22050), sr=22050, n_fft=2048, hop_length=1024, n_mels=96, fmax=11025)
    SdB = librosa.power_to_db(S, ref=np.max)
    fps = 22050 / 1024
    ROW = 160.0
    for r in range(int(np.ceil(dur / ROW))):
        a, b = r * ROW, min(dur, (r + 1) * ROW)
        fig, ax = plt.subplots(figsize=(22, 4.2), dpi=90)
        ax.imshow(SdB[:, int(a * fps):int(b * fps)], origin="lower", aspect="auto", cmap="magma", vmin=-70, vmax=0,
                  extent=[a, b, 0, 96])
        mel_hz = librosa.mel_frequencies(n_mels=96, fmax=11025)
        ticks = [60, 250, 500, 2000, 5000, 10000]
        ax.set_yticks([np.argmin(np.abs(mel_hz - h)) for h in ticks]); ax.set_yticklabels([f"{h}" for h in ticks])
        for t, txt in secs:
            if a <= t < b:
                ax.axvline(t, color="cyan", lw=1.4); ax.text(t + 0.5, 90, txt.split(" - ")[0][:22], color="cyan", fontsize=9)
        for t, txt in evs:
            if a <= t < b:
                ax.axvline(t, color="white", lw=0.6, ls="--"); ax.text(t + 0.3, 4, mm(t), color="white", fontsize=7, rotation=90)
        ax.set_xticks(np.arange(np.ceil(a / 10) * 10, b, 10)); ax.set_xticklabels([mm(t) for t in np.arange(np.ceil(a / 10) * 10, b, 10)], fontsize=7)
        ax.set_title(f"ROIT mix spectrogram {mm(a)} - {mm(b)}  (cyan = new track, dashed = transition event)")
        fig.tight_layout(); fig.savefig(os.path.join(out, f"spec_row{r + 1}.png")); plt.close(fig)
    # ---------------------------------------------------------------- 2 tonal balance per 10 s
    W = 10.0
    rows = []
    for t in np.arange(0, dur - W, W):
        seg = ym[int(t * SR):int((t + W) * SR)]
        rows.append(band_db(seg, B6))
    Bm = np.array(rows)
    loud = Bm.max(1, keepdims=True)                                  # normalise per window: balance, not level
    rel = Bm - np.log10(np.sum(10 ** (Bm / 10), 1, keepdims=True)) * 10
    med = np.median(rel, 0)
    dev = rel - med
    names = [b[0] for b in B6]
    print("tonal balance: set median (dB rel. total)", " ".join(f"{n} {v:+.1f}" for n, v in zip(names, med)))
    rules = [("boomy", "sub", +5), ("boomy", "bass", +4), ("thin", "bass", -6), ("muddy", "mud", +4), ("harsh", "pres", +4),
             ("dull", "air", -8), ("dull", "pres", -6)]
    sec_at = lambda t: [s for ts, s in secs if ts <= t][-1].split(" - ")[0] if any(ts <= t for ts, _ in secs) else "-"
    flagged = []
    for i, t in enumerate(np.arange(0, dur - W, W)):
        hits = [f"{lab} ({b} {dev[i, names.index(b)]:+.1f})" for lab, b, th in rules if (th > 0 and dev[i, names.index(b)] >= th) or (th < 0 and dev[i, names.index(b)] <= th)]
        if hits:
            flagged.append((t, hits))
    print(f"{len(flagged)} of {len(rel)} ten-second windows stand out:")
    for t, h in flagged:
        print(f"  {mm(t)}-{mm(t + W)}  {sec_at(t + 5)[:28]:28s} " + ", ".join(h))
    # ---------------------------------------------------------------- 3 overlaps: bass clash + key clash
    items = log["items"]
    RD = os.path.join(config.WORK_DIR, "render")
    aud = {}
    def it_audio(i):
        if i not in aud:
            aud[i] = np.load(os.path.join(RD, f"{i:03d}.npy"), mmap_mode="r")
        return aud[i]
    step = 1.0
    print("overlaps (two or more items audible in the same second):")
    prev = None
    for t in np.arange(0, dur - step, step):
        a, b = int(t * SR), int((t + step) * SR)
        act = []
        for d in items:
            if d["start"] < b and d["start"] + d["n"] > a:
                x = it_audio(d["i"]); lo, hi = max(0, a - d["start"]), min(x.shape[1], b - d["start"])
                if hi - lo < SR // 4:
                    continue
                seg = np.asarray(x[:, lo:hi]).mean(0)
                lv = 10 * np.log10(np.mean(seg ** 2) + 1e-12)
                if lv > -40:
                    lowb = band_db(seg, [("low", 40, 250)])[0]
                    act.append((lv, lowb, d, seg))
        act.sort(key=lambda r: -r[0])
        if len(act) >= 2 and act[1][0] > act[0][0] - 12:
            (l1, b1, d1, s1), (l2, b2, d2, s2) = act[0], act[1]
            note = []
            if b1 > -25 and b2 > -25 and abs(b1 - b2) < 6:
                note.append(f"BASS CLASH low {b1:.0f}/{b2:.0f} dB")
            try:
                c1 = librosa.feature.chroma_stft(y=s1, sr=SR, n_fft=4096, hop_length=2048).mean(1, keepdims=True)
                c2 = librosa.feature.chroma_stft(y=s2, sr=SR, n_fft=4096, hop_length=2048).mean(1, keepdims=True)
                cons = harm.consonance(c1, c2)
                if cons < 0.03:
                    note.append(f"key clash? consonance {cons:.3f}")
            except Exception:
                pass
            key = (d1["label"][:30], d2["label"][:30])
            if note or key != prev:
                print(f"  {mm(t)}  {d1['label'][:42]:42s} {l1:5.1f} | {d2['label'][:42]:42s} {l2:5.1f}  " + "; ".join(note))
            prev = key
    # ---------------------------------------------------------------- 4 loudness per section + stereo
    print("sections: short-term loudness (median of 3 s windows) and stereo correlation")
    tt, L = mix.short_term_lufs(y.T, win=3.0, hop=1.0)
    allmed = np.median(L[L > -40])
    bounds = [s[0] for s in secs] + [dur]
    for k, (ts, name) in enumerate(secs):
        m = (tt >= ts) & (tt < bounds[k + 1] - 3)
        seg = y[int(ts * SR):int(bounds[k + 1] * SR)]
        corr = np.corrcoef(seg[::50, 0], seg[::50, 1])[0, 1] if len(seg) > 1000 else 1.0
        lm = np.median(L[m]) if m.any() else np.nan
        flag = "  <- quieter" if lm < allmed - 2 else ("  <- louder" if lm > allmed + 2 else "")
        print(f"  {mm(ts)}  {name.split(' - ')[0][:30]:30s} {lm:6.1f} LUFS (set {allmed:.1f})  corr {corr:+.2f}{flag}{'  <- phase!' if corr < 0.2 else ''}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
