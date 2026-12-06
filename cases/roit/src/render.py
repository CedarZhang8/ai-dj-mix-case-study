"""Render setlist.py: every clip/event in parallel -> sum -> reverb bus -> master bus -> wav/mp3 + render log."""
import os, sys, json, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, soundfile as sf
from multiprocessing import get_context
from pedalboard import Pedalboard, Reverb
from pedalboard.io import AudioFile
import config, mix

RD = os.path.join(config.WORK_DIR, "render")
NAME = "roit_mix"


def work(i):
    import setlist
    label, o = setlist.ITEMS[i]
    ck = setlist.CLOCK
    t0 = time.time()
    verb = None
    if isinstance(o, mix.FreeClip):
        start, y, info = mix.render_free(o, ck)
    elif isinstance(o, mix.Clip):
        start, y, info = mix.render_clip(o, ck)
    else:
        start, y = o.render(ck); info = {}
    if isinstance(o, mix.Clip):
        n = y.shape[1]
        if o.send_echo:
            env = mix.env_samples(o.send_echo, ck, start, n)
            if env.max() > 0:
                pk = start + int(np.argmax(env > 0))
                delay = o.echo[0] * float(ck.beat(ck.mbt(pk / mix.SR)))
                tail = mix.echo_tail(y * env[None, :], delay, fb=o.echo[1], repeats=10)
                out = np.zeros((2, max(n, tail.shape[1])), np.float32)
                out[:, :n] += y; out[:, :tail.shape[1]] += tail
                y = out
        if o.send_verb:
            env = mix.env_samples(o.send_verb, ck, start, n)
            verb = (y[:, :n] * env[None, :]).astype(np.float32)
    np.save(os.path.join(RD, f"{i:03d}.npy"), y.astype(np.float32))
    if verb is not None:
        np.save(os.path.join(RD, f"{i:03d}_verb.npy"), verb)
    return i, label, int(start), int(y.shape[1]), info, round(time.time() - t0, 1)


def main(only_until=None):
    import setlist
    os.makedirs(RD, exist_ok=True)
    for f in os.listdir(RD):
        os.remove(os.path.join(RD, f))
    t0 = time.time()
    idx = list(range(len(setlist.ITEMS)))
    log = []
    with get_context("spawn").Pool(8) as p:
        for i, label, start, n, info, dt in p.imap_unordered(work, idx):
            log.append(dict(i=i, label=label, start=start, n=n, info=info))
            print(f"  [{i:2d}] {start / mix.SR:7.1f}s +{n / mix.SR:6.1f}s  {dt:5.1f}s  {label[:90]} {info.get('lag_ms', '')}", flush=True)
    log.sort(key=lambda d: d["i"])
    total = max(d["start"] + d["n"] for d in log) + mix.SR * 2
    master = np.zeros((2, total), np.float32)
    vbus = np.zeros((2, total), np.float32)
    for d in log:
        y = np.load(os.path.join(RD, f"{d['i']:03d}.npy"))
        s = d["start"]
        if s < 0:
            y = y[:, -s:]; s = 0
        master[:, s:s + y.shape[1]] += y
        vp = os.path.join(RD, f"{d['i']:03d}_verb.npy")
        if os.path.exists(vp):
            v = np.load(vp); vbus[:, s:s + v.shape[1]] += v
    if np.abs(vbus).max() > 0:
        rv = Pedalboard([Reverb(room_size=0.88, damping=0.45, wet_level=1.0, dry_level=0.0, width=1.0)])
        CH = mix.SR * 30
        for s in range(0, total, CH):
            master[:, s:s + CH] += rv.process(np.ascontiguousarray(vbus[:, s:s + CH]), mix.SR, reset=(s == 0))
    print(f"summed {total / mix.SR / 60:.2f} min, peak {20 * np.log10(np.abs(master).max()):.1f} dBFS ({time.time() - t0:.0f}s)", flush=True)
    np.save(os.path.join(config.WORK_DIR, "premaster.npy"), master)
    lim = mix.master_bus(master.copy())
    nz = np.where(np.max(np.abs(lim), axis=0) > 10 ** (-70 / 20))[0]
    lim = lim[:, : nz[-1] + mix.SR]
    os.makedirs(config.OUT_DIR, exist_ok=True)
    wav = os.path.join(config.OUT_DIR, NAME + ".wav")
    sf.write(wav, lim.T, mix.SR, subtype="PCM_24")
    with AudioFile(os.path.join(config.OUT_DIR, NAME + ".mp3"), "w", samplerate=mix.SR, num_channels=2, quality="320k") as f:
        f.write(lim)
    print(f"final {mix.lufs_integrated(lim):.2f} LUFS, TP {mix.true_peak_db(lim):.2f} dBTP, {lim.shape[1] / mix.SR / 60:.2f} min", flush=True)
    json.dump(dict(items=log, sections=[(float(setlist.CLOCK.t(m)), t) for m, t in setlist.SECTIONS], events=sorted((float(setlist.CLOCK.t(m)), t) for m, t in setlist.EVENTS),
                   tempo=setlist.TEMPO), open(os.path.join(config.WORK_DIR, "render_log.json"), "w"), ensure_ascii=False, indent=1)
    print(f"done in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
