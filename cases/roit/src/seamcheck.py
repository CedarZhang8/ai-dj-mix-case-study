"""Seam check: find every jump in the rendered mix that a listener hears as a 'cut', and decide whether the jump is
the song's own arrangement or something the mix did.

1. Scan the master in 23 ms frames: power in 5 bands (sub <100, low 100-300, mid 300-2k, high 2-8k, air 8-16k) and
   0.4 s momentary loudness.  Candidates:
     STEP  a band changes by >= 7 dB between the 0.4 s before and the 0.4 s after a moment, and the louder side is a
           prominent level for that band (within 12 dB of the band's 75th percentile over the whole mix)
     HOLE  loudness falls >= 8 LU below the surrounding 8 s for >= 0.3 s
2. Attribute: every item (clip/event) was rendered to its own file, so the step is measured per item; the item whose
   band changed most is the cause.
3. Baseline: for a clip, the same band step is measured in its source (stems at the gains they had just before the
   moment, no fader/filter automation).  If the source has the same step (within 4 dB) it is the song's own
   arrangement -> ignored.  Otherwise (automation, clip start/end, stem switch, events) -> CHECK.
4. Drops listed in setlist.DROPS: report loudness / kick-band impact in the mix next to the impact of the same
   moment in the incoming song's source, so a weakened drop shows up too.

usage: seamcheck.py mix.wav [render_log.json]   (uses work/render/NNN.npy of the same render)"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, soundfile as sf
import config, mix

BANDS = [("sub", 30, 100), ("low", 100, 300), ("mid", 300, 2000), ("high", 2000, 8000), ("air", 8000, 16000)]
N_FFT, HOP = 4096, 1024
SR = mix.SR
STEP_DB, HOLE_LU, SAME_DB, W_S = 7.0, 8.0, 4.0, 0.4
_f = np.fft.rfftfreq(N_FFT, 1 / SR)
_idx = [(_f >= lo) & (_f < hi) for _, lo, hi in BANDS]
_win = np.hanning(N_FFT).astype(np.float32)


def bands_of(x):
    """mean band power (5,) of a mono segment."""
    if len(x) < N_FFT:
        x = np.pad(x, (0, N_FFT - len(x)))
    n = 1 + (len(x) - N_FFT) // HOP
    fr = np.lib.stride_tricks.as_strided(x, shape=(n, N_FFT), strides=(x.strides[0] * HOP, x.strides[0]))
    S = np.abs(np.fft.rfft(fr * _win, axis=1)) ** 2
    return np.array([S[:, m].sum(1).mean() for m in _idx])


def step_of(x, c):
    """band step (dB, 5) of mono signal x around sample c: after window minus before window."""
    W = int(W_S * SR)
    a = x[max(0, c - W):c]; b = x[c:c + W]
    if len(a) < W // 2 or len(b) < W // 2:
        return np.zeros(5), np.full(5, -120.0)
    pa, pb = bands_of(np.ascontiguousarray(a)), bands_of(np.ascontiguousarray(b))
    return 10 * np.log10(pb + 1e-12) - 10 * np.log10(pa + 1e-12), 10 * np.log10(np.maximum(pa, pb) + 1e-12)


def frames(y):
    n = 1 + (len(y) - N_FFT) // HOP
    out = np.zeros((5, n))
    for c0 in range(0, n, 2048):
        c1 = min(n, c0 + 2048)
        fr = np.lib.stride_tricks.as_strided(y[c0 * HOP:], shape=(c1 - c0, N_FFT), strides=(y.strides[0] * HOP, y.strides[0]))
        S = np.abs(np.fft.rfft(fr * _win, axis=1)) ** 2
        for k, m in enumerate(_idx):
            out[k, c0:c1] = S[:, m].sum(1)
    return out


def momentary(y, n):
    p = mix.kweight_power(np.vstack([y, y])).astype(np.float64)
    cs = np.concatenate([[0], np.cumsum(p)])
    W = int(0.4 * SR)
    c = np.arange(n) * HOP + N_FFT // 2
    a = np.clip(c - W // 2, 0, len(p)); b = np.clip(c + W // 2, 0, len(p))
    return -0.691 + 10 * np.log10((cs[b] - cs[a]) / np.maximum(b - a, 1) + 1e-12)


class Items:
    def __init__(self, log):
        import setlist
        self.S = setlist
        self.ck = setlist.CLOCK
        self.objs = dict(enumerate(o for _, o in setlist.ITEMS))
        self.log = log["items"]
        self._mm = {}

    def audio(self, i):
        if i not in self._mm:
            self._mm[i] = np.load(os.path.join(config.WORK_DIR, "render", f"{i:03d}.npy"), mmap_mode="r")
        return self._mm[i]

    def active(self, s0, s1):
        return [d for d in self.log if d["start"] < s1 and d["start"] + d["n"] > s0]

    def per_item_step(self, c, band):
        W = int(W_S * SR)
        res = []
        for d in self.active(c - W, c + W):
            y = self.audio(d["i"])
            lo = c - W - d["start"]; hi = c + W - d["start"]
            seg = np.zeros(2 * W, np.float32)
            a, b = max(0, lo), min(y.shape[1], hi)
            if b > a:
                seg[a - lo:b - lo] = np.asarray(y[:, a:b]).mean(0)
            pa, pb = bands_of(seg[:W]), bands_of(seg[W:])
            res.append((float(pb[band] - pa[band]), d, pa[band], pb[band]))
        return res

    def source_step(self, d, c, band):
        """same band step in the clip's source, stems frozen at their gains 0.5 s before the moment."""
        o = self.objs[d["i"]]
        if not isinstance(o, mix.Clip):
            return None
        if isinstance(o, mix.FreeClip):                          # native speed: source second = t0 + time since clip start
            src_t = o.t0 + c / SR - d["start"] / SR
            W = int(W_S * SR)
            a = int(src_t * SR) - W
            if a < 0:
                return None
            x = np.asarray(mix.read(o.tid, "mix", a, a + 2 * W)).mean(0).astype(np.float32)
            pa, pb = bands_of(x[:W]), bands_of(x[W:2 * W])
            return float(10 * np.log10(pb[band] + 1e-12) - 10 * np.log10(pa[band] + 1e-12))
        g = mix.grid(o.tid); P, T0 = g["beat"], g["bar0"]
        t = c / SR
        mb = float(self.ck.mbt(np.array([t]))[0]); mb0 = float(self.ck.mbt(np.array([t - 0.5]))[0])
        s = float(o.s_of_mb(mb))
        if not (o.s0 - 1 <= s <= o.s1 + 1):
            return None
        stems = None
        if o.stems is not None:
            stems = {}
            for k in mix.STEM_NAMES:
                v = o.stems.get(k, -120.0)
                stems[k] = float(mix.keys_interp(v, np.array([mb0]))[0]) if isinstance(v, (list, tuple)) else float(v)
        c2 = mix.Clip(o.tid, o.s0, o.s1, o.at, o.r, stems=stems)
        src_t = T0 + s * P
        stretch = P / (o.r * float(self.ck.beat(mb)))           # source seconds per output second
        W = int(W_S * stretch * SR)
        a = int(src_t * SR) - W; b = int(src_t * SR) + W
        if a < 0:
            return None
        x = mix.stem_mix(c2, self.ck, a, b, T0, P)
        x = np.asarray(x).mean(0).astype(np.float32)
        pa, pb = bands_of(x[:W]), bands_of(x[W:2 * W])
        return float(10 * np.log10(pb[band] + 1e-12) - 10 * np.log10(pa[band] + 1e-12))


