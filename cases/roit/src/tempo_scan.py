"""Wide tempo scan (55-210 BPM) with phase-stability check, for tracks whose pass-1 grid drifted.
For each candidate peak of the comb score, measure the best grid phase in 8-bar windows; a true tempo
gives a stable phase across windows, a wrong one (4:3, 3:2 errors) drifts."""
import os, sys, json, glob
import numpy as np
import librosa
from pedalboard.io import AudioFile
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config

SR, HOP = 22050, 128
FPS = SR / HOP


def envs(path):
    with AudioFile(path) as f:
        sr0 = f.samplerate
        y = f.read(f.frames).mean(0)
    y = librosa.resample(np.nan_to_num(y), orig_sr=sr0, target_sr=SR, res_type="soxr_hq")
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=HOP)) ** 2
    fr = librosa.fft_frequencies(sr=SR, n_fft=1024)
    def on(lo, hi):
        e = 10 * np.log10(S[(fr >= lo) & (fr < hi)].sum(0) + 1e-10)
        d = np.maximum(0, np.diff(e, prepend=e[0]))
        return d / (np.percentile(d, 99) + 1e-9)
    low, mid, full = on(30, 150), on(1000, 5000), on(30, 11000)
    return low, mid, full, len(y) / SR


def comb(env, bpm):
    p = FPS * 60 / bpm
    k = np.arange(int((len(env) - 1) / p)) * p
    ph = np.arange(0, p, 0.5)
    v = np.interp(ph[:, None] + k[None, :], np.arange(len(env)), env).mean(1)
    i = int(np.argmax(v))
    return v[i] / (v.mean() + 1e-9), ph[i]


def stability(env, bpm):
    p = FPS * 60 / bpm
    win = int(32 * p)
    phs, ws = [], []
    for s in range(0, len(env) - win, win // 2):
        seg = env[s:s + win]
        ph = np.arange(0, p, 0.5)
        v = np.interp(ph[:, None] + (np.arange(31) * p)[None, :], np.arange(len(seg)), seg).mean(1)
        i = int(np.argmax(v))
        st = v[i] / (v.mean() + 1e-9)
        phs.append(((s + ph[i]) % p) / p * 2 * np.pi); ws.append(max(st - 1, 0))
    phs, ws = np.array(phs), np.array(ws)
    R = abs((ws * np.exp(1j * phs)).sum()) / (ws.sum() + 1e-9)
    return float(R), len(phs)


def run(path):
    name = os.path.splitext(os.path.basename(path))[0]
    low, mid, full, dur = envs(path)
    env = full + 0.8 * low
    bpms = np.arange(55, 210, 0.1)
    sc = np.array([comb(env, b)[0] for b in bpms])
    peaks = []
    for i in np.argsort(-sc):
        b = bpms[i]
        if all(abs(b - q) / q > 0.03 for q in peaks):
            peaks.append(b)
        if len(peaks) >= 6:
            break
    out = []
    for b in peaks:
        fine = np.arange(b - 0.15, b + 0.15, 0.01)
        fs = [comb(env, x)[0] for x in fine]
        bb = float(fine[int(np.argmax(fs))])
        for snap in (round(bb), round(bb * 2) / 2):
            if abs(snap - bb) < 0.08 and comb(env, snap)[0] >= 0.985 * max(fs):
                bb = float(snap); break
        R_full, n = stability(env, bb)
        R_low, _ = stability(low, bb)
        out.append((bb, float(max(fs)), R_full, R_low))
    return name, dur, out


if __name__ == "__main__":
    files = sorted(glob.glob(os.path.join(config.SONGS_DIR, "*.mp3")))
    if len(sys.argv) > 1:
        files = [f for f in files if any(a in f for a in sys.argv[1:])]
    res = {}
    with Pool(8) as p:
        for name, dur, out in p.imap(run, files):
            res[name] = out
            print(f"{name[:44]:44s}", "  ".join(f"{b:6.2f}(c{c:.2f} R{r:.2f}/{rl:.2f})" for b, c, r, rl in out), flush=True)
    json.dump(res, open(os.path.join(config.WORK_DIR, "tempo_scan.json"), "w"), ensure_ascii=False)
