"""Per-track analysis for DJ mixing: tempo grid, downbeats, bar-level energy map, key."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import config
import sys, os, json, glob
import numpy as np
import librosa
from pedalboard.io import AudioFile
from multiprocessing import Pool

SR = 22050
HOP = 256
FPS = SR / HOP
SRC = config.SONGS_DIR
OUT = config.ANALYSIS1

KK_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
PCS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def camelot(pc, minor):
    if minor:
        pc = (pc + 3) % 12
    num = ((pc * 7) % 12 + 7) % 12 + 1
    return f"{num}{'A' if minor else 'B'}"


def load_mono(path):
    with AudioFile(path) as f:
        sr0 = f.samplerate
        y = f.read(f.frames)
    mono = y.mean(axis=0)
    return librosa.resample(mono, orig_sr=sr0, target_sr=SR, res_type="soxr_hq"), sr0, y.shape[1] / sr0


def comb(env, bpm, n_phase=None):
    """Return (best_score, best_phase_frames) for a fixed-period grid."""
    p = FPS * 60.0 / bpm
    nb = int((len(env) - 1) / p)
    k = np.arange(nb) * p
    ph = np.arange(0, p, 0.25)
    pos = ph[:, None] + k[None, :]
    pos = pos[pos[:, -1] < len(env) - 1] if pos.shape[0] else pos
    vals = np.interp(pos, np.arange(len(env)), env).mean(axis=1)
    i = int(np.argmax(vals))
    return vals[i], ph[i]


def refine_bpm(env, est):
    lo, hi = est * 0.97, est * 1.03
    cands = np.arange(lo, hi, 0.05)
    sc = [comb(env, b)[0] for b in cands]
    b0 = cands[int(np.argmax(sc))]
    cands = np.arange(b0 - 0.08, b0 + 0.08, 0.005)
    sc = np.array([comb(env, b)[0] for b in cands])
    best = cands[int(np.argmax(sc))]
    # snap to integer / half if nearly as good (DAW-produced tracks)
    for snap in (round(best), round(best * 2) / 2):
        if abs(snap - best) < 0.06:
            s_snap = comb(env, snap)[0]
            if s_snap >= 0.985 * sc.max():
                return float(snap), float(sc.max())
    return float(best), float(sc.max())


def analyze(path):
    name = os.path.splitext(os.path.basename(path))[0]
    y, sr0, dur = load_mono(path)
    # onset envelopes: full band + low band (kick)
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP))
    mel = librosa.feature.melspectrogram(S=S**2, sr=SR, n_mels=96, fmax=11000)
    logmel = librosa.power_to_db(mel)
    env_full = librosa.onset.onset_strength(S=logmel, sr=SR, hop_length=HOP)
    melfreqs = librosa.mel_frequencies(n_mels=96, fmax=11000)
    low_idx = melfreqs < 150
    env_low = np.maximum(0, np.diff(logmel[low_idx].mean(axis=0), prepend=logmel[low_idx, :1].mean()))
    env = env_full / (env_full.max() + 1e-9) + 0.7 * env_low / (env_low.max() + 1e-9)

    est = float(librosa.feature.tempo(onset_envelope=env_full, sr=SR, hop_length=HOP, start_bpm=125, max_tempo=200)[0])
    bpm, score = refine_bpm(env, est)
    # octave check
    alt = {}
    for m in (0.5, 2.0, 0.75, 1.5):
        b = bpm * m
        if 60 <= b <= 200:
            alt[f"x{m}"] = [round(b, 2), round(float(comb(env, b)[0]), 4)]
    _, phase = comb(env, bpm)
    period = FPS * 60.0 / bpm
    # re-anchor grid phase on the kick: per-8-bar windows, circular weighted mean
    kick = env_low
    win = int(32 * period)
    devs, ws = [], []
    for s in range(0, len(kick) - win, win):
        seg = kick[s:s + win]
        ph = np.arange(0, period, 0.25)
        kk = np.arange(31) * period
        v = np.interp(ph[:, None] + kk[None, :], np.arange(len(seg)), seg).mean(1)
        i = int(np.argmax(v))
        stren = v[i] / (v.mean() + 1e-9)
        if stren >= 3:
            devs.append((s + ph[i]) % period)
            ws.append(stren ** 2)
    if ws:
        ang = np.array(devs) / period * 2 * np.pi
        w = np.array(ws)
        kick_phase = (np.angle((w * np.exp(1j * ang)).sum()) % (2 * np.pi)) / (2 * np.pi) * period
        kick_cons = float(np.abs((w * np.exp(1j * ang)).sum()) / w.sum())
        phase = kick_phase
    else:
        kick_cons = 0.0
    phase = phase % period
    beat_frames = np.arange(phase, len(env) - 1, period)
    beat_times = beat_frames / FPS

    # grid fit quality: deviation of librosa tracked beats from grid
    _, tr = librosa.beat.beat_track(onset_envelope=env_full, sr=SR, hop_length=HOP, bpm=bpm, tightness=400)
    tr_t = tr / FPS
    if len(tr_t):
        d = (tr_t - beat_times[0]) / (60 / bpm)
        dev_ms = float(np.median(np.abs(d - np.round(d))) * 60 / bpm * 1000)
    else:
        dev_ms = -1.0
    # drift check: best phase in first vs second half
    h = len(env) // 2
    _, ph1 = comb(env[:h], bpm)
    _, ph2 = comb(env[h:], bpm)
    wrap = lambda x: (x + period / 2) % period - period / 2
    drift_ms = float((wrap(ph2 - (phase - h) % period) - wrap(ph1 - phase)) / FPS * 1000)

    # beat-synchronous features
    nb = len(beat_frames)
    bidx = np.clip(np.round(beat_frames).astype(int), 0, logmel.shape[1] - 1)
    F = np.stack([logmel[:, bidx[i]:bidx[i + 1]].mean(axis=1) if i + 1 < nb else logmel[:, bidx[i]:].mean(axis=1) for i in range(nb)], axis=1)
    pw = librosa.db_to_power(logmel)
    low_e = pw[melfreqs < 120].sum(axis=0)
    hi_e = pw[melfreqs > 4000].sum(axis=0)
    mid_e = pw[(melfreqs > 300) & (melfreqs < 3000)].sum(axis=0)
    tot_e = pw.sum(axis=0)

    def per_beat(x):
        return np.array([x[bidx[i]:bidx[i + 1] if i + 1 < nb else None].mean() if (i + 1 >= nb or bidx[i + 1] > bidx[i]) else x[bidx[i]] for i in range(nb)])

    lb, hb, mb, tb = (per_beat(v) for v in (low_e, hi_e, mid_e, tot_e))
    # downbeat: structural novelty
    nov = np.zeros(nb)
    for i in range(4, nb - 4):
        nov[i] = np.linalg.norm(F[:, i:i + 4].mean(1) - F[:, i - 4:i].mean(1))
    lbd = 10 * np.log10(lb + 1e-10)
    jump = np.zeros(nb)
    for i in range(4, nb - 4):
        jump[i] = abs(lbd[i:i + 4].mean() - lbd[i - 4:i].mean())
    # bass-entry jumps (drops land on downbeats)
    jin = np.zeros(nb)
    for i in range(2, nb - 2):
        jin[i] = lbd[i:i + 2].mean() - lbd[i - 2:i].mean()
    sc4 = []
    for o in range(4):
        sel = np.arange(o, nb, 4)
        top = np.sort(jin[sel])[-4:]
        sc4.append(top.sum() + 2.0 * nov[sel].mean())
    db_off = int(np.argmax(sc4))
    db_conf = float(sorted(sc4)[-1] / (sorted(sc4)[-2] + 1e-9))

    # bars
    bar_starts = np.arange(db_off, nb - 3, 4)
    nbar = len(bar_starts)
    def per_bar(x):
        return np.array([x[s:s + 4].mean() for s in bar_starts])
    L, H, M, T = (10 * np.log10(per_bar(v) + 1e-10) for v in (lb, hb, mb, tb))
    Ln, Hn, Mn, Tn = (v - np.percentile(v, 95) for v in (L, H, M, T))
    # phrase offset (bars mod 8) from bar-level novelty
    bj = np.array([max(jin[s], 0) for s in bar_starts])
    sc8 = [np.sort(bj[o::8])[-3:].sum() for o in range(8)]
    ph_off = int(np.argmax(sc8))

    # bar map: bass presence & overall level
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
    barmap = "".join(chars)

    # key
    yh = y
    chroma = librosa.feature.chroma_cqt(y=yh, sr=SR, hop_length=2048, bins_per_octave=36)
    cm = chroma.mean(axis=1)
    best = (-2, 0, False)
    for pc in range(12):
        for minor, prof in ((False, KK_MAJ), (True, KK_MIN)):
            r = np.corrcoef(cm, np.roll(prof, pc))[0, 1]
            if r > best[0]:
                best = (r, pc, minor)
    r, pc, minor = best
    key = PCS[pc] + ("m" if minor else "")

    res = dict(
        name=name, file=os.path.basename(path), sr=sr0, duration=round(dur, 2),
        bpm=bpm, bpm_est=round(est, 2), grid_score=round(score, 4), alt=alt,
        first_beat=round(float(beat_times[0]), 4), n_beats=int(nb),
        grid_dev_ms=round(dev_ms, 1), drift_ms=round(drift_ms, 1), kick_cons=round(kick_cons, 3),
        downbeat_offset=db_off, downbeat_conf=round(db_conf, 3), phrase_offset_bars=ph_off,
        n_bars=int(nbar), bar_time0=round(float(beat_times[db_off]), 4),
        key=key, camelot=camelot(pc, minor), key_r=round(float(r), 3),
        barmap=barmap,
        bar_low=[round(float(v), 2) for v in Ln], bar_tot=[round(float(v), 2) for v in Tn],
        bar_hi=[round(float(v), 2) for v in Hn], bar_mid=[round(float(v), 2) for v in Mn],
        loud_db=round(float(10 * np.log10(np.mean(y**2) + 1e-12)), 2),
    )
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump(res, f, ensure_ascii=False)
    return name


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    files = sorted(glob.glob(os.path.join(SRC, "*.mp3")))
    if len(sys.argv) > 1:
        files = [f for f in files if any(a in f for a in sys.argv[1:])]
    with Pool(8) as p:
        for n in p.imap_unordered(analyze, files):
            print("done", n, flush=True)
