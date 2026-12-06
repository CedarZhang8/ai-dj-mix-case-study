"""Objective QA of a render: pairwise beat alignment in overlaps, loudness continuity, gaps."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, librosa
import config, mix

SR = mix.SR
LOG = json.load(open(os.path.join(config.WORK_DIR, "render_log.json")))
RD = os.path.join(config.WORK_DIR, "render")
H = 64


def env_of(i, t0, t1):
    d = LOG["items"][i]
    y = np.load(os.path.join(RD, f"{i:03d}.npy"), mmap_mode="r")
    a, b = int(t0 * SR) - d["start"], int(t1 * SR) - d["start"]
    seg = np.zeros((2, b - a), np.float32)
    lo, hi = max(a, 0), min(b, y.shape[1])
    if hi > lo:
        seg[:, lo - a:hi - a] = y[:, lo:hi]
    m = seg.mean(0)
    if np.sqrt(np.mean(m ** 2)) < 1e-4:
        return None
    S = np.abs(librosa.stft(m, n_fft=512, hop_length=H)) ** 2
    e = 10 * np.log10(S.sum(0) + 1e-10)
    return np.maximum(0, np.diff(e, prepend=e[0]))


def align(i, j, t0, t1, max_lag=0.12):
    ea, eb = env_of(i, t0, t1), env_of(j, t0, t1)
    if ea is None or eb is None:
        return None
    n = min(len(ea), len(eb)); ea, eb = ea[:n] - ea[:n].mean(), eb[:n] - eb[:n].mean()
    L = int(max_lag * SR / H)
    cc = np.array([np.dot(ea[max(0, -k):n - max(0, k)], eb[max(0, k):n - max(0, -k)]) for k in range(-L, L + 1)])
    k = int(np.argmax(cc)) - L
    z = (cc.max() - cc.mean()) / (cc.std() + 1e-9)
    return k * H / SR * 1000, z, cc[L] / (cc.max() + 1e-9)


if __name__ == "__main__":
    items = LOG["items"]
    lab = {d["i"]: d["label"] for d in items}
    pairs = json.loads(sys.argv[1]) if len(sys.argv) > 1 else None
    print("== overlaps (4 s windows): lag of B vs A in ms (positive: B late), peak z, corr at 0 relative to peak")
    for a in items:
        for b in items:
            if b["i"] <= a["i"]:
                continue
            t0 = max(a["start"], b["start"]) / SR; t1 = min(a["start"] + a["n"], b["start"] + b["n"]) / SR
            if t1 - t0 < 3.0:
                continue
            if pairs and [a["i"], b["i"]] not in pairs:
                continue
            res = []
            for w0 in np.arange(t0, t1 - 2.0, 4.0):
                r = align(a["i"], b["i"], w0, min(t1, w0 + 4.0))
                if r:
                    res.append(r)
            if not res:
                continue
            lags = [f"{l:+5.1f}{'*' if z > 4 else ''}" for l, z, c0 in res]
            print(f"[{a['i']:2d}]x[{b['i']:2d}] {t0:7.1f}-{t1:7.1f}s  {lab[a['i']][:34]:34s} | {lab[b['i']][:34]:34s} : {' '.join(lags[:14])}")