def main(wav, logp):
    y, sr = sf.read(wav, dtype="float32")
    assert sr == SR
    ym = y.mean(1).astype(np.float32)
    P = frames(ym); n = P.shape[1]; hs = HOP / SR
    W = int(round(W_S / hs))
    pw = np.vstack([np.convolve(p, np.ones(W) / W, "full")[:n] for p in P])
    before = 10 * np.log10(pw + 1e-12); after = np.roll(before, -W, axis=1)
    D = after - before; D[:, :W] = 0; D[:, -W:] = 0
    lvl = 10 * np.log10(np.vstack([np.convolve(p, np.ones(9) / 9, "same") for p in P]) + 1e-12)
    p75 = np.percentile(lvl, 75, axis=1)[:, None]
    D[np.maximum(before, after) < p75 - 12] = 0
    L = momentary(y.T.copy(), n)
    log = json.load(open(logp))
    it = Items(log)
    mm = lambda t: "%d:%05.2f" % (t // 60, t % 60)
    cands = []
    for k in range(5):
        x = np.abs(D[k]); idx = np.where(x >= STEP_DB)[0]
        last = -10 ** 9
        for i in idx:
            if i - last < int(0.8 / hs):
                if x[i] > x[last]:
                    cands[-1] = (i, k)
                    last = i
                continue
            cands.append((i, k)); last = i
    checks, own = [], 0
    for i, k in cands:
        c = int(i * HOP + N_FFT // 2)
        step = D[k, i]
        per = it.per_item_step(c, k)
        if not per:
            continue
        # cause = item with the largest absolute power change in this band
        cause = max(per, key=lambda r: abs(r[3] - r[2]))
        src = it.source_step(cause[1], c, k)
        label = cause[1]["label"][:70]
        if src is not None and np.sign(src) == np.sign(step) and abs(src) >= abs(step) - SAME_DB:   # the song does it too
            own += 1
            continue
        checks.append((c / SR, "STEP", f"{BANDS[k][0]:4s} {step:+5.1f} dB", label, src))
    # holes
    big = int(4.0 / hs)
    ctx = np.interp(np.arange(n), np.arange(0, n, 10), [np.median(L[max(0, j - big):j + big]) for j in range(0, n, 10)])
    low = (L < ctx - HOLE_LU) & (ctx > np.median(L) - 15)
    i = 0
    while i < n:
        if low[i]:
            j = i
            while j < n and low[j]:
                j += 1
            if (j - i) * hs >= 0.3:
                c = int(((i + j) // 2) * HOP)
                act = [d["label"][:40] for d in it.active(c - 1, c + 1)]
                checks.append((i * hs, "HOLE", f"{(j - i) * hs:.2f}s {np.min(L[i:j] - ctx[i:j]):+.1f} LU", " + ".join(act), None))
            i = j
        else:
            i += 1
    checks.sort()
    print(f"{len(cands)} band steps found; {own} are the songs' own arrangement (same step in the source); {len(checks)} to check:")
    for t, kind, txt, label, src in checks:
        s = "" if src is None else f"  (source {src:+.1f} dB)"
        print(f"  {mm(t)}  {kind} {txt:22s} <- {label}{s}")
    drops = getattr(it.S, "DROPS", [])
    if drops:
        print("drops (mix impact vs the incoming song's own impact at that moment):")
        for m, tid_label in drops:
            t = float(it.ck.t(m)); c = int(t * SR)
            stm, _ = step_of(ym, c)
            Lb = np.mean(L[max(0, int((t - 0.9) / hs)):int((t - 0.1) / hs)]); La = np.mean(L[int((t + 0.1) / hs):int((t + 0.9) / hs)])
            per = [r for r in it.per_item_step(c, 0) if r[1]["start"] <= c + int(0.05 * SR)]
            inc = max(per, key=lambda r: r[3]) if per else None
            src = it.source_step(inc[1], c + int(0.02 * SR), 0) if inc else None
            print(f"  {mm(t)}  {tid_label:28s} loudness {La - Lb:+5.1f} LU, sub {stm[0]:+5.1f} dB, low {stm[1]:+5.1f} dB"
                  + ("" if src is None else f"   | song's own sub step there {src:+5.1f} dB"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(config.WORK_DIR, "render_log.json"))
