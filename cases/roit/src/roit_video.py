"""ROIT MIX video: the poster on the left (camera drifts to the LoL / VALORANT half of whatever is playing,
light runs along its diagonal on drops), Claude the DJ small at the bottom behind a mini booth, and a dynamic UI on
the right: only the header, a spectrum strip and the timeline are fixed - track cards slide in and out with the songs,
and an effect panel pops up for each technique while it happens, pushing the other cards around.

  roit_video.py still <video_seconds> [...]       -> work/stills_roit/*.png
  roit_video.py clip <start_s> <dur_s> <out.mp4>  -> preview with audio
  roit_video.py full <out.mp4>                    -> whole video"""
import os, sys, json, math, subprocess, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import skia
import config
from vid_common import *
import vid_clawd as CL
from vid_ui import sticker, boom, icon_ripple, icon_cloud, icon_filter, icon_roll, icon_scissors, icon_brake, icon_up, icon_play
import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
VZ = os.path.join(config.WORK_DIR, "viz_roit")
META = json.load(open(os.path.join(VZ, "meta.json")))
MAS = np.load(os.path.join(VZ, "master.npz"))
DUR = float(META["dur"])
MIXWAV = os.path.join(config.OUT_DIR, "roit_mix.wav")
POSTER = os.environ.get("ROIT_POSTER", os.path.join(config.OUT_DIR, "assets", "poster.webp"))   # not in the repo
NF = int(math.ceil((INTRO + DUR + OUTRO) * FPS))

GAME = {"LOL": "#2E8FD8", "VAL": "#FF4655", "MIX": "#D6A84E"}
GAME_D = {"LOL": "#1B5E96", "VAL": "#B8323E", "MIX": "#9C7A35"}
GAME_TAG = {"LOL": "LEAGUE OF LEGENDS", "VAL": "VALORANT", "MIX": "REMIX"}
BG = "#10162A"
CREAM, INK, MUTED = "#FBF5EA", "#2E2A28", "#7D736B"
WAVEC = [np.array([232, 114, 90]), np.array([242, 193, 78]), np.array([251, 242, 224])]

# ---------------------------------------------------------------- data
TRACKS = META["tracks"]
TID = {t["tid"]: k for k, t in enumerate(TRACKS)}
TD = {}
for t in TRACKS:
    z = np.load(os.path.join(VZ, f"track_{t['tid']}.npz"))
    TD[t["tid"]] = dict(level=z["level"].astype(np.float32), wave=z["wave"].astype(np.float32), beats=z["beats"])
    w = TD[t["tid"]]["wave"]
    TD[t["tid"]]["wnorm"] = np.percentile(w, 99.5, axis=1)[:, None] + 1e-6
    segs = []
    for a, b in t["segs"]:                                   # merge short gaps so cards do not blink
        if segs and a - segs[-1][1] < 6.0:
            segs[-1][1] = b
        else:
            segs.append([a, b])
    t["segs"] = segs
FX = META["fx"]
STEMS = META["stems"]
TEMPO = META["tempo"]
SECS = META["sections"]
BEATM = np.array(META["beats_master"], float)

_rms = MAS["rms"].astype(float)
from scipy.ndimage import uniform_filter1d
ENERGY = np.clip((uniform_filter1d(_rms, 15) + 30) / 18, 0, 1)
_low = uniform_filter1d(MAS["low"].astype(float), 4)
BASS = np.clip((_low - (np.percentile(_low, 95) - 20)) / 20, 0, 1)
_spec = MAS["spec"].astype(float)
_p5, _p99 = np.percentile(_spec, 5, axis=0), np.percentile(_spec, 99.5, axis=0)
SPEC = np.clip((_spec - _p5) / (_p99 - _p5 + 1e-9), 0, 1)
NM = len(_rms)


def sig(arr, t):
    i = int(round(t * FPS))
    return float(arr[min(max(i, 0), len(arr) - 1)]) if len(arr) else 0.0


def lvl(tid, t):
    a = TD[tid]["level"]; i = int(round(t * FPS))
    return float(a[i]) if 0 <= i < len(a) else -120.0


def master_bpm(t):
    mb = None
    ts = [x for x in TEMPO]
    # TEMPO is [(mb, bpm)]; convert via the beat list (mb index -> time)
    return None


_TM = np.array([[BEATM[min(int(m), len(BEATM) - 1), 0] if m < len(BEATM) else BEATM[-1, 0], b] for m, b in TEMPO])


def bpm_at(t):
    return float(np.interp(t, _TM[:, 0], _TM[:, 1]))


def presence_segs(segs, t, tin=0.45, tout=0.6):
    p = 0.0
    for a, b in segs:
        if a - tin <= t <= b + tout:
            u_in = clamp((t - (a - tin)) / tin)
            u_out = clamp(((b + tout) - t) / tout)
            p = max(p, min(smooth(u_in), smooth(u_out)))
    return p


def dominant(t):
    best, bl = None, -999
    for tr in TRACKS:
        l = lvl(tr["tid"], t)
        if l > bl:
            best, bl = tr, l
    return best if bl > -45 else None


def beat_state(t, tr=None):
    """felt beat of the dominant track (its own grid); falls back to the master grid."""
    if tr is not None:
        b = TD[tr["tid"]]["beats"]
        if len(b) > 2:
            i = int(np.searchsorted(b[:, 0], t, "right")) - 1
            if 0 <= i < len(b) - 1 and b[i + 1, 0] - b[i, 0] < 2.0:
                ph = (t - b[i, 0]) / (b[i + 1, 0] - b[i, 0])
                k = i
                while k > 0 and b[k, 1] < 0.5 and i - k < 4:
                    k -= 1
                return ph, (i - k) % 4, bool(b[i, 1] > 0.5)
    i = int(np.searchsorted(BEATM[:, 0], t, "right")) - 1
    if 0 <= i < len(BEATM) - 1:
        ph = (t - BEATM[i, 0]) / (BEATM[i + 1, 0] - BEATM[i, 0])
        return ph, i % 4, i % 4 == 0
    return (t * 2) % 1, int(t * 2) % 4, False


def clip_pitch(tid, t):
    ps = [st.get("pitch", 0.0) for st in STEMS if st["tid"] == tid and st["t0"] - 0.05 <= t <= st["t1"]]
    return max(ps, key=abs) if ps else 0.0


def stem_gains(tid, t):
    g = {s: -120.0 for s in ("drums", "bass", "other", "vocals")}
    any_ = False
    for st in STEMS:
        if st["tid"] == tid and st["t0"] - 0.05 <= t <= st["t1"]:
            any_ = True
            for s, ks in st["keys"].items():
                ts = [k[0] for k in ks]; vs = [k[1] for k in ks]
                g[s] = max(g[s], float(np.interp(t, ts, vs)))
    return g if any_ else None


DROPS = [e for e in FX if e["kind"] == "drop"]
CARD_FX = [e for e in FX if e["kind"] not in ("drop", "combo")]
FULL_W = ("chop", "double", "megamix")
FX_H = dict(roll=200, echo=170, freeze=170, filter=170, pitch=200, lead=180, scratch=190, jump=170, brake=180, chop=190,
            double=180, tempo=170, megamix=200, twotoone=180)
# two-column assignment for half-width effect cards (stable for the card's whole life)
_free = [-1e9, -1e9]
for e in CARD_FX:
    if e["kind"] in FULL_W:
        e["col"] = -1
        _free = [max(_free[0], e["t1"]), max(_free[1], e["t1"])]
        continue
    col = 0 if _free[0] <= _free[1] + 0.01 else 1
    if _free[col] > e["t0"] and _free[1 - col] <= e["t0"]:
        col = 1 - col
    e["col"] = col
    _free[col] = e["t1"] + 0.6

# ---------------------------------------------------------------- layout constants
LW = 860
PX, PY, PW, PH = 108, 34, 646, 808          # poster card
RX, RW = 884, 1006
DYN_Y0, DYN_Y1 = 126, 970
GAP = 14
HALF = (RW - GAP) / 2


