"""Per-track loudness used for level matching in setlist.py: integrated LUFS and 'loud' = the 75th percentile of
3-s short-term loudness (how loud the song is when it is going, ignoring intros and breakdowns).
Writes work/loudness.json.  Needs mix.prepare() to have cached the source audio (render.py / grid.py do this)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import config, ids, mix


def main():
    res = {}
    for tid in sorted(ids.files()):
        mix.prepare(tid)
        x = np.asarray(mix.src(tid, "mix"))
        t, st = mix.short_term_lufs(x, win=3.0, hop=1.0)
        st = st[st > -50]
        res[tid] = dict(integrated=round(float(mix.lufs_integrated(x)), 2), loud=round(float(np.percentile(st, 75)), 2))
        print(f"{tid:11s} {res[tid]}")
    json.dump(res, open(os.path.join(config.WORK_DIR, "loudness.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
