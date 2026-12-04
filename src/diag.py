"""Post-hoc transition diagnosis on the rendered stems / final mix.
1) wide-lag alignment (+-0.55 beat) between processed stems in each overlap
2) beat clarity (comb strength of onset envelope at the master tempo) around each take-over vs. reference windows"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import config
import os, sys, json, glob
import numpy as np
import soundfile as sf
import librosa
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E
from plan import T

HERE = os.path.dirname(os.path.abspath(__file__))
meta = json.load(open(config.RENDER_META))
shift = meta["shift"]
ids = [t["id"] for t in E.TL["tracks"]]
SR = E.SR


def newest(p):
    return sorted(glob.glob(p), key=os.path.getmtime)[-1]


def flux(x):
    m = x.mean(axis=0) if x.ndim > 1 else x
    S = np.abs(librosa.stft(m, n_fft=1024, hop_length=128))
    e = np.log1p(20 * S).sum(0)
    d = np.maximum(0, np.diff(e, prepend=e[0]))
    return (d - d.mean()) / (d.std() + 1e-9)


def wide_align(a, b, beat_s):
    ea, eb = flux(a), flux(b)
    fps = SR / 128
    L = int(0.55 * beat_s * fps)
    n = min(len(ea), len(eb))
    ea, eb = ea[:n], eb[:n]
    lags = np.arange(-L, L + 1)
    sc = np.array([(ea[max(0, -l):n - max(0, l)] * eb[max(0, l):n - max(0, -l)]).mean() for l in lags])
    k = int(np.argmax(sc))
    z0 = sc[L]
    return lags[k] / fps * 1000, float((sc[k] - sc.mean()) / (sc.std() + 1e-9)), float((z0 - sc.mean()) / (sc.std() + 1e-9))


mix, _ = sf.read(config.MIX_WAV, dtype="float32", always_2d=True)
mixm = mix.mean(axis=1)


def clarity(t0, t1, bpm):
    seg = mixm[int(t0 * SR):int(t1 * SR)]
    e = flux(seg)
    fps = SR / 128
    p = fps * 60 / bpm
    best = 0
    for ph in np.arange(0, p, 0.5):
        idx = (ph + np.arange(0, len(e) - 1 - ph, p)).astype(int)
        best = max(best, e[idx].mean())
    return best


rows = []
for k, tr in enumerate(T):
    A, B = ids[k], ids[k + 1]
    mA, mB = E.Map(E.TRK[A], shift[A]), E.Map(E.TRK[B], shift[B])
    take = float(mB.t(tr["b"])) + E.PRE
    bpm = float(E.T_of_M(tr["b"] + E.TRK[B]["offset"])) if not E.TRK[B].get("native") else E.TRK[B]["bpm"]
    beat = 60 / bpm
    lo = float(mB.t(tr["b_start"])) + E.PRE
    hi = float(mA.t(tr["a_end"])) + E.PRE
    al = ("-", "-", "-")
    if hi - lo > 2.0 and tr["kind"] != "jump":
        sa = np.load(newest(os.path.join(E.CACHE, f"s3_{A}_*.npy")), mmap_mode="r")
        sb = np.load(newest(os.path.join(E.CACHE, f"s3_{B}_*.npy")), mmap_mode="r")
        def cut(s, st):
            i, j = int(lo * SR) - st, int(hi * SR) - st
            return np.asarray(s[:, max(i, 0):max(j, 0)], dtype=np.float32)
        a, b = cut(sa, meta["starts"][A]), cut(sb, meta["starts"][B])
        n = min(a.shape[1], b.shape[1])
        if n > SR * 2:
            al = wide_align(a[:, :n], b[:, :n], beat)
    c_tr = clarity(max(lo, take - 8 * beat), take + 2 * beat, bpm)
    c_ref = clarity(take + 16 * beat, take + 32 * beat, bpm)
    rows.append(dict(k=k + 1, A=A, B=B, take=take, kind=tr["kind"], overlap=hi - lo, wide=al, clar=c_tr, clar_ref=c_ref))

print(f"{'#':>2} {'transition':28s} {'time':>6} {'kind':6s} {'ovl':>5} {'best_lag_ms':>11} {'peak_z':>6} {'z@0':>5} {'clarity':>7} {'ref':>5} ratio")
for r in rows:
    w = r["wide"]
    t = r["take"]
    ratio = r["clar"] / (r["clar_ref"] + 1e-9)
    flag = ""
    if w[0] != "-" and abs(w[0]) > 45 and w[1] > 2.5:
        flag += " <-- grid offset?"
    if ratio < 0.6:
        flag += " <-- weak beat"
    ws = f"{w[0]:+11.0f} {w[1]:6.1f} {w[2]:5.1f}" if w[0] != "-" else f"{'-':>11} {'-':>6} {'-':>5}"
    print(f"{r['k']:2d} {r['A'] + '->' + r['B']:28s} {int(t//60):02d}:{int(t%60):02d} {r['kind']:6s} {r['overlap']:5.1f} {ws} {r['clar']:7.2f} {r['clar_ref']:5.2f} {ratio:5.2f}{flag}")
json.dump(rows, open(os.path.join(config.WORK_DIR, "diag.json"), "w"), default=float)