# ---------------------------------------------------------------- static assets
def make_bg():
    s = skia.Surface(W, H); c = s.getCanvas()
    c.clear(hexc(BG))
    pts = [skia.Point(0, 0), skia.Point(LW, H)]
    sh = skia.GradientShader.MakeLinear(pts, [argb("#1C3E6E"), argb("#141A2E"), argb("#5A1A24")], [0.0, 0.5, 1.0])
    c.drawRect(skia.Rect.MakeXYWH(0, 0, LW, H), skia.Paint(Shader=sh))
    sh2 = skia.GradientShader.MakeLinear([skia.Point(LW, 0), skia.Point(W, H)], [argb("#18213A"), argb("#121726")], [0.0, 1.0])
    c.drawRect(skia.Rect.MakeXYWH(LW, 0, W - LW, H), skia.Paint(Shader=sh2))
    # faint hex grid on the right (LoL hextech) and a torn paper edge between halves
    for yy in range(0, H + 60, 52):
        for xx in range(LW, W + 60, 60):
            ox = 30 if (yy // 52) % 2 else 0
            p = skia.Path(); cx, cy = xx + ox, yy
            for k in range(7):
                a = math.radians(60 * k + 30)
                (p.moveTo if k == 0 else p.lineTo)(cx + 22 * math.cos(a), cy + 22 * math.sin(a))
            c.drawPath(p, paint("#FFFFFF", 0.025, stroke=1))
    edge = [(LW - 6, 0)]
    for y in range(0, H + 24, 24):
        edge.append((LW - 6 + 7 * h1(y, 3.3), y))
    edge += [(LW + 40, H), (LW + 40, 0)]
    c.drawPath(poly_path(edge), paint("#0B0F1D", 0.6, blur=6))
    return s.makeImageSnapshot()


def placeholder_poster(w=1122, h=1402):
    """stand-in for the user's poster: LoL blue / VALORANT red split with the same diagonal."""
    surf = skia.Surface(w, h); c = surf.getCanvas()
    c.clear(hexc("#141A2E"))
    c.drawPath(poly_path([(0, 0), (1085, 0), (0, 1250)]), paint("#1C4E86"))
    c.drawPath(poly_path([(1085, 0), (w, 0), (w, h), (0, h), (0, 1250)]), paint("#7A1E2A"))
    c.drawLine(1085, 0, 0, 1250, paint("#E9C46A", 1, stroke=10))
    text(c, "LEAGUE OF LEGENDS", 70, 200, 70, "#C8AA6E", "mark")
    text(c, "VALORANT", w - 70, h - 140, 90, "#FF4655", "mark", "right")
    text(c, "(your poster here)", w / 2, h / 2 + 20, 40, "#FBF5EA", "handb", "center", alpha=0.6)
    return surf.makeImageSnapshot()


class Assets:
    def __init__(self):
        self.bg = make_bg()
        if os.path.exists(POSTER):
            d = open(POSTER, "rb").read()
            self.poster = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(d))
        else:
            self.poster = placeholder_poster()
        self.texture = make_texture()


# ---------------------------------------------------------------- left: poster, particles, robot
def game_mix(t):
    """weights of LOL/VAL/MIX by the presence of the playing tracks (smooth in t)."""
    w = {"LOL": 0.0, "VAL": 0.0, "MIX": 0.0}
    for tr in TRACKS:
        p = presence_segs(tr["segs"], t, 1.2, 1.5)
        if p > 0:
            l = clamp((lvl(tr["tid"], t) + 45) / 30)
            w[tr["game"]] += p * (0.3 + 0.7 * l)
    s = sum(w.values())
    if s < 1e-3:
        return {"LOL": 0.5, "VAL": 0.5, "MIX": 0.0}
    return {k: v / s for k, v in w.items()}


def mixcol(gw):
    r = g = b = 0.0
    for k, v in gw.items():
        cc = hexc(GAME[k])
        r += cc.fR * v; g += cc.fG * v; b += cc.fB * v
    return skia.Color4f(r, g, b, 1.0)


def drop_age(t):
    best = 99.0
    for e in DROPS:
        if e["t0"] <= t:
            best = min(best, t - e["t0"])
    return best


def draw_poster(c, A, t, kick, gw, e):
    focus = {"LOL": (0.32, 0.30), "VAL": (0.66, 0.70), "MIX": (0.5, 0.5)}
    fx_ = sum(focus[k][0] * v for k, v in gw.items()); fy_ = sum(focus[k][1] * v for k, v in gw.items())
    zoom = 1.06 + 0.02 * math.sin(t * 0.07) + 0.006 * kick
    col = mixcol(gw)
    c.save()
    c.translate(PX + PW / 2, PY + PH / 2); c.rotate(-1.2 + 0.4 * math.sin(t * 0.05)); c.translate(-PW / 2, -PH / 2)
    # glow in the colour of the game that is playing
    gl = skia.Paint(Color4f=skia.Color4f(col.fR, col.fG, col.fB, 0.30 + 0.45 * e + 0.25 * kick), AntiAlias=True,
                    MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 26))
    c.drawRoundRect(skia.Rect.MakeXYWH(-10, -10, PW + 20, PH + 20), 18, 18, gl)
    paper(c, rrect_path(-12, -12, PW + 24, PH + 24, 10), CREAM, sh=(8, 12), sh_alpha=0.45, blur=8)
    c.save(); c.clipRect(skia.Rect.MakeXYWH(0, 0, PW, PH))
    iw, ih = A.poster.width(), A.poster.height()
    sc = max(PW / iw, PH / ih) * zoom
    vw, vh = iw * sc, ih * sc
    ox = -(vw - PW) * fx_; oy = -(vh - PH) * fy_
    c.drawImageRect(A.poster, skia.Rect.MakeXYWH(ox, oy, vw, vh), skia.SamplingOptions(skia.FilterMode.kLinear))
    # light along the poster's diagonal on every drop
    da = drop_age(t)
    if da < 1.1:
        u = ease_out(clamp(da / 0.7))
        x0, y0 = ox + 1085 * sc, oy + 0 * sc
        x1, y1 = ox + 0 * sc, oy + 1250 * sc
        px_, py_ = lerp(x0, x1, u), lerp(y0, y1, u)
        a = clamp(1.1 - da)
        for rr, al in ((90, 0.18), (40, 0.35), (14, 0.9)):
            c.drawCircle(px_, py_, rr, paint("#FFE7A6", al * a, blur=rr * 0.5, blend=skia.BlendMode.kScreen))
        c.drawLine(lerp(x0, x1, max(0, u - 0.25)), lerp(y0, y1, max(0, u - 0.25)), px_, py_,
                   paint("#FFE7A6", 0.8 * a, stroke=5, blend=skia.BlendMode.kScreen))
        c.drawRect(skia.Rect.MakeXYWH(0, 0, PW, PH), paint("#FFFFFF", 0.22 * math.exp(-da * 6), blend=skia.BlendMode.kScreen))
    c.restore()
    # tape corners
    for (x, y, r) in ((-6, 8, -38), (PW - 38, -6, 32)):
        c.save(); c.translate(x + 22, y + 10); c.rotate(r)
        c.drawRect(skia.Rect.MakeXYWH(-30, -10, 60, 20), paint("#E9DCC0", 0.8)); c.restore()
    c.restore()


def draw_particles(c, t, e, gw):
    col = mixcol(gw)
    for k in range(26):
        sp = 18 + 30 * h1(k, 1.1)
        x = (h1(k, 2.2) * LW + 15 * math.sin(t * 0.6 + k)) % LW
        y = H - ((t * sp + h1(k, 3.3) * H) % (H + 40))
        r = 1.5 + 2.5 * h1(k, 4.4)
        cc = col if k % 3 else hexc("#FFE7A6")
        c.drawCircle(x, y, r, skia.Paint(Color4f=skia.Color4f(cc.fR, cc.fG, cc.fB, 0.25 + 0.5 * e), AntiAlias=True))


