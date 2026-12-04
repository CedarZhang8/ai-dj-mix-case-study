"""Consolidated per-track analysis: BPM, consensus beat phase, downbeat, bar map, key.
Writes analysis2/<name>.json"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import config
import sys, os, json, glob
import numpy as np
import librosa
from pedalboard.io import AudioFile
from multiprocessing import Pool

SR, HOP = 22050, 128
FPS = SR / HOP
SRC = config.SONGS_DIR
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = config.ANALYSIS2

KK_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
PCS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def camelot(pc, minor):
    if minor:
        pc = (pc + 3) % 12
    return f"{((pc * 7) % 12 + 7) % 12 + 1}{'A' if minor else 'B'}"


def circ_mean(ph, w, P):
    z = (np.asarray(w) * np.exp(1j * np.asarray(ph) / P * 2 * np.pi)).sum()
    return (np.angle(z) % (2 * np.pi)) / (2 * np.pi) * P, float(abs(z) / (np.sum(w) + 1e-12))


def cdist(a, b, P):
    return abs((a - b + P / 2) % P - P / 2)


def comb_best(env, bpm, step=0.25):
    p = FPS * 60.0 / bpm
    k = np.arange(int((len(env) - 1) / p)) * p
    ph = np.arange(0, p, step)
    pos = ph[:, None] + k[None, :]
    v = np.interp(pos, np.arange(len(env)), env).mean(1)
    i = int(np.argmax(v))
    return v[i], ph[i] / FPS


def refine_bpm(env, est):
    cands = np.arange(est * 0.97, est * 1.03, 0.05)
    sc = [comb_best(env, b, 0.5)[0] for b in cands]
    b0 = cands[int(np.argmax(sc))]
    cands = np.arange(b0 - 0.08, b0 + 0.08, 0.005)
    sc = np.array([comb_best(env, b, 0.5)[0] for b in cands])
    best = cands[int(np.argmax(sc))]
    for snap in (round(best), round(best * 2) / 2):
        if abs(snap - best) < 0.06 and comb_best(env, snap, 0.5)[0] >= 0.985 * sc.max():
            return float(snap)
    return float(best)


def fold(env, t0, period, steps, sel=None):
    n = int((len(env) / FPS - t0) / period)
    acc, c = np.zeros(steps), 0
    for b in range(max(n, 0)):
        if sel is not None and not sel(t0 + b * period):
            continue
        ts = t0 + b * period + np.arange(steps) * period / steps
        acc += np.interp(ts * FPS, np.arange(len(env)), env)
        c += 1
    return acc / max(c, 1)


def analyze(path):
    name = os.path.splitext(os.path.basename(path))[0]
    with AudioFile(path) as f:
        sr0 = f.samplerate
        yst = f.read(f.frames)
    dur = yst.shape[1] / sr0
    y = librosa.resample(np.nan_to_num(yst.mean(0)), orig_sr=sr0, target_sr=SR, res_type="soxr_hq")

    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=HOP)) ** 2
    fr = librosa.fft_frequencies(sr=SR, n_fft=1024)
    def band_db(lo, hi):
        return 10 * np.log10(S[(fr >= lo) & (fr < hi)].sum(0) + 1e-10)
    def onset(e):
        return np.maximum(0, np.diff(e, prepend=e[0]))
    Llvl, Mlvl, Hlvl = band_db(30, 150), band_db(1000, 5000), band_db(6000, 11000)
    Tlvl = 10 * np.log10(S.sum(0) + 1e-10)
    Lon, Mon, Hon = onset(Llvl), onset(Mlvl), onset(Hlvl)
    mel = librosa.feature.melspectrogram(S=S, sr=SR, n_mels=96, fmax=11000)
    logmel = librosa.power_to_db(mel)
    env_full = librosa.onset.onset_strength(S=logmel, sr=SR, hop_length=HOP)
    env = env_full / (env_full.max() + 1e-9) + 0.7 * Lon / (Lon.max() + 1e-9)

    bpm = float(json.load(open(os.path.join(config.ANALYSIS1, name + ".json")))["bpm"])  # validated in pass 1
    P = 60.0 / bpm
    beatF = P * FPS

    cands = {}
    # 1) combined-env comb
    _, ph = comb_best(env, bpm)
    cands["comb"] = (ph, 0.8)
    # 2) kick windows (8 bars)
    win = int(32 * beatF)
    devs, ws = [], []
    for s in range(0, len(Lon) - win, win):
        seg = Lon[s:s + win]
        phs = np.arange(0, beatF, 0.5)
        v = np.interp(phs[:, None] + (np.arange(31) * beatF)[None, :], np.arange(len(seg)), seg).mean(1)
        i = int(np.argmax(v))
        st = v[i] / (v.mean() + 1e-9)
        if st >= 3:
            devs.append(((s + phs[i]) / FPS) % P)
            ws.append(st ** 2)
    if ws:
        kp, kc = circ_mean(devs, ws, P)
        cands["kick"] = (kp, kc)
    # 3) bass-entry anchors, mode cluster
    pre_w, post_w = int(2 * beatF), int(beatF)
    jl = []
    for t in range(pre_w, len(Llvl) - post_w, 2):
        jl.append((np.median(Llvl[t:t + post_w]) - np.median(Llvl[t - pre_w:t]), t))
    jl = np.array(jl)
    anchors = []
    if len(jl):
        used = []
        for idx in np.argsort(-jl[:, 0]):
            j, t = jl[idx]
            if j < 9 or len(anchors) >= 10:
                break
            t = int(t)
            if any(abs(t - u) < 8 * beatF for u in used):
                continue
            used.append(t)
            lo, hi = max(1, t - int(0.4 * beatF)), min(len(Llvl) - 1, t + int(0.4 * beatF))
            k = lo + int(np.argmax(np.diff(Llvl[lo - 1:hi + 1])))
            anchors.append((k / FPS, float(j)))
    if anchors:
        at = np.array([a[0] for a in anchors]) % P
        aw = np.array([a[1] for a in anchors])
        sup = [aw[[cdist(x, y2, P) < 0.04 for y2 in at]].sum() for x in at]
        c = int(np.argmax(sup))
        m = np.array([cdist(at[c], y2, P) < 0.04 for y2 in at])
        ap, _ = circ_mean(at[m], aw[m], P)
        cands["anchor"] = (ap, float(aw[m].sum() / aw.sum()) * min(1, m.sum() / 2))
    # 4) clap alternating component (bar fold of mid onsets, energetic bars)
    thr = np.percentile(Llvl, 55)
    def loud(t):
        a, b = int(t * FPS), int((t + 4 * P) * FPS)
        return b <= len(Llvl) and Llvl[a:b].mean() > thr
    ref = cands["comb"][0]
    F = fold(Mon, ref, 4 * P, 128, loud)
    per = np.mean([np.roll(F, -32 * k) for k in range(4)], axis=0)
    A = F - np.tile(per[:32], 4)
    s = int(np.argmax(A))
    prom = float(A[s] / (F.std() + 1e-9))
    cands["clap"] = ((ref + s * 4 * P / 128) % P, min(1.0, prom / 3))

    # consensus
    keys = list(cands)
    sup = {k: sum(cands[j][1] for j in keys if cdist(cands[k][0], cands[j][0], P) < 0.05) for k in keys}
    pri = {"anchor": 3, "comb": 2, "kick": 1, "clap": 0}
    best = max(keys, key=lambda k: (round(sup[k], 3), pri[k]))
    grp = [j for j in keys if cdist(cands[best][0], cands[j][0], P) < 0.05]
    phase, _ = circ_mean([cands[j][0] for j in grp], [max(cands[j][1], 0.05) for j in grp], P)
    # fine refine on full-band onset within +-25ms (attack of kick/clap)
    Fb = fold(env, 0.0, P, 512)
    offs = np.linspace(-0.025, 0.025, 51)
    idx = (np.round(((phase + offs) % P) / P * 512).astype(int)) % 512
    phase = (phase + offs[int(np.argmax(Fb[idx]))]) % P
    agree = len(grp)

    # beat grid
    beat_times = np.arange(phase, dur - 0.01, P)
    nb = len(beat_times)
    bf = np.clip(np.round(beat_times * FPS).astype(int), 0, len(Llvl) - 1)
    def per_beat_pow(db):
        p = 10 ** (db / 10)
        return np.array([p[bf[i]:(bf[i + 1] if i + 1 < nb else len(p))].mean() for i in range(nb)])
    lb, mb, hb, tb = (per_beat_pow(x) for x in (Llvl, Mlvl, Hlvl, Tlvl))
    lbd = 10 * np.log10(lb + 1e-10)
    Fm = np.stack([logmel[:, bf[i]:(bf[i + 1] if i + 1 < nb else None)].mean(1) for i in range(nb)], 1)
    nov = np.zeros(nb)
    for i in range(4, nb - 4):
        nov[i] = np.linalg.norm(Fm[:, i:i + 4].mean(1) - Fm[:, i - 4:i].mean(1))
    # downbeat votes: anchors quantized to final grid + novelty
    votes = np.zeros(4)
    for t, j in anchors:
        bi = int(round((t - phase) / P))
        if abs((t - phase) / P - bi) < 0.3:
            votes[bi % 4] += j
    nv = np.array([nov[o::4].mean() for o in range(4)])
    score = votes / (votes.sum() + 1e-9) + 0.5 * nv / (nv.sum() + 1e-9)
    db_off = int(np.argmax(score))
    _ovr = json.load(open(config.DB_OVERRIDE))
    if name in _ovr:
        db_off = int(_ovr[name])
    db_conf = float(np.sort(score)[-1] - np.sort(score)[-2])

    bar_starts = np.arange(db_off, nb - 3, 4)
    nbar = len(bar_starts)
    def per_bar(x):
        return np.array([x[s:s + 4].mean() for s in bar_starts])
    L, M, H, T = (10 * np.log10(per_bar(v) + 1e-10) for v in (lb, mb, hb, tb))
    Ln, Mn, Hn, Tn = (v - np.percentile(v, 95) for v in (L, M, H, T))
    # phrase offset from anchors (bar index mod 8)
    ph8 = np.zeros(8)
    for t, j in anchors:
        bi = (t - (phase + db_off * P)) / (4 * P)
        if abs(bi - round(bi)) < 0.08:
            ph8[int(round(bi)) % 8] += j
    phrase_off = int(np.argmax(ph8)) if ph8.sum() > 0 else 0
    chars = []
    for i in range(nbar):
        if Tn[i] < -30:
            c = " "
        elif Ln[i] < -15:
            c = "." if Tn[i] < -10 else "-"
        elif Ln[i] < -6:
            c = "="
        else:
            c = "#"
        chars.append(c)

    chroma = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=2048, bins_per_octave=36)
    cm = chroma.mean(1)
    kb = (-2, 0, False)
    for pc in range(12):
        for minor, prof in ((False, KK_MAJ), (True, KK_MIN)):
            r = np.corrcoef(cm, np.roll(prof, pc))[0, 1]
            if r > kb[0]:
                kb = (r, pc, minor)
    r, pc, minor = kb

    res = dict(
        name=name, file=os.path.basename(path), sr=sr0, duration=round(dur, 3), bpm=bpm,
        phase=round(float(phase), 5), cands={k: [round(float(v[0]), 4), round(float(v[1]), 3)] for k, v in cands.items()},
        agree=agree, winner=best,
        anchors=[[round(a, 3), round(b, 1)] for a, b in anchors],
        downbeat_offset=db_off, downbeat_conf=round(db_conf, 3), phrase_offset_bars=phrase_off,
        bar0=round(float(phase + db_off * P), 5), n_bars=int(nbar),
        key=PCS[pc] + ("m" if minor else ""), camelot=camelot(pc, minor), key_r=round(float(r), 3),
        barmap="".join(chars),
        bar_low=[round(float(v), 2) for v in Ln], bar_tot=[round(float(v), 2) for v in Tn],
        bar_mid=[round(float(v), 2) for v in Mn], bar_hi=[round(float(v), 2) for v in Hn],
        bar_tot_abs=[round(float(v), 2) for v in T],
    )
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump(res, f, ensure_ascii=False)
    return res


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    files = sorted(f for f in glob.glob(os.path.join(SRC, "*.mp3")) if "Yearmix" not in f)
    if len(sys.argv) > 1:
        files = [f for f in files if any(a in f for a in sys.argv[1:])]
    with Pool(8) as p:
        for d in p.imap(analyze, files):
            P = 60 / d["bpm"]
            c = " ".join(f"{k}={v[0]*1000:4.0f}/{v[1]:.2f}" for k, v in d["cands"].items())
            print(f"{d['name'][:30]:30s} {d['bpm']:6.2f} ph={d['phase']*1000:4.0f}ms win={d['winner']:6s} agree={d['agree']} | {c} | db={d['downbeat_offset']}({d['downbeat_conf']:.2f}) phr={d['phrase_offset_bars']}", flush=True)
