"""Paper-style DJ video renderer. Usage:
  render_video.py still <video_seconds> [...]      -> stills/*.png
  render_video.py clip <start_s> <dur_s> <out.mp4> -> short preview (with audio)
  render_video.py full <out.mp4>                   -> full video (parallel segments + audio)"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import config
import os, sys, json, math, subprocess, time
import numpy as np
import skia
from scipy.ndimage import uniform_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from vid_common import *
import vid_scene as SC
import vid_ui as UI
import vid_clawd as CL
import engine as E
from plan import T as PLAN_T
import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
VIZ = config.VIZ
MIX = config.MIX_WAV
META = json.load(open(os.path.join(VIZ, "meta.json")))
MAS = np.load(os.path.join(VIZ, "master.npz"))
DUR = float(META["dur"])
TRACKS = META["tracks"]
EVENTS = META["events"]
ACTS = META["acts"]
ACT_T = [a[0] for a in ACTS]
NF = int(math.ceil((INTRO + DUR + OUTRO) * FPS))
for k, t in enumerate(TRACKS):
    b = PLAN_T[k - 1]["b"] if k > 0 else 8
    t["src_drop"] = t["bar0"] + b * 4 * t["P"]
FINALE_T = TRACKS[-1]["take"]

# ---------------------------------------------------------------- global signals
_b = np.array(META["beats"], dtype=float)
BEAT_T = _b[:, 0]
IS_BAR = _b[:, 1] > 0.5
IS_PHR = _b[:, 2] > 0.5
BAR_POS = np.zeros(len(BEAT_T), int)
BAR_IDX = np.zeros(len(BEAT_T), int)
pos, bars = 0, 0
for i in range(len(BEAT_T)):
    if IS_BAR[i]:
        pos = 0; bars += 1
    BAR_POS[i] = pos; BAR_IDX[i] = bars; pos += 1

_rms = uniform_filter1d(MAS["rms"].astype(float), FPS)
ENERGY = np.clip((_rms + 26) / 15, 0, 1)
_low = uniform_filter1d(MAS["low"].astype(float), 8)
BASS = np.clip((_low - (np.percentile(_low, 95) - 22)) / 22, 0, 1)
_spec = MAS["spec"].astype(float)
_p5, _p99 = np.percentile(_spec, 5, axis=0), np.percentile(_spec, 99.5, axis=0)
SPEC = np.clip((_spec - _p5) / (_p99 - _p5 + 1e-9), 0, 1)
NMF = len(ENERGY)


def sig_at(arr, t):
    i = int(round(t * FPS))
    if i < 0 or i >= len(arr):
        return 0.0 if arr.ndim == 1 else arr[0] * 0
    return arr[i]


def energy_at(t):
    return float(sig_at(ENERGY, t))


def beat_state(t):
    n = len(BEAT_T)
    i = int(np.searchsorted(BEAT_T, t, "right")) - 1
    if i < 0:
        P = 60 / 85.0
        x = (t - BEAT_T[0]) / P
        k = math.floor(x)
        return k, x - k, k % 4, k // 4, ((k % 4) + (x - k)) / 4
    if i >= n - 1:
        P = BEAT_T[-1] - BEAT_T[-2]
        x = (t - BEAT_T[-1]) / P
        k = math.floor(x)
        ii = n - 1 + k
        bb = (BAR_POS[-1] + k) % 4
        return ii, x - k, bb, BAR_IDX[-1] + (BAR_POS[-1] + k) // 4, (bb + x - k) / 4
    ph = (t - BEAT_T[i]) / (BEAT_T[i + 1] - BEAT_T[i])
    return i, ph, BAR_POS[i] % 4, BAR_IDX[i], ((BAR_POS[i] % 4) + ph) / 4


def act_at(t):
    a = 0
    for k, ta in enumerate(ACT_T):
        if t >= ta - 0.0:
            a = k
    return a


def act_weights(t):
    w = {}
    a = act_at(t)
    w[a] = 1.0
    for k in range(1, len(ACT_T)):
        u = (t - (ACT_T[k] - 1.5)) / 3.0
        if 0 <= u <= 1:
            w = {k - 1: 1 - smooth(u), k: smooth(u)}
    return w


IMPACTS = sorted(e["t0"] for e in EVENTS if e["kind"] == "impact")
PYRO = []
for e in EVENTS:
    if e["kind"] == "impact" and e["t0"] >= ACT_T[4] - 0.1:
        PYRO.append((e["t0"], 1.0))
for i in range(len(BEAT_T)):
    t = BEAT_T[i]
    if t >= ACT_T[4] and IS_PHR[i] and BASS[min(NMF - 1, int((t + 0.3) * FPS))] > 0.6:
        if all(abs(t - p[0]) > 4 for p in PYRO):
            PYRO.append((t, 0.75))
PYRO.sort()
CONFETTI = [(t, 420, 260) for t in IMPACTS] + [(t, 420, 200) for t in ACT_T[1:]] + [(FINALE_T, 420, 200)]

# ---------------------------------------------------------------- per-track data (lazy)
_TD = {}


def tdata(k):
    if k not in _TD:
        t = TRACKS[k]
        wv = np.load(os.path.join(VIZ, f"wave_{t['id']}.npz"))
        fr = np.load(os.path.join(VIZ, f"frames_{t['id']}.npz"))
        AU = E.track_automation(t["id"])
        def kf(keys):
            if not keys:
                return None
            ks = sorted(keys, key=lambda q: q[0])
            return np.array([q[0] for q in ks], float), np.array([q[1] for q in ks], float)
        L_, M_, H_, F_, C_ = kf(AU["low"]), kf(AU["mid"]), kf(AU["high"]), kf(AU["fader"]), kf(AU["fader_cut"])
        def gain_fn(y):
            gl = np.interp(y, *L_) if L_ else 1.0
            gm = E.db2g(np.interp(y, *M_)) if M_ else 1.0
            gh = E.db2g(np.interp(y, *H_)) if H_ else 1.0
            gf = E.db2g(np.interp(y, *F_)) * (E.db2g(np.interp(y, *C_)) if C_ else 1.0)
            return gl, gm, gh, gf
        _TD[k] = dict(W=wv["W"], ov=wv["ov"].astype(np.float32), fr={n: fr[n] for n in fr.files}, gain_fn=gain_fn)
    return _TD[k]


DECK_TRACKS = [[t for t in TRACKS if t["deck"] == d] for d in range(2)]


def deck_at(d, tf, full=True):
    cur = None
    for t in DECK_TRACKS[d]:
        if t["load"][0] <= tf:
            cur = t
    D = dict(state="empty", track=None)
    if cur is None:
        return D
    if tf < cur["load"][1]:
        st = "loading"
    elif tf < cur["t_start"]:
        st = "ready"
    elif tf <= cur["t_end"]:
        st = "playing"
    elif tf < cur["t_end"] + 0.9:
        st = "ejecting"
    else:
        return D
    td = tdata(cur["k"])
    fr = td["fr"]
    i = int(clamp(round(tf * FPS) - int(fr["f0"]), 0, len(fr["src"]) - 1))
    D.update(state=st, track=cur, progress=clamp((tf - cur["load"][0]) / max(cur["load"][1] - cur["load"][0], 0.05)),
             eject_u=clamp((tf - cur["t_end"]) / 0.9) if st == "ejecting" else 0.0,
             low=float(fr["low"][i]), mid=float(fr["mid"][i]), high=float(fr["high"][i]), fader=float(fr["fader"][i]),
             hp=float(fr["hp"][i]), lp=float(fr["lp"][i]), bpm=float(fr["bpm"][i]), vu=float(fr["vu"][i]),
             src=float(fr["src"][i]) if st in ("playing", "ejecting") else cur["src_start"], fi=i)
    if full:
        D.update(W=td["W"], ov=td["ov"], gain_fn=td["gain_fn"])
    D["jog_angle"] = D["src"] * 200.0
    return D


def busy_target(d, tf):
    D = deck_at(d, tf, full=False)
    if D["state"] != "playing":
        return None
    fr = tdata(D["track"]["k"])["fr"]
    i = D["fi"]; j = max(0, i - 8)
    ch = {
        "low": abs(fr["low"][i] - fr["low"][j]), "mid": abs(fr["mid"][i] - fr["mid"][j]),
        "high": abs(fr["high"][i] - fr["high"][j]), "fader": abs(fr["fader"][i] - fr["fader"][j]),
        "filt": max(abs(math.log(fr["hp"][i] / fr["hp"][j])), abs(math.log(fr["lp"][i] / fr["lp"][j]))) / 3,
    }
    k = max(ch, key=ch.get)
    if ch[k] < 0.012:
        return None
    x = SC.COLX[d]
    if k == "fader":
        wx, wy = SC.ctrl_map(x, SC.fader_y(float(fr["fader"][i])))
        return (wx, wy - 8)
    if k == "low" and ch["mid"] > 0.012 and ch["mid"] >= ch["low"] * 0.8:
        k = "mid"
    wx, wy = SC.ctrl_map(x, SC.KNOB_Y[k])
    return (wx, wy - 10)


def last_event(kind, t, deck=None):
    best = None
    for e in EVENTS:
        if e["kind"] == kind and e["t0"] <= t and (deck is None or e["deck"] == deck):
            if best is None or e["t0"] > best["t0"]:
                best = e
    return best


def raw_hands(t, act):
    i, ph, bb, bar_i, bph = beat_state(t)
    b = float(sig_at(BASS, t)); e = energy_at(t)
    press = 6 * math.exp(-ph * 6) * max(b, 0.3)
    L = (CL.REST[0][0] + 6 * math.sin(2 * math.pi * bph), CL.REST[0][1] + press)
    R = (CL.REST[1][0] - 6 * math.sin(2 * math.pi * bph), CL.REST[1][1] + press)
    if t < 0.4:
        return L, (CL.UP[1][0] + 30 * math.sin(t * 9), 300)
    if t > DUR:
        return (CL.UP[0][0] + 30 * math.sin(t * 9 + 1), 300), (CL.UP[1][0] + 30 * math.sin(t * 9), 300)
    imp = last_event("impact", t)
    if imp and t - imp["t0"] < 1.3:
        up = CL.UP[0][1] + 18 * math.sin((t - imp["t0"]) * 12)
        return (CL.UP[0][0], up), (CL.UP[1][0], up)
    bA, bB = busy_target(0, t), busy_target(1, t)
    gest_L = gest_R = None
    drop = b > 0.62
    if act == 0 and bb in (1, 3) and ph < 0.45 and bar_i % 2 == 0 and bA is None:
        gest_R = CL.SNAP
    elif act == 2 and drop and bb in (0, 2) and ph < 0.6:
        gest_R = (CL.UP[1][0], CL.UP[1][1] + 40 - 20 * math.exp(-ph * 5))
    elif act == 3 and drop:
        sw = 25 * math.sin(2 * math.pi * (i + ph) / 4)
        gest_L, gest_R = (CL.UP[0][0] + sw, CL.UP[0][1] + 40), (CL.UP[1][0] + sw, CL.UP[1][1] + 40)
    elif act == 4 and drop and bar_i % 2 == 0:
        bounce = 20 * math.exp(-ph * 5)
        gest_L, gest_R = (CL.UP[0][0], CL.UP[0][1] + bounce), (CL.UP[1][0], CL.UP[1][1] + bounce)
    if t >= FINALE_T and drop:
        bounce = 25 * math.exp(-ph * 6)
        gest_L, gest_R = (CL.UP[0][0], CL.UP[0][1] + bounce), (CL.UP[1][0], CL.UP[1][1] + bounce)
    # Clawd faces the audience: its left hand (image right) works deck A, its right hand (image left) deck B
    Lh = bB if bB else gest_L if gest_L else L
    Rh = bA if bA else gest_R if gest_R else R
    if bB:
        Lh = (Lh[0] + 4 * math.sin(t * 14), Lh[1] + 3 * math.cos(t * 14))
    if bA:
        Rh = (Rh[0] + 4 * math.sin(t * 14 + 1), Rh[1] + 3 * math.cos(t * 14 + 1))
    return Lh, Rh


def robot_pose(tq, tf):
    act = act_at(tq)
    i, ph, bb, bar_i, bph = beat_state(tq)
    e = energy_at(tq); b = float(sig_at(BASS, tq))
    kick = math.exp(-ph * 5.5) * max(b, 0.25 * e)
    encore = tq >= FINALE_T - 0.2
    php = (ph * 2) % 1 if encore else ph
    sway = [3.0, 2.5, 2.0, 4.0, 2.5][act] * math.sin(math.pi * 2 * (i + ph) / (4.0 if act == 3 else 2.0)) * (0.35 + 0.65 * e)
    body_dy = [5, 7, 12, 0, 10][act] * math.exp(-php * 6) * (0.4 + 0.6 * e)
    stepA = [6, 8, 12, 0, 10][act] * (0.3 + 0.7 * e)
    lift = stepA * math.sin(math.pi * php)
    legs = [lift, 0, lift, 0] if i % 2 == 0 else [0, lift, 0, lift]
    if act == 3:
        body_dy = -14 - 8 * math.sin(tq * 1.2)
        legs = [4 + 3 * math.sin(tq * 2 + k) for k in range(4)]
    tuck = 0.0
    if act == 4 and b > 0.62 and bb == 0:
        j = 4 * ph * (1 - ph)
        body_dy = -34 * j; tuck = 16 * j
    imp = last_event("impact", tq)
    hype = 0.0
    if imp is not None and tq - imp["t0"] < 1.6:
        u = tq - imp["t0"]
        hype = clamp(1.6 - u)
        jmp = math.exp(-u * 3) * abs(math.sin(u * 7))
        body_dy += -40 * jmp; tuck = max(tuck, 18 * jmp)
    if tuck > 0:
        legs = [max(l_, tuck) for l_ in legs]
    eyes = "closed" if act == 3 else "open"
    if hype > 0:
        eyes = "happy"
    blink = 0.12 if (tq % 3.7) < 0.13 else 1.0
    look = -6 if (act == 1 and e < 0.5) else 0
    accs = []
    for name in ("sunhat", "sunglasses", "beanie", "cap", "visor", "chain", "halo", "wings", "crown", "starglasses", "cape"):
        vis, dx, dy, rot, al = SC.acc_state(name, act, tq, ACT_T)
        if vis:
            accs.append((name, dx, dy, rot, al))
    hs = [raw_hands(tq - k * 0.06, act) for k in range(6)]
    hands = [(sum(h[s][0] for h in hs) / 6, sum(h[s][1] for h in hs) / 6) for s in (0, 1)]
    snap = 0.0
    if act == 0 and bb in (1, 3) and bar_i % 2 == 0 and ph < 0.45 and busy_target(0, tq) is None:
        snap = math.exp(-ph * 8)
    return dict(tq=tq, tf=tf, sway=sway, body_dy=body_dy, squash=1 - 0.05 * kick, legs=legs, hype=hype,
                kick=kick, eyes=eyes, blink=blink, look=look, accs=accs, hands=hands, snap=snap,
                phase=ph, energy=e, beat_i=i, bar_i=bar_i, bar_phase=bph, act=act, encore=encore)


# ---------------------------------------------------------------- static assets
class Assets:
    def __init__(self):
        self.backdrops = [SC.make_backdrop(a) for a in range(5)]
        self.controller = SC.make_controller()
        self.right = UI.make_right_base()
        self.texture = make_texture()


def draw_intro(c, tv):
    if tv > 3.6:
        return
    u_in = ease_out_back(clamp(tv / 0.7), 1.8)
    u_out = clamp((tv - 2.7) / 0.8)
    c.save(); c.translate(W / 2, H / 2 - 40 - 800 * ease_out(u_out) * 0 - 700 * (u_out ** 2)); c.scale(u_in, u_in)
    c.rotate(-2 + 4 * u_out)
    paper(c, rrect_path(-430, -170, 860, 340, 30), "#FBF5EA", sh=(8, 12), sh_alpha=0.35, blur=8)
    paper(c, spark_path(-330, -60, 52, 8, 4.0, rot=tv * 40), "#D97757", sh=(3, 4), sh_alpha=0.3)
    text(c, "COMEON MIX", 40, -30, 110, "#2E2A28", "mark", "center")
    text(c, "36 tracks · 85 → 133 → 172 BPM · 44:30", 0, 50, 30, "#6E655E", "hand", "center")
    text(c, "mixed by Claude  ♪", 0, 110, 28, "#D97757", "handb", "center")
    c.restore()


def draw_outro(c, tf):
    u = tf - DUR
    if u < 0:
        return
    s = ease_out_back(clamp(u / 0.8), 1.8)
    c.save(); c.translate(W / 2, H / 2 - 40); c.scale(s, s)
    paper(c, rrect_path(-460, -160, 920, 320, 30), "#FBF5EA", sh=(8, 12), sh_alpha=0.35, blur=8)
    text(c, "THANKS FOR LISTENING", 0, -20, 76, "#2E2A28", "mark", "center")
    text(c, "COMEON MIX · 36 tracks · mixed by Claude", 0, 50, 30, "#6E655E", "hand", "center")
    paper(c, spark_path(0, 110, 30, 8, 4.0, rot=tf * 60), "#D97757", sh=(2, 3), sh_alpha=0.3)
    c.restore()


def render_frame(f, A, arr, c):
    tv = f / FPS
    tf = tv - INTRO
    tq = math.floor(tv * 15) / 15 - INTRO
    i, ph, bb, bar_i, bph = beat_state(tf)
    e = energy_at(tf); b = float(sig_at(BASS, tf))
    decks = [deck_at(0, tf), deck_at(1, tf)]
    playing = [d for d in range(2) if decks[d]["state"] == "playing"]
    master = None
    for d in playing:
        if master is None or decks[d]["track"]["take"] > decks[master]["track"]["take"] and decks[d]["track"]["take"] <= tf:
            master = d
    if master is None and playing:
        master = playing[0]
    gA = decks[0]["fader"] if decks[0]["state"] == "playing" else 0.0
    gB = decks[1]["fader"] if decks[1]["state"] == "playing" else 0.0
    xf = gB / (gA + gB) if gA + gB > 0.05 else 0.5
    nxt = next((t for t in TRACKS if t["t_start"] > tf + 0.01), None)
    evs = [e_ for e_ in EVENTS if e_["t0"] - 0.6 <= tf <= e_["t1"] + 0.6]
    fi = int(round(tf * FPS))
    spec = SPEC[min(max(fi, 0), NMF - 1)] if 0 <= fi < NMF else np.zeros(32)
    caps = np.zeros(32)
    if 0 <= fi < NMF:
        lo = max(0, fi - 20)
        win = SPEC[lo:fi + 1]
        caps = (win - 0.025 * np.arange(len(win) - 1, -1, -1)[:, None]).max(axis=0)
    pose = robot_pose(tq, tf)
    pose.update(spec=spec, pyro=[p for p in PYRO if 0 <= tq - p[0] < 1.4],
                confetti=[q for q in CONFETTI if 0 <= tq - q[0] < 2.4], hands_up_crowd=1.0 if (b > 0.62) else 0.0)
    imp = last_event("impact", tf)
    imp_age = tf - imp["t0"] if imp else 99
    shake = (0, 0)
    if imp_age < 0.45:
        k = math.exp(-imp_age * 8)
        shake = (8 * k * math.sin(imp_age * 70), 6 * k * math.cos(imp_age * 53))
    S = dict(tf=tf, dur=DUR, events=evs, beat_pulse=math.exp(-ph * 6) if tf > 0 else 0, master_deck=master,
             master_bpm=decks[master]["bpm"] if master is not None else (85.0 if tf < 1 else TRACKS[-1]["bpm"]),
             beat_in_bar=bb, xfader=xf, next_title=(nxt["title"] if nxt else ""))
    # ---------------- left scene
    c.save(); c.translate(*shake)
    c.save(); c.clipRect(skia.Rect.MakeXYWH(-20, -20, SC.LW + 40, H + 40))
    wts = act_weights(tf)
    order = sorted(wts.items())
    first = True
    for a, w in order:
        if first:
            c.drawImage(A.backdrops[a], 0, 0)
            first = False
        else:
            c.drawImage(A.backdrops[a], 0, 0, skia.SamplingOptions(), paint("#000000", w))
    for a, w in order:
        SC.draw_lights(c, a, w, pose)
    SC.draw_speakers(c, pose)
    if pose["act"] == 4:
        SC.draw_pyro(c, pose)
    CL.draw_clawd(c, pose)
    c.drawImage(A.controller, 0, 0)
    ctrl_st = dict(beat_i=i, tf=tf, xfader=xf)
    SC.draw_controller_dynamic(c, decks, ctrl_st)
    CL.draw_clawd_arms(c, pose)
    crowd = sum(w * [0.0, 0.0, 0.9, 0.0, 1.0][a] for a, w in wts.items())
    SC.draw_crowd(c, pose, crowd)
    SC.draw_notes(c, pose, BEAT_T, energy_at)
    SC.draw_confetti(c, pose)
    pose_b = dict(pose, tf=tf, act=act_at(tf))
    SC.draw_banner(c, pose_b, ACT_T)
    dim = 0.0
    for e_ in evs:
        if e_["kind"] == "gap" and e_["t0"] <= tf <= e_["t1"] - 0.25:
            dim = 0.55
        if e_["kind"] == "brake" and e_["t0"] <= tf <= e_["t1"]:
            dim = max(dim, 0.5 * clamp((tf - e_["t0"]) / max(e_["t1"] - e_["t0"], 0.1)))
    if FINALE_T - 0.45 <= tf < FINALE_T:
        dim = 0.75
    flash = 0.0
    if pose["act"] in (2, 4) and b > 0.7 and e > 0.7 and bb == 0:
        flash = 0.12 * math.exp(-ph * 10)
    if tf >= FINALE_T and b > 0.6:
        flash = max(flash, 0.10 * math.exp(-ph * 10))
    flash = max(flash, 0.28 * math.exp(-imp_age * 7) if imp_age < 1 else 0)
    if dim > 0:
        c.drawRect(skia.Rect.MakeXYWH(-20, -20, SC.LW + 40, H + 40), paint("#120E16", dim))
    if flash > 0.005:
        c.drawRect(skia.Rect.MakeXYWH(-20, -20, SC.LW + 40, H + 40), paint("#FFFFFF", flash, blend=skia.BlendMode.kScreen))
    c.restore()
    # ---------------- right UI
    c.drawImage(A.right, 0, 0)
    UI.draw_header(c, S)
    for d in range(2):
        UI.draw_deck(c, arr, d, decks[d], S)
    UI.draw_bassswap(c, S)
    UI.draw_mixer(c, decks, S)
    UI.draw_eq(c, decks)
    UI.draw_spectrum(c, spec, caps)
    UI.draw_fxrack(c, S)
    UI.draw_timeline(c, S, TRACKS, ACTS)
    if flash > 0.005:
        c.drawRect(skia.Rect.MakeXYWH(850, 0, W - 850, H), paint("#FFFFFF", flash * 0.25))
    c.restore()
    draw_intro(c, tv)
    draw_outro(c, tf)
    c.drawImage(A.texture, 0, 0, skia.SamplingOptions(), paint("#000000", 0.55, blend=skia.BlendMode.kSoftLight))


def make_canvas():
    arr = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(arr)
    return arr, surf, surf.getCanvas()


def still(times, outdir):
    os.makedirs(outdir, exist_ok=True)
    A = Assets()
    arr, surf, c = make_canvas()
    for tv in times:
        f = int(round(tv * FPS))
        t0 = time.time()
        render_frame(f, A, arr, c)
        dt = time.time() - t0
        img = skia.Image.fromarray(arr.copy())
        data = img.encodeToData(skia.kPNG, 100)
        p = os.path.join(outdir, f"still_{tv:08.2f}.png")
        open(p, "wb").write(bytes(data))
        print(f"{p}  {dt*1000:.0f} ms", flush=True)


def encode_segment(args):
    f0, f1, path = args
    A = Assets()
    arr, surf, c = make_canvas()
    cmd = [FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-tune", "animation",
           "-pix_fmt", "yuv420p", "-threads", "2", "-g", "60", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(f0, f1):
        render_frame(f, A, arr, c)
        p.stdin.write(arr.tobytes())
    p.stdin.close(); p.wait()
    return path, f1 - f0, time.time() - t0


def mux(video, out, start=0.0, dur=None):
    cmd = [FF, "-y", "-loglevel", "error", "-i", video]
    a_start = start - INTRO
    if a_start >= 0:
        cmd += ["-ss", f"{a_start:.3f}", "-i", MIX]
        af = "apad"
    else:
        cmd += ["-i", MIX]
        ms = int(round(-a_start * 1000))
        af = f"adelay={ms}|{ms},apad"
    cmd += ["-filter_complex", f"[1:a]{af}[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
            "-b:a", "256k", "-shortest", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "still":
        still([float(x) for x in sys.argv[2:]], os.path.join(config.WORK_DIR, "stills"))
    elif mode == "clip":
        s, d, out = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        f0, f1 = int(s * FPS), int((s + d) * FPS)
        from multiprocessing import Pool
        n = 8
        bounds = np.linspace(f0, f1, n + 1).astype(int)
        segs = [(int(bounds[k]), int(bounds[k + 1]), os.path.join(config.WORK_DIR, f"clipseg_{k:02d}.mp4")) for k in range(n)]
        with Pool(n) as p:
            res = p.map(encode_segment, segs)
        lst = os.path.join(config.WORK_DIR, "clipseg.txt")
        open(lst, "w").write("".join(f"file '{r[0]}'\n" for r in res))
        tmp = os.path.join(config.WORK_DIR, "clip_noaudio.mp4")
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", tmp], check=True)
        mux(tmp, out, start=s)
        print("clip ok", out, [round(r[1] / r[2], 1) for r in res], "fps per worker")
    elif mode == "full":
        out = sys.argv[2]
        from multiprocessing import Pool
        nseg = 24
        bounds = np.linspace(0, NF, nseg + 1).astype(int)
        segs = [(int(bounds[k]), int(bounds[k + 1]), os.path.join(config.WORK_DIR, "segs", f"seg_{k:03d}.mp4")) for k in range(nseg)]
        os.makedirs(os.path.join(config.WORK_DIR, "segs"), exist_ok=True)
        t0 = time.time()
        with Pool(8) as p:
            res = []
            for r in p.imap_unordered(encode_segment, segs):
                res.append(r)
                print(f"segment done {os.path.basename(r[0])} {r[1]} frames {r[1]/r[2]:.1f} fps  [{len(res)}/{nseg}] {time.time()-t0:.0f}s", flush=True)
        lst = os.path.join(config.WORK_DIR, "segs", "list.txt")
        open(lst, "w").write("".join(f"file '{s[2]}'\n" for s in segs))
        tmp = os.path.join(config.WORK_DIR, "segs", "full_noaudio.mp4")
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", tmp], check=True)
        mux(tmp, out, start=0.0)
        print("FULL DONE", out, f"{time.time()-t0:.0f}s", flush=True)
