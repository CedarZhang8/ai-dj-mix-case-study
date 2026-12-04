"""Precompute everything the video needs from the real mix render.
Video time = file time + INTRO. All times stored here are FILE times (seconds into comeon_mix.wav)."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import config
import os, sys, json, glob, math
import numpy as np
import soundfile as sf
from scipy import signal
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E
from plan import T, FX, ORDER

OUT = config.VIZ
os.makedirs(OUT, exist_ok=True)
FPS = 30
SR = E.SR
META = json.load(open(config.RENDER_META))
SHIFT = META["shift"]
IDS = [t["id"] for t in E.TL["tracks"]]
MIX = config.MIX_WAV


def amap(tid):
    return E.Map(E.TRK[tid], SHIFT[tid])


def ft(tid, bar):  # file time of a track bar
    return float(amap(tid).t(bar)) + E.PRE


def newest(pattern):
    c = sorted(glob.glob(pattern), key=os.path.getmtime)
    return c[-1]


# ------------------------------------------------------------ per-track waveform (source time)
def track_wave(tid):
    tr = E.TRK[tid]
    x = E.load_audio(tr["file"]).astype(np.float64).mean(axis=0)
    low = signal.sosfiltfilt(signal.butter(3, 200, "low", fs=SR, output="sos"), x)
    lp = signal.sosfiltfilt(signal.butter(3, 2500, "low", fs=SR, output="sos"), x)
    mid, high = lp - low, x - lp
    hop = SR // 200
    n = len(x) // hop
    def env(s):
        return np.sqrt((s[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    W = np.stack([env(low), env(mid), env(high) * 1.6])
    scale = np.percentile(W.sum(axis=0), 99.5) + 1e-9
    W = np.clip(W / scale, 0, 1.2).astype(np.float16)
    # overview: 900 points max-pooled
    m = 900
    k = max(1, n // m)
    ov = W[:, : (n // k) * k].reshape(3, -1, k).max(axis=2)
    an = json.load(open(os.path.join(config.ANALYSIS2, tr["name"] + ".json")))
    np.savez_compressed(os.path.join(OUT, f"wave_{tid}.npz"), W=W, ov=ov.astype(np.float16), rate=200,
                        dur=len(x) / SR)
    return tid, len(x) / SR


# ------------------------------------------------------------ per-track automation & VU per frame
def track_frames(args):
    tid, f0, f1 = args
    tr = E.TRK[tid]
    mp = amap(tid)
    tfile = np.arange(f0, f1) / FPS
    y = mp.y(tfile - E.PRE)
    AU = E.track_automation(tid)
    def ev_lin(keys, default):
        if not keys:
            return np.full(len(y), default)
        k = sorted(keys, key=lambda q: q[0])
        return np.interp(y, [q[0] for q in k], [q[1] for q in k])
    low = ev_lin(AU["low"], 1.0)
    mid = E.db2g(E.lerp_db(y, AU["mid"])) if AU["mid"] else np.ones(len(y))
    high = E.db2g(E.lerp_db(y, AU["high"])) if AU["high"] else np.ones(len(y))
    fad = E.db2g(E.lerp_db(y, AU["fader"]))
    if AU["fader_cut"]:
        fad = fad * E.db2g(E.lerp_db(y, AU["fader_cut"]))
    def ev_log(keys, default):
        if not keys:
            return np.full(len(y), default)
        k = sorted(keys, key=lambda q: q[0])
        return np.exp(np.interp(y, [q[0] for q in k], np.log([q[1] for q in k])))
    hp = ev_log(AU["hp"], 20.0)
    lp = ev_log(AU["lp"], 20000.0)
    # source time for waveform scroll
    P = 60.0 / tr["bpm"]
    src = tr["bar0"] + y * 4 * P
    bpm_now = np.full(len(y), tr["bpm"]) if tr.get("native") else E.T_of_M(y + tr["offset"])
    # VU from processed stem
    stem = np.load(newest(os.path.join(E.CACHE, f"s3_{tid}_*.npy")), mmap_mode="r")
    st = META["starts"][tid]
    vu = np.full(len(y), -80.0)
    hop = SR // FPS
    for i, f in enumerate(range(f0, f1)):
        a = int(f / FPS * SR) - st
        b = a + hop
        if b <= 0 or a >= stem.shape[1]:
            continue
        seg = np.asarray(stem[:, max(a, 0):min(b, stem.shape[1])], dtype=np.float32)
        if seg.size:
            vu[i] = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-7)
    np.savez_compressed(os.path.join(OUT, f"frames_{tid}.npz"), f0=f0, y=y.astype(np.float32),
                        src=src.astype(np.float64), low=low.astype(np.float32), mid=mid.astype(np.float32),
                        high=high.astype(np.float32), fader=fad.astype(np.float32), hp=hp.astype(np.float32),
                        lp=lp.astype(np.float32), bpm=bpm_now.astype(np.float32), vu=vu.astype(np.float32))
    return tid


def master_frames():
    x, sr = sf.read(MIX, dtype="float32", always_2d=True)
    m = x.mean(axis=1)
    dur = len(m) / sr
    nF = int(math.ceil(dur * FPS))
    hop = sr // FPS
    nfft = 4096
    pad = np.concatenate([np.zeros(nfft), m, np.zeros(nfft)])
    win = np.hanning(nfft)
    freqs = np.fft.rfftfreq(nfft, 1 / sr)
    edges = np.geomspace(30, 16000, 33)
    Bm = np.zeros((len(freqs), 32))
    for i in range(32):
        sel = (freqs >= edges[i]) & (freqs < edges[i + 1])
        if not sel.any():
            sel = np.argmin(np.abs(freqs - np.sqrt(edges[i] * edges[i + 1]))) == np.arange(len(freqs))
        Bm[sel, i] = 1.0 / sel.sum()
    lowsel = (freqs > 35) & (freqs < 130)
    spec = np.zeros((nF, 32), np.float32)
    rms = np.zeros(nF, np.float32)
    low = np.zeros(nF, np.float32)
    for f in range(nF):
        c = nfft + f * hop
        seg = pad[c - nfft // 2:c + nfft // 2]
        S = np.abs(np.fft.rfft(seg * win)) ** 2
        spec[f] = 10 * np.log10(S @ Bm + 1e-10)
        s2 = pad[c:c + hop]
        rms[f] = 20 * np.log10(np.sqrt(np.mean(s2 ** 2)) + 1e-7)
        low[f] = 10 * np.log10(S[lowsel].sum() + 1e-10)
    np.savez_compressed(os.path.join(OUT, "master.npz"), spec=spec, rms=rms, low=low, dur=dur)
    return nF, dur


def build_meta(dur, wave_durs):
    tracks = []
    for k, tid in enumerate(IDS):
        tr = E.TRK[tid]
        an = json.load(open(os.path.join(config.ANALYSIS2, tr["name"] + ".json")))
        title, _, artist = tr["name"].partition(" - ")
        s, e = tr["play"]
        tin = T[k - 1] if k > 0 else None
        tout = T[k] if k < len(T) else None
        take = ft(tid, tin["b"]) if tin else E.PRE
        t_start = ft(tid, s)
        t_end = ft(tid, e)
        cues = {"IN": ft(tid, s), "DROP": take, "OUT": t_end}
        tracks.append(dict(id=tid, k=k, deck=k % 2, title=title, artist=artist.replace(" _ ", ", "),
                           bpm=tr["bpm"], key=an["key"], camelot=an["camelot"], bar0=tr["bar0"],
                           P=60.0 / tr["bpm"], t_start=t_start, t_end=t_end, take=take,
                           src_start=tr["bar0"] + s * 4 * 60.0 / tr["bpm"], src_end=tr["bar0"] + e * 4 * 60.0 / tr["bpm"],
                           cues=cues, dur=wave_durs[tid], native=bool(tr.get("native"))))
    # load windows: deck free after the track two before ends
    for k, t in enumerate(tracks):
        prev_end = tracks[k - 2]["t_end"] + 0.6 if k >= 2 else -3.0
        load_end = t["t_start"] - 0.4
        load_start = max(prev_end, load_end - 4.0)
        if load_end - load_start < 0.8:
            load_start = prev_end
            load_end = max(load_start + 0.8, t["t_start"] - 0.05)
        t["load"] = [load_start, load_end]
    # events
    ev = []
    def add(kind, deck, t0, t1, **kw):
        ev.append(dict(kind=kind, deck=deck, t0=float(t0), t1=float(t1), **kw))
    for k, tr in enumerate(T):
        A, B = tracks[k], tracks[k + 1]
        a, b = A["id"], B["id"]
        if tr["kind"] in ("swap", "blend"):
            sw = tr.get("swap", tr["b"]) if tr["kind"] == "blend" else tr["b"]
            add("bassswap", B["deck"], ft(b, sw), ft(b, sw) + 1.6)
        if tr["kind"] == "wash":
            add("wash", A["deck"], ft(a, tr["a_end"]) - 1.0, ft(a, tr["a_end"]) + 4.0)
        if "a_hpf" in tr:
            x0, x1, f1 = tr["a_hpf"]
            add("hpf", A["deck"], ft(a, x0), ft(a, x1), f1=f1)
        if "b_lpf" in tr:
            x0, x1, f0 = tr["b_lpf"]
            add("lpf", B["deck"], ft(b, x0), ft(b, x1), f0=f0)
        th = tr.get("throw")
        if th:
            te = ft(a, tr["a_end"])
            bs = 60.0 / E.T_of_M(tr["a_end"] + E.TRK[a]["offset"])
            add({"echo": "echo", "reverb": "reverb", "both": "echoverb"}[th[0]], A["deck"], te - th[1] * bs, te + 4.5,
                delay=0.75 * bs)
        if tr.get("roll"):
            pt = min(tr["a"], tr["a_end"])
            add("roll", A["deck"], ft(a, pt - tr["roll"] / 4), ft(a, pt))
        if tr.get("gap"):
            pt = min(tr["a"], tr["a_end"])
            add("gap", A["deck"], ft(a, pt - tr["gap"] / 4), ft(a, pt) + 0.25)
        if tr.get("brake"):
            add("brake", A["deck"], ft(a, tr["a_end"] - tr["brake"] / 4), ft(a, tr["a_end"]) + 0.3)
        if "riser" in tr:
            x0, x1, _ = tr["riser"]
            add("riser", B["deck"], ft(b, x0), ft(b, x1))
        if tr.get("impact") is not None:
            add("impact", B["deck"], ft(b, tr["b"]), ft(b, tr["b"]) + 1.8)
        add("eject", A["deck"], A["t_end"], A["t_end"] + 0.6)
    for tid, fl in FX.items():
        t = next(x for x in tracks if x["id"] == tid)
        for f in fl:
            if f[0] == "riser":
                add("riser", t["deck"], ft(tid, f[1]), ft(tid, f[2]))
            elif f[0] == "impact":
                add("impact", t["deck"], ft(tid, f[1]), ft(tid, f[1]) + 1.8)
            elif f[0] == "lpf":
                add("lpf", t["deck"], ft(tid, f[1]), ft(tid, f[2]), f0=f[3])
            elif f[0] == "end_throw":
                add("echoverb", t["deck"], ft(tid, f[1]) - 0.7, ft(tid, f[1]) + 4.5, delay=0.26)
    for t in tracks:
        add("load", t["deck"], t["load"][0], t["load"][1], tid=t["id"])
        add("play", t["deck"], t["t_start"], t["t_start"] + 0.8, tid=t["id"])
    ev.sort(key=lambda e: e["t0"])
    # beats (file time): master grid until the jump, then the finale's native grid
    jA = E.TL["jump"]
    lastA = jA["a_end"] + E.TRK[jA["A"]]["offset"]
    beats = []
    M = E.GRID[0]
    while M <= lastA:
        beats.append((float(E.t_of_M(M)) + E.PRE, int(round(M * 4)) % 4 == 0, int(round(M * 4)) % 32 == 0))
        M += 0.25
    fin = tracks[-1]
    n = 0
    while True:
        tb = fin["t_start"] + n * fin["P"]
        if tb > fin["t_end"]:
            break
        beats.append((tb, n % 4 == 0, n % 32 == 0)); n += 1
    acts = [(tracks[0]["take"], "ACT I", "GOLDEN HOUR"), (tracks[8]["take"], "ACT II", "TWILIGHT"),
            (tracks[11]["take"], "ACT III", "CLUB"), (tracks[18]["take"], "ACT IV", "HEAVEN"),
            (tracks[22]["take"], "ACT V", "FINAL PEAK")]
    acts[0] = (0.0,) + acts[0][1:]
    json.dump(dict(dur=dur, fps=FPS, tracks=tracks, events=ev, beats=beats, acts=acts),
              open(os.path.join(OUT, "meta.json"), "w"), ensure_ascii=False)
    return tracks


if __name__ == "__main__":
    with Pool(8) as p:
        wave_durs = dict(p.map(track_wave, IDS))
    print("waves done", flush=True)
    nF, dur = master_frames()
    print("master done", nF, dur, flush=True)
    tracks = build_meta(dur, wave_durs)
    jobs = []
    for t in tracks:
        f0 = max(0, int((t["load"][0] - 0.5) * FPS))
        f1 = min(nF, int((t["t_end"] + 6.0) * FPS))
        jobs.append((t["id"], f0, f1))
    with Pool(8) as p:
        for tid in p.imap_unordered(track_frames, jobs):
            pass
    print("frames done", flush=True)
    for t in tracks:
        print(f"{t['k']:2d} deck {'AB'[t['deck']]} load {t['load'][0]:7.1f}-{t['load'][1]:7.1f} play {t['t_start']:7.1f}-{t['t_end']:7.1f} {t['title'][:30]}")
