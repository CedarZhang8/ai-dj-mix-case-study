"""Human-readable beat view for auditing downbeats: per beat, stem levels as digits 0-9 (drums/bass/other/vocals)
plus 8th-note kick (k) / snare (s) hits, harmonic change and lyric line starts. Usage: beatview.py tid [bar0 bar1] [shift_beats]"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, soundfile as sf, librosa
import config, ids
from grid import load, onset, SR, HOP, FPS

tid = sys.argv[1]
g = json.load(open(os.path.join(config.WORK_DIR, "grid", tid + ".json")))
b0, b1 = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, g["n_bars"])
shift = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
P = g["beat"]; T0 = g["bar0"] + shift * P
st = {s: load(tid, s) for s in ("drums", "bass", "other", "vocals")}
n = min(len(x) for x in st.values())
S = np.abs(librosa.stft(st["drums"][:n], n_fft=1024, hop_length=HOP)) ** 2
fr = librosa.fft_frequencies(sr=SR, n_fft=1024)
band = lambda lo, hi: 10 * np.log10(S[(fr >= lo) & (fr < hi)].sum(0) + 1e-10)
kick = onset(band(30, 110)); sn = onset(band(150, 500)) + onset(band(1500, 5000))
kthr, sthr = np.percentile(kick, 99.0), np.percentile(sn, 99.0)
rms = {s: np.sqrt(np.convolve(x[:n] ** 2, np.ones(1024) / 1024, "same")[::HOP] + 1e-12) for s, x in st.items()}
ref = {s: np.percentile(20 * np.log10(r), 99) for s, r in rms.items()}
lyr = json.load(open(os.path.join(config.WORK_DIR, "lyrics.json"))).get(ids.name_of(tid), [])
wpath = os.path.join(config.WORK_DIR, "words", tid + ".json")
words = json.load(open(wpath))["words"] if os.path.exists(wpath) else []


def hit(x, t, thr, w=0.035):
    a, b = int((t - w) * FPS), int((t + w) * FPS)
    if a < 0 or b >= len(x):
        return False
    return x[a:b].max() > thr * 0.35


print(f"{tid}: bpm {g['bpm']} beat {P:.4f}s bar0 {T0:.3f}s (shift {shift} beats); digits = level, 9 = loudest; k/s per 8th")
for bar in range(b0, b1):
    t = T0 + bar * 4 * P
    cols = []
    for s in ("drums", "bass", "other", "vocals"):
        dg = ""
        for k in range(4):
            a, b = int((t + k * P) * FPS), int((t + (k + 1) * P) * FPS)
            if b >= len(rms[s]) or a < 0:
                dg += " "; continue
            lv = 20 * np.log10(np.sqrt(np.mean(rms[s][a:b] ** 2))) - ref[s]
            dg += str(int(np.clip(9 + lv / 4, 0, 9)))
        cols.append(dg)
    ks = "".join(("K" if hit(kick, t + e * P / 2, kthr) else ".") + ("s" if hit(sn, t + e * P / 2, sthr) else ".") for e in range(8))
    ly = " | ".join(f"{(l['t'] - t) / P:+.2f}b {l['text'][:30]}" for l in lyr if t - 0.25 * P <= l["t"] < t + 3.75 * P)
    wd = " ".join(f"{w['w']}@{(w['t0'] - t) / P:.1f}" for w in words if t <= w["t0"] < t + 4 * P)[:70]
    print(f"{bar:3d} {t:7.2f}  D{cols[0]} B{cols[1]} O{cols[2]} V{cols[3]}  {ks}  {ly}{'  ~ ' + wd if wd and not ly else ''}")
