"""Build the master timeline from plan.py + analysis2: offsets, tempo curve, ratio checks."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import config
import os, json, glob, math
import numpy as np
from plan import ORDER, T, FX, FIRST_START, LAST_END

HERE = os.path.dirname(os.path.abspath(__file__))


def load_analysis():
    A = {}
    for f in glob.glob(os.path.join(config.ANALYSIS2, "*.json")):
        d = json.load(open(f))
        A[d["name"]] = d
    out = {}
    for tid, sub, home in ORDER:
        m = [k for k in A if sub in k]
        assert len(m) == 1, (sub, m)
        out[tid] = A[m[0]]
    return out


def build():
    AN = load_analysis()
    ids = [o[0] for o in ORDER]
    home = {o[0]: o[2] for o in ORDER}
    n = len(ids)
    offset = {ids[0]: -FIRST_START}
    play = {ids[0]: [FIRST_START, None]}
    jump = None
    for k, tr in enumerate(T):
        A, B = ids[k], ids[k + 1]
        play[A][1] = tr["a_end"]
        if tr["kind"] == "jump":
            jump = dict(A=A, B=B, a_end=tr["a_end"], gap_sec=tr["gap_sec"], b_start=tr["b_start"])
            play[B] = [tr["b_start"], LAST_END]
            continue
        offset[B] = offset[A] + tr["a"] - tr["b"]
        play[B] = [tr["b_start"], None]
    play[ids[-1]][1] = LAST_END

    # tempo keypoints over master bars (grid part only)
    kp = [(play[ids[0]][0] + offset[ids[0]], home[ids[0]])]
    for k, tr in enumerate(T):
        if tr["kind"] == "jump":
            continue
        A, B = ids[k], ids[k + 1]
        ta, tb = home[A], home[B]
        ov0 = tr["b_start"] + offset[B]
        ov1 = tr["a_end"] + offset[A]
        if ov1 < ov0:
            ov1 = ov0
        diff = abs(ta / tb - 1)
        pre, post = tr.get("ramp", (8, 8) if diff >= 0.012 else (0, 0))
        if diff < 0.012:
            if ov1 - ov0 < 2:
                kp += [(ov0 - 4, ta), (ov1 + 4, tb)]
            else:
                kp += [(ov0, ta), (ov1, tb)]
        else:
            mid = math.sqrt(ta * tb)
            kp += [(ov0 - pre, ta), (ov0, mid), (ov1, mid), (ov1 + post, tb)]
    last_grid = jump["A"] if jump else ids[-1]
    kp.append((play[last_grid][1] + offset[last_grid] + 1, home[last_grid]))
    # monotonic check
    ms = [p[0] for p in kp]
    bad = [(i, kp[i - 1], kp[i]) for i in range(1, len(kp)) if kp[i][0] < kp[i - 1][0]]
    # bar-level tempo function (value at bar center), master bars from M0..M1
    M0 = int(math.floor(kp[0][0]))
    M1 = int(math.ceil(kp[-1][0]))
    xs = np.array([p[0] for p in kp], float)
    ys = np.array([p[1] for p in kp], float)
    # fine tempo resolution: 1/16 bar steps (piecewise-constant within each step)
    STEP = 1 / 16
    grid = np.arange(M0, M1 + STEP / 2, STEP)
    tempo = np.interp(grid[:-1] + STEP / 2, xs, ys)
    dt = STEP * 4 * 60.0 / tempo
    tgrid = np.concatenate([[0.0], np.cumsum(dt)])  # time (s) at each grid point, relative to M0

    def t_of_M(M):
        return np.interp(M, grid, tgrid)

    def T_of_M(M):
        return np.interp(M, xs, ys)

    tracks = []
    for tid in ids:
        d = AN[tid]
        if jump and tid == jump["B"]:
            continue
        s, e = play[tid]
        Ms, Me = s + offset[tid], e + offset[tid]
        Ms_arr = np.linspace(Ms, Me, 200)
        ratio = T_of_M(Ms_arr) / d["bpm"]
        tracks.append(dict(id=tid, name=d["name"], file=d["file"], bpm=d["bpm"], bar0=d["bar0"],
                           offset=offset[tid], play=[s, e], M=[Ms, Me],
                           t=[float(t_of_M(Ms)), float(t_of_M(Me))],
                           ratio=[float(ratio.min()), float(ratio.max())]))
    tl = dict(M0=M0, grid_step=STEP, grid=grid.tolist(), tgrid=tgrid.tolist(), kp=kp, tracks=tracks, bad=bad)
    if jump:
        d = AN[jump["B"]]
        tA_end = float(t_of_M(jump["a_end"] + offset[jump["A"]]))
        tB0 = tA_end + jump["gap_sec"]
        P = 60.0 / d["bpm"]
        s, e = play[jump["B"]]
        tracks.append(dict(id=jump["B"], name=d["name"], file=d["file"], bpm=d["bpm"], bar0=d["bar0"],
                           offset=None, play=[s, e], M=None, t=[tB0, tB0 + (e - s) * 4 * P],
                           ratio=[1.0, 1.0], native=True))
        tl["jump"] = dict(jump, tB0=tB0)
    return tl


if __name__ == "__main__":
    tl = build()
    if tl["bad"]:
        print("NON-MONOTONIC KEYPOINTS:", tl["bad"])
    for tr in tl["tracks"]:
        flag = "  <-- RATIO!" if tr["ratio"][0] < 0.935 or tr["ratio"][1] > 1.07 else ""
        mm = lambda s: f"{int(s // 60):2d}:{s % 60:04.1f}"
        print(f"{tr['id']:12s} bars {tr['play'][0]:3d}-{tr['play'][1]:3d}  {mm(tr['t'][0])} -> {mm(tr['t'][1])}  "
              f"len {tr['t'][1]-tr['t'][0]:5.1f}s  ratio {tr['ratio'][0]:.3f}-{tr['ratio'][1]:.3f}{flag}")
    end = max(t["t"][1] for t in tl["tracks"])
    print(f"TOTAL ~ {end/60:.1f} min")
    json.dump(tl, open(config.TIMELINE, "w"))
