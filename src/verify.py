"""Post-render QA: residual beat alignment per overlap, loudness curve, silence gaps, tracklist."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import config
import os, sys, json
import numpy as np
import soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E
from plan import T, ORDER

HERE = os.path.dirname(os.path.abspath(__file__))
out_dir = sys.argv[1]
meta = json.load(open(config.RENDER_META))
shift = meta["shift"]
ids = [t["id"] for t in E.TL["tracks"]]

# 1) residual alignment on processed (stage-3) stems in the overlap where both are audible
print("== residual alignment (processed stems) ==")
import glob
s3 = {}
for tid in ids:
    c = sorted(glob.glob(os.path.join(E.CACHE, f"s3_{tid}_*.npy")), key=os.path.getmtime)
    s3[tid] = c[-1]
for k, tr in enumerate(T):
    A_id, B_id = ids[k], ids[k + 1]
    if tr["kind"] in ("jump", "wash", "echo"):
        continue
    mA, mB = E.Map(E.TRK[A_id], shift[A_id]), E.Map(E.TRK[B_id], shift[B_id])
    lo = float(mB.t(tr["b_start"])); hi = float(mA.t(tr["a_end"]))
    if hi - lo < 3:
        continue
    DA = dict(audio=np.load(s3[A_id], mmap_mode="r"), t0=meta["starts"][A_id] / E.SR - E.PRE)
    DB = dict(audio=np.load(s3[B_id], mmap_mode="r"), t0=meta["starts"][B_id] / E.SR - E.PRE)
    lag, sharp = E.align_pair(DA, DB, lo, hi)
    print(f"  {A_id:12s} -> {B_id:12s} residual {lag*1000:+6.1f} ms  (sharpness {sharp:4.1f})")

# 2) loudness curve & silence
x, sr = sf.read(os.path.join(out_dir, "comeon_mix.wav"), dtype="float32", always_2d=True)
x = x.T
p = E.kweight_power(x)
win = sr * 10
L = [(-0.691 + 10 * np.log10(p[i:i + win].mean() + 1e-12)) for i in range(0, len(p) - win, win)]
print("== short-term loudness per 10 s (LUFS) ==")
row = []
for i, l in enumerate(L):
    row.append(f"{i*10//60:02d}:{i*10%60:02d} {l:5.1f}")
for i in range(0, len(row), 8):
    print("  " + " | ".join(row[i:i + 8]))
blk = int(0.05 * sr)
env = np.sqrt(np.mean(x[:, : (x.shape[1] // blk) * blk].reshape(2, -1, blk) ** 2, axis=(0, 2)))
quiet = env < 10 ** (-45 / 20)
gaps, start = [], None
for i, q in enumerate(quiet):
    if q and start is None:
        start = i
    if not q and start is not None:
        if (i - start) * 0.05 >= 0.3:
            gaps.append((start * 0.05, (i - start) * 0.05))
        start = None
print("== silences >= 0.3 s (below -45 dBFS) ==", [(f"{int(a//60)}:{a%60:04.1f}", round(d, 2)) for a, d in gaps])
print(f"== peak {20*np.log10(np.abs(x).max()):.2f} dBFS, clipped samples {(np.abs(x) >= 0.9999).sum()}, duration {x.shape[1]/sr/60:.2f} min")

# 2b) bass check at every take-over point: low-band level 1 bar before vs 2 bars after
from scipy import signal as sg
lowb = sg.sosfiltfilt(sg.butter(3, 150, "low", fs=sr, output="sos"), x.mean(axis=0))
print("== bass level around each take-over (dB, before | after) ==")
for k, tr in enumerate(T):
    B_id = ids[k + 1]
    m = E.Map(E.TRK[B_id], shift[B_id])
    tb = float(m.t(tr["b"])) + E.PRE
    bar = 4 * 60 / (E.T_of_M(tr["b"] + E.TRK[B_id]["offset"]) if not E.TRK[B_id].get("native") else E.TRK[B_id]["bpm"])
    i = int(tb * sr); w = int(bar * sr)
    pre = 20 * np.log10(np.sqrt(np.mean(lowb[max(0, i - w):i] ** 2)) + 1e-9)
    post = 20 * np.log10(np.sqrt(np.mean(lowb[i:i + 2 * w] ** 2)) + 1e-9)
    flag = "  <-- weak bass after" if post < -24 else ""
    print(f"  {int(tb//60):02d}:{tb%60:04.1f} {ids[k]:>12s} -> {B_id:12s} {pre:6.1f} | {post:6.1f}{flag}")

# 3) tracklist: time each track takes over (its alignment point)
names = {o[0]: o[1] for o in ORDER}
full = {t["id"]: t["name"] for t in E.TL["tracks"]}
lines = []
for k, tid in enumerate(ids):
    if k == 0:
        t0 = 0.0
    else:
        tr = T[k - 1]
        m = E.Map(E.TRK[tid], shift[tid])
        t0 = float(m.t(tr["b"])) + E.PRE
    lines.append((t0, tid))
with open(os.path.join(out_dir, "tracklist.txt"), "w") as f:
    for t0, tid in lines:
        nm = full[tid]
        title, _, artist = nm.partition(" - ")
        f.write(f"{int(t0//60):02d}:{int(t0%60):02d}  {artist.replace(' _ ', ', ')} - {title}\n")
print(open(os.path.join(out_dir, "tracklist.txt")).read())