# robot: CL draws in its own frame (CX=420, feet at 592); it is scaled down and parked at the bottom
RS = 0.40
ROX, ROY = 430 - RS * 420, 1004 - RS * 600


def to_rob(x, y):
    return (x - ROX) / RS, (y - ROY) / RS


JOGS = [(318, 1012), (542, 1012)]


def robot_pose(t, ph, bb, kick, e, busy, hype):
    sway = 3.0 * math.sin(math.pi * (t * 2.0)) * (0.3 + 0.7 * e)
    body_dy = 8 * math.exp(-ph * 6) * (0.4 + 0.6 * e)
    lift = 8 * (0.3 + 0.7 * e) * math.sin(math.pi * ph)
    legs = [lift, 0, lift, 0] if int(t * 4) % 2 == 0 else [0, lift, 0, lift]
    press = 10 * math.exp(-ph * 6)
    Lj, Rj = to_rob(*JOGS[0]), to_rob(*JOGS[1])
    L = (Lj[0] + 10 * math.sin(t * 3), Lj[1] + press)
    R = (Rj[0] - 10 * math.sin(t * 3), Rj[1] + press)
    if busy:
        L = (L[0] + 14 * math.sin(t * 15), L[1] + 8 * math.cos(t * 13))
        R = (R[0] + 14 * math.sin(t * 16 + 1), R[1] + 8 * math.cos(t * 12))
    if hype > 0:
        up = 200 + 22 * math.sin(t * 12)
        L = (lerp(L[0], 130, hype), lerp(L[1], up, hype)); R = (lerp(R[0], 710, hype), lerp(R[1], up, hype))
        body_dy -= 26 * hype * abs(math.sin(t * 7))
    blink = 0.12 if (t % 3.7) < 0.13 else 1.0
    return dict(tq=t, sway=sway, body_dy=body_dy, squash=1 - 0.05 * kick, legs=legs, hype=hype, kick=kick,
                eyes="happy" if hype > 0.3 else "open", blink=blink, look=0, accs=[], hands=[L, R], snap=0.0)


def draw_booth(c, t, kick, gw):
    col = mixcol(gw)
    paper(c, rrect_path(212, 990, 436, 110, 16), "#2A2C3E", sh=(4, 6), sh_alpha=0.5)
    c.drawRect(skia.Rect.MakeXYWH(212, 990, 436, 6), skia.Paint(Color4f=skia.Color4f(col.fR, col.fG, col.fB, 0.9)))
    for k, (x, y) in enumerate(JOGS):
        c.drawCircle(x, y + 22, 34, paint("#3B3E55"))
        c.save(); c.translate(x, y + 22); c.rotate(t * 200 * (1 if k else -1))
        c.drawLine(0, -30, 0, -14, paint(CREAM, 0.8, stroke=4)); c.restore()
        c.drawCircle(x, y + 22, 34, paint(CREAM, 0.25, stroke=2))
    for k in range(6):
        h_ = 8 + 24 * clamp(kick * (0.6 + 0.4 * h1(k, 9)))
        c.drawRect(skia.Rect.MakeXYWH(404 + k * 9, 1040 - h_, 6, h_), paint("#F2C14E" if k < 4 else "#FF4655", 0.9))
    text(c, "CLAUDE  ·  DJ", 430, 1072, 17, "#C9C2B8", "handb", "center")


def draw_robot(c, pose):
    c.save(); c.translate(ROX, ROY); c.scale(RS, RS)
    CL.draw_clawd(c, pose)
    CL.draw_clawd_arms(c, pose)
    c.restore()


# ---------------------------------------------------------------- right: fixed bits
def fmt(s):
    s = max(0, s)
    return f"{int(s // 60)}:{int(s % 60):02d}"


def draw_header(c, t, tr, ph, bb):
    paper(c, rrect_path(RX, 18, RW, 92, 16), CREAM, sh=(4, 6), sh_alpha=0.4)
    paper(c, spark_path(RX + 38, 64, 20, 8, 2.0, rot=t * 30), "#D97757", sh=None)
    text(c, "ROIT MIX", RX + 66, 78, 44, INK, "mark")
    text(c, "LEAGUE OF LEGENDS  ·  VALORANT", RX + 68, 100, 14, MUTED, "handb")
    text(c, "TIME", RX + 300, 46, 14, MUTED, "handb")
    text(c, f"{fmt(t)} / {fmt(DUR)}", RX + 300, 84, 30, INK, "avenir")
    bpm_m = bpm_at(t)
    bpm = (tr["bpm"] if tr and tr.get("free") else bpm_m / (tr["r"] if tr else 1.0))
    text(c, "BPM", RX + 548, 46, 14, MUTED, "handb")
    text(c, f"{bpm:.1f}", RX + 548, 86, 38, INK, "avenir")
    if tr and tr.get("free"):
        text(c, "free tempo", RX + 550, 104, 13, MUTED, "handb")
    elif tr and abs(tr["r"] - 1) > 0.01:
        text(c, f"master {bpm_m:.1f}", RX + 550, 104, 13, MUTED, "handb")
    for k in range(4):
        on = k == bb
        c.drawCircle(RX + 672 + k * 18, 72, 7 if on else 5, paint("#D97757" if on else "#D9CDBB", 1.0))
    text(c, "NOW", RX + 742, 46, 14, MUTED, "handb")
    if tr:
        text(c, tr["title"], RX + 742, 80, 24, INK, "handb", maxw=250)
        text(c, GAME_TAG[tr["game"]], RX + 742, 101, 13, GAME[tr["game"]], "handb")


def draw_spectrum(c, t, gw):
    y0, h = 900, 70
    paper(c, rrect_path(RX, y0, RW, h, 14), "#1D2440", sh=(3, 4), sh_alpha=0.4)
    fi = int(round(t * FPS))
    v = SPEC[min(max(fi, 0), NM - 1)] if 0 <= fi < NM else np.zeros(32)
    col = mixcol(gw)
    bw = (RW - 40) / 32
    for k in range(32):
        hh = 6 + (h - 20) * float(v[k])
        a = 0.55 + 0.45 * float(v[k])
        cc = col if k > 6 else hexc("#F2C14E")
        c.drawRoundRect(skia.Rect.MakeXYWH(RX + 20 + k * bw, y0 + h - 8 - hh, bw - 5, hh), 3, 3,
                        skia.Paint(Color4f=skia.Color4f(cc.fR, cc.fG, cc.fB, a), AntiAlias=True))


FX_ICON = dict(roll="#E6B84F", echo="#3F8F8A", freeze="#6FB7D6", filter="#D97757", pitch="#7B5EA7", lead="#E94F9B",
               scratch="#2E2A28", jump="#8DB46E", brake="#C8323A", chop="#FF4655", double="#F2C14E", tempo="#5C8FB0",
               megamix="#D6A84E", twotoone="#2E8FD8")


def draw_timeline(c, t):
    y0, h = 984, 78
    paper(c, rrect_path(RX, y0, RW, h, 14), CREAM, sh=(3, 4), sh_alpha=0.4)
    x0, w = RX + 18, RW - 36
    tx = lambda s: x0 + w * s / DUR
    for k, (ts, name) in enumerate(SECS):
        te = SECS[k + 1][0] if k + 1 < len(SECS) else DUR
        tid = None
        for tr in TRACKS:
            if name.startswith(tr["title"][:10]) or name.split(" - ")[0] == tr["title"] or tr["title"].startswith(name.split(" - ")[0][:8]):
                tid = tr; break
        g = tid["game"] if tid else ("VAL" if "VALORANT" in name else "LOL")
        on = ts <= t < te
        c.drawRoundRect(skia.Rect.MakeXYWH(tx(ts) + 1, y0 + 14, max(2, tx(te) - tx(ts) - 2), 26), 5, 5,
                        paint(GAME[g], 1.0 if on else 0.55))
    for e in FX:
        if e["kind"] in ("drop",):
            continue
        cc = FX_ICON.get(e["kind"], "#7D736B")
        c.drawCircle(tx(e["t0"]), y0 + 54, 4 if t < e["t0"] else 5, paint(cc, 0.9 if e["t0"] <= t else 0.45))
    px = tx(clamp(t, 0, DUR))
    c.drawLine(px, y0 + 8, px, y0 + h - 8, paint(INK, 1, stroke=3))
    c.drawCircle(px, y0 + 8, 6, paint("#D97757"))
    cur = [s for ts, s in SECS if ts <= t]
    if cur:
        text(c, cur[-1].split(" - ")[0], x0, y0 + h - 6, 14, MUTED, "handb", maxw=520)


