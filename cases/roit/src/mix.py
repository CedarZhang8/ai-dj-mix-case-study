"""ROIT clip engine: unlimited decks.
Master clock = master beats (MB) with a piecewise-linear tempo map. Every clip plays a range of one track's own
beats (source beats, counted from that track's first downbeat) at a ratio r = master beats per source beat
(1 = straight, 1.5 = 3:2 metric modulation of a slow track under a fast master, 0.5 = half-time, 2 = double).
Stem gains are applied in the source domain before time-stretching (mix + sum (g-1) * stem, so all-1 gains give
the untouched original); faders, 3-band EQ, filters, gates and sends are applied after stretching, in master time.
"""
import os, sys, json, math, time, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, soundfile as sf, librosa
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from pedalboard import time_stretch, Reverb, Pedalboard, Compressor, HighpassFilter
from pedalboard.io import AudioFile
import numba
import config, ids

SR = 44100
STEM_NAMES = ("drums", "bass", "other", "vocals")
NPY = os.path.join(config.WORK_DIR, "npy")
GRID = {}


def grid(tid):
    if tid not in GRID:
        g = json.load(open(config.data_or_work("grid", tid + ".json")))
        ov = json.load(open(os.path.join(config.DATA_DIR, "grid_override.json"))).get(tid, {})
        g.update(ov)
        GRID[tid] = g
    return GRID[tid]


# ---------------------------------------------------------------- source audio (float32 npy memmaps)
def prepare(tid):
    os.makedirs(NPY, exist_ok=True)
    dst = os.path.join(NPY, f"{tid}_mix.npy")
    if not os.path.exists(dst):
        with AudioFile(ids.files()[tid]) as f:
            sr0 = f.samplerate
            x = f.read(f.frames).astype(np.float32)
        if x.shape[0] == 1:
            x = np.vstack([x, x])
        if sr0 != SR:
            x = librosa.resample(x, orig_sr=sr0, target_sr=SR, res_type="soxr_hq", axis=1).astype(np.float32)
        np.save(dst, np.ascontiguousarray(x))
    for s in STEM_NAMES:
        d = os.path.join(NPY, f"{tid}_{s}.npy")
        if not os.path.exists(d):
            y, sr = sf.read(os.path.join(ids.STEMS, tid, s + ".wav"), dtype="float32", always_2d=True)
            assert sr == SR
            np.save(d, np.ascontiguousarray(y.T))


_MM = {}


def src(tid, stem="mix"):
    k = (tid, stem)
    if k not in _MM:
        _MM[k] = np.load(os.path.join(NPY, f"{tid}_{stem}.npy"), mmap_mode="r")
    return _MM[k]


def read(tid, stem, a, b):
    """samples [a, b) of a source, zero-padded outside the file."""
    x = src(tid, stem)
    n = x.shape[1]
    out = np.zeros((2, b - a), np.float32)
    lo, hi = max(a, 0), min(b, n)
    if hi > lo:
        out[:, lo - a:hi - a] = x[:, lo:hi]
    return out


# ---------------------------------------------------------------- master clock
class Clock:
    def __init__(self, keys, max_beats=20000, res=64):
        self.kx = np.array([k[0] for k in keys], float)
        self.ky = np.array([k[1] for k in keys], float)
        self._mb = np.arange(0, max_beats, 1.0 / res)
        bpm = np.interp(self._mb + 0.5 / res, self.kx, self.ky)
        self._t = np.r_[0.0, np.cumsum(60.0 / bpm / res)][:-1]

    def t(self, mb):
        return np.interp(mb, self._mb, self._t)

    def mbt(self, t):
        return np.interp(t, self._t, self._mb)

    def bpm(self, mb):
        return np.interp(mb, self.kx, self.ky)

    def beat(self, mb):
        return 60.0 / self.bpm(mb)


def keys_interp(keys, x, left=None):
    """keys [(x, value)] -> value at x (linear); constant outside."""
    kx = np.array([k[0] for k in keys], float); ky = np.array([k[1] for k in keys], float)
    return np.interp(x, kx, ky)


def db2g(d):
    return np.where(np.asarray(d) <= -80, 0.0, 10 ** (np.asarray(d, float) / 20))


# ---------------------------------------------------------------- DSP helpers
_SOS = {}


