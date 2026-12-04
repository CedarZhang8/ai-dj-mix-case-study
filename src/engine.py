"""DJ mix renderer. Stages: stretch -> fine-align -> per-track mixer/FX -> master."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import config
import os, sys, json, math, hashlib, time
import numpy as np
import librosa
import soundfile as sf
from scipy import signal
from multiprocessing import Pool
from pedalboard import time_stretch, Reverb, Compressor
from pedalboard.io import AudioFile
import numba, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from plan import ORDER, T, FX, FIRST_START, LAST_END

SR = 44100
PRE = 0.5  # lead-in seconds
SRC = config.SONGS_DIR
CACHE = config.CACHE
os.makedirs(CACHE, exist_ok=True)
TL = json.load(open(config.TIMELINE))
GRID = np.array(TL["grid"])
TGRID = np.array(TL["tgrid"])
KPX = np.array([k[0] for k in TL["kp"]], float)
KPY = np.array([k[1] for k in TL["kp"]], float)
TRK = {t["id"]: t for t in TL["tracks"]}
IDS = [o[0] for o in ORDER]
REF_RMS = 10 ** (-14 / 20)


def t_of_M(M):
    M = np.asarray(M, float)
    t = np.interp(M, GRID, TGRID)
    t = np.where(M < GRID[0], TGRID[0] + (M - GRID[0]) * 240.0 / KPY[0], t)
    t = np.where(M > GRID[-1], TGRID[-1] + (M - GRID[-1]) * 240.0 / KPY[-1], t)
    return t


def M_of_t(t):
    t = np.asarray(t, float)
    M = np.interp(t, TGRID, GRID)
    M = np.where(t < TGRID[0], GRID[0] + (t - TGRID[0]) * KPY[0] / 240.0, M)
    M = np.where(t > TGRID[-1], GRID[-1] + (t - TGRID[-1]) * KPY[-1] / 240.0, M)
    return M


def T_of_M(M):
    return np.interp(M, KPX, KPY)


# ---------------------------------------------------------------- mapping per track
class Map:
    def __init__(self, tr, shift=0.0):
        self.tr, self.shift = tr, shift
        self.native = tr.get("native", False)
        self.P = 60.0 / tr["bpm"]

    def t(self, y):  # own bar -> master time (s, excluding PRE)
        if self.native:
            return TL["jump"]["tB0"] + (np.asarray(y, float) - self.tr["play"][0]) * 4 * self.P + self.shift
        return t_of_M(np.asarray(y, float) + self.tr["offset"]) + self.shift

    def y(self, t):  # master time -> own bar
        if self.native:
            return self.tr["play"][0] + (np.asarray(t, float) - self.shift - TL["jump"]["tB0"]) / (4 * self.P)
        return M_of_t(np.asarray(t, float) - self.shift) - self.tr["offset"]

    def beat_sec(self, y):
        if self.native:
            return self.P
        return 60.0 / T_of_M(y + self.tr["offset"])


# ---------------------------------------------------------------- audio helpers
def load_audio(fname):
    with AudioFile(os.path.join(SRC, fname)) as f:
        sr0 = f.samplerate
        x = f.read(f.frames).astype(np.float32)
    x = np.nan_to_num(x)
    if x.shape[0] == 1:
        x = np.vstack([x, x])
    if sr0 != SR:
        x = librosa.resample(x, orig_sr=sr0, target_sr=SR, res_type="soxr_hq", axis=1).astype(np.float32)
    return x


def kweight(x):
    """BS.1770 K-weighting at SR."""
    fs = SR
    G, fc, Q = 3.999843853973347, 1681.974450955533, 0.7071752369554196
    A = 10 ** (G / 40); w0 = 2 * np.pi * fc / fs; al = np.sin(w0) / (2 * Q); c = np.cos(w0)
    b1 = [A * ((A + 1) + (A - 1) * c + 2 * np.sqrt(A) * al), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - 2 * np.sqrt(A) * al)]
    a1 = [(A + 1) - (A - 1) * c + 2 * np.sqrt(A) * al, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - 2 * np.sqrt(A) * al]
    fc2, Q2 = 38.13547087602444, 0.5003270373238773
    w0 = 2 * np.pi * fc2 / fs; al = np.sin(w0) / (2 * Q2); c = np.cos(w0)
    b2 = [(1 + c) / 2, -(1 + c), (1 + c) / 2]; a2 = [1 + al, -2 * c, 1 - al]
    y = signal.lfilter(b1, a1, x, axis=-1)
    return signal.lfilter(b2, a2, y, axis=-1)


def kweight_power(x, chunk=SR * 60):
    """Sum over channels of K-weighted squared signal, computed in chunks (low memory)."""
    fs = SR
    G, fc, Q = 3.999843853973347, 1681.974450955533, 0.7071752369554196
    A = 10 ** (G / 40); w0 = 2 * np.pi * fc / fs; al = np.sin(w0) / (2 * Q); c = np.cos(w0)
    b1 = [A * ((A + 1) + (A - 1) * c + 2 * np.sqrt(A) * al), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - 2 * np.sqrt(A) * al)]
    a1 = [(A + 1) - (A - 1) * c + 2 * np.sqrt(A) * al, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - 2 * np.sqrt(A) * al]
    w0 = 2 * np.pi * 38.13547087602444 / fs; al = np.sin(w0) / (2 * 0.5003270373238773); c = np.cos(w0)
    b2 = [(1 + c) / 2, -(1 + c), (1 + c) / 2]; a2 = [1 + al, -2 * c, 1 - al]
    sos = np.vstack([np.r_[b1, a1] / a1[0], np.r_[b2, a2] / a2[0]])
    zi = np.zeros((x.shape[0], 2, 2))
    p = np.zeros(x.shape[1], np.float32)
    for s in range(0, x.shape[1], chunk):
        seg = x[:, s:s + chunk].astype(np.float64)
        zz = np.zeros((2, x.shape[0], 2))
        out = np.empty_like(seg)
        for ch in range(x.shape[0]):
            out[ch], zi[ch] = signal.sosfilt(sos, seg[ch], zi=zi[ch])
        p[s:s + chunk] = (out ** 2).sum(axis=0)
    return p


def lufs_integrated(x):
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    p = kweight_power(x).astype(np.float64)
    cs = np.concatenate([[0], np.cumsum(p)])
    idx = np.arange(0, len(p) - blk, hop)
    ms = (cs[idx + blk] - cs[idx]) / blk
    L = -0.691 + 10 * np.log10(ms + 1e-12)
    g = ms[L > -70]
    if len(g) == 0:
        return -70.0
    rel = -0.691 + 10 * np.log10(g.mean()) - 10
    g2 = ms[(L > -70) & (L > rel)]
    return float(-0.691 + 10 * np.log10(g2.mean()))


def drop_loudness(x, an):
    """Loudness (LUFS-ish, ungated) over the track's full-energy bars."""
    P = 60 / an["bpm"]
    bm = an["barmap"]
    bars = [i for i, c in enumerate(bm) if c == "#"]
    if len(bars) < 4:
        tot = np.array(an["bar_tot"])
        bars = list(np.argsort(-tot)[: max(4, len(tot) // 3)])
    z = kweight(x.astype(np.float64))
    acc, n = 0.0, 0
    for b in bars:
        a = int((an["bar0"] + b * 4 * P) * SR)
        e = int((an["bar0"] + (b + 1) * 4 * P) * SR)
        if e > z.shape[1]:
            continue
        acc += np.sum(z[:, a:e] ** 2); n += (e - a)
    return float(-0.691 + 10 * np.log10(acc / max(n, 1) + 1e-12))


# ---------------------------------------------------------------- stage 1: stretch
def stage1(tid):
    tr = TRK[tid]
    an = json.load(open(os.path.join(config.ANALYSIS2, tr["name"] + ".json")))
    x = load_audio(tr["file"])
    P = 60.0 / tr["bpm"]
    s, e = tr["play"]
    y0, y1 = s - 1, e + 1.0
    i0 = max(0, int(round((tr["bar0"] + y0 * 4 * P) * SR)))
    i1 = min(x.shape[1], int(round((tr["bar0"] + y1 * 4 * P) * SR)))
    seg = np.ascontiguousarray(x[:, i0:i1])
    yy = ((np.arange(i0, i1) / SR) - tr["bar0"]) / (4 * P)
    mp = Map(tr)
    if tr.get("native"):
        r = np.ones(len(yy))
    else:
        r = T_of_M(yy + tr["offset"]) / tr["bpm"]
    key = hashlib.md5(f"{tr['file']}|{i0}|{i1}|{np.round(r[::4410], 6).tobytes().hex()}".encode()).hexdigest()[:16]
    path = os.path.join(CACHE, f"s1_{tid}_{key}.npy")
    if not os.path.exists(path):
        if np.allclose(r, 1.0, atol=1e-6):
            out = seg
        else:
            out = time_stretch(seg, SR, stretch_factor=r.astype(np.float64), high_quality=False,
                               transient_mode="crisp")
        np.save(path, out.astype(np.float32))
    t0 = float(mp.t(yy[0]))
    norm_db = -14.0 - drop_loudness(x, an)
    return tid, path, t0, norm_db


# ---------------------------------------------------------------- stage 2: fine alignment
def band_flux(x):
    m = x.mean(axis=0)
    S = np.abs(librosa.stft(m, n_fft=512, hop_length=32, center=True))
    f = librosa.fft_frequencies(sr=SR, n_fft=512)
    out = []
    for lo, hi in ((20, 200), (200, 3000), (3000, 16000)):
        e = np.log1p(30 * S[(f >= lo) & (f < hi)].sum(0))
        d = np.maximum(0, np.diff(e, prepend=e[0]))
        d = (d - d.mean()) / (d.std() + 1e-9)
        out.append(d)
    return np.array(out)


def align_pair(A, B, t_lo, t_hi):
    """A, B: dicts with 'audio', 't0'. Returns (lag_sec to ADD to B, sharpness)."""
    margin = 0.06
    def cut(D, a, b):
        i = int((a - D["t0"]) * SR); j = int((b - D["t0"]) * SR)
        i = max(i, 0); j = min(j, D["audio"].shape[1])
        return D["audio"][:, i:j] if j - i > SR else None
    xa = cut(A, t_lo - margin, t_hi + margin)
    xb = cut(B, t_lo - margin, t_hi + margin)
    if xa is None or xb is None:
        return 0.0, 0.0
    n = min(xa.shape[1], xb.shape[1])
    ea, eb = band_flux(xa[:, :n]), band_flux(xb[:, :n])
    L = int(0.04 * SR / 32)
    lags = np.arange(-L, L + 1)
    m = ea.shape[1]
    sc = []
    for l in lags:
        if l >= 0:
            v = (ea[:, : m - l] * eb[:, l:]).sum()
        else:
            v = (ea[:, -l:] * eb[:, : m + l]).sum()
        sc.append(v / (m - abs(l)))
    sc = np.array(sc)
    k = int(np.argmax(sc))
    sharp = float((sc[k] - np.median(sc)) / (sc.std() + 1e-9))
    lag = lags[k] * 32 / SR  # B's onsets occur `lag` after A's -> shift B by -lag
    if k in (0, len(lags) - 1):
        return 0.0, sharp
    return -lag, sharp


# ---------------------------------------------------------------- DSP building blocks
def lerp_db(y, keys, left=None, right=None):
    xs = np.array([k[0] for k in keys], float); ys = np.array([k[1] for k in keys], float)
    o = np.argsort(xs, kind="stable"); xs, ys = xs[o], ys[o]
    return np.interp(y, xs, ys, left=ys[0] if left is None else left, right=ys[-1] if right is None else right)


def db2g(d):
    return np.where(d <= -79, 0.0, 10 ** (d / 20))


SOS_LP180 = signal.butter(2, 180, "low", fs=SR, output="sos")
SOS_LP3K = signal.butter(2, 3000, "low", fs=SR, output="sos")


def three_band(x):
    low = signal.sosfiltfilt(SOS_LP180, x, axis=1)
    lp3 = signal.sosfiltfilt(SOS_LP3K, x, axis=1)
    return low, lp3 - low, x - lp3


def biquad(kind, f, Q):
    f = min(max(f, 10.0), SR * 0.45)
    w0 = 2 * np.pi * f / SR; c = np.cos(w0); al = np.sin(w0) / (2 * Q)
    if kind == "lp":
        b = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2])
    else:
        b = np.array([(1 + c) / 2, -(1 + c), (1 + c) / 2])
    a = np.array([1 + al, -2 * c, 1 - al])
    return b / a[0], a / a[0]


def sweep(x, yv, keys, kind):
    """Time-varying resonant 4-pole HPF/LPF; keys = [(bar, Hz)], log-interpolated."""
    xs = np.array([k[0] for k in keys], float); fs_ = np.log(np.array([k[1] for k in keys], float))
    fc = np.exp(np.interp(yv, xs, fs_, left=fs_[0], right=fs_[-1]))
    active = fc > 22 if kind == "hp" else fc < 19000
    if not active.any():
        return x
    idx = np.where(active)[0]
    a0, a1 = idx[0], idx[-1] + 1
    xf = 441  # 10 ms crossfades at the edges
    a0 = max(0, a0 - xf); a1 = min(x.shape[1], a1 + xf)
    seg = x[:, a0:a1].astype(np.float64)
    out = np.empty_like(seg)
    BL = 256
    zs = [np.zeros((2, 2)), np.zeros((2, 2))]
    for s in range(0, seg.shape[1], BL):
        e = min(seg.shape[1], s + BL)
        f = fc[a0 + (s + e) // 2]
        blk = seg[:, s:e]
        for st, Q in enumerate((0.6, 1.5)):
            b, a = biquad(kind, f, Q)
            blk, zs[st] = signal.lfilter(b, a, blk, axis=1, zi=zs[st])
        out[:, s:e] = blk
    y = x.copy()
    w = np.ones(seg.shape[1])
    ramp = np.linspace(0, 1, xf)
    if a0 > 0:
        w[:xf] = ramp
    if a1 < x.shape[1]:
        w[-xf:] = np.minimum(w[-xf:], ramp[::-1])
    y[:, a0:a1] = (out * w + seg * (1 - w)).astype(np.float32)
    return y


def echo_tail(send, delay_s, fb=0.55, repeats=9):
    D = int(delay_s * SR)
    n = send.shape[1]
    out = np.zeros((2, n + D * (repeats + 1)), np.float32)
    sos = np.vstack([signal.butter(1, 350, "high", fs=SR, output="sos"), signal.butter(1, 5000, "low", fs=SR, output="sos")])
    cur = send.astype(np.float64)
    for k in range(1, repeats + 1):
        cur = signal.sosfilt(sos, cur, axis=1) * fb
        pan = np.array([[1.0], [0.4]]) if k % 2 else np.array([[0.4], [1.0]])
        out[:, k * D:k * D + n] += (cur * pan).astype(np.float32)
    return out


def reverb_tail(send, size=0.92, tail_s=7.0):
    pad = np.zeros((2, int(tail_s * SR)), np.float32)
    x = np.concatenate([send.astype(np.float32), pad], axis=1)
    rv = Reverb(room_size=size, damping=0.35, wet_level=1.0, dry_level=0.0, width=1.0)
    y = rv(x, SR)
    y = signal.sosfilt(signal.butter(2, 250, "high", fs=SR, output="sos"), y, axis=1)
    return y.astype(np.float32)


def make_riser(dur, level_db, seed=0):
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((2, n))
    nf, hop = 2048, 512
    out = []
    for ch in range(2):
        f, tt, Z = signal.stft(noise[ch], fs=SR, nperseg=nf, noverlap=nf - hop)
        tau = np.clip(tt / dur, 0, 1)
        fc = 250 * (9000 / 250) ** tau
        ff = np.maximum(f, 1.0)[:, None]
        mask = np.exp(-0.5 * (np.log2(ff / fc[None, :]) / 1.3) ** 2) + 0.25 * (ff > fc[None, :])
        _, xr = signal.istft(Z * mask, fs=SR, nperseg=nf, noverlap=nf - hop)
        out.append(xr[:n])
    r = np.array(out)
    tau = np.linspace(0, 1, n)
    r *= tau ** 2.2
    tail = r[:, int(0.9 * n):]
    r *= REF_RMS * 10 ** (level_db / 20) / (np.sqrt(np.mean(tail ** 2)) + 1e-9)
    r[:, -int(0.02 * SR):] *= np.linspace(1, 0, int(0.02 * SR))
    return r.astype(np.float32)


def make_impact(level_db, seed=1):
    dur = 3.5
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 34 + 70 * np.exp(-t / 0.06)
    ph = 2 * np.pi * np.cumsum(f) / SR
    boom = np.sin(ph) * np.exp(-t / 0.45) * (1 - np.exp(-t / 0.002))
    rng = np.random.default_rng(seed)
    nz = rng.standard_normal((2, n))
    nz = signal.sosfilt(signal.butter(2, 2500, "high", fs=SR, output="sos"), nz, axis=1)
    crash = nz * np.exp(-t / 0.4) * 0.35
    x = np.vstack([boom, boom]) * 0.9 + crash
    rv = reverb_tail(x[:, : int(0.3 * SR)].astype(np.float32), size=0.85, tail_s=3.2)[:, :n]
    x = x + 0.35 * rv
    head = x[:, : int(0.15 * SR)]
    x *= REF_RMS * 10 ** (level_db / 20) / (np.sqrt(np.mean(head ** 2)) + 1e-9)
    return x.astype(np.float32)


def apply_roll(x, i_end, beat_n, beats):
    """Loop roll over `beats` beats ending at sample i_end: 1/4-beat slices, then 1/8-beat."""
    i0 = i_end - int(beats * beat_n)
    if i0 < 0:
        return
    src = x[:, i0:i0 + int(beat_n / 4)].copy()
    fade = int(0.0015 * SR)
    def fill(a, b, L):
        sl = src[:, :L].copy()
        sl[:, :fade] *= np.linspace(0, 1, fade); sl[:, -fade:] *= np.linspace(1, 0, fade)
        p = a
        while p < b:
            m = min(L, b - p)
            x[:, p:p + m] = sl[:, :m]
            p += L
    half = i0 + int(beats * beat_n / 2)
    fill(i0, half, int(beat_n / 4))
    fill(half, i_end, int(beat_n / 8))


def apply_gap(x, i_a, i_b):
    i_a, i_b = max(0, i_a), min(x.shape[1], i_b)
    if i_b <= i_a:
        return
    f = int(0.004 * SR)
    x[:, i_a:i_b] = 0
    if i_a - f >= 0:
        x[:, i_a - f:i_a] *= np.linspace(1, 0, f)


def apply_brake(x, i_end, n):
    i0 = max(0, i_end - n)
    n = i_end - i0
    u = np.linspace(0, 1, n)
    rate = (1 - u) ** 1.3
    pos = i0 + np.cumsum(rate)
    seg = np.vstack([np.interp(pos, np.arange(x.shape[1]), x[c]) for c in range(2)])
    seg *= np.linspace(1, 0.6, n)
    x[:, i0:i_end] = seg.astype(np.float32)
    x[:, i_end:] = 0


# ---------------------------------------------------------------- stage 3: mixer per track
def track_automation(tid):
    """Collect keyframes (own bars) for this track from incoming/outgoing transitions + FX."""
    k = IDS.index(tid)
    tin = T[k - 1] if k > 0 else None
    tout = T[k] if k < len(T) else None
    s, e = TRK[tid]["play"]
    A = dict(fader=[(s - 1, -80), (s, -80), (s + 0.0625, 0)], fader_cut=[], low=[], mid=[], high=[],
             hp=[], lp=[], fx=[], edits=[])
    if tin is None:
        pass
    else:
        kind = tin["kind"]
        b, bs = tin["b"], tin["b_start"]
        if kind in ("swap", "blend"):
            sw = tin.get("swap", b) if kind == "blend" else b
            d0, d1 = tin["b_in"]
            A["low"] += [(bs, 0.0), (sw - 0.02, 0.0), (sw, 1.0)]
            A["mid"] += [(bs, d0), (sw - 0.02, d1), (sw, 0.0)]
            A["high"] += [(bs, d0), (sw - 0.02, d1), (sw, 0.0)]
            A["fader"] = [(bs - 1, -80), (bs, -40), (bs + 0.5, 0)]
        elif kind == "wash":
            f0, f1, dbs = tin["b_fade"]
            A["fader"] = [(f0 - 1, -80), (f0, dbs), (f1, 0)]
        elif kind in ("echo", "jump"):
            A["fader"] = [(bs - 1, -80), (bs, -80), (bs + 0.03, 0)]
        if "b_lpf" in tin:
            a_, b_, f0 = tin["b_lpf"]
            A["lp"] += [(a_, f0), (b_, 20000)]
        if "riser" in tin:
            A["fx"].append(("riser",) + tuple(tin["riser"]))
        if "impact" in tin:
            A["fx"].append(("impact", b, tin["impact"]))
        if tin.get("gap"):
            A["edits"].append(("gap", b, tin["gap"]))
    if tout is not None:
        kind = tout["kind"]
        a_al, a_end = tout["a"], tout["a_end"]
        if kind == "blend":
            swA = tout["swap"] + tout["a"] - tout["b"]
            L = a_end - swA
            A["low"] += [(swA - 0.02, 1.0), (swA, 0.0)]
            A["mid"] += [(swA, 0), (swA + 0.5 * L, -3), (a_end - 0.15 * L, -14), (a_end, -80)]
            A["high"] += [(swA, 0), (swA + 0.5 * L, -4), (a_end - 0.15 * L, -16), (a_end, -80)]
        A["fader_cut"] = [(a_end - 0.004, 0), (a_end, -80)]
        if "a_hpf" in tout:
            a_, b_, f1 = tout["a_hpf"]
            A["hp"] += [(a_, 20), (b_, f1)]
        if tout.get("roll"):
            A["edits"].append(("roll", min(a_al, a_end), tout["roll"]))
        if tout.get("gap"):
            A["edits"].append(("gap", min(a_al, a_end), tout["gap"]))
        if tout.get("brake"):
            A["edits"].append(("brake", a_end, tout["brake"]))
        if "throw" in tout:
            A["fx"].append(("throw", a_end) + tuple(tout["throw"]))
    else:
        A["fader_cut"] = [(e - 0.004, 0), (e, -80)]
    for f in FX.get(tid, []):
        if f[0] == "fadein":
            _, a_, b_, d = f
            A["fader"] = [(a_ - 1, -80), (a_, d), (b_, 0)]
        elif f[0] == "lpf":
            _, a_, b_, f0, f1 = f
            A["lp"] += [(a_, f0), (b_, f1)]
        elif f[0] == "riser":
            A["fx"].append(f)
        elif f[0] == "impact":
            A["fx"].append(f)
        elif f[0] == "end_throw":
            _, bar, beats, lv = f
            A["fx"].append(("throw", bar, "both", beats, lv))
    return A


def stage3(job):
    tid, path, start, norm_db, shift = job
    tr = TRK[tid]
    mp = Map(tr, shift)
    x = np.load(path)
    n = x.shape[1]
    t = (start + np.arange(n)) / SR - PRE
    yv = mp.y(t)
    AU = track_automation(tid)
    # edits on dry audio
    def idx_of(y):
        return int(round((float(mp.t(y)) + PRE) * SR)) - start
    gap_regions = []
    for ed in AU["edits"]:
        kind, bar, beats = ed
        i_end = idx_of(bar)
        beat_n = mp.beat_sec(bar - 0.01) * SR
        if kind == "roll":
            apply_roll(x, i_end, beat_n, beats)
        elif kind == "gap":
            apply_gap(x, i_end - int(beats * beat_n), i_end)
        elif kind == "brake":
            apply_brake(x, i_end, int(beats * beat_n))
    # 3-band EQ
    if AU["low"] or AU["mid"] or AU["high"]:
        low, mid, high = three_band(x)
        gl = np.interp(yv, [k[0] for k in AU["low"]], [k[1] for k in AU["low"]]) if AU["low"] else 1.0
        gm = db2g(lerp_db(yv, AU["mid"])) if AU["mid"] else 1.0
        gh = db2g(lerp_db(yv, AU["high"])) if AU["high"] else 1.0
        x = (low * gl + mid * gm + high * gh).astype(np.float32)
    if AU["hp"]:
        x = sweep(x, yv, AU["hp"], "hp")
    if AU["lp"]:
        x = sweep(x, yv, AU["lp"], "lp")
    g_base = db2g(lerp_db(yv, AU["fader"])) * 10 ** (norm_db / 20)
    pre_cut = x * g_base.astype(np.float32)
    g_cut = db2g(lerp_db(yv, AU["fader_cut"])) if AU["fader_cut"] else 1.0
    out = (pre_cut * g_cut).astype(np.float32)
    # FX tails (absolute master sample positions)
    tails = []
    for f in AU["fx"]:
        if f[0] == "throw":
            _, bar, kind, beats, lv = f
            i_end = idx_of(bar)
            bs = mp.beat_sec(bar - 0.01)
            i_a = max(0, i_end - int(beats * bs * SR))
            send = pre_cut[:, i_a:min(i_end, n)].copy()
            if send.shape[1] < 100:
                continue
            fl = int(0.004 * SR)
            send[:, -fl:] *= np.linspace(1, 0, fl)
            g = 10 ** (lv / 20)
            if kind in ("echo", "both"):
                tails.append((start + i_a, echo_tail(send, 0.75 * bs) * g))
            if kind in ("reverb", "both"):
                tails.append((start + i_a, reverb_tail(send) * g * (0.8 if kind == "both" else 1.0)))
        elif f[0] == "riser":
            _, a_, b_, lv = f
            ta, tb = float(mp.t(a_)), float(mp.t(b_))
            r = make_riser(tb - ta, lv, seed=zlib.crc32(tid.encode()) % 1000)
            tails.append((int(round((ta + PRE) * SR)), r))
        elif f[0] == "impact":
            _, bar, lv = f
            ti = float(mp.t(bar))
            tails.append((int(round((ti + PRE) * SR)) - int(0.004 * SR), make_impact(lv, seed=zlib.crc32(tid.encode()) % 997)))
    np.save(path.replace("s1_", "s3_"), out)
    tp = path.replace("s1_", "tails_").replace(".npy", ".npz")
    np.savez(tp, starts=np.array([s_ for s_, _ in tails], np.int64), *[a for _, a in tails])
    return tid, path.replace("s1_", "s3_"), start, tp


# ---------------------------------------------------------------- master
@numba.njit(cache=True)
def _release(g1, rel_coef):
    out = np.empty_like(g1)
    cur = 1.0
    for i in range(len(g1)):
        cur = cur + (1.0 - cur) * rel_coef
        if g1[i] < cur:
            cur = g1[i]
        out[i] = cur
    return out


def limiter(x, ceiling_db=-1.0, look_ms=5.0, release_ms=120.0):
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    c = 10 ** (ceiling_db / 20)
    # true-peak aware detection: max |x| over 4x-oversampled signal, folded back per sample
    pk = np.empty(x.shape[1], np.float32)
    CH = SR * 20
    for s0 in range(0, x.shape[1], CH):
        a0 = max(0, s0 - 64); a1 = min(x.shape[1], s0 + CH + 64)
        up = signal.resample_poly(x[:, a0:a1].astype(np.float64), 4, 1, axis=1)
        m = np.abs(up).max(axis=0)
        m = m[: (m.shape[0] // 4) * 4].reshape(-1, 4).max(axis=1)
        n_ = min(CH, x.shape[1] - s0)
        pk[s0:s0 + n_] = np.maximum(m[s0 - a0:s0 - a0 + n_], np.abs(x[:, s0:s0 + n_]).max(axis=0))
    gt = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    L = int(look_ms * 1e-3 * SR)
    g1 = minimum_filter1d(gt, size=L, origin=-(L // 2))  # min over [n, n+L)
    g2 = _release(g1.astype(np.float64), 1 - math.exp(-1 / (release_ms * 1e-3 * SR)))
    g3 = uniform_filter1d(g2, size=L, origin=(L - 1) // 2)  # average over (n-L, n]
    g3 = np.minimum(g3, gt)
    return (x * g3[None, :]).astype(np.float32)


def true_peak_db(x):
    m = 0.0
    for s in range(0, x.shape[1], SR * 30):
        seg = signal.resample_poly(x[:, s:s + SR * 30], 4, 1, axis=1)
        m = max(m, float(np.max(np.abs(seg))))
    return 20 * np.log10(m + 1e-12)


def main(out_dir, name="comeon_mix"):
    t_start = time.time()
    ids = [t["id"] for t in TL["tracks"]]
    print("stage1: time-stretching", len(ids), "tracks", flush=True)
    with Pool(8) as p:
        s1 = {tid: (path, t0, nd) for tid, path, t0, nd in p.imap_unordered(stage1, ids)}
    print(f"  done in {time.time()-t_start:.0f}s", flush=True)
    # stage 2: fine alignment (sequential, cumulative shifts)
    shift = {ids[0]: 0.0}
    diag = []
    for k, tr in enumerate(T):
        A_id, B_id = ids[k], ids[k + 1]
        if tr["kind"] in ("jump",):
            shift[B_id] = 0.0
            continue
        shift[B_id] = shift[A_id]
        if tr["kind"] in ("wash", "echo"):
            continue
        mA, mB = Map(TRK[A_id], shift[A_id]), Map(TRK[B_id], shift[B_id])
        # overlap region where B is near full and A still present
        lo = float(mB.t(tr["b_start"])); hi = float(mA.t(tr["a_end"]))
        if hi - lo < 3.0:
            continue
        pa, ta0, _ = s1[A_id]; pb, tb0, _ = s1[B_id]
        DA = dict(audio=np.load(pa, mmap_mode="r"), t0=ta0 + shift[A_id])
        DB = dict(audio=np.load(pb, mmap_mode="r"), t0=tb0 + shift[B_id])
        lag, sharp = align_pair(DA, DB, lo, hi)
        applied = abs(lag) <= 0.035 and sharp >= 3.0
        if applied:
            shift[B_id] += lag
        diag.append((A_id, B_id, round(lag * 1000, 1), round(sharp, 1), applied))
    for d in diag:
        print("  align", d, flush=True)
    # stage 3
    jobs = []
    for tid in ids:
        path, t0, nd = s1[tid]
        start = int(round((t0 + shift[tid] + PRE) * SR))
        jobs.append((tid, path, start, nd, shift[tid]))
    print("stage3: mixer + fx", flush=True)
    with Pool(8) as p:
        s3 = list(p.imap_unordered(stage3, jobs))
    total = max(st + np.load(pp, mmap_mode="r").shape[1] for _, pp, st, _ in s3)
    for _, _, _, tp in s3:
        z = np.load(tp)
        for i, s_ in enumerate(z["starts"]):
            total = max(total, int(s_) + z[f"arr_{i}"].shape[1])
    total += SR
    master = np.zeros((2, total), np.float32)
    for tid, pp, st, tp in s3:
        a = np.load(pp)
        master[:, st:st + a.shape[1]] += a
        z = np.load(tp)
        for i, s_ in enumerate(z["starts"]):
            arr = z[f"arr_{i}"]
            s_ = int(s_)
            if s_ < 0:
                arr = arr[:, -s_:]; s_ = 0
            master[:, s_:s_ + arr.shape[1]] += arr
    print(f"  summed, {total/SR/60:.1f} min, peak {20*np.log10(np.abs(master).max()):.1f} dBFS", flush=True)
    # master bus
    from pedalboard import Pedalboard, HighpassFilter
    bus = Pedalboard([HighpassFilter(cutoff_frequency_hz=25), Compressor(threshold_db=-16, ratio=2.0, attack_ms=25, release_ms=220)])
    CH = SR * 30
    for s_ in range(0, master.shape[1], CH):
        master[:, s_:s_ + CH] = bus.process(np.ascontiguousarray(master[:, s_:s_ + CH]), SR, reset=(s_ == 0))
    target = -9.5
    for it in range(3):
        L = lufs_integrated(master)
        g = 10 ** ((target - L) / 20)
        lim = limiter(master * g, ceiling_db=-1.3)
        L2 = lufs_integrated(lim)
        target += (-9.5 - L2) * 0.9
        print(f"  loudness pass {it}: pre {L:.2f} -> limited {L2:.2f} LUFS", flush=True)
        if abs(L2 + 9.5) < 0.15:
            break
    tp = true_peak_db(lim)
    if tp > -1.0:
        lim = lim * 10 ** ((-1.0 - tp) / 20)
    print(f"  final: {lufs_integrated(lim):.2f} LUFS, true peak {true_peak_db(lim):.2f} dBTP", flush=True)
    # trim trailing silence
    nz = np.where(np.max(np.abs(lim), axis=0) > 10 ** (-70 / 20))[0]
    lim = lim[:, : min(lim.shape[1], nz[-1] + SR)]
    os.makedirs(out_dir, exist_ok=True)
    wav = os.path.join(out_dir, name + ".wav")
    sf.write(wav, lim.T, SR, subtype="PCM_24")
    mp3 = os.path.join(out_dir, name + ".mp3")
    with AudioFile(mp3, "w", samplerate=SR, num_channels=2, quality="320k") as f:
        f.write(lim)
    json.dump(dict(shift=shift, diag=diag, starts={tid: st for tid, _, st, _ in s3}), open(config.RENDER_META, "w"))
    print(f"wrote {wav} and {mp3} in {time.time()-t_start:.0f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else config.OUT_DIR)
