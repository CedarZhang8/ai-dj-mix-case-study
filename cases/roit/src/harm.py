"""Harmonic compatibility helpers: per-bar chroma of chosen stems, consonance of two aligned spans,
best pitch shift of a vocal snippet against a bed."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, librosa
import mix

_C = {}


def chroma_span(tid, stems, s0, s1, res_beats=1.0):
    """chroma (12, n) for source beats [s0, s1) of the sum of stems, one column per res_beats."""
    g = mix.grid(tid); P, T0 = g["beat"], g["bar0"]
    a, b = int((T0 + s0 * P) * mix.SR), int((T0 + s1 * P) * mix.SR)
    x = sum(np.asarray(mix.read(tid, s, a, b)).mean(0) for s in stems)
    y = librosa.resample(x, orig_sr=mix.SR, target_sr=22050)
    C = librosa.feature.chroma_cqt(y=y, sr=22050, hop_length=512, bins_per_octave=36)
    n = int(round((s1 - s0) / res_beats))
    edges = np.linspace(0, C.shape[1], n + 1).astype(int)
    return np.stack([C[:, edges[i]:max(edges[i + 1], edges[i] + 1)].mean(1) for i in range(n)], 1)


def consonance(Ca, Cb):
    """mean over columns of a consonance score: projection of the summed chroma onto its best-fitting major/minor triad
    family minus dissonant semitone/tritone clashes between the two chroma vectors."""
    sc = []
    for a, b in zip(Ca.T, Cb.T):
        a = a / (a.sum() + 1e-9); b = b / (b.sum() + 1e-9)
        clash = 0.0
        for d, w in ((1, 1.0), (11, 1.0), (6, 0.5), (2, 0.25), (10, 0.25)):
            clash += w * np.sum(a * np.roll(b, d))
        same = np.sum(a * b) + 0.6 * (np.sum(a * np.roll(b, 7)) + np.sum(a * np.roll(b, 5))) + 0.4 * (np.sum(a * np.roll(b, 3)) + np.sum(a * np.roll(b, 4)) + np.sum(a * np.roll(b, 8)) + np.sum(a * np.roll(b, 9)))
        sc.append(same - clash)
    return float(np.mean(sc))


def best_shift(Cv, Cbed, shifts=range(-3, 4)):
    res = []
    for s in shifts:
        res.append((consonance(np.roll(Cv, s, axis=0), Cbed), s))
    return sorted(res, reverse=True)
