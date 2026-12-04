"""Find drop/bass-entry anchor points (frame-accurate) -> grid phase + downbeat."""
import numpy as np, librosa

SR, HOP = 22050, 128
FPS = SR / HOP


def low_db(y):
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=HOP)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=1024)
    return 10 * np.log10(S[(f > 30) & (f < 150)].sum(0) + 1e-10), 10 * np.log10(S.sum(0) + 1e-10)


def find_anchors(y, bpm):
    """Return list of (time_sec, jump_db) where bass enters strongly."""
    L, T = low_db(y)
    beat = FPS * 60 / bpm
    n = len(L)
    pre_w, post_w = int(2 * beat), int(1 * beat)
    out = []
    t = pre_w
    # smoothed pre (median over 2 beats before), post (median over 1 beat after)
    cands = []
    for t in range(pre_w, n - post_w, 2):
        pre = np.median(L[t - pre_w:t])
        post = np.median(L[t:t + post_w])
        cands.append((post - pre, t))
    cands = np.array(cands)
    if not len(cands):
        return []
    order = np.argsort(-cands[:, 0])
    used = []
    for idx in order:
        jump, t = cands[idx]
        if jump < 9:
            break
        t = int(t)
        if any(abs(t - u) < 8 * beat for u in used):
            continue
        used.append(t)
        # refine onset: steepest rise in L within +-0.4 beat
        lo, hi = max(1, t - int(0.4 * beat)), min(n - 1, t + int(0.4 * beat))
        d = np.diff(L[lo - 1:hi + 1])
        k = lo + int(np.argmax(d))
        out.append((k / FPS, float(jump)))
        if len(out) >= 8:
            break
    return sorted(out)


def phase_from_anchors(anchors, bpm, fallback_phase_sec):
    """Circular mean of anchor times modulo beat period; downbeat via anchors mod bar."""
    if len(anchors) == 0:
        return fallback_phase_sec, None, 0.0
    P = 60 / bpm
    ts = np.array([a[0] for a in anchors])
    w = np.array([a[1] for a in anchors])
    ang = (ts % P) / P * 2 * np.pi
    z = (w * np.exp(1j * ang)).sum()
    cons = float(abs(z) / w.sum())
    phase = (np.angle(z) % (2 * np.pi)) / (2 * np.pi) * P
    # bar phase: anchors modulo bar (4 beats), quantized to beats relative to phase
    beat_idx = np.round((ts - phase) / P).astype(int)
    votes = np.zeros(4)
    for b, ww in zip(beat_idx, w):
        votes[b % 4] += ww
    return float(phase), int(np.argmax(votes)), cons
