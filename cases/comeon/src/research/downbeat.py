"""Downbeat check: per-beat bass/total level; transitions (|jump| > 6dB) should land on bar lines.
Score each offset o by: transitions at beat%4==o (entries weighted more) + within-bar homogeneity."""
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


def run(jf):
    d = json.load(open(jf))
    with AudioFile(os.path.join(config.SONGS_DIR, d["file"])) as a:
        sr0 = a.samplerate
        y = a.read(a.frames).mean(0)
    y = librosa.resample(np.nan_to_num(y), orig_sr=sr0, target_sr=SR, res_type="soxr_hq")
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=HOP)) ** 2
    fr = librosa.fft_frequencies(sr=SR, n_fft=1024)
    mel = librosa.power_to_db(librosa.feature.melspectrogram(S=S, sr=SR, n_mels=40, fmax=11000))
    low = S[(fr > 30) & (fr < 150)].sum(0)
    P = 60 / d["bpm"]
    bt = np.arange(d["phase"], len(y) / SR - P, P)
    bf = (bt * FPS).astype(int)
    nb = len(bf) - 1
    L = np.array([10 * np.log10(low[bf[i]:bf[i + 1]].mean() + 1e-10) for i in range(nb)])
    Fm = np.stack([mel[:, bf[i]:bf[i + 1]].mean(1) for i in range(nb)], 1)
    # transitions
    jump = np.zeros(nb)
    for i in range(2, nb - 2):
        jump[i] = L[i:i + 2].mean() - L[i - 2:i].mean()
    tr_score = np.zeros(4)
    for i in range(nb):
        if jump[i] > 8:
            tr_score[i % 4] += jump[i]
        elif jump[i] < -8:
            tr_score[(i) % 4] += 0.5 * -jump[i]
    # homogeneity: within-bar spread of mel features vs offset
    hom = np.zeros(4)
    for o in range(4):
        v = []
        for s in range(o, nb - 4, 4):
            blk = Fm[:, s:s + 4]
            v.append(np.abs(np.diff(blk, axis=1)).mean())
        hom[o] = np.mean(v)
    hz = (hom.mean() - hom) / (hom.std() + 1e-9)  # higher = more homogeneous
    tz = tr_score / (tr_score.sum() + 1e-9)
    total = tz + 0.15 * hz
    return d["name"], d["downbeat_offset"], d["downbeat_conf"], np.round(tz, 2), np.round(hz, 1), int(np.argmax(total)), int(np.argmax(tz)), int(np.argmax(hz))


if __name__ == "__main__":
    files = sorted(glob.glob(os.path.join(config.ANALYSIS2, "*.json")))
    with Pool(8) as p:
        for n, db, conf, tz, hz, best, bt, bh in p.imap(run, files):
            flag = "" if best == db else "  <-- differs"
            print(f"{n[:34]:34s} cur={db}({conf:.2f}) trans={tz} hom={hz} -> trans:{bt} hom:{bh} combined:{best}{flag}", flush=True)
