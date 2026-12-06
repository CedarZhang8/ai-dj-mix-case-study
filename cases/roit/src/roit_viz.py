"""Data for the ROIT video, from the final render: per-track audible segments, levels, 3-band waveforms and felt beats;
master energy / bass / spectrum; and the list of effects (with exact times and parameters) taken from setlist.py.
Writes work/viz_roit/{meta.json, master.npz, track_<tid>.npz}.  Run after render.py (uses work/render/NNN.npy)."""
import os, sys, json, re, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, soundfile as sf
from scipy import signal
import config, mix, harm
import setlist as S

FPS = 30
SR = mix.SR
OUT = os.path.join(config.WORK_DIR, "viz_roit")
WAV = os.path.join(config.OUT_DIR, "roit_mix.wav")
CK = S.CLOCK
t_of = lambda mb: float(CK.t(mb))

INFO = {
    "warriors": ("Warriors", "2WEI, Edda Hayes", "LOL"),
    "rise": ("RISE", "Mako, The Word Alive, The Glitch Mob", "LOL"),
    "waytoolong": ("Way Too Long", "Pudding_PD", "MIX"),
    "legends": ("Legends Never Die", "Against the Current", "LOL"),
    "burn": ("Burn It All Down", "PVRIS", "LOL"),
    "dieforyou": ("Die For You", "Grabbitz", "VAL"),
    "ticking": ("Ticking Away", "Grabbitz, bbno$", "VAL"),
    "ifthesun": ("If The Sun Burns Out Tonight", "Grabbitz, Oli Sykes, Courtney LaPlante", "VAL"),
    "gods": ("GODS", "NewJeans", "LOL"),
    "knowmyname": ("Know My Name", "True Damage", "LOL"),
    "fireagain": ("Fire Again", "Ashnikko", "VAL"),
    "lastshot": ("Last Shot", "templuv, 347aidan", "VAL"),
    "worlds2026": ("2026 Worlds Theme", "Pentakill", "LOL"),
}
NOT_DECK = ("megamix hook", "pitch play", "Way Too Long lead phrase", "spiral freeze", "freeze:", "wash:", "scratch:")
KEYN = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def key_of(tid, pitch):
    g = mix.grid(tid)
    nb = int(g.get("n_bars", 60))
    c = harm.chroma_span(tid, ["other", "bass"], 4, (nb - 2) * 4, 8.0).mean(1)   # whole song, no vocals
    best = max([(np.corrcoef(np.roll(MAJ, k), c)[0, 1], k, "maj") for k in range(12)] +
               [(np.corrcoef(np.roll(MIN, k), c)[0, 1], k, "min") for k in range(12)])
    k = (best[1] + int(round(pitch))) % 12
    return f"{KEYN[k]} {best[2]}"


def frames_rms(y, n_frames, start):
    """per-frame RMS (linear) of item audio y (2, n) placed at sample `start`, on the 30 fps grid."""
    hop = SR // FPS
    m = y.mean(0)
    out = np.zeros(n_frames, np.float32)
    f0 = start // hop
    seg = np.asarray(m, np.float32)
    k = len(seg) // hop
    if k <= 0:
        return out
    r = np.sqrt(np.mean(seg[:k * hop].reshape(k, hop) ** 2, axis=1) + 1e-12)
    a, b = max(0, f0), min(n_frames, f0 + k)
    if b > a:
        out[a:b] = r[a - f0:b - f0]
    return out


def bands100(x):
    """3-band envelope (low <250, mid, high >2.5k) at 100 Hz of mono x."""
    hop = SR // 100
    lo = signal.sosfilt(signal.butter(2, 250, "low", fs=SR, output="sos"), x)
    hi = signal.sosfilt(signal.butter(2, 2500, "high", fs=SR, output="sos"), x)
    mi = x - lo - hi
    k = len(x) // hop
    env = lambda z: np.sqrt(np.mean(z[:k * hop].reshape(k, hop) ** 2, axis=1) + 1e-12)
    return np.stack([env(lo), env(mi), env(hi)]).astype(np.float32)


