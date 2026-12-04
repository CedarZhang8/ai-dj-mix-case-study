"""Groove fingerprint: fold per-band onset envelopes over one bar (64 steps) on the
current grid, to resolve on/off-beat ambiguity (claps on 2&4, kicks on beats)."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import config
import sys, os, json, glob
import numpy as np, librosa
from pedalboard.io import AudioFile
from multiprocessing import Pool

SR, HOP = 22050, 128
FPS = SR / HOP
HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = 64


def bands(path):
    with AudioFile(path) as a:
        sr0 = a.samplerate
        y = a.read(a.frames).mean(0)
    y = librosa.resample(y, orig_sr=sr0, target_sr=SR, res_type="soxr_hq")
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=HOP)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=1024)
    out = {}
    for name, lo, hi in (("low", 30, 150), ("mid", 1000, 4000), ("high", 6000, 11000)):
        e = 10 * np.log10(S[(f >= lo) & (f < hi)].sum(0) + 1e-10)
        out[name] = np.maximum(0, np.diff(e, prepend=e[0]))
    out["lowlvl"] = 10 * np.log10(S[(f >= 30) & (f < 150)].sum(0) + 1e-10)
    return out


def fold(env, t0, P, mask_bars=None):
    nbar = int((len(env) / FPS - t0) / (4 * P))
    acc = np.zeros(STEPS)
    cnt = 0
    for b in range(nbar):
        if mask_bars is not None and not mask_bars[b]:
            continue
        ts = t0 + b * 4 * P + np.arange(STEPS) * 4 * P / STEPS
        acc += np.interp(ts * FPS, np.arange(len(env)), env)
        cnt += 1
    return acc / max(cnt, 1)


def digits(v):
    v16 = np.array([v[i * 4 - 1:i * 4 + 2].max() if i else max(v[-1], v[0], v[1]) for i in range(16)])
    v16 = v16 - np.median(v)
    v16 = np.clip(v16 / (v16.max() + 1e-9) * 9, 0, 9)
    return "".join(str(int(round(x))) for x in v16)


def run(jf):
    d = json.load(open(jf))
    B = bands(os.path.join(config.SONGS_DIR, d["file"]))
    P = 60 / d["bpm"]
    t0 = d["first_beat"] % P
    # mask: bars where bass level is high (drops)
    lvl = B["lowlvl"]
    nbar = int((len(lvl) / FPS - t0) / (4 * P))
    bl = np.array([lvl[int((t0 + b * 4 * P) * FPS):int((t0 + (b + 1) * 4 * P) * FPS)].mean() for b in range(nbar)])
    mask = bl > np.percentile(bl, 50)
    res = {}
    for k in ("low", "mid", "high"):
        res[k] = fold(B[k], t0, P, mask)
    # fine offset of strongest low peak (in ms) relative to each beat position
    low = res["low"]
    fine = []
    for beat in range(4):
        c = beat * 16
        win = [(c + o) % STEPS for o in range(-8, 9)]
        i = int(np.argmax(low[win]))
        fine.append(round((i - 8) * 4 * P / STEPS * 1000))
    return d["name"], d["bpm"], {k: digits(v) for k, v in res.items()}, fine


if __name__ == "__main__":
    files = sorted(f for f in glob.glob(os.path.join(config.ANALYSIS1, "*.json")) if "Yearmix" not in f and ".phase." not in f)
    if len(sys.argv) > 1:
        files = [f for f in files if any(a in f for a in sys.argv[1:])]
    with Pool(8) as p:
        for name, bpm, dg, fine in p.imap(run, files):
            print(f"{name[:36]:36s} {bpm:6.1f}  L {dg['low']}  M {dg['mid']}  H {dg['high']}  lowpeak_ms {fine}", flush=True)