# ---------------------------------------------------------------- cards
def card(c, x, y, w, h, p, accent, title, sub=None, tilt=0.0):
    """paper card scaled/slid in by presence p; returns False if invisible."""
    if p <= 0.01:
        return False
    e = ease_out_back(p, 1.4)
    c.save()
    c.translate(x + w / 2 + 70 * (1 - p), y + h / 2)
    c.rotate(tilt * (1 - p) + 0.0)
    c.scale(0.9 + 0.1 * e, 0.9 + 0.1 * e)
    c.translate(-w / 2, -h / 2)
    if p < 0.999:
        c.saveLayerAlpha(None, int(255 * clamp(p * 1.4)))
    paper(c, rrect_path(0, 0, w, h, 14), CREAM, sh=(4, 6), sh_alpha=0.4)
    c.drawRoundRect(skia.Rect.MakeXYWH(0, 0, 8, h), 4, 4, paint(accent))
    if title:
        text(c, title, 24, 34, 24, INK, "mark")
    if sub:
        text(c, sub, w - 18, 30, 16, MUTED, "handb", "right", maxw=w * 0.55)
    return True


def end_card(p):
    if p < 0.999:
        pass
    # balanced restores done by caller via close_card


def close_card(c, p):
    if p < 0.999:
        c.restore()
    c.restore()


def draw_wave(c, tid, t, x, y, w, h, win=4.0):
    td = TD[tid]; wv = td["wave"]; nrm = td["wnorm"]
    tr = TRACKS[TID[tid]]
    n = 200
    ts = t + (np.arange(n) / (n - 1) - 0.5) * 2 * win
    idx = np.round((ts - tr["wave_t0"]) * 100).astype(int)
    ok = (idx >= 0) & (idx < wv.shape[1])
    vals = np.zeros((3, n))
    vals[:, ok] = np.clip(wv[:, idx[ok]] / nrm, 0, 1.2)
    bw = w / n
    cy = y + h / 2
    for i in range(n):
        lo, mi, hi = vals[0, i], vals[1, i], vals[2, i]
        tot = min(1.0, (lo + mi + hi) / 1.8)
        past = ts[i] < t
        a = 1.0 if past else 0.75
        for frac, col in ((tot, WAVEC[0]), (min(tot, mi * 0.9 + hi * 0.4), WAVEC[1]), (min(tot, hi * 0.8), WAVEC[2])):
            hh = frac * (h / 2 - 2)
            if hh > 0.5:
                c.drawRect(skia.Rect.MakeXYWH(x + i * bw, cy - hh, max(1.0, bw - 0.6), 2 * hh),
                           skia.Paint(Color=skia.Color(int(col[0]), int(col[1]), int(col[2]), int(255 * a))))
    b = td["beats"]
    if len(b):
        lo_i = int(np.searchsorted(b[:, 0], t - win)); hi_i = int(np.searchsorted(b[:, 0], t + win))
        for k in range(lo_i, hi_i):
            bx = x + w * (b[k, 0] - (t - win)) / (2 * win)
            c.drawLine(bx, y + 2, bx, y + (14 if b[k, 1] > 0.5 else 6), paint(CREAM, 0.9 if b[k, 1] > 0.5 else 0.5, stroke=2))
    c.drawLine(x + w / 2, y - 4, x + w / 2, y + h + 4, paint("#FF4655", 1, stroke=2.5))


def draw_deck_card(c, tr, x, y, w, h, p, t):
    acc = GAME[tr["game"]]
    if not card(c, x, y, w, h, p, acc, None):
        return
    # badge
    c.drawCircle(42, 44, 24, paint(acc))
    text(c, {"LOL": "L", "VAL": "V", "MIX": "★"}[tr["game"]], 42, 54, 28, CREAM, "mark", "center")
    text(c, tr["title"], 78, 42, 28, INK, "mark", maxw=w * 0.5)
    text(c, f"{tr['artist']}  ·  {GAME_TAG[tr['game']]}", 80, 66, 15, MUTED, "handb", maxw=w * 0.42)
    bpm_m = bpm_at(t)
    if tr.get("free"):
        play, sub = tr["bpm"], "BPM  ·  free tempo, not synced"
    elif abs(tr["r"] - 1) > 0.01:
        play = bpm_m / tr["r"]
        sub = f"BPM  ·  1 beat = {tr['r']:g} master beats ({bpm_m:.1f})"
    else:
        play, sub = bpm_m, f"BPM  ·  original {tr['bpm']:.1f}"
    text(c, f"{play:.1f}", w - 236, 46, 30, INK, "avenir", "right")
    text(c, sub, w - 236, 66, 13, MUTED, "handb", "right")
    pc = clip_pitch(tr["tid"], t)
    if pc:
        sticker(c, w - 470, 30, f"{pc:+.0f} semitone", "#7B5EA7", 1.0, size=13, rot=-3)
    # stems pills
    g = stem_gains(tr["tid"], t)
    names = (("drums", "D"), ("bass", "B"), ("other", "S"), ("vocals", "V"))
    for k, (s, lab) in enumerate(names):
        gv = 1.0 if g is None else clamp((g[s] + 30) / 30)
        cx = w - 192 + k * 44
        c.drawRoundRect(skia.Rect.MakeXYWH(cx - 17, 24, 34, 28), 8, 8, paint(acc if gv > 0.05 else "#D9CDBB", 0.25 + 0.75 * gv))
        text(c, lab, cx, 45, 17, CREAM if gv > 0.4 else MUTED, "handb", "center")
    text(c, "STEMS", w - 192 - 17, 68, 11, MUTED, "handb")
    # level meter
    lv = clamp((lvl(tr["tid"], t) + 42) / 36)
    for k in range(10):
        on = k / 10 < lv
        c.drawRect(skia.Rect.MakeXYWH(w - 18, h - 18 - k * 9, 8, 6), paint(("#8DB46E" if k < 7 else "#F2C14E" if k < 9 else "#FF4655") if on else "#E2D8C8"))
    draw_wave(c, tr["tid"], t, 22, 82, w - 52, h - 96)
    close_card(c, p)


# ---------------------------------------------------------------- effect cards
def u_of(e, t):
    return clamp((t - e["t0"]) / max(e["t1"] - e["t0"], 1e-3))


