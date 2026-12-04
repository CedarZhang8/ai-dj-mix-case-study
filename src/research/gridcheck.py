"""Windowed grid-consistency check using kick-band onset envelope.
For each 8-bar window, find best phase offset vs. the global grid (ms) and its strength."""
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


def kick_env(path):
    with AudioFile(path) as f:
        sr0 = f.samplerate
        y = f.read(f.frames).mean(axis=0)
    y = librosa.resample(y, orig_sr=sr0, target_sr=SR, res_type="soxr_hq")
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=HOP)) ** 2
    freqs = librosa.fft_frequencies(sr=SR, n_fft=1024)
    lo = 10 * np.log10(S[(freqs > 30) & (freqs < 130)].sum(0) + 1e-10)
    env = np.maximum(0, np.diff(lo, prepend=lo[0]))
    return env


def best_bpm_phase(env, bpm_lo, bpm_hi, step):
    best = (-1, 0, 0)
    for b in np.arange(bpm_lo, bpm_hi, step):
        p = FPS * 60 / b
        k = np.arange(int((len(env) - 1) / p)) * p
        ph = np.arange(0, p, 0.5)
        v = np.interp(ph[:, None] + k[None, :], np.arange(len(env)), env).mean(1)
        i = int(np.argmax(v))
        if v[i] > best[0]:
            best = (v[i], b, ph[i])
    return best


def check(name):
    d = json.load(open(os.path.join(config.ANALYSIS1, name + ".json")))
    env = kick_env(os.path.join(config.SONGS_DIR, d["file"]))
    bpm, t0 = d["bpm"], d["first_beat"]
    # global refit on kick env alone
    g = best_bpm_phase(env, bpm * 0.985, bpm * 1.015, 0.01)
    p = FPS * 60 / bpm
    win = int(32 * p)  # 8 bars
    out = []
    for s in range(0, len(env) - win, win):
        seg = env[s:s + win]
        ph = np.arange(0, p, 0.5)
        k = np.arange(32) * p
        v = np.interp(ph[:, None] + k[None, :], np.arange(len(seg)), seg).mean(1)
        i = int(np.argmax(v))
        strength = v[i] / (v.mean() + 1e-9)
        exp = (t0 * FPS - s) % p
        dev = ((ph[i] - exp + p / 2) % p - p / 2) / FPS * 1000
        out.append((round(dev), round(float(strength), 1)))
    return name, bpm, round(float(g[1]), 2), out


if __name__ == "__main__":
    names = sys.argv[1:]
    with Pool(8) as pool:
        for name, bpm, kb, out in pool.imap(check, names):
            print(f"{name[:40]:40s} grid={bpm} kickfit={kb}")
            print("   ", " ".join(f"{a:+d}/{b}" for a, b in out))
