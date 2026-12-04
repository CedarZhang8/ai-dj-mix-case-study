"""Beat phase from the clap/snare alternating component, refined on kick onset.
Writes analysis/<name>.phase.json and prints a verification groove fold."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import config
import sys, os, json, glob
import numpy as np, librosa
from pedalboard.io import AudioFile
from multiprocessing import Pool

SR, HOP = 22050, 128
FPS = SR / HOP
HERE = os.path.dirname(os.path.abspath(__file__))
N = 128  # steps per bar


def bands(path):
    with AudioFile(path) as a:
        sr0 = a.samplerate
        y = a.read(a.frames).mean(0)
    y = librosa.resample(y, orig_sr=sr0, target_sr=SR, res_type="soxr_hq")
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=HOP)) ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=1024)
    out = {}
    for name, lo, hi in (("low", 30, 150), ("mid", 1000, 5000), ("high", 6000, 11000)):
        e = 10 * np.log10(S[(f >= lo) & (f < hi)].sum(0) + 1e-10)
        out[name] = np.maximum(0, np.diff(e, prepend=e[0]))
        out[name + "lvl"] = e
    return out, len(y) / SR


def fold(env, t0, period, steps, mask=None, nper=None):
    n = int((len(env) / FPS - t0) / period)
    acc, c = np.zeros(steps), 0
    for b in range(max(n, 0)):
        if mask is not None and not mask(t0 + b * period):
            continue
        ts = t0 + b * period + np.arange(steps) * period / steps
        acc += np.interp(ts * FPS, np.arange(len(env)), env)
        c += 1
    return acc / max(c, 1)


def run(jf):
    d = json.load(open(jf))
    B, dur = bands(os.path.join(config.SONGS_DIR, d["file"]))
    P = 60 / d["bpm"]
    ref = d["first_beat"] % P
    # energetic sections mask (by low level)
    lvl = B["lowlvl"]
    thr = np.percentile(lvl, 55)
    def mask(t):
        a, b = int(t * FPS), int((t + 4 * P) * FPS)
        return lvl[a:b].mean() > thr if b <= len(lvl) else False

    F = fold(B["mid"], ref, 4 * P, N, mask)
    per = np.mean([np.roll(F, -32 * k) for k in range(4)], axis=0)  # 1-beat periodic part
    A = F - np.tile(per[:32], 4)
    s = int(np.argmax(A))
    prom = float(A[s] / (F.std() + 1e-9))
    # 2&4 claps -> a second peak 64 steps away
    partner = float(A[(s + 64) % N] / (A[s] + 1e-9))
    clap_t = ref + s * 4 * P / N
    phase_c = clap_t % P
    # refine on low-band kick onset within +-45 ms around phase_c (fold over 1 beat, fine)
    Lb = fold(B["low"], 0.0, P, 256, None)
    Mb = fold(B["mid"], 0.0, P, 256, None)
    def peak_near(Fb, ph, win_s):
        idx = (np.round((ph + np.linspace(-win_s, win_s, 61)) / P * 256).astype(int)) % 256
        j = int(np.argmax(Fb[idx]))
        return (ph + np.linspace(-win_s, win_s, 61)[j]) % P, float(Fb[idx][j] / (np.median(Fb) + 1e-9))
    phase_k, kstr = peak_near(Lb, phase_c, 0.045)
    phase_m, mstr = peak_near(Mb, phase_c, 0.045)
    # choose: kick-refined if strong kick there, else mid
    phase = phase_k if kstr > 1.5 else phase_m
    wrap = lambda x: (x + P / 2) % P - P / 2
    # downbeat candidates: clap beat is beat 2 or 4 -> beat 1 is clap - 1 beat (mod 2 beats)
    clap_beat = round((clap_t - phase) / P)  # integer beat index of clap relative to phase
    # verification fold on final grid, bar starts at beat (clap-1)
    db0 = phase + (clap_beat - 1) * P
    db0 = db0 % (2 * P)
    out = dict(name=d["name"], bpm=d["bpm"], phase=phase, phase_clap=phase_c, clap_prom=prom, clap_partner=partner,
               kick_strength=kstr, mid_strength=mstr, db_half=db0,
               diff_vs_old_ms=wrap(phase - ref) * 1000)
    json.dump(out, open(jf.replace(".json", ".phase.json"), "w"))
    def dig(env):
        v = fold(env, db0, 4 * P, 16, mask)
        v = v - np.median(v)
        v = np.clip(v / (v.max() + 1e-9) * 9, 0, 9)
        return "".join(str(int(round(x))) for x in v)
    return out, dig(B["low"]), dig(B["mid"]), dig(B["high"])


if __name__ == "__main__":
    files = sorted(f for f in glob.glob(os.path.join(config.ANALYSIS1, "*.json")) if "Yearmix" not in f and ".phase" not in f)
    if len(sys.argv) > 1:
        files = [f for f in files if any(a in f for a in sys.argv[1:])]
    with Pool(8) as p:
        for o, l, m, h in p.imap(run, files):
            print(f"{o['name'][:32]:32s} {o['bpm']:6.1f} clap_prom={o['clap_prom']:4.1f} partner={o['clap_partner']:4.2f} kick={o['kick_strength']:4.1f} d_old={o['diff_vs_old_ms']:+5.0f}ms | L {l} M {m} H {h}", flush=True)