def fx_roll(c, e, t, w, h):
    st = e["stages"]
    lab = lambda sl: {2.0: "2", 1.0: "1", 0.5: "1/2", 0.25: "1/4", 0.125: "1/8", 3.0: "2", 1.5: "1", 0.75: "1/2", 0.375: "1/4", 0.1875: "1/8"}.get(round(sl, 4), f"{sl:g}")
    n = len(st)
    cw = (w - 60) / n
    cur = None
    for k, (a, b, sl) in enumerate(st):
        x = 24 + k * cw
        on = a <= t < b; done = t >= b
        if on:
            cur = (k, a, b, sl)
        col = "#E6B84F" if on else ("#F2E3BE" if done else "#FFFFFF")
        paper(c, rrect_path(x, 52, cw - 10, 46, 10), col, sh=(2, 3) if on else None, sh_alpha=0.3)
        if on:
            c.drawRect(skia.Rect.MakeXYWH(x, 92, (cw - 10) * clamp((t - a) / (b - a)), 6), paint("#D97757"))
        text(c, lab(sl), x + (cw - 10) / 2, 84, 24, INK if (on or done) else MUTED, "avenir", "center")
    text(c, "beat loop", 24, 118, 14, MUTED, "handb")
    # spinning loop ring: one segment per repeat in the current stage
    cx, cy, r = 70, h - 42, 28
    if cur:
        k, a, b, sl = cur
        reps = max(1, int(round((b - a) / max(1e-3, (b - a) / max(1, round((st[k][1] - st[k][0]) / ((60 / bpm_at(t)) * sl)))))))
        prog = (t - a) / (b - a)
        c.drawArc(skia.Rect.MakeXYWH(cx - r, cy - r, 2 * r, 2 * r), -90, 360 * prog, False, paint("#D97757", 1, stroke=7))
    c.drawCircle(cx, cy, r, paint("#D9CDBB", 0.6, stroke=2))
    icon_roll(c, cx, cy, t * 0.5)
    # HPF meter
    if e["hp"]:
        ts = [q[0] for q in e["hp"]]; vs = [math.log(max(q[1], 1)) for q in e["hp"]]
        hz = math.exp(np.interp(t, ts, vs))
        fr = clamp(math.log(hz / 20) / math.log(4000 / 20))
        x0, y0, ww = 120, h - 52, w - 150
        text(c, f"HPF  {hz:,.0f} Hz", x0, y0 - 6, 15, INK, "handb")
        c.drawRoundRect(skia.Rect.MakeXYWH(x0, y0 + 4, ww, 12), 6, 6, paint("#E2D8C8"))
        c.drawRoundRect(skia.Rect.MakeXYWH(x0, y0 + 4, ww * fr, 12), 6, 6, paint("#D97757"))
    if e.get("echo"):
        sticker(c, 210, 26, "+ ECHO", "#3F8F8A", 1.0, size=13)


def fx_echo(c, e, t, w, h):
    d_s = e["delay"] * 60 / bpm_at(e["t0"])
    age = t - e["t0"]
    for k in range(12):
        tk = k * d_s
        if age < tk:
            break
        a = 0.6 ** k * clamp(1 - (age - tk) / 3.0)
        side = -1 if k % 2 else 1
        x = w / 2 + side * (40 + 18 * k)
        r = 18 * (0.88 ** k) + 6 * math.exp(-(age - tk) * 6)
        c.drawCircle(x, 100, r, paint("#3F8F8A", 0.15 + 0.85 * a))
        c.drawCircle(x, 100, r + 6 * (age - tk), paint("#3F8F8A", 0.5 * a * math.exp(-(age - tk) * 2), stroke=2))
    lab = f"delay {e['delay']:g} beat" + ("  =  1 Die For You beat (♩.)" if abs(e["delay"] - 1.5) < 0.01 and "Burn" in e["src"] else "")
    text(c, lab, 24, h - 22, 15, MUTED, "handb", maxw=w - 40)
    icon_ripple(c, w - 40, 30, t)


def fx_freeze(c, e, t, w, h):
    age = t - e["t0"]
    dec = clamp(1 - age / max(e["t1"] - e["t0"], 0.1))
    cx, cy = 80, h / 2 + 12
    c.save(); c.translate(cx, cy); c.rotate(age * 20)
    for k in range(6):
        c.save(); c.rotate(60 * k)
        c.drawLine(0, 0, 0, -38, paint("#6FB7D6", 1, stroke=5))
        c.drawLine(0, -22, -10, -32, paint("#6FB7D6", 1, stroke=4)); c.drawLine(0, -22, 10, -32, paint("#6FB7D6", 1, stroke=4))
        c.restore()
    c.restore()
    text(c, e.get("note", ""), 140, h / 2 + 4, 22, INK, "handb", maxw=w - 160)
    text(c, "reverb tail", 140, h / 2 + 34, 14, MUTED, "handb")
    c.drawRoundRect(skia.Rect.MakeXYWH(140, h / 2 + 44, (w - 170), 12), 6, 6, paint("#E2D8C8"))
    c.drawRoundRect(skia.Rect.MakeXYWH(140, h / 2 + 44, (w - 170) * dec, 12), 6, 6, paint("#6FB7D6"))


def fx_filter(c, e, t, w, h):
    ts = [q[0] for q in e["keys"]]; vs = [math.log(max(q[1], 1)) for q in e["keys"]]
    hz = math.exp(np.interp(t, ts, vs))
    x0, y0, ww, hh = 24, 52, w - 48, h - 86
    c.drawRoundRect(skia.Rect.MakeXYWH(x0, y0, ww, hh), 8, 8, paint("#F3EADB"))
    fx = lambda f: x0 + ww * math.log(f / 20) / math.log(1000)
    for f in (100, 1000, 10000):
        c.drawLine(fx(f), y0, fx(f), y0 + hh, paint("#D9CDBB", 1, stroke=1))
        text(c, f"{f // 1000}k" if f >= 1000 else f"{f}", fx(f), y0 + hh + 16, 12, MUTED, "handb", "center")
    p = skia.Path()
    for i in range(80):
        f = 20 * 1000 ** (i / 79)
        r = f / hz
        g = (r ** 4 / (1 + r ** 4)) if e["mode"] == "hp" else (1 / (1 + r ** 4))
        yv = y0 + hh - (hh - 8) * g ** 0.5
        (p.moveTo if i == 0 else p.lineTo)(fx(f), yv)
    p2 = skia.Path(p); p2.lineTo(x0 + ww, y0 + hh); p2.lineTo(x0, y0 + hh); p2.close()
    c.drawPath(p2, paint("#D97757", 0.25)); c.drawPath(p, paint("#D97757", 1, stroke=3))
    c.drawLine(fx(hz), y0, fx(hz), y0 + hh, paint(INK, 0.8, stroke=2))
    text(c, f"{hz:,.0f} Hz", min(fx(hz) + 6, x0 + ww - 70), y0 + 18, 16, INK, "avenir")
    icon_filter(c, w - 40, 30, t)


SEMI = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


def fx_pitch(c, e, t, w, h):
    cur = None
    for a, b, st in e["notes"]:
        if a <= t < b:
            cur = st
    base = 8   # 'Legends' sample sits on G#
    x0, y0, kw, kh = 24, 56, (w - 48) / 22, h - 110
    whites = [k for k in range(-4, 34) if SEMI[(base + k) % 12].find("#") < 0][:22]
    wx = {}
    for i, k in enumerate(whites):
        on = cur is not None and k == cur
        c.drawRect(skia.Rect.MakeXYWH(x0 + i * kw, y0, kw - 2, kh), paint("#E94F9B" if on else "#FFFFFF"))
        c.drawRect(skia.Rect.MakeXYWH(x0 + i * kw, y0, kw - 2, kh), paint("#BDB2A3", 1, stroke=1))
        wx[k] = x0 + i * kw
    for k in range(-4, 34):
        if SEMI[(base + k) % 12].find("#") >= 0 and (k - 1) in wx:
            on = cur is not None and k == cur
            c.drawRect(skia.Rect.MakeXYWH(wx[k - 1] + kw * 0.62, y0, kw * 0.7, kh * 0.6), paint("#E94F9B" if on else INK))
    if cur is not None:
        text(c, f"\"Legends\"  {SEMI[(base + cur) % 12]}", 24, h - 22, 20, "#E94F9B", "handb")
    text(c, "hot-cue melody · G#m → A", w - 24, h - 22, 14, MUTED, "handb", "right")


def fx_lead(c, e, t, w, h):
    rows = {"E": 0, "D#": 1, "C#": 2}
    x0, y0, ww, hh = 24, 54, w - 48, h - 92
    t0, t1 = e["notes"][0][0], e["notes"][-1][1]
    tx = lambda s: x0 + ww * (s - t0) / (t1 - t0)
    for name, r in rows.items():
        c.drawRect(skia.Rect.MakeXYWH(x0, y0 + r * hh / 3, ww, hh / 3 - 3), paint("#F3EADB"))
        text(c, name, x0 + 4, y0 + r * hh / 3 + hh / 6 + 6, 14, MUTED, "handb")
    for a, b, n in e["notes"]:
        r = rows[n]
        on = a <= t < b
        paper(c, rrect_path(tx(a) + 26, y0 + r * hh / 3 + 4, max(8, tx(b) - tx(a) - 4), hh / 3 - 11, 5),
              "#E94F9B" if on else "#F2A7B5", sh=(2, 2) if on else None)
    px = tx(clamp(t, t0, t1)) + 26
    c.drawLine(px, y0 - 4, px, y0 + hh, paint(INK, 1, stroke=2))
    text(c, "Way Too Long lead, two bars early", 24, h - 14, 14, MUTED, "handb")