def _sos(kind, f, order=2):
    k = (kind, f, order)
    if k not in _SOS:
        _SOS[k] = signal.butter(order, f, kind, fs=SR, output="sos")
    return _SOS[k]


def three_band(x, f_lo=180.0, f_hi=2600.0):
    low = signal.sosfiltfilt(_sos("low", f_lo), x, axis=1).astype(np.float32)
    rest = x - low
    high = signal.sosfiltfilt(_sos("high", f_hi), rest, axis=1).astype(np.float32)
    return low, rest - high, high


def sweep(x, keys_hz, kind, block=256, Q2=1.2):
    """4-pole resonant HP/LP whose cutoff follows keys_hz: array of cutoff per sample (or None=bypass)."""
    n = x.shape[1]
    out = np.empty_like(x)
    zs = [np.zeros((2, 2)), np.zeros((2, 2))]
    for s in range(0, n, block):
        e = min(n, s + block)
        f = float(keys_hz[(s + e) // 2])
        f = min(max(f, 12.0), SR * 0.45)
        blk = x[:, s:e].astype(np.float64)
        for i, Q in enumerate((0.54, Q2)):
            w0 = 2 * np.pi * f / SR; c = np.cos(w0); al = np.sin(w0) / (2 * Q)
            bb = np.array([(1 + c) / 2, -(1 + c), (1 + c) / 2]) if kind == "hp" else np.array([(1 - c) / 2, 1 - c, (1 - c) / 2])
            aa = np.array([1 + al, -2 * c, 1 - al])
            blk, zs[i] = signal.lfilter(bb / aa[0], aa / aa[0], blk, axis=1, zi=zs[i])
        out[:, s:e] = blk
    return out.astype(np.float32)


def onset_env(x, hop=64):
    m = x.mean(0) if x.ndim == 2 else x
    S = np.abs(librosa.stft(m, n_fft=512, hop_length=hop)) ** 2
    e = 10 * np.log10(S.sum(0) + 1e-10)
    return np.maximum(0, np.diff(e, prepend=e[0]))


# ---------------------------------------------------------------- clip rendering
class Clip:
    """tid, s0/s1 source beats (from the track's first downbeat), at = master beat of s0, r = master beats per source beat.
    stems: None (original mix) or {stem: dB or [(mb, dB), ...]} - missing stems are muted.
    vol/low/mid/high: [(mb, dB)] post-stretch fader and 3-band EQ.  hp/lp: [(mb, Hz)] filter sweeps.
    gate: [(mb0, mb1)] open intervals (fader cuts); outside them the clip is muted (2 ms ramps).
    send_echo/send_verb: [(mb, level 0..1)];  echo=(beats, feedback);  pitch: semitones;  fade_ms: edge fades."""

    def __init__(self, tid, s0, s1, at, r=1.0, stems=None, vol=None, low=None, mid=None, high=None, hp=None, lp=None,
                 gate=None, send_echo=None, send_verb=None, echo=(0.75, 0.55), pitch=0.0, fade_ms=(4, 4), label="",
                 brake=None, tag=None, crest=None, gate_ms=2.0, width=None):
        self.__dict__.update(locals()); del self.__dict__["self"]

    def mb_of_s(self, s):
        return self.at + (np.asarray(s, float) - self.s0) * self.r

    def s_of_mb(self, mb):
        return self.s0 + (np.asarray(mb, float) - self.at) / self.r

    @property
    def mb_end(self):
        return float(self.mb_of_s(self.s1))


def stem_mix(c, clock, a, b, t_src0, P):
    """Source-domain signal for samples [a, b) of the track, with stem gains applied (keys mapped to source time)."""
    x = read(c.tid, "mix", a, b)
    if c.stems is None:
        return x
    ts = (np.arange(a, b, 256) + 128) / SR
    mb = c.mb_of_s((ts - t_src0) / P)
    out = np.zeros_like(x)
    all_one = True
    gains = {}
    for s in STEM_NAMES:
        k = c.stems.get(s, -120.0)
        g = db2g(keys_interp(k, mb)) if isinstance(k, (list, tuple)) else np.full(len(ts), float(db2g(k)))
        gains[s] = np.repeat(g, 256)[: b - a].astype(np.float32)
        if np.any(np.abs(gains[s] - 1) > 1e-4):
            all_one = False
    if all_one:
        return x
    out = x.copy()
    for s in STEM_NAMES:
        g = gains[s]
        if np.all(np.abs(g - 1) < 1e-4):
            continue
        out += read(c.tid, s, a, b) * (g - 1)[None, :]
    return out


def render_clip(c, clock, margin=0.6):
    """Returns (start_sample_in_master, audio, info). Source beat s0 lands exactly on master beat c.at."""
    g = grid(c.tid)
    P, T0 = g["beat"], g["bar0"]
    t_s0, t_s1 = T0 + c.s0 * P, T0 + c.s1 * P
    a = int(round((t_s0 - margin) * SR)); b = int(round((t_s1 + margin) * SR))
    x = stem_mix(c, clock, a, b, T0, P)
    ts = np.arange(a, b) / SR
    mb = c.mb_of_s(np.clip((ts - T0) / P, c.s0 - 4, c.s1 + 4))
    f = P / (c.r * clock.beat(mb))           # input speed (stretch factor) per input sample
    if np.ptp(f) < 1e-7:
        f = np.full(len(f), float(f[0]))
        if abs(f[0] - 1) < 1e-7 and not c.pitch:
            y = x.copy()
        else:
            y = time_stretch(np.ascontiguousarray(x), SR, stretch_factor=float(f[0]), pitch_shift_in_semitones=float(c.pitch),
                             high_quality=False, transient_mode="crisp", preserve_formants=True)
    else:
        f = np.repeat(f[::2048], 2048)[: len(f)].astype(np.float64)
        y = time_stretch(np.ascontiguousarray(x), SR, stretch_factor=f, pitch_shift_in_semitones=float(c.pitch),
                         high_quality=False, transient_mode="crisp", preserve_formants=True)
    tau = np.r_[0.0, np.cumsum(1.0 / f)]      # output samples elapsed before input sample j
    lag = measure_lag(x, y, f) if (y is not x and abs(np.mean(f) - 1) + abs(c.pitch) > 0) else 0.0
    if abs(lag) > 0.025:
        print(f"   ! {c.label or c.tid}: lag {lag*1000:.1f} ms ignored", flush=True)
        lag = 0.0
    j0 = int(round(t_s0 * SR)) - a; j1 = int(round(t_s1 * SR)) - a
    i0 = int(round(tau[j0] + lag * SR)); i1 = int(round(tau[min(j1, len(tau) - 1)] + lag * SR))
    i0 = max(0, i0); i1 = min(y.shape[1], i1)
    y = y[:, i0:i1].copy()
    start = int(round(clock.t(c.at) * SR))
    y = post(c, clock, y, start)
    return start, y, dict(lag_ms=round(lag * 1000, 2), n=y.shape[1])


def measure_lag(x, y, f, max_lag=0.03):
    """Cross-correlate the onset envelope of the stretched output with the input envelope warped by the ideal map."""
    hop = 64
    ei = onset_env(x, hop)
    eo = onset_env(y, hop)
    t_out_rel = np.r_[0.0, np.cumsum(1.0 / f)] / SR
    t_in_frames = np.arange(len(ei)) * hop
    t_in_frames = np.clip(t_in_frames, 0, len(t_out_rel) - 1)
    t_o = t_out_rel[t_in_frames]                     # output time of each input frame
    grid_o = np.arange(len(eo)) * hop / SR
    ew = np.interp(grid_o, t_o, ei, left=0, right=0)  # ideal output envelope
    L = int(max_lag * SR / hop)
    n = min(len(ew), len(eo))
    if n < 4 * L:
        return 0.0
    ew, eo2 = ew[:n] - ew[:n].mean(), eo[:n] - eo[:n].mean()
    cc = [np.dot(ew[max(0, -k):n - max(0, k)], eo2[max(0, k):n - max(0, -k)]) for k in range(-L, L + 1)]
    k = int(np.argmax(cc)) - L
    return k * hop / SR  # positive: output is late


def env_samples(keys, clock, start, n, conv=None, default=0.0, hop=128):
    """keys [(mb, v)] evaluated for master samples [start, start+n)."""
    if keys is None:
        return None
    tt = (start + np.arange(0, n + hop, hop)) / SR
    mb = clock.mbt(tt)
    v = keys_interp(keys, mb)
    if conv:
        v = conv(v)
    return np.interp(np.arange(n), np.arange(0, n + hop, hop), v).astype(np.float32)


def post(c, clock, y, start):
    n = y.shape[1]
    if any(k is not None for k in (c.low, c.mid, c.high)):
        lo, mi, hi = three_band(y)
        y = np.zeros_like(y)
        for band, k in ((lo, c.low), (mi, c.mid), (hi, c.high)):
            gk = env_samples(k, clock, start, n, conv=db2g)
            y += band * (gk[None, :] if gk is not None else 1.0)
    # filter sweeps interpolate log-frequency (v4): linear Hz moved the cutoff through the bass in the first moments of a
    # sweep and through the highs at the very end, which sounded like a snap at both ends
    if c.hp is not None:
        y = sweep(y, np.exp(env_samples([(k, np.log(max(v, 1.0))) for k, v in c.hp], clock, start, n)), "hp")
    if c.lp is not None:
        y = sweep(y, np.exp(env_samples([(k, np.log(max(v, 1.0))) for k, v in c.lp], clock, start, n)), "lp")
    if c.vol is not None:
        y = y * env_samples(c.vol, clock, start, n, conv=db2g)[None, :]
    if c.gate is not None:
        gm = np.zeros(n, np.float32)
        tt = (start + np.arange(n)) / SR
        mb = clock.mbt(tt)
        for m0, m1 in c.gate:
            gm[(mb >= m0) & (mb < m1)] = 1.0
        k = max(2, int(getattr(c, "gate_ms", 2.0) * 1e-3 * SR))
        gm = np.convolve(gm, np.ones(k) / k, "same").astype(np.float32)
        y = y * gm[None, :]
    if c.brake is not None:  # (mb_start, beats): slip vinyl brake - audio slows to a stop, track keeps running silently
        m0, nb = c.brake
        i0 = int(round(clock.t(m0) * SR)) - start
        i1 = int(round(clock.t(m0 + nb) * SR)) - start
        if 0 <= i0 < n:
            seg = y[:, i0:min(n, i0 + int((i1 - i0) * 1.0) + 1)].copy()
            br = vinyl_brake(seg)
            y[:, i0:] = 0
            y[:, i0:i0 + br.shape[1]] = br
    if getattr(c, "width", None) is not None:  # stereo width (mid/side): <1 narrows a very wide source for mono safety
        mid_, side_ = 0.5 * (y[0] + y[1]), 0.5 * (y[0] - y[1]) * float(c.width)
        y = np.vstack([mid_ + side_, mid_ - side_]).astype(np.float32)
    if getattr(c, "crest", None) and n > SR:  # tame a peaky master so the final limiter treats it like the others
        L = lufs_integrated(y)
        y = limiter(y, ceiling_db=L + c.crest, look_ms=3.0, release_ms=80.0)
    f0, f1 = (int(c.fade_ms[0] * 1e-3 * SR), int(c.fade_ms[1] * 1e-3 * SR))
    if f0 and n > f0:
        y[:, :f0] *= np.linspace(0, 1, f0, dtype=np.float32)
    if f1 and n > f1:
        y[:, -f1:] *= np.linspace(1, 0, f1, dtype=np.float32)
    return y.astype(np.float32)


def vinyl_brake(x, power=1.6):
    """Platter decelerates linearly-ish to zero over len(x): read position = integral of speed; pitch falls with speed."""
    n = x.shape[1]
    u = np.linspace(0, 1, n)
    speed = (1 - u) ** power
    pos = np.cumsum(speed); pos -= pos[0]
    pos = np.clip(pos, 0, n - 2)
    y = np.vstack([np.interp(pos, np.arange(n), x[ch]) for ch in range(2)]).astype(np.float32)
    lp = signal.sosfilt(_sos("low", 1200, 2), y, axis=1).astype(np.float32)
    w = speed.astype(np.float32)
    y = y * w + lp * (1 - w)
    return (y * np.linspace(1, 0.0, n, dtype=np.float32) ** 0.5).astype(np.float32)


# ---------------------------------------------------------------- FX tails
def echo_tail(send, delay_s, fb=0.55, repeats=10, pingpong=True):
    D = int(round(delay_s * SR))
    n = send.shape[1]
    out = np.zeros((2, n + D * (repeats + 1)), np.float32)
    sos = np.vstack([_sos("high", 250, 1), _sos("low", 5500, 1)])
    cur = send.astype(np.float64)
    for k in range(1, repeats + 1):
        cur = signal.sosfilt(sos, cur, axis=1) * fb
        if pingpong:
            pan = np.array([[1.0], [0.35]]) if k % 2 else np.array([[0.35], [1.0]])
            seg = (cur * pan).astype(np.float32)
        else:
            seg = cur.astype(np.float32)
        out[:, k * D:k * D + n] += seg
    return out


def reverb_tail(send, size=0.9, tail_s=6.0, damping=0.4):
    rv = Reverb(room_size=size, damping=damping, wet_level=1.0, dry_level=0.0, width=1.0)
    x = np.concatenate([send, np.zeros((2, int(tail_s * SR)), np.float32)], axis=1)
    return rv(np.ascontiguousarray(x), SR)


# ---------------------------------------------------------------- master bus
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
    c = 10 ** (ceiling_db / 20)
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
    g1 = minimum_filter1d(gt, size=L, origin=-(L // 2))
    g2 = _release(g1.astype(np.float64), 1 - math.exp(-1 / (release_ms * 1e-3 * SR)))
    g3 = uniform_filter1d(g2, size=L, origin=(L - 1) // 2)
    g3 = np.minimum(g3, gt)
    return (x * g3[None, :]).astype(np.float32)


def kweight_power(x, chunk=SR * 60):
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


def short_term_lufs(x, win=3.0, hop=1.0):
    p = kweight_power(x).astype(np.float64)
    cs = np.concatenate([[0], np.cumsum(p)])
    W, H = int(win * SR), int(hop * SR)
    idx = np.arange(0, len(p) - W, H)
    return idx / SR, -0.691 + 10 * np.log10((cs[idx + W] - cs[idx]) / W + 1e-12)


def true_peak_db(x):
    m = 0.0
    for s in range(0, x.shape[1], SR * 30):
        seg = signal.resample_poly(x[:, s:s + SR * 30], 4, 1, axis=1)
        m = max(m, float(np.max(np.abs(seg))))
    return 20 * np.log10(m + 1e-12)


def master_bus(master, target=-9.5):
    bus = Pedalboard([HighpassFilter(cutoff_frequency_hz=25), Compressor(threshold_db=-16, ratio=2.0, attack_ms=25, release_ms=220)])
    CH = SR * 30
    for s_ in range(0, master.shape[1], CH):
        master[:, s_:s_ + CH] = bus.process(np.ascontiguousarray(master[:, s_:s_ + CH]), SR, reset=(s_ == 0))
    tg = target
    for it in range(4):
        L = lufs_integrated(master)
        lim = limiter(master * 10 ** ((tg - L) / 20), ceiling_db=-1.3)
        L2 = lufs_integrated(lim)
        print(f"  loudness pass {it}: pre {L:.2f} -> limited {L2:.2f} LUFS", flush=True)
        if abs(L2 - target) < 0.15:
            break
        tg += (target - L2) * 0.9
    tp = true_peak_db(lim)
    if tp > -1.0:
        lim = lim * 10 ** ((-1.0 - tp) / 20)
    return lim


# ---------------------------------------------------------------- free (unsynced) clips: native speed, placed by time
class FreeClip(Clip):
    """Plays source seconds [t0, t1) at native speed starting at master beat `at` (for tracks without a usable grid)."""

    def __init__(self, tid, t0, t1, at, **kw):
        super().__init__(tid, 0, 0, at, **kw)
        self.t0, self.t1 = t0, t1


def render_free(c, clock):
    a, b = int(round(c.t0 * SR)), int(round(c.t1 * SR))
    if c.stems is None:
        x = read(c.tid, "mix", a, b)
    else:
        x = read(c.tid, "mix", a, b)
        for s in STEM_NAMES:
            k = c.stems.get(s, -120.0)
            g = float(db2g(k)) if not isinstance(k, (list, tuple)) else None
            if g is None:  # time-varying stem gains: keys in master beats
                tt = (np.arange(a, b, 256) - a) / SR + clock.t(c.at)
                gg = db2g(keys_interp(k, clock.mbt(tt)))
                gv = np.repeat(gg, 256)[: b - a].astype(np.float32)
                x += read(c.tid, s, a, b) * (gv - 1)[None, :]
            elif abs(g - 1) > 1e-4:
                x += read(c.tid, s, a, b) * (g - 1)
    if c.pitch:
        x = time_stretch(np.ascontiguousarray(x), SR, stretch_factor=1.0, pitch_shift_in_semitones=float(c.pitch),
                         high_quality=True, preserve_formants=True)[:, : b - a]
    start = int(round(clock.t(c.at) * SR))
    return start, post(c, clock, x.astype(np.float32), start), dict(lag_ms=0.0, n=x.shape[1])


# ---------------------------------------------------------------- generated events (techniques)
def _source_at_master(tid, s0, s_len, at, r, clock, stems=None, pitch=0.0):
    """Render source beats [s0, s0+s_len) time-stretched to the master tempo at `at` (one-shot material)."""
    c = Clip(tid, s0, s0 + s_len, at, r, stems=stems, pitch=pitch, fade_ms=(2, 6))
    _, y, _ = render_clip(c, clock)
    return y


class Event:
    gain_db = 0.0

    def render(self, clock):
        raise NotImplementedError


class Scratch(Event):
    """Turntable scratch of a short sample (source beats s0..s0+s_len of tid) starting at master beat `at`.
    pattern keyframes: [(beat_time, record_position_in_beats)] in master beats; fader: open intervals in beats."""
    PAT = {
        "baby": [(0, 0), (0.25, 0.5), (0.5, 0), (0.75, 0.5), (1.0, 0), (1.25, 0.5), (1.5, 0), (1.75, 0.5), (2.0, 0)],
        "tear": [(0, 0), (0.125, 0.3), (0.25, 0.3), (0.375, 0.6), (0.5, 0), (0.625, 0.3), (0.75, 0.3), (0.875, 0.6), (1.0, 0),
                 (1.125, 0.3), (1.25, 0.3), (1.375, 0.6), (1.5, 0), (1.75, 0.6), (2.0, 0)],
        "forward": [(0, 0), (0.18, 0.5), (0.5, 0.5), (0.5001, 0), (0.68, 0.5), (1.0, 0.5), (1.0001, 0), (1.18, 0.5), (1.5, 0.5),
                    (1.5001, 0), (1.62, 0.25), (1.75, 0.25), (1.7501, 0), (1.87, 0.25), (2.0, 0.25)],
    }

    def __init__(self, tid, s0, s_len, at, pattern="baby", r=1.0, stems=None, gain_db=0.0, fader=None, pitch=0.0, reps=1):
        self.__dict__.update(locals()); del self.__dict__["self"]

    def render(self, clock):
        smp = _source_at_master(self.tid, self.s0, self.s_len + 1, self.at, self.r, clock, self.stems, self.pitch)
        beat = float(clock.beat(self.at))
        keys = self.PAT[self.pattern] if isinstance(self.pattern, str) else self.pattern
        L = keys[-1][0]
        keys = [(k[0] + rep * L, k[1]) for rep in range(self.reps) for k in keys]
        dur_b = keys[-1][0]
        n = int(dur_b * beat * SR)
        tb = np.arange(n) / SR / beat
        kt = np.array([k[0] for k in keys]); kp = np.array([k[1] for k in keys])
        idx = np.clip(np.searchsorted(kt, tb, "right") - 1, 0, len(kt) - 2)
        seg = np.maximum(kt[idx + 1] - kt[idx], 1e-6)
        u = np.clip((tb - kt[idx]) / seg, 0, 1)
        u = 0.5 - 0.5 * np.cos(np.pi * u)
        pos = (kp[idx] + (kp[idx + 1] - kp[idx]) * u) * beat * SR
        pos = np.clip(pos, 0, smp.shape[1] - 2)
        out = np.vstack([np.interp(pos, np.arange(smp.shape[1]), smp[ch]) for ch in range(2)]).astype(np.float32)
        vel = np.abs(np.gradient(pos))
        g = np.clip(vel, 0, 1.6) ** 0.5
        dull = signal.sosfilt(_sos("low", 1800, 2), out, axis=1).astype(np.float32)
        w = np.clip(vel, 0, 1).astype(np.float32)
        out = (out * w + dull * (1 - w)) * g.astype(np.float32)
        if self.fader:
            fg = np.zeros(n, np.float32)
            for b0, b1 in self.fader:
                fg[int(b0 * beat * SR):int(b1 * beat * SR)] = 1
            k = int(0.0015 * SR)
            out *= np.convolve(fg, np.ones(k) / k, "same")[None, :].astype(np.float32)
        out *= 10 ** (self.gain_db / 20)
        return int(round(clock.t(self.at) * SR)), out


class Roll(Event):
    """Loop-roll build-up: slice of `slice0` beats taken at source beat s0, repeated with halving lengths.
    schedule [(stage_beats, slice_beats)] in master beats; optional rising HPF (Hz) and pitch rise (semitones)."""

    def __init__(self, tid, s0, at, schedule, r=1.0, stems=None, gain_db=0.0, hp=None, pitch_rise=0.0, pitch=0.0, vol=None,
                 echo=None):
        self.__dict__.update(locals()); del self.__dict__["self"]

    def render(self, clock):
        beat = float(clock.beat(self.at))
        big = max(sl for _, sl in self.schedule)
        smp = _source_at_master(self.tid, self.s0, big / self.r + 0.5, self.at, self.r, clock, self.stems, self.pitch)
        out = []
        for stage, sl in self.schedule:
            L = max(int(round(sl * beat * SR)), 64)
            piece = smp[:, :L].copy()
            f = min(int(0.002 * SR), L // 4)
            piece[:, :f] *= np.linspace(0, 1, f, dtype=np.float32); piece[:, -f:] *= np.linspace(1, 0, f, dtype=np.float32)
            reps = int(round(stage / sl))
            out.append(np.tile(piece, (1, reps)))
        y = np.concatenate(out, axis=1)
        n = y.shape[1]
        if self.pitch_rise:
            st = np.linspace(0, self.pitch_rise, n) ** 1.0
            y = time_stretch(np.ascontiguousarray(y), SR, stretch_factor=1.0, pitch_shift_in_semitones=st.astype(np.float64),
                             high_quality=False)[:, :n]
        if self.hp:
            u = np.linspace(0, 1, n)
            hz = np.exp(np.interp(u, [k[0] for k in self.hp], np.log([k[1] for k in self.hp])))
            y = sweep(y, hz, "hp")
        if self.vol:
            u = np.linspace(0, 1, n)
            y = y * db2g(np.interp(u, [k[0] for k in self.vol], [k[1] for k in self.vol]))[None, :].astype(np.float32)
        y = y * 10 ** (self.gain_db / 20)
        if self.echo:  # echo-out of the last two stages (the tail rings over the gap before the next drop)
            beats, fb = self.echo
            tail_n = int(sum(st for st, _ in self.schedule[-2:]) * beat * SR)
            send = np.zeros_like(y); send[:, -tail_n:] = y[:, -tail_n:]
            tl = echo_tail(send, beats * beat, fb=fb, repeats=8)
            out = np.zeros((2, tl.shape[1]), np.float32); out[:, :n] = y; out += tl
            y = out
        return int(round(clock.t(self.at) * SR)), y.astype(np.float32)


class PitchPlay(Event):
    """Hot-cue melody: one-shot (source beats s0..s0+s_len) played at semitone offsets. notes [(beat_offset, semis, len_beats)]."""

    def __init__(self, tid, s0, s_len, at, notes, r=1.0, stems=None, gain_db=0.0, verb=0.25, hp=150.0):
        self.__dict__.update(locals()); del self.__dict__["self"]

    def render(self, clock):
        beat = float(clock.beat(self.at))
        smp = _source_at_master(self.tid, self.s0, self.s_len, self.at, self.r, clock, self.stems)
        total = max(o + l for o, _, l in self.notes)
        t_at = float(clock.t(self.at))
        tot_s = float(clock.t(self.at + total)) - t_at
        out = np.zeros((2, int(tot_s * SR) + SR * 4), np.float32)
        cache = {}
        for off, st, ln in self.notes:
            if st not in cache:
                cache[st] = time_stretch(np.ascontiguousarray(smp), SR, stretch_factor=1.0, pitch_shift_in_semitones=float(st),
                                         high_quality=True, preserve_formants=False) if st else smp.copy()
            i = int((float(clock.t(self.at + off)) - t_at) * SR)
            j = int((float(clock.t(self.at + off + ln)) - t_at) * SR)
            s = cache[st][:, :j - i].copy()
            f = min(int(0.004 * SR), s.shape[1] // 4)
            s[:, :f] *= np.linspace(0, 1, f, dtype=np.float32); s[:, -f * 3:] *= np.linspace(1, 0, f * 3, dtype=np.float32)
            out[:, i:i + s.shape[1]] += s
        if self.hp:
            out = signal.sosfilt(_sos("high", self.hp, 2), out, axis=1).astype(np.float32)
        if self.verb:
            wet = reverb_tail(out[:, : int(tot_s * SR)], size=0.75, tail_s=3.0)
            m = max(out.shape[1], wet.shape[1])
            o2 = np.zeros((2, m), np.float32); o2[:, :out.shape[1]] += out; o2[:, :wet.shape[1]] += self.verb * wet
            out = o2
        return int(round(clock.t(self.at) * SR)), (out * 10 ** (self.gain_db / 20)).astype(np.float32)


class Freeze(Event):
    """Spiral freeze: grain of `grain_beats` at source beat s0 (rendered at master tempo), sustained with randomized
    overlap-add for `beats`, then fed into a big reverb; fades out."""

    def __init__(self, tid, s0, at, beats, grain_beats=0.5, r=1.0, stems=None, gain_db=-4.0, lp=6000.0, hp=180.0, attack_s=0.03):
        self.__dict__.update(locals()); del self.__dict__["self"]

    def render(self, clock):
        beat = float(clock.beat(self.at))
        g = _source_at_master(self.tid, self.s0, self.grain_beats / self.r + 0.1, self.at, self.r, clock, self.stems)
        G = min(g.shape[1], int(self.grain_beats * beat * SR))
        g = g[:, :G]
        n = int(self.beats * beat * SR)
        out = np.zeros((2, n + G), np.float32)
        rng = np.random.default_rng(7)
        win = np.hanning(G).astype(np.float32)
        hop = max(G // 6, 256)
        for s in range(0, n, hop):
            off = int(rng.integers(0, max(1, G // 3)))
            seg = np.roll(g, -off, axis=1) * win
            out[:, s:s + G] += seg * 0.35
        out = out[:, :n] * (np.linspace(1, 0, n, dtype=np.float32) ** 1.3)
        a = min(n, int(getattr(self, "attack_s", 0.03) * SR))
        out[:, :a] *= np.linspace(0, 1, a, dtype=np.float32)
        out = signal.sosfilt(np.vstack([_sos("high", self.hp, 2), _sos("low", self.lp, 2)]), out, axis=1).astype(np.float32)
        wet = reverb_tail(out, size=0.95, tail_s=5.0, damping=0.5)
        y = 0.6 * np.concatenate([out, np.zeros((2, wet.shape[1] - n), np.float32)], axis=1) + 0.8 * wet
        return int(round(clock.t(self.at) * SR)), (y * 10 ** (self.gain_db / 20)).astype(np.float32)


class Noise(Event):
    """White-noise riser (rising band-pass) or downlifter, `beats` long at master beat `at`."""

    def __init__(self, at, beats, kind="riser", gain_db=-20.0, seed=0):
        self.__dict__.update(locals()); del self.__dict__["self"]

    def render(self, clock):
        t0, t1 = float(clock.t(self.at)), float(clock.t(self.at + self.beats))
        n = int((t1 - t0) * SR)
        rng = np.random.default_rng(self.seed)
        x = rng.standard_normal((2, n)).astype(np.float32) * 0.3
        u = np.linspace(0, 1, n)
        if self.kind == "riser":
            hz = np.exp(np.log(300) + (np.log(9000) - np.log(300)) * u ** 1.5)
            env = u ** 2
        else:
            hz = np.exp(np.log(9000) + (np.log(200) - np.log(9000)) * u ** 0.7)
            env = (1 - u) ** 2
        y = sweep(x, hz, "hp", Q2=2.0)
        y = sweep(y, hz * 2.5, "lp", Q2=1.0)
        y *= env[None, :].astype(np.float32)
        return int(round(t0 * SR)), (y * 10 ** (self.gain_db / 20)).astype(np.float32)