def main():
    os.makedirs(OUT, exist_ok=True)
    log = json.load(open(os.path.join(config.WORK_DIR, "render_log.json")))
    y, sr = sf.read(WAV, dtype="float32"); assert sr == SR
    dur = len(y) / SR
    NF = int(math.ceil(dur * FPS)) + 1
    objs = [o for _, o in S.ITEMS]
    # ------------------------------------------------------------ master signals
    hop = SR // FPS
    ym = y.mean(1)
    k = len(ym) // hop
    rms = 20 * np.log10(np.sqrt(np.mean(ym[:k * hop].reshape(k, hop) ** 2, 1)) + 1e-9)
    low = signal.sosfilt(signal.butter(2, 150, "low", fs=SR, output="sos"), ym)
    lowdb = 20 * np.log10(np.sqrt(np.mean(low[:k * hop].reshape(k, hop) ** 2, 1)) + 1e-9)
    nfft = 4096
    f = np.fft.rfftfreq(nfft, 1 / SR)
    edges = np.geomspace(40, 16000, 33)
    spec = np.zeros((k, 32), np.float32)
    win = np.hanning(nfft)
    for i in range(k):
        c = i * hop + hop // 2
        seg = ym[max(0, c - nfft // 2):c + nfft // 2]
        if len(seg) < nfft:
            seg = np.pad(seg, (0, nfft - len(seg)))
        P = np.abs(np.fft.rfft(seg * win)) ** 2
        spec[i] = [10 * np.log10(P[(f >= edges[j]) & (f < edges[j + 1])].sum() + 1e-9) for j in range(32)]
    np.savez_compressed(os.path.join(OUT, "master.npz"), rms=rms.astype(np.float32), low=lowdb.astype(np.float32), spec=spec)
    print("master", k, "frames")
    # ------------------------------------------------------------ tracks: audible segments, level, waveform, beats
    by_tid = {}
    for d in log["items"]:
        o = objs[d["i"]]
        tid = getattr(o, "tid", None)
        if tid is None or any(d["label"].startswith(p) for p in NOT_DECK):
            continue
        by_tid.setdefault(tid, []).append((d, o))
    tracks = []
    for tid, lst in by_tid.items():
        lev = np.zeros(NF, np.float32)
        s0 = min(d["start"] for d, _ in lst); s1 = max(d["start"] + d["n"] for d, _ in lst)
        acc = np.zeros(s1 - s0, np.float32)
        for d, o in lst:
            a = np.load(os.path.join(config.WORK_DIR, "render", f"{d['i']:03d}.npy"), mmap_mode="r")
            lev = np.sqrt(lev ** 2 + frames_rms(a, NF, d["start"]) ** 2)
            acc[d["start"] - s0:d["start"] - s0 + a.shape[1]] += np.asarray(a).mean(0)
        db = 20 * np.log10(lev + 1e-9)
        on = db > -38
        segs, i = [], 0
        while i < NF:
            if on[i]:
                j = i
                while j < NF and (on[j] or (j + 45 < NF and on[j:j + 45].any())):
                    j += 1
                if (j - i) / FPS >= 1.0:
                    segs.append([i / FPS, j / FPS])
                i = j
            else:
                i += 1
        wave = bands100(acc)
        beats = []
        for d, o in lst:
            if isinstance(o, mix.FreeClip):
                g = mix.grid(tid); P, T0 = g["beat"], g["bar0"]
                t_start = d["start"] / SR
                n0 = math.ceil((o.t0 - T0) / P); n1 = math.floor((o.t1 - T0) / P)
                beats += [(t_start + (T0 + n * P - o.t0), int(n % 4 == 0)) for n in range(n0, n1 + 1)]
            elif isinstance(o, mix.Clip):
                for sb in range(int(math.ceil(o.s0)), int(math.floor(o.s1)) + 1):
                    beats.append((t_of(o.at + (sb - o.s0) * o.r), int(sb % 4 == 0)))
        beats = sorted(set((round(a, 3), b) for a, b in beats))
        pitch = max((getattr(o, "pitch", 0.0) or 0.0 for _, o in lst), key=abs)
        g = mix.grid(tid)
        rs = [o.r for _, o in lst if isinstance(o, mix.Clip) and not isinstance(o, mix.FreeClip)]
        title, artist, game = INFO[tid]
        tr = dict(tid=tid, title=title, artist=artist, game=game, segs=segs, bpm=round(g["bpm"], 1), r=(rs[0] if rs else 1.0),
                  free=any(isinstance(o, mix.FreeClip) for _, o in lst),
                  pitch=pitch, key=key_of(tid, pitch), wave_t0=s0 / SR, first=segs[0][0] if segs else s0 / SR)
        np.savez_compressed(os.path.join(OUT, f"track_{tid}.npz"), level=db.astype(np.float16), wave=wave.astype(np.float16),
                            beats=np.array(beats, np.float32))
        tracks.append(tr)
        print(f"  {tid:11s} segs {[(round(a, 1), round(b, 1)) for a, b in segs]}  key {tr['key']}  beats {len(beats)}")
    tracks.sort(key=lambda t: t["first"])
    # ------------------------------------------------------------ stems per deck clip (gains over time, for the stem pills)
    stems = []
    for d in log["items"]:
        o = objs[d["i"]]
        if not isinstance(o, mix.Clip) or isinstance(o, mix.FreeClip) or any(d["label"].startswith(p) for p in NOT_DECK):
            continue
        keys = {}
        for s_ in mix.STEM_NAMES:
            v = 0.0 if o.stems is None else o.stems.get(s_, -120.0)
            if isinstance(v, (list, tuple)):
                keys[s_] = [(t_of(m), float(g)) for m, g in v]
            else:
                keys[s_] = [(0.0, float(v))]
        stems.append(dict(tid=o.tid, t0=d["start"] / SR, t1=(d["start"] + d["n"]) / SR, keys=keys, pitch=float(o.pitch or 0.0)))
    # ------------------------------------------------------------ effects
    fx = []
    def add(kind, t0, t1, **kw):
        fx.append(dict(kind=kind, t0=round(t0, 3), t1=round(t1, 3), **kw))
    for d in log["items"]:
        o = objs[d["i"]]
        lab = d["label"]
        t0 = d["start"] / SR
        name = INFO.get(getattr(o, "tid", ""), ("",))[0]
        if isinstance(o, mix.Roll):
            stages, m = [], o.at
            for st, sl in o.schedule:
                stages.append([t_of(m), t_of(m + st), sl])
                m += st
            hp = [[t_of(o.at + u * (m - o.at)), hz] for u, hz in (o.hp or [])]
            add("roll", t_of(o.at), t_of(m), src=name, stages=stages, hp=hp, echo=bool(o.echo),
                note="鼓加花" if o.tid == "rise" else ("\"tonight\"" if o.tid == "ifthesun" else "伴奏"))
        elif isinstance(o, mix.Freeze):
            add("freeze", t_of(o.at), t_of(o.at + o.beats) + 2.0, src=name,
                note={"warriors": "last chord · C#m", "burn": "last \"down\"", "lastshot": "build → wash"}.get(o.tid, ""))
        elif isinstance(o, mix.PitchPlay):
            notes = [[t_of(o.at + off), t_of(o.at + off + ln), st] for off, st, ln in o.notes]
            add("pitch", notes[0][0], notes[-1][1] + 0.6, src=name, notes=notes, word="Legends")
        elif isinstance(o, mix.Scratch):
            add("scratch", t_of(o.at), t_of(o.at + 2.0), src=name, pattern=o.pattern,
                keys=[[t_of(o.at + kb), pos] for kb, pos in o.PAT[o.pattern]])
        elif isinstance(o, mix.Clip):
            if lab.startswith("Way Too Long lead phrase"):
                b = 60 / 132.75
                t_ = t_of(o.at)
                add("lead", t_ - 0.4, t_of(o.at + (o.s1 - o.s0)) + 0.8, src=name,
                    notes=[[t_, t_ + 0.5 * b, "E"], [t_ + 0.5 * b, t_ + 0.75 * b, "D#"], [t_ + 0.75 * b, t_ + 1.25 * b, "C#"],
                           [t_ + 1.25 * b, t_ + 4.25 * b, "D#"]])
            if o.brake:
                add("brake", t_of(o.brake[0]) - 0.3, t_of(o.brake[0] + o.brake[1]) + 1.0, src=name)
            for nm in ("hp", "lp"):
                ks = sorted(getattr(o, nm) or [], key=lambda q: q[0])
                for (m0, v0), (m1, v1) in zip(ks, ks[1:]):
                    if m1 - m0 >= 1.0 and max(v0, v1) / max(min(v0, v1), 1) >= 2.5 and m0 > 0:
                        add("filter", t_of(m0), t_of(m1), src=name, mode=nm, keys=[[t_of(m), v] for m, v in ks])
            if o.send_echo and not lab.startswith("megamix hook"):
                ks = o.send_echo
                on = [m for m, v in ks if v > 0.05]
                if on and max(on) - min(on) >= 1.0:
                    add("echo", t_of(min(on)), t_of(max(on)) + 2.5, src=name, delay=o.echo[0])
    # chop
    add("chop", t_of(S.CH), t_of(S.CH + 24) + 0.3, src="Die For You + Ticking Away",
        T=[[t_of(a), t_of(b)] for a, b in S.GT], D=[[t_of(a), t_of(b)] for a, b in S.GD])
    # beat jumps, double drop, combos (from the event text)
    for t, e in log["events"]:
        m = re.search(r"跳拍 (\d+)→(\d+)", e)
        if m:
            sec = [s for ts, s in log["sections"] if ts <= t + 0.5]
            add("jump", t - 0.5, t + 3.0, src=sec[-1].split(" - ")[0] if sec else "", a=int(m.group(1)), b=int(m.group(2)))
        if e.startswith("双重高潮："):
            add("double", t - 0.3, t_of(S.DD + 64), src="Legends Never Die + Burn It All Down")
        if "组合连招 1" in e:
            add("combo", t, t + 6.0, n=1, label="LOOP ROLL + HPF + ECHO")
        if "组合连招 2" in e:
            add("combo", t, t + 7.0, n=2, label="STEMS VOCAL + 2:1 TEMPO")
            add("twotoone", t - 0.5, t + 22.0, a="RISE 88.5", b="WORLDS 175")
    # drops
    for m, lab in S.DROPS:
        add("drop", t_of(m), t_of(m) + 1.4, label=lab)
    # tempo changes
    TP = sorted(S.TEMPO)
    for (m0, b0), (m1, b1) in zip(TP, TP[1:]):
        if abs(b1 - b0) > 0.2:
            ta, tb = t_of(m0), t_of(m1)
            add("tempo", ta - 0.8, max(tb, ta + 0.1) + 3.0, a=b0, b=b1, ramp=(tb - ta) > 0.5, ta=ta, tb=tb)
    # megamix
    hooks = [[S.HOOKS[k][0], t_of(a), t_of(b), S.HOOKS[k][5]] for k, (tid, a, b) in enumerate(S.HOOK_POS)]
    add("megamix", hooks[0][1] - 1.0, hooks[-1][2] + 1.0, hooks=[[INFO[h[0]][0], h[1], h[2], h[3]] for h in hooks])
    fx.sort(key=lambda e: e["t0"])
    beats_master = [[t_of(mb), int(mb % 4 == 0)] for mb in range(0, int(S.W2.mb(184)))]
    meta = dict(dur=dur, nf=NF, tracks=tracks, fx=fx, stems=stems, sections=log["sections"], tempo=TP,
                beats_master=beats_master)
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), ensure_ascii=False)
    kinds = {}
    for e in fx:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    print("fx:", kinds)


if __name__ == "__main__":
    main()