def fx_scratch(c, e, t, w, h):
    ks = e["keys"]
    ts = [q[0] for q in ks]; ps = [q[1] for q in ks]
    pos = float(np.interp(t, ts, ps))
    cx, cy, r = 86, h / 2 + 16, 56
    c.drawCircle(cx, cy, r, paint("#2E2A28"))
    for rr in (44, 34, 24):
        c.drawCircle(cx, cy, rr, paint("#4A4440", 1, stroke=1))
    c.drawCircle(cx, cy, 14, paint("#FF4655"))
    c.save(); c.translate(cx, cy); c.rotate(pos * 300)
    c.drawLine(0, -14, 0, -r + 4, paint(CREAM, 1, stroke=4)); c.restore()
    x0, y0, ww, hh = 170, 60, w - 194, h - 100
    c.drawRoundRect(skia.Rect.MakeXYWH(x0, y0, ww, hh), 8, 8, paint("#F3EADB"))
    p = skia.Path()
    for i, (tk, pk) in enumerate(ks):
        xx = x0 + ww * (tk - ts[0]) / (ts[-1] - ts[0]); yy = y0 + hh - 6 - (hh - 12) * pk / max(ps)
        (p.moveTo if i == 0 else p.lineTo)(xx, yy)
    c.drawPath(p, paint(INK, 1, stroke=3))
    px = x0 + ww * clamp((t - ts[0]) / (ts[-1] - ts[0]))
    c.drawLine(px, y0, px, y0 + hh, paint("#FF4655", 1, stroke=2))
    text(c, f"{e['pattern'].upper()} scratch  ·  record position", x0, h - 14, 14, MUTED, "handb")


def fx_jump(c, e, t, w, h):
    u = clamp((t - e["t0"]) / 0.9)
    text(c, f"{e['a']}", 70, 108, 52, MUTED if u > 0.5 else INK, "avenir", "center")
    text(c, f"{e['b']}", w - 90, 108, 52, "#8DB46E" if u > 0.5 else MUTED, "avenir", "center")
    p = skia.Path(); p.moveTo(120, 90); p.cubicTo(200, 20, w - 220, 20, w - 140, 90)
    meas = skia.PathMeasure(p, False)
    L = meas.getLength()
    seg = skia.Path(); meas.getSegment(0, L * ease_out(u), seg, True)
    c.drawPath(seg, paint("#8DB46E", 1, stroke=6))
    if u > 0.05:
        res = meas.getPosTan(L * ease_out(u))
        pos_ = res[-2] if len(res) == 3 else res[0]
        c.drawCircle(pos_.x(), pos_.y(), 9, paint("#8DB46E"))
    text(c, "bars", w / 2, 120, 14, MUTED, "handb", "center")
    text(c, e["src"], 24, h - 18, 15, MUTED, "handb", maxw=w - 40)


def fx_brake(c, e, t, w, h):
    age = t - (e["t0"] + 0.3)
    sp = 1.0 if age < 0 else math.exp(-age * 2.5)
    ang = (t * 400) if age < 0 else (e["t0"] + 0.3) * 400 + 400 * (1 - math.exp(-age * 2.5)) / 2.5
    cx, cy, r = 86, h / 2 + 14, 54
    c.drawCircle(cx, cy, r, paint("#2E2A28"))
    c.save(); c.translate(cx, cy); c.rotate(ang); c.drawLine(0, -12, 0, -r + 4, paint(CREAM, 1, stroke=4)); c.restore()
    c.drawCircle(cx, cy, 12, paint("#C8323A"))
    x0, y0, ww, hh = 170, 60, w - 194, h - 100
    c.drawRoundRect(skia.Rect.MakeXYWH(x0, y0, ww, hh), 8, 8, paint("#F3EADB"))
    p = skia.Path()
    for i in range(60):
        uu = i / 59
        sv = 1.0 if uu < 0.25 else math.exp(-(uu - 0.25) * 6)
        (p.moveTo if i == 0 else p.lineTo)(x0 + ww * uu, y0 + 8 + (hh - 16) * (1 - sv))
    c.drawPath(p, paint("#C8323A", 1, stroke=3))
    text(c, f"speed {sp * 100:.0f}%", x0, h - 14, 15, MUTED, "handb")


def fx_chop(c, e, t, w, h):
    x0, ww = 140, w - 170
    t0, t1 = e["t0"], e["t1"] - 0.3
    tx = lambda s: x0 + ww * (s - t0) / (t1 - t0)
    rows = (("TICKING", e["T"], "#FF4655", 58), ("DIE FOR YOU", e["D"], "#B8323E", 108))
    for name, iv, col, y in rows:
        text(c, name, 24, y + 28, 15, INK, "handb")
        c.drawRoundRect(skia.Rect.MakeXYWH(x0, y, ww, 40), 6, 6, paint("#F3EADB"))
        for a, b in iv:
            on = a <= t < b
            c.drawRect(skia.Rect.MakeXYWH(tx(a) + 0.5, y + 3, max(1.5, tx(b) - tx(a) - 1), 34), paint(col, 1.0 if on else (0.55 if b <= t else 0.22)))
    px = tx(clamp(t, t0, t1))
    c.drawLine(px, 52, px, 156, paint(INK, 1, stroke=3))
    u = clamp((t - t0) / (t1 - t0))
    res = ["half bar", "1 beat", "1/2 beat", "1/4 → 1/8 beat"][min(3, int(u * 4))]
    text(c, f"Die For You kick + bass underneath  ·  now: {res}", 24, h - 12, 15, MUTED, "handb")
    icon_scissors(c, w - 40, 30, t)


def fx_double(c, e, t, w, h):
    tids = ("legends", "burn")
    for k, tid in enumerate(tids):
        tr = TRACKS[TID[tid]]
        y = 52 + k * 56
        c.drawCircle(36, y + 22, 14, paint(GAME[tr["game"]]))
        text(c, tr["title"], 58, y + 16, 15, INK, "handb", maxw=170)
        draw_wave(c, tid, t, 230, y, w - 270, 46, win=2.5)
    u = clamp((t - e["t0"]) / max(e["t1"] - e["t0"], 1))
    who = "Legends" if u < 0.5 else "Burn"
    sticker(c, w - 120, h - 24, f"LOW END: {who}", "#2E8FD8" if who == "Legends" else "#C8323A", 1.0, size=14)
    text(c, "beat-matched  ±8 ms", 24, h - 14, 14, MUTED, "handb")


def fx_tempo(c, e, t, w, h):
    x0, y0, ww, hh = 24, 54, w - 48, h - 96
    ta, tb = e["t0"] - 2, e["t1"] + 1
    bpms = [bpm_at(ta + (tb - ta) * i / 59) for i in range(60)]
    lo, hi = min(bpms) - 2, max(bpms) + 2
    c.drawRoundRect(skia.Rect.MakeXYWH(x0, y0, ww, hh), 8, 8, paint("#F3EADB"))
    p = skia.Path()
    for i, b in enumerate(bpms):
        (p.moveTo if i == 0 else p.lineTo)(x0 + ww * i / 59, y0 + hh - 6 - (hh - 12) * (b - lo) / (hi - lo))
    c.drawPath(p, paint("#5C8FB0", 1, stroke=3))
    px = x0 + ww * clamp((t - ta) / (tb - ta))
    c.drawLine(px, y0, px, y0 + hh, paint(INK, 1, stroke=2))
    text(c, f"{bpm_at(t):.1f}", w - 24, h - 14, 26, INK, "avenir", "right")
    text(c, f"{e['a']:g} → {e['b']:g}  {'ramp' if e['ramp'] else 'step'}", 24, h - 16, 15, MUTED, "handb")


