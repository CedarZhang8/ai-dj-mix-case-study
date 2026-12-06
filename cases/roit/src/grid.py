"""Beat / downbeat / bar analysis from Demucs stems (no neural beat tracker).
For every track:
  * tempo: comb filter on the drum-stem onset envelope around the wide-scan candidates, then local phase tracking
    in 8-beat windows (detects drift, tempo changes and sections where the grid does not hold)
  * downbeat (beat index mod 4): votes from kick-on-1, snare-off-1, harmonic change (bass+other chroma),
    bass onsets, lyric line starts (LRC) and section novelty; every vote is kept so it can be audited
  * per-bar stem levels (drums/bass/other/vocals), chroma, key from harmonic stems, section boundaries
Writes work/grid/<id>.json"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, soundfile as sf, librosa
from multiprocessing import Pool
import config, ids

SR, HOP = 22050, 128
FPS = SR / HOP
OUT = os.path.join(config.WORK_DIR, "grid")
KK_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
PCS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SCAN_BPM = {"worlds2026": 175.0, "burn": 145.0, "dieforyou": 95.0, "fireagain": 100.0, "gods": 146.0, "ifthesun": 100.0,
            "knowmyname": 138.0, "lastshot": 144.0, "legends": 140.0, "rise": 88.5, "ticking": 95.0, "warriors": None,
            "waytoolong": 133.0}


def camelot(pc, minor):
    if minor:
        pc = (pc + 3) % 12
    return f"{((pc * 7) % 12 + 7) % 12 + 1}{'A' if minor else 'B'}"


def load(tid, stem):
    y, sr = sf.read(os.path.join(ids.STEMS, tid, stem + ".wav"), dtype="float32", always_2d=True)
    return librosa.resample(y.mean(1), orig_sr=sr, target_sr=SR, res_type="soxr_hq")


def comb(env, bpm, step=0.25):
    p = FPS * 60.0 / bpm
    k = np.arange(int((len(env) - 1) / p)) * p
    ph = np.arange(0, p, step)
    v = np.interp(ph[:, None] + k[None, :], np.arange(len(env)), env).mean(1)
    i = int(np.argmax(v))
    return v[i] / (v.mean() + 1e-9), ph[i] / FPS


def refine(env, est, span=0.02):
    c = np.arange(est * (1 - span), est * (1 + span), 0.02)
    s = np.array([comb(env, b, 0.5)[0] for b in c])
    b0 = c[int(np.argmax(s))]
    c = np.arange(b0 - 0.04, b0 + 0.04, 0.002)
    s = np.array([comb(env, b, 0.25)[0] for b in c])
    best = float(c[int(np.argmax(s))])
    for snap in (round(best), round(best * 2) / 2, round(best * 10) / 10):
        if abs(snap - best) < 0.03 and comb(env, snap, 0.25)[0] >= 0.995 * s.max():
            return float(snap)
    return best


def local_phase(env, phase, P, win_beats=8, hop_beats=4):
    """Offset (s) of the locally best grid relative to the global grid, per window; plus window strength."""
    out = []
    bf = P * FPS
    n = int((len(env) / FPS - phase) / P)
    offs = np.linspace(-0.5, 0.5, 101) * P
    for b in range(0, n - win_beats, hop_beats):
        ts = phase + (b + np.arange(win_beats)) * P
        v = np.array([np.interp((ts + o) * FPS, np.arange(len(env)), env).mean() for o in offs])
        i = int(np.argmax(v))
        seg = env[int(ts[0] * FPS):int((ts[-1] + P) * FPS)]
        out.append((float(ts[0]), float(offs[i]), float(v[i] / (seg.mean() + 1e-9))))
    return out


def onset(db):
    return np.maximum(0, np.diff(db, prepend=db[0]))


def analyze(tid):
    d, b, o, v = (load(tid, s) for s in ("drums", "bass", "other", "vocals"))
    n = min(map(len, (d, b, o, v)))
    d, b, o, v = d[:n], b[:n], o[:n], v[:n]
    dur = n / SR
    Sd = np.abs(librosa.stft(d, n_fft=1024, hop_length=HOP)) ** 2
    fr = librosa.fft_frequencies(sr=SR, n_fft=1024)
    band = lambda S, lo, hi: 10 * np.log10(S[(fr >= lo) & (fr < hi)].sum(0) + 1e-10)
    kick = onset(band(Sd, 30, 120))
    snare = onset(band(Sd, 180, 1200)) + onset(band(Sd, 2000, 6000))
    melD = librosa.power_to_db(librosa.feature.melspectrogram(S=Sd, sr=SR, n_mels=64, fmax=11000))
    envD = librosa.onset.onset_strength(S=melD, sr=SR, hop_length=HOP)
    mix = d + b + o + v
    Sm = np.abs(librosa.stft(mix, n_fft=1024, hop_length=HOP)) ** 2
    envM = librosa.onset.onset_strength(S=librosa.power_to_db(librosa.feature.melspectrogram(S=Sm, sr=SR, n_mels=64)), sr=SR, hop_length=HOP)
    drum_level = 10 * np.log10(np.mean(d ** 2) + 1e-12)
    env = envD / (envD.max() + 1e-9) + 0.5 * kick / (kick.max() + 1e-9)
    if drum_level < -32:  # almost no drums (orchestral): use the full mix
        env = envM / (envM.max() + 1e-9)

    # ---- tempo
    est = SCAN_BPM[tid]
    if est is None:
        cands = np.arange(60, 190, 0.1)
        sc = np.array([comb(env, x, 0.5)[0] for x in cands])
        est = float(cands[int(np.argmax(sc))])
    bpm = refine(env, est)
    P = 60.0 / bpm
    strength, phase = comb(env, bpm, 0.1)
    lp = local_phase(env, phase, P)
    offs = np.array([x[1] for x in lp]); st = np.array([x[2] for x in lp])
    good = st > np.percentile(st, 40)
    # linear drift check: fit offset vs time in strong windows -> correct bpm
    if good.sum() > 6:
        tt = np.array([x[0] for x in lp])[good]
        A = np.vstack([tt, np.ones_like(tt)]).T
        slope, icpt = np.linalg.lstsq(A, offs[good], rcond=None)[0]
        drift_ms = slope * dur * 1000
    else:
        drift_ms = 0.0
    # attack refine: fold full-band drum env over the beat, align to steepest rise near the grid
    phs = np.linspace(-0.03, 0.03, 61)
    fold = [np.interp((phase + p + np.arange(int((dur - phase - 0.1) / P)) * P) * FPS, np.arange(len(env)), env).mean() for p in phs]
    phase = (phase + phs[int(np.argmax(fold))]) % P
    beats = np.arange(phase, dur - 0.05, P)
    nb = len(beats)
    bfr = np.round(beats * FPS).astype(int)

    def at_beat(x, w=0.04):
        k = int(w * FPS)
        return np.array([x[max(0, i - k):i + k + 1].max() if i < len(x) else 0 for i in bfr])

    K, Sn = at_beat(kick), at_beat(snare)
    # beat-synchronous chroma of harmonic stems
    harm = b + o
    C = librosa.feature.chroma_stft(y=harm, sr=SR, hop_length=512, n_fft=4096)
    cf = np.clip(np.round(beats * SR / 512).astype(int), 0, C.shape[1] - 1)
    Cb = np.stack([C[:, cf[i]:(cf[i + 1] if i + 1 < nb else C.shape[1])].mean(1) if cf[i] < (cf[i + 1] if i + 1 < nb else C.shape[1]) else C[:, cf[i]] for i in range(nb)], 1)
    Cn = Cb / (np.linalg.norm(Cb, axis=0, keepdims=True) + 1e-9)
    H = np.r_[0, 1 - (Cn[:, 1:] * Cn[:, :-1]).sum(0)]
    rms = lambda x: np.sqrt(np.convolve(x ** 2, np.ones(HOP * 4) / (HOP * 4), "same")[::HOP] + 1e-12)
    bass_db = 20 * np.log10(rms(b))
    Bo = at_beat(onset(bass_db), 0.05)
    # beat-level stem energies
    def beat_db(x):
        r = rms(x)
        return np.array([20 * np.log10(np.mean(r[bfr[i]:(bfr[i + 1] if i + 1 < nb else len(r))] ** 2) ** 0.5 + 1e-9) for i in range(nb)])
    E = {s: beat_db(x) for s, x in (("drums", d), ("bass", b), ("other", o), ("vocals", v))}
    loud = E["drums"] > np.percentile(E["drums"], 50) - 6

    def vote(x, mask=None, sign=1):
        x = (x - x.mean()) / (x.std() + 1e-9) * sign
        m = mask if mask is not None else np.ones(nb, bool)
        r = np.array([x[(np.arange(nb) % 4 == k) & m].mean() for k in range(4)])
        return r
    votes = {
        "kick": vote(K, loud),
        "snare_off": vote(Sn, loud, -1),
        "harm": vote(H),
        "bass_on": vote(Bo),
    }
    # lyric line starts
    lyr = json.load(open(os.path.join(config.WORK_DIR, "lyrics.json"))).get(ids.name_of(tid), [])
    lv = np.zeros(4)
    for l in lyr:
        x = (l["t"] - phase) / P
        k = int(round(x))
        if abs(x - k) < 0.35 and 0 <= k:
            lv[k % 4] += 1
        # pickup: line starting half a beat early still points at the next downbeat
    votes["lyric"] = (lv - lv.mean()) / (lv.std() + 1e-9) * 0.5 if lv.sum() >= 4 else np.zeros(4)
    # section novelty (16-beat checkerboard on stem energies + chroma)
    F = np.vstack([np.stack([E[s] for s in E]) / 10, Cn * 2])
    nov = np.zeros(nb)
    for i in range(8, nb - 8):
        nov[i] = np.linalg.norm(F[:, i:i + 8].mean(1) - F[:, i - 8:i].mean(1))
    votes["novelty"] = vote(nov)
    # section anchors: biggest jumps of stem energy (4-beat windows) -> strongest downbeat evidence
    Ez = np.stack([E[s_] for s_ in E])
    jump = np.zeros(nb)
    for i in range(4, nb - 4):
        jump[i] = np.abs(Ez[:, i:i + 4].mean(1) - Ez[:, i - 4:i].mean(1)).sum()
    anchors = []
    for i in np.argsort(-jump):
        if jump[i] < 6 or len(anchors) >= 14:
            break
        if all(abs(i - a) >= 8 for a, _ in anchors):
            anchors.append((int(i), float(jump[i])))
    av = np.zeros(4)
    for i, j in anchors:
        av[i % 4] += j
    votes["anchor"] = (av - av.mean()) / (av.std() + 1e-9) if av.sum() > 0 else np.zeros(4)
    w = {"kick": 1.0, "snare_off": 0.6, "harm": 1.2, "bass_on": 0.8, "lyric": 0.7, "novelty": 0.5, "anchor": 1.5}
    total = sum(w[k] * votes[k] for k in votes)
    db = int(np.argmax(total))
    srt = np.sort(total)
    conf = float(srt[-1] - srt[-2])

    # bars
    bar_beats = np.arange(db, nb - 3, 4)
    nbar = len(bar_beats)
    bar_t = beats[bar_beats]
    Eb = {s: np.array([E[s][i:i + 4].mean() for i in bar_beats]) for s in E}
    ref = {s: np.percentile(Eb[s], 95) for s in Eb}
    Ebn = {s: (Eb[s] - ref[s]).round(1).tolist() for s in Eb}
    chroma_bar = np.stack([Cb[:, i:i + 4].mean(1) for i in bar_beats], 1)
    nov_bar = np.array([nov[i] for i in bar_beats])
    # phrase offset: section-boundary novelty folded mod 8
    ph8 = np.array([nov_bar[k::8].mean() for k in range(8)]) if nbar >= 16 else np.zeros(8)
    # key from harmonic stems (+ vocals)
    Ck = librosa.feature.chroma_cqt(y=b + o + 0.5 * v, sr=SR, hop_length=2048, bins_per_octave=36).mean(1)
    kb = (-2, 0, False)
    for pc in range(12):
        for minor, prof in ((False, KK_MAJ), (True, KK_MIN)):
            r = np.corrcoef(Ck, np.roll(prof, pc))[0, 1]
            if r > kb[0]:
                kb = (r, pc, minor)
    gk = np.zeros(8); gs = np.zeros(8); cnt = 0
    for i in range(0, nb - 4, 4):
        if not loud[i]:
            continue
        ts = beats[i] + np.arange(8) * P / 2
        fi = np.clip((ts * FPS).astype(int), 0, len(kick) - 1)
        gk += [kick[max(0, f - 4):f + 5].max() for f in fi]; gs += [snare[max(0, f - 4):f + 5].max() for f in fi]; cnt += 1
    groove = dict(kick=(gk / max(cnt, 1)).round(2).tolist(), snare=(gs / max(cnt, 1)).round(2).tolist())
    res = dict(groove=groove, anchors=anchors,
        id=tid, duration=round(dur, 3), bpm=round(bpm, 4), bpm_est=est, comb_strength=round(float(strength), 3),
        drum_level=round(float(drum_level), 1), drift_ms=round(float(drift_ms), 1),
        local=[[round(t, 2), round(o * 1000, 1), round(s, 2)] for t, o, s in lp],
        phase=round(float(phase), 5), beat=round(P, 6), n_beats=nb,
        votes={k: [round(float(x), 2) for x in v_] for k, v_ in votes.items()}, total=[round(float(x), 2) for x in total],
        downbeat=db, db_conf=round(conf, 2), bar0=round(float(beats[db]), 5), n_bars=int(nbar),
        bar_t=[round(float(t), 4) for t in bar_t], E=Ebn, nov_bar=nov_bar.round(3).tolist(), ph8=ph8.round(3).tolist(),
        phrase_off=int(np.argmax(ph8)),
        chroma_bar=chroma_bar.round(3).T.tolist(),
        key=PCS[kb[1]] + ("m" if kb[2] else ""), camelot=camelot(kb[1], kb[2]), key_r=round(float(kb[0]), 3),
    )
    os.makedirs(OUT, exist_ok=True)
    json.dump(res, open(os.path.join(OUT, tid + ".json"), "w"))
    return res


def barmap(r):
    """One char per bar: vocals (V/v/.) over drums level (#/=/-/space)."""
    E = r["E"]
    d = "".join("#" if x > -6 else "=" if x > -14 else "-" if x > -26 else " " for x in E["drums"])
    bs = "".join("B" if x > -6 else "b" if x > -14 else " " for x in E["bass"])
    vo = "".join("V" if x > -8 else "v" if x > -18 else " " for x in E["vocals"])
    return d, bs, vo


if __name__ == "__main__":
    tids = sys.argv[1:] or list(ids.files())
    with Pool(min(7, len(tids))) as p:
        for r in p.imap(analyze, tids):
            lo = np.array([x[1] for x in r["local"]]); s = np.array([x[2] for x in r["local"]])
            g = s > np.percentile(s, 40)
            print(f"{r['id']:11s} bpm={r['bpm']:8.3f} (est {r['bpm_est']}) comb={r['comb_strength']:.2f} drums={r['drum_level']}dB "
                  f"drift={r['drift_ms']:+.0f}ms local|off| med={np.median(np.abs(lo[g])):.0f}ms p90={np.percentile(np.abs(lo[g]),90):.0f}ms "
                  f"db={r['downbeat']} conf={r['db_conf']} key={r['key']}({r['camelot']},{r['key_r']}) bars={r['n_bars']} phr={r['phrase_off']}", flush=True)
            print("      groove(from beat0, 8ths) K", r["groove"]["kick"], " S", r["groove"]["snare"], " anchors(beat%4)", [(a % 4, round(j)) for a, j in r["anchors"]])
            print("      votes " + "  ".join(f"{k}={v}" for k, v in r["votes"].items()) + f"  TOTAL={r['total']}", flush=True)