def fx_megamix(c, e, t, w, h):
    hooks = e["hooks"]
    cw = (w - 48) / 4
    for k, (name, a, b, p) in enumerate(hooks):
        x = 24 + (k % 4) * cw; y = 52 + (k // 4) * 62
        on = a <= t < b; done = t >= b
        paper(c, rrect_path(x, y, cw - 10, 52, 10), "#D6A84E" if on else ("#F2E3BE" if done else "#FFFFFF"), sh=(2, 3) if on else None)
        if on:
            c.drawRect(skia.Rect.MakeXYWH(x + 4, y + 2, (cw - 18) * clamp((t - a) / (b - a)), 4), paint("#D97757"))
        text(c, name, x + 10, y + 24, 16, INK if (on or done) else MUTED, "handb", maxw=cw - 24)
        text(c, f"{p:+.0f} st" if p else "0 st", x + 10, y + 44, 13, MUTED, "handb")
    text(c, "hooks of 8 earlier songs over Last Shot's instrumental", 24, h - 10, 14, MUTED, "handb")


def fx_twotoone(c, e, t, w, h):
    bpm = bpm_at(t)
    for k, (lab, mult, col) in enumerate((("RISE  88.5", 1.5, "#2E8FD8"), ("WORLDS  175", 0.75, "#D6A84E"))):
        cx = 90 + k * (w - 200)
        beat = 60 / bpm * mult
        ph = (t % beat) / beat
        c.drawCircle(cx, 100, 42, paint("#F3EADB"))
        c.drawArc(skia.Rect.MakeXYWH(cx - 42, 58, 84, 84), -90, 360 * ph, False, paint(col, 1, stroke=8))
        c.drawCircle(cx, 100, 10 + 8 * math.exp(-ph * 6), paint(col))
        text(c, lab, cx, 168, 15, INK, "handb", "center")
    text(c, "1 : 2", w / 2, 112, 40, INK, "mark", "center")
    text(c, "RISE vocals on the Worlds theme", w / 2, 140, 13, MUTED, "handb", "center")


FX_DRAW = dict(roll=("LOOP ROLL", fx_roll), echo=("ECHO", fx_echo), freeze=("FREEZE", fx_freeze), filter=(None, fx_filter),
               pitch=("PITCH PLAY", fx_pitch), lead=("LEAD PRE-LAY", fx_lead), scratch=("SCRATCH", fx_scratch),
               jump=("BEAT JUMP", fx_jump), brake=("SLIP BRAKE", fx_brake), chop=("CHOP", fx_chop),
               double=("DOUBLE DROP  x2", fx_double), tempo=("TEMPO", fx_tempo), megamix=("MEGAMIX", fx_megamix),
               twotoone=("2 : 1 TEMPO", fx_twotoone))


def draw_fx_card(c, e, x, y, w, h, p, t):
    title, fn = FX_DRAW[e["kind"]]
    if e["kind"] == "filter":
        title = "HIGH-PASS" if e["mode"] == "hp" else "LOW-PASS"
    sub = e.get("src", "")
    if e["kind"] == "roll":
        sub = f"{e['src']} · {e.get('note', '')}"
    if not card(c, x, y, w, h, p, FX_ICON[e["kind"]], title, sub, tilt=2.0):
        return
    fn(c, e, t, w, h)
    close_card(c, p)


def fx_presence(e, t):
    a, b = e["t0"] - 0.35, e["t1"] + 0.55
    if t < a or t > b:
        return 0.0
    return min(smooth(clamp((t - a) / 0.35)), smooth(clamp((b - t) / 0.55)))


def draw_visualiser(c, x, y, w, h, t, gw):
    if h < 30:
        return
    paper(c, rrect_path(x, y, w, h, 14), "#1D2440", sh=(3, 4), sh_alpha=0.4)
    fi = int(round(t * FPS))
    v = SPEC[min(max(fi, 0), NM - 1)] if 0 <= fi < NM else np.zeros(32)
    col = mixcol(gw)
    n = 32
    bw = (w - 40) / n
    mid = y + 24 + (h - 24) / 2 if h > 160 else y + h - 10
    for k in range(n):
        val = float(v[k])
        hh = 4 + (h - 60) * val * (0.5 if h > 160 else 1.0) if h > 160 else 4 + (h - 24) * val
        a = 0.5 + 0.5 * val
        cc = col if k > 6 else hexc("#F2C14E")
        pnt = skia.Paint(Color4f=skia.Color4f(cc.fR, cc.fG, cc.fB, a), AntiAlias=True)
        if h > 160:
            c.drawRoundRect(skia.Rect.MakeXYWH(x + 20 + k * bw, mid - hh, bw - 5, 2 * hh), 3, 3, pnt)
        else:
            c.drawRoundRect(skia.Rect.MakeXYWH(x + 20 + k * bw, mid - hh, bw - 5, hh), 3, 3, pnt)
    if h > 160:
        e = sig(ENERGY, t)
        text(c, "MASTER", x + 22, y + 30, 16, "#8E96B8", "handb")
        c.drawRoundRect(skia.Rect.MakeXYWH(x + 90, y + 18, 160, 10), 5, 5, paint("#2A3256"))
        c.drawRoundRect(skia.Rect.MakeXYWH(x + 90, y + 18, 160 * e, 10), 5, 5, skia.Paint(Color4f=col, AntiAlias=True))


VIS_MIN = 76


def layout_and_draw(c, t, gw):
    decks = []
    for tr in TRACKS:
        p = presence_segs(tr["segs"], t)
        if p > 0:
            decks.append((tr, p))
    act = [(e, fx_presence(e, t)) for e in CARD_FX]
    act = [(e, p) for e, p in act if p > 0]
    area = DYN_Y1 - DYN_Y0
    res = lambda p: smooth(min(1.0, p * 1.8))                 # room opens faster than the card fades in
    def stack(deck_h):
        y = DYN_Y0
        pd = []
        for tr, p in decks:
            pd.append((tr, y, p)); y += (deck_h + GAP) * res(p)
        cols = [y, y]
        pf = []
        for e, p in act:
            hh = FX_H[e["kind"]]
            if e["col"] < 0:
                yy = max(cols); pf.append((e, RX, yy, RW, hh, p)); cols = [yy + (hh + GAP) * res(p)] * 2
            else:
                yy = cols[e["col"]]; pf.append((e, RX + e["col"] * (HALF + GAP), yy, HALF, hh, p)); cols[e["col"]] += (hh + GAP) * res(p)
        return pd, pf, max(cols)
    nd = sum(p for _, p in decks)
    pd, pf, bottom = stack(150)
    spare = DYN_Y1 - VIS_MIN - bottom
    grow = clamp(spare / 400) * 70 if nd > 0 else 0          # deck cards breathe when the panel is empty
    pd, pf, bottom = stack(150 + grow)
    sc = min(1.0, (DYN_Y1 - VIS_MIN - DYN_Y0) / max(bottom - DYN_Y0, 1))
    c.save()
    if sc < 1.0:
        c.translate(RX + RW / 2, DYN_Y0); c.scale(sc, sc); c.translate(-(RX + RW / 2), -DYN_Y0)
    for tr, yy, p in pd:
        draw_deck_card(c, tr, RX, yy, RW, 150 + grow, p, t)
    for e, x, yy, ww, hh, p in pf:
        draw_fx_card(c, e, x, yy, ww, hh, p, t)
    c.restore()
    vis_y = DYN_Y0 + (bottom - DYN_Y0) * sc
    draw_visualiser(c, RX, vis_y, RW, DYN_Y1 - vis_y, t, gw)
    return pd, sc


def draw_stickers(c, t, pos_d, sc):
    for e in DROPS:
        u = t - e["t0"]
        if 0 <= u < 1.7:
            y = DYN_Y0 + 40
            boom(c, RX + 600, DYN_Y0 + 118, u, 8 * math.sin(e["t0"]), "DROP!")
    for e in FX:
        if e["kind"] == "combo":
            u = t - e["t0"]
            if 0 <= u < e["t1"] - e["t0"]:
                u_in = clamp(u / 0.5); u_out = clamp((e["t1"] - e["t0"] - u) / 0.5)
                sticker(c, RX + RW - 250, DYN_Y0 + 176, f"COMBO {e['n']} :  {e['label']}", "#D97757", u_in, u_out, rot=-3, size=22)


# ---------------------------------------------------------------- intro / outro
def draw_intro(c, tv):
    if tv > 3.6:
        return
    u_in = ease_out_back(clamp(tv / 0.7), 1.8)
    u_out = clamp((tv - 2.7) / 0.8)
    c.save(); c.translate(W / 2, H / 2 - 40 - 700 * (u_out ** 2)); c.scale(u_in, u_in); c.rotate(-2 + 4 * u_out)
    paper(c, rrect_path(-470, -170, 940, 340, 30), CREAM, sh=(8, 12), sh_alpha=0.45, blur=8)
    paper(c, spark_path(-360, -60, 52, 8, 4.0, rot=tv * 40), "#D97757", sh=(3, 4), sh_alpha=0.3)
    text(c, "ROIT MIX", 40, -30, 110, INK, "mark", "center")
    text(c, "League of Legends  ·  VALORANT  ·  13 tracks  ·  " + fmt(DUR), 0, 50, 30, "#6E655E", "hand", "center")
    text(c, "mixed by Claude  ♪", 0, 110, 28, "#D97757", "handb", "center")
    c.restore()


def draw_outro(c, t):
    u = t - DUR
    if u < 0:
        return
    s = ease_out_back(clamp(u / 0.8), 1.8)
    c.save(); c.translate(W / 2, H / 2 - 40); c.scale(s, s)
    paper(c, rrect_path(-480, -160, 960, 320, 30), CREAM, sh=(8, 12), sh_alpha=0.45, blur=8)
    text(c, "THANKS FOR LISTENING", 0, -20, 76, INK, "mark", "center")
    text(c, "ROIT MIX  ·  League of Legends  ·  VALORANT  ·  mixed by Claude", 0, 50, 28, "#6E655E", "hand", "center")
    paper(c, spark_path(0, 110, 30, 8, 4.0, rot=t * 60), "#D97757", sh=(2, 3), sh_alpha=0.3)
    c.restore()


# ---------------------------------------------------------------- frame
def render_frame(f, A, c):
    tv = f / FPS
    t = tv - INTRO
    tr = dominant(t)
    ph, bb, isbar = beat_state(t, tr)
    e = sig(ENERGY, t); b = sig(BASS, t)
    kick = math.exp(-ph * 5.5) * max(b, 0.25 * e) if 0 <= t <= DUR else 0.0
    gw = game_mix(t)
    da = drop_age(t)
    hype = clamp(1.6 - da) if da < 1.6 else 0.0
    busy = any(x["kind"] in ("roll", "scratch", "brake", "chop", "pitch") and x["t0"] <= t <= x["t1"] for x in FX)
    c.drawImage(A.bg, 0, 0)
    # left
    c.save(); c.clipRect(skia.Rect.MakeXYWH(0, 0, LW, H))
    col = mixcol(gw)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, LW, H), skia.Paint(Color4f=skia.Color4f(col.fR, col.fG, col.fB, 0.10 + 0.08 * e)))
    draw_particles(c, t, e, gw)
    draw_poster(c, A, t, kick, gw, e)
    pose = robot_pose(t, ph, bb, kick, e, busy, hype)
    draw_robot(c, pose)
    draw_booth(c, t, kick, gw)
    c.restore()
    # right
    draw_header(c, t, tr, ph, bb)
    pos_d, sc = layout_and_draw(c, t, gw)
    draw_timeline(c, t)
    draw_stickers(c, t, pos_d, sc)
    draw_intro(c, tv)
    draw_outro(c, t)
    c.drawImage(A.texture, 0, 0, skia.SamplingOptions(), paint("#000000", 0.35, blend=skia.BlendMode.kSoftLight))


def make_canvas():
    arr = np.zeros((H, W, 4), np.uint8)
    surf = skia.Surface(arr)
    return arr, surf, surf.getCanvas()


def still(times, outdir):
    os.makedirs(outdir, exist_ok=True)
    A = Assets(); arr, surf, c = make_canvas()
    for tv in times:
        t0 = time.time()
        render_frame(int(round(tv * FPS)), A, c)
        dt = time.time() - t0
        p = os.path.join(outdir, f"still_{tv:08.2f}.png")
        open(p, "wb").write(bytes(skia.Image.fromarray(arr.copy()).encodeToData(skia.kPNG, 100)))
        print(f"{p}  {dt * 1000:.0f} ms", flush=True)


def encode_segment(args):
    f0, f1, path = args
    A = Assets(); arr, surf, c = make_canvas()
    cmd = [FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "2", "-g", "60", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(f0, f1):
        render_frame(f, A, c)
        p.stdin.write(arr.tobytes())
    p.stdin.close(); p.wait()
    return path, f1 - f0, time.time() - t0


def mux(video, out, start=0.0):
    cmd = [FF, "-y", "-loglevel", "error", "-i", video]
    a_start = start - INTRO
    if a_start >= 0:
        cmd += ["-ss", f"{a_start:.3f}", "-i", MIXWAV]; af = "apad"
    else:
        ms = int(round(-a_start * 1000)); cmd += ["-i", MIXWAV]; af = f"adelay={ms}|{ms},apad"
    cmd += ["-filter_complex", f"[1:a]{af}[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
            "-shortest", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)


def run_segments(f0, f1, nseg, tag):
    from multiprocessing import get_context
    d = os.path.join(config.WORK_DIR, "vsegs_" + tag); os.makedirs(d, exist_ok=True)
    bounds = np.linspace(f0, f1, nseg + 1).astype(int)
    segs = [(int(bounds[k]), int(bounds[k + 1]), os.path.join(d, f"seg_{k:03d}.mp4")) for k in range(nseg)]
    t0 = time.time(); done = 0
    with get_context("spawn").Pool(8) as p:
        for r in p.imap_unordered(encode_segment, segs):
            done += 1
            print(f"  segment {os.path.basename(r[0])} {r[1]} frames {r[1] / r[2]:.1f} fps  [{done}/{nseg}] {time.time() - t0:.0f}s", flush=True)
    lst = os.path.join(d, "list.txt")
    open(lst, "w").write("".join(f"file '{s[2]}'\n" for s in segs))
    tmp = os.path.join(d, "noaudio.mp4")
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", tmp], check=True)
    return tmp


def smoke():
    """render one frame at the start, middle and end of every effect, and every 20 s of the set."""
    A = Assets(); arr, surf, c = make_canvas()
    ts = [x for e in FX for x in (e["t0"] + 0.05, (e["t0"] + e["t1"]) / 2, e["t1"] - 0.05)] + list(np.arange(-2.5, DUR + 3.5, 20.0))
    t0 = time.time()
    for t in ts:
        render_frame(int(round((t + INTRO) * FPS)), A, c)
    print(f"smoke ok: {len(ts)} frames, {(time.time() - t0) / len(ts) * 1000:.0f} ms/frame")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "smoke":
        smoke()
    if mode == "still":
        still([float(x) for x in sys.argv[2:]], os.path.join(config.WORK_DIR, "stills_roit"))
    elif mode == "clip":
        s, d, out = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        tmp = run_segments(int(s * FPS), int((s + d) * FPS), 8, "clip")
        mux(tmp, out, start=s); print("clip ok", out)
    elif mode == "full":
        out = sys.argv[2]
        t0 = time.time()
        tmp = run_segments(0, NF, 32, "full")
        mux(tmp, out, start=0.0); print("FULL DONE", out, f"{time.time() - t0:.0f}s")
