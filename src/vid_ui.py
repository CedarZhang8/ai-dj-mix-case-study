"""Right half: DJ-software UI (dual decks w/ loading, cue flags, EQ-aware waveforms, FX stickers),
mixer simulation, EQ response curves, spectrum, FX rack, set timeline."""
import math, colorsys
import numpy as np
import skia
from vid_common import *

RX = 860
RW = 1030
DECK_Y = [102, 386]
LANE_X, LANE_W = 880, 990
LANE_H = 128
OV_H = 30
BEATS_BEFORE, BEATS_SPAN = 6.0, 17.0
PH_COL = int(LANE_W * BEATS_BEFORE / BEATS_SPAN)
CARDS = dict(header=(860, 16, 1030, 76), deckA=(860, 102, 1030, 272), deckB=(860, 386, 1030, 272),
             mixer=(860, 670, 372, 330), eq=(1244, 670, 318, 222), spec=(1572, 670, 318, 222),
             fx=(1244, 902, 646, 98), timeline=(860, 1010, 1030, 58))


def rgb(h):
    h = h.lstrip("#"); return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], np.float32)


C_INK = rgb("#2E2A28"); C_LOW = rgb(WAVE["low"]); C_MID = rgb(WAVE["mid"]); C_HIGH = rgb(WAVE["high"])
C_GHOST = rgb("#8A817A")


def camelot_color(cam):
    n = int(cam[:-1])
    r, g, b = colorsys.hsv_to_rgb(((n - 1) / 12 + 0.02) % 1, 0.45 if cam[-1] == "A" else 0.32, 0.88)
    return "#%02X%02X%02X" % (int(r * 255), int(g * 255), int(b * 255))


def fmt_time(s):
    s = max(0, s)
    return f"{int(s // 60)}:{int(s % 60):02d}"


# ------------------------------------------------------------------ static base
def make_right_base():
    s = skia.Surface(W, H)
    c = s.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    pts = [(W, 0), (W, H)]
    y = H
    i = 0
    while y > 0:
        pts.append((838 + 10 * h1(i, 77), y))
        y -= 14 + 10 * h1(i, 78); i += 1
    pts.append((840, 0))
    edge = poly_path(pts)
    c.save(); c.translate(-6, 0); c.drawPath(edge, paint("#2E2A28", 0.35, blur=6)); c.restore()
    c.drawPath(edge, paint("#EFE4D2"))
    for name, (x, y_, w, h) in CARDS.items():
        dark = name == "timeline"
        paper(c, rrect_path(x, y_, w, h, 16), "#2E2A28" if dark else "#FBF5EA", sh=(3, 5), sh_alpha=0.22, blur=4)
    for d in range(2):
        y0 = DECK_Y[d]
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(LANE_X - 2, y0 + 72 - 2, LANE_W + 4, OV_H + 4), 8, 8), paint("#2E2A28"))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(LANE_X - 2, y0 + 108 - 2, LANE_W + 4, LANE_H + 4), 10, 10), paint("#2E2A28"))
    text(c, "MIXER", 880, 698, 20, "#2E2A28", "handb")
    text(c, "EQ CURVE", 1262, 698, 20, "#2E2A28", "handb")
    text(c, "SPECTRUM", 1590, 698, 20, "#2E2A28", "handb")
    text(c, "FX RACK", 1262, 928, 20, "#2E2A28", "handb")
    # EQ plot grid
    x0, x1, y0, y1 = 1262, 1546, 712, 860
    for f, lab in ((100, "100"), (1000, "1k"), (10000, "10k")):
        x = x0 + (math.log10(f) - math.log10(20)) / 3 * (x1 - x0)
        c.drawLine(x, y0, x, y1, paint("#2E2A28", 0.12, stroke=1))
        text(c, lab, x, 880, 12, "#6E655E", "round", "center")
    for db in (0, -12, -24):
        y = y0 + (6 - db) / 42 * (y1 - y0)
        c.drawLine(x0, y, x1, y, paint("#2E2A28", 0.25 if db == 0 else 0.1, stroke=1))
        text(c, f"{db}", x0 - 4, y + 4, 10, "#6E655E", "round", "right")
    c.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), paint("#2E2A28", 0.4, stroke=1.2))
    # mixer labels
    for d, (xk, xf) in enumerate(((912, 1012), (1180, 1080))):
        for k, (nm, yy) in enumerate((("HI", 736), ("MID", 784), ("LOW", 832), ("FILT", 886))):
            text(c, nm, xk + (-26 if d == 0 else 26), yy + 4, 11, "#6E655E", "round", "right" if d == 0 else "left")
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(xf - 5, 724, 10, 180), 5, 5), paint("#2E2A28"))
        for k in range(0, 9):
            yy = 724 + k * 22.5
            c.drawLine(xf - 16, yy, xf - 9, yy, paint("#2E2A28", 0.4, stroke=1.2))
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(986, 954, 120, 10), 5, 5), paint("#2E2A28"))
    text(c, "A", 972, 965, 16, DECK[0], "handb", "center")
    text(c, "B", 1120, 965, 16, DECK[1], "handb", "center")
    text(c, "X-FADER", 1046, 990, 11, "#6E655E", "round", "center")
    return s.makeImageSnapshot()


# ------------------------------------------------------------------ waveform raster (numpy, in-place)
_ROWS = {}


def raster_wave(arr, x0, y0, w, h, tot, mid, hi, ghost, dim_cols=None, reveal=None, alpha=1.0):
    """tot/mid/hi/ghost: per-column heights (0..1 of half-height). Draws centred symmetric layers."""
    key = (h,)
    if key not in _ROWS:
        cy = (h - 1) / 2
        _ROWS[key] = np.abs(np.arange(h, dtype=np.float32) - cy)[:, None]
    dy = _ROWS[key]
    half = h / 2 - 2
    reg = arr[y0:y0 + h, x0:x0 + w, :3].astype(np.float32)
    def layer(hh, col, a):
        cov = np.clip(hh[None, :] * half - dy + 0.5, 0, 1) * a
        if reveal is not None:
            cov = cov * reveal[None, :]
        return cov[..., None], col
    out = reg
    for hh, col, a in ((ghost, C_GHOST, 0.35), (tot, C_LOW, 1.0), (mid, C_MID, 1.0), (hi, C_HIGH, 1.0)):
        cov, col = layer(hh, col, a * alpha)
        out = out * (1 - cov) + col[None, None, :] * cov
    if dim_cols is not None:
        out[:, :dim_cols] *= 0.55
    arr[y0:y0 + h, x0:x0 + w, :3] = np.clip(out, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ stickers & icons
def sticker(c, x, y, label, color, u_in, u_out=1.0, rot=0.0, size=18, tcol="#FBF5EA", icon=None, t=0.0):
    s = ease_out_back(u_in, 2.4) * (1 - ease_out(1 - u_out) if u_out < 1 else 1)
    if s <= 0.02:
        return
    f = font("handb", size)
    w = f.measureText(label) + (30 if icon else 0) + 26
    h = size + 18
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(s, s)
    paper(c, rrect_path(-w / 2, -h / 2, w, h, 10), color, sh=(3, 4), sh_alpha=0.35)
    c.drawRect(skia.Rect.MakeXYWH(-16, -h / 2 - 7, 32, 13), paint("#E9DCC0", 0.75))
    tx = -w / 2 + 13 + (30 if icon else 0)
    text(c, label, tx, size * 0.36, size, tcol, "handb")
    if icon:
        icon(c, -w / 2 + 26, 0, t)
    c.restore()


def icon_ripple(c, x, y, t):
    for k in range(3):
        r = 4 + ((t * 1.5 + k / 3) % 1) * 11
        c.drawCircle(x, y, r, paint("#FBF5EA", 1 - ((t * 1.5 + k / 3) % 1), stroke=2))


def icon_cloud(c, x, y, t):
    for dx, dy, r in ((-6, 2, 6), (0, -3, 7), (7, 2, 6)):
        c.drawCircle(x + dx, y + dy, r * (1 + 0.1 * math.sin(t * 6)), paint("#FBF5EA"))


def icon_filter(c, x, y, t):
    p = skia.Path(); p.moveTo(x - 11, y + 8); p.quadTo(x - 4, y + 8, x - 1, y - 6); p.lineTo(x + 11, y - 6)
    c.drawPath(p, paint("#FBF5EA", 1, stroke=2.5))


def icon_roll(c, x, y, t):
    c.save(); c.translate(x, y); c.rotate(t * 720)
    c.drawArc(skia.Rect.MakeXYWH(-9, -9, 18, 18), 20, 280, False, paint("#FBF5EA", 1, stroke=3))
    c.drawPath(poly_path([(8, -8), (12, 0), (3, -1)]), paint("#FBF5EA"))
    c.restore()


def icon_scissors(c, x, y, t):
    a = 18 * abs(math.sin(t * 12))
    for sg in (-1, 1):
        c.save(); c.translate(x, y); c.rotate(sg * a)
        c.drawLine(-10, 0, 10, 0, paint("#FBF5EA", 1, stroke=3))
        c.drawCircle(-12, sg * 4, 4, paint("#FBF5EA", 1, stroke=2))
        c.restore()


def icon_up(c, x, y, t):
    k = (t * 2) % 1
    c.drawPath(poly_path([(x, y - 10 - 3 * k), (x + 8, y), (x + 3, y), (x + 3, y + 9), (x - 3, y + 9), (x - 3, y), (x - 8, y)]),
               paint("#FBF5EA"))


def icon_brake(c, x, y, t):
    c.save(); c.translate(x, y); c.rotate(360 * (1 - math.exp(-t * 2)) * 2)
    c.drawCircle(0, 0, 10, paint("#FBF5EA", 1, stroke=2.5)); c.drawLine(0, 0, 0, -9, paint("#FBF5EA", 1, stroke=2.5))
    c.restore()


def icon_play(c, x, y, t):
    c.drawPath(poly_path([(x - 6, y - 8), (x - 6, y + 8), (x + 8, y)]), paint("#FBF5EA"))


def icon_eject(c, x, y, t):
    c.drawPath(poly_path([(x - 8, y + 1), (x + 8, y + 1), (x, y - 9)]), paint("#FBF5EA"))
    c.drawRect(skia.Rect.MakeXYWH(x - 8, y + 4, 16, 4), paint("#FBF5EA"))


def boom(c, x, y, u, rot, label="BOOM!"):
    s = ease_out_back(clamp(u / 0.25), 3.0) * (1 if u < 1.2 else clamp(1 - (u - 1.2) / 0.5))
    if s <= 0.02:
        return
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(s, s)
    paper(c, star_path(0, 0, 92, 58, 12), "#F2C14E", sh=(4, 6), sh_alpha=0.35)
    paper(c, star_path(0, 0, 72, 46, 12, rot=-75), "#E8483B", sh=None)
    text(c, label, 0, 14, 38, "#FBF5EA", "mark", "center")
    c.restore()


FX_STYLE = {
    "echo": ("ECHO ¾", "#3F8F8A", icon_ripple), "echoverb": ("ECHO + VERB", "#7B5EA7", icon_ripple),
    "reverb": ("REVERB", "#5C8FB0", icon_cloud), "wash": ("REVERB WASH", "#5C8FB0", icon_cloud),
    "hpf": ("HPF", "#D97757", icon_filter), "lpf": ("LPF OPEN", "#8DB46E", icon_filter),
    "roll": ("LOOP ROLL", "#E6B84F", icon_roll), "gap": ("CUT!", "#2E2A28", icon_scissors),
    "brake": ("VINYL BRAKE", "#C8323A", icon_brake), "riser": ("RISER", "#E94F9B", icon_up),
    "play": ("PLAY", "#5BBF6A", icon_play), "eject": ("EJECT", "#6E655E", icon_eject),
}


# ------------------------------------------------------------------ deck panel
def draw_deck(c, arr, d, D, S):
    """D: deck state dict; S: global frame state."""
    y0 = DECK_Y[d]
    tf = S["tf"]
    col = DECK[d]
    tr = D.get("track")
    playing = D["state"] == "playing"
    # badge
    ring = 1 + 0.15 * S["beat_pulse"] if playing else 1
    c.drawCircle(RX + 40, y0 + 40, 25 * ring, paint(col, 0.25))
    paper(c, circle_path(RX + 40, y0 + 40, 22), col, sh=(2, 3), sh_alpha=0.3)
    text(c, "AB"[d], RX + 40, y0 + 50, 28, "#FBF5EA", "mark", "center")
    if tr is None or D["state"] == "empty":
        text(c, "— deck empty · waiting for the next record —", RX + 80, y0 + 48, 22, "#9A918A", "hand")
        for k in range(0, LANE_W, 24):
            c.drawLine(LANE_X + k, y0 + 108 + LANE_H / 2, LANE_X + k + 12, y0 + 108 + LANE_H / 2, paint("#6E655E", 0.6, stroke=2))
        return
    st = D["state"]
    ej = D.get("eject_u", 0.0)
    alpha = 1 - ej
    # title block (slides in during loading)
    slide = 0.0
    if st == "loading":
        slide = (1 - ease_out_back(clamp(D["progress"] / 0.35), 1.6)) * 600
    c.save(); c.translate(slide, 0)
    text(c, tr["title"], RX + 76, y0 + 37, 26, "#2E2A28", "handb", maxw=560, alpha=alpha)
    text(c, tr["artist"], RX + 76, y0 + 62, 17, "#6E655E", "hand", maxw=560, alpha=alpha)
    c.restore()
    prog = D.get("progress", 1.0)
    # key badge + BPM + time
    kx = RX + RW - 330
    if st != "loading" or prog > 0.7:
        sc = ease_out_back(clamp((prog - 0.7) / 0.2), 3) if st == "loading" else 1
        c.save(); c.translate(kx, y0 + 40); c.scale(sc, sc)
        paper(c, circle_path(0, 0, 21), camelot_color(tr["camelot"]), sh=(2, 3), sh_alpha=0.3)
        text(c, tr["camelot"], 0, 6, 16, "#2E2A28", "round", "center")
        c.restore()
        text(c, tr["key"], kx, y0 + 76, 11, "#6E655E", "round", "center")
    bpm = D.get("bpm", tr["bpm"])
    if st == "loading":
        bpm = tr["bpm"] * clamp((prog - 0.3) / 0.5) if prog > 0.3 else 0.0
    text(c, f"{bpm:5.1f}", RX + RW - 160, y0 + 46, 34, "#2E2A28", "round", "right")
    pitch = (D.get("bpm", tr["bpm"]) / tr["bpm"] - 1) * 100 if st == "playing" else 0.0
    text(c, f"BPM  {pitch:+.1f}%", RX + RW - 160, y0 + 66, 13, col, "round", "right")
    if st == "playing":
        rem = tr["t_end"] - tf
    else:
        rem = tr["t_end"] - tr["t_start"]
    text(c, "-" + fmt_time(rem), RX + RW - 24, y0 + 46, 26, "#2E2A28", "round", "right")
    text(c, "REMAIN", RX + RW - 24, y0 + 66, 11, "#6E655E", "round", "right")
    # ---------------- overview lane
    ov = D["ov"]  # (3, n)
    n = ov.shape[1]
    idx = np.minimum((np.arange(LANE_W) * n / LANE_W).astype(int), n - 1)
    tot = ov[0][idx] * 1.1
    mid = ov[1][idx]
    hi = ov[2][idx] * 0.8
    dur = tr["dur"]
    src = D["src"]
    pos_col = int(clamp(src / dur) * LANE_W)
    reveal = None
    if st == "loading":
        reveal = (np.arange(LANE_W) < prog * 1.25 * LANE_W).astype(np.float32)
    oy = y0 + 72
    # mix region highlight
    a_col = int(clamp(tr["src_start"] / dur) * LANE_W); b_col = int(clamp(tr["src_end"] / dur) * LANE_W)
    c.drawRect(skia.Rect.MakeXYWH(LANE_X + a_col, oy, max(b_col - a_col, 1), OV_H), paint(col, 0.30 * alpha))
    raster_wave(arr, LANE_X, oy, LANE_W, OV_H, tot, mid, hi, tot * 0, dim_cols=pos_col if st == "playing" else None,
                reveal=reveal, alpha=alpha)
    if st != "loading":
        for lab, tcue, cc in (("IN", tr["src_start"], "#5BBF6A"), ("DROP", tr["src_drop"], col), ("OUT", tr["src_end"], "#E8483B")):
            x = LANE_X + clamp(tcue / dur) * LANE_W
            c.drawPath(poly_path([(x - 6, oy + 1), (x + 6, oy + 1), (x, oy + 10)]), paint(cc, alpha))
            c.drawLine(x, oy + 1, x, oy + OV_H - 1, paint(cc, 0.6 * alpha, stroke=1.5))
        x = LANE_X + pos_col
        c.drawLine(x, oy - 2, x, oy + OV_H + 2, paint("#FBF5EA", alpha, stroke=2.5))
    # ---------------- main lane
    ly = y0 + 108
    if st == "loading":
        raster_wave(arr, LANE_X, ly, LANE_W, LANE_H, *(np.zeros(LANE_W, np.float32),) * 4)
        text(c, "LOADING" + "." * (int(tf * 4) % 4), LANE_X + LANE_W / 2, ly + 56, 30, "#FBF5EA", "handb", "center")
        txt = "analyzing beat grid" if prog < 0.5 else "detecting key" if prog < 0.8 else "ready!"
        text(c, txt, LANE_X + LANE_W / 2, ly + 84, 16, "#B9AFA5", "hand", "center")
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(LANE_X + 300, ly + 98, 390, 10), 5, 5), paint("#5A534D"))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(LANE_X + 300, ly + 98, 390 * clamp(prog), 10), 5, 5), paint(col))
        # flying track card
        u = clamp(prog / 0.45)
        cx = lerp(RX + RW + 140, LANE_X + 140, ease_out(u)); cy = lerp(y0 - 30, ly + 64, ease_out(u))
        if u < 1:
            c.save(); c.translate(cx, cy); c.rotate(-12 * (1 - u))
            paper(c, rrect_path(-62, -62, 124, 124, 10), col, sh=(4, 6), sh_alpha=0.35)
            c.drawCircle(0, 0, 40, paint("#2E2A28")); c.drawCircle(0, 0, 13, paint("#FBF5EA"))
            c.restore()
    else:
        P = tr["P"]
        nb_now = (src - tr["bar0"]) / P
        offs = -BEATS_BEFORE + BEATS_SPAN * (np.arange(LANE_W) / LANE_W)
        s_col = src + offs * P
        W_ = D["W"]
        ii = np.clip((s_col * 200).astype(int), 0, W_.shape[1] - 1)
        valid = ((s_col >= 0) & (s_col < dur)).astype(np.float32)
        L, M, Hh = (W_[0, ii].astype(np.float32), W_[1, ii].astype(np.float32), W_[2, ii].astype(np.float32))
        yy = (s_col - tr["bar0"]) / (4 * P)
        gl, gm, gh, gf = D["gain_fn"](yy)
        ghost = np.maximum(np.maximum(L * 1.15, M), Hh * 0.8) * valid
        tot = gl * L * gf * valid * 1.15
        mid = gm * M * gf * valid
        hi = gh * Hh * gf * valid * 0.8
        sl = 0.0
        if st == "ejecting":
            sl = ej
        raster_wave(arr, LANE_X, ly, LANE_W, LANE_H, np.minimum(tot, 1.05), np.minimum(mid, 1.05),
                    np.minimum(hi, 1.05), np.minimum(ghost, 1.05), dim_cols=PH_COL, alpha=1 - sl)
        # beat grid
        k0 = math.ceil(nb_now - BEATS_BEFORE); k1 = math.floor(nb_now - BEATS_BEFORE + BEATS_SPAN)
        for k in range(k0, k1 + 1):
            x = LANE_X + (k - nb_now + BEATS_BEFORE) / BEATS_SPAN * LANE_W
            if k % 32 == 0:
                c.drawLine(x, ly, x, ly + LANE_H, paint("#F2C14E", 0.55 * alpha, stroke=2))
                text(c, f"{k // 4}", x + 4, ly + 14, 11, "#F2C14E", "round", alpha=alpha)
            elif k % 4 == 0:
                c.drawLine(x, ly, x, ly + LANE_H, paint("#FBF5EA", 0.35 * alpha, stroke=1.5))
            else:
                c.drawLine(x, ly + LANE_H * 0.42, x, ly + LANE_H * 0.58, paint("#FBF5EA", 0.25 * alpha, stroke=1))
        for lab, tcue, cc in (("IN", tr["src_start"], "#5BBF6A"), ("DROP", tr["src_drop"], col), ("OUT", tr["src_end"], "#E8483B")):
            bx = (tcue - src) / P
            if -BEATS_BEFORE <= bx <= BEATS_SPAN - BEATS_BEFORE:
                x = LANE_X + (bx + BEATS_BEFORE) / BEATS_SPAN * LANE_W
                c.drawLine(x, ly, x, ly + LANE_H, paint(cc, 0.9 * alpha, stroke=2.5))
                paper(c, rrect_path(x, ly + LANE_H - 22, 46, 18, 4), cc, sh=None)
                text(c, lab, x + 23, ly + LANE_H - 8, 11, "#FBF5EA", "round", "center")
        phx = LANE_X + PH_COL
        pulse = S["beat_pulse"] if playing else 0
        c.drawLine(phx, ly - 4, phx, ly + LANE_H + 4, paint("#FBF5EA", 0.35 * pulse, stroke=9))
        c.drawLine(phx, ly - 4, phx, ly + LANE_H + 4, paint("#FBF5EA", 1, stroke=3))
        c.drawPath(poly_path([(phx - 8, ly - 6), (phx + 8, ly - 6), (phx, ly + 4)]), paint("#FBF5EA"))
        c.drawPath(poly_path([(phx - 8, ly + LANE_H + 6), (phx + 8, ly + LANE_H + 6), (phx, ly + LANE_H - 4)]), paint("#FBF5EA"))
    # ---------------- status chips
    cy = y0 + 252
    chips = []
    if st == "playing":
        chips.append(("SYNC", "#3F8F8A" if not tr["native"] else "#6E655E"))
        if S["master_deck"] == d:
            chips.append(("MASTER", "#D97757"))
        chips.append(("▶ PLAYING", "#5BBF6A"))
        if D["low"] < 0.15:
            chips.append(("LOW KILL", "#E8483B"))
        if D["hp"] > 25:
            chips.append((f"HPF {int(D['hp'])} Hz", "#D97757"))
        if D["lp"] < 19000:
            chips.append((f"LPF {int(D['lp'])} Hz", "#8DB46E"))
        if D["fader"] < 0.9:
            chips.append((f"FADER {20 * math.log10(max(D['fader'], 1e-4)):.0f} dB", "#7B5EA7"))
    elif st == "ready":
        chips.append(("CUED @ IN", "#E6B84F")); chips.append(("SYNC", "#3F8F8A"))
    elif st == "loading":
        chips.append((f"LOADING {int(prog * 100)}%", "#E94F9B"))
    elif st == "ejecting":
        chips.append(("EJECT", "#6E655E"))
    x = LANE_X
    for lab, cc in chips:
        f = font("round", 13)
        w = f.measureText(lab) + 22
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, cy - 12, w, 22), 11, 11), paint(cc))
        text(c, lab, x + w / 2, cy + 4, 13, "#FBF5EA", "round", "center")
        x += w + 8
    # ---------------- FX stickers on this deck
    draw_deck_fx(c, d, D, S, ly)


def draw_deck_fx(c, d, D, S, ly):
    tf = S["tf"]
    phx = LANE_X + PH_COL
    slots = 0
    tr = D.get("track")
    bpm = D.get("bpm", 128)
    def t2x(t):
        return phx + (t - tf) * bpm / 60 / BEATS_SPAN * LANE_W
    for ev in S["events"]:
        if ev["deck"] != d or ev["kind"] in ("load", "bassswap"):
            continue
        k = ev["kind"]
        t0, t1 = ev["t0"], ev["t1"]
        if not (t0 - 0.05 <= tf <= t1 + 0.35):
            continue
        u_in = clamp((tf - t0) / 0.3)
        u_out = clamp((t1 + 0.35 - tf) / 0.35)
        if k == "impact":
            boom(c, phx + 90, ly + 40, tf - t0, -8 + 16 * h1(t0))
            a = 0.35 * math.exp(-(tf - t0) * 5)
            c.drawRect(skia.Rect.MakeXYWH(LANE_X, ly, LANE_W, LANE_H), paint("#FFFFFF", a))
            continue
        if k == "riser":
            xa, xb = t2x(t0), t2x(t1)
            xa_c, xb_c = max(xa, LANE_X), min(xb, LANE_X + LANE_W)
            if xb_c > xa_c:
                def yv(x):
                    return ly + LANE_H - 6 - (LANE_H - 18) * clamp((x - xa) / max(xb - xa, 1)) ** 2
                p = poly_path([(xa_c, ly + LANE_H - 6), (xa_c, yv(xa_c)), (xb_c, yv(xb_c)), (xb_c, ly + LANE_H - 6)])
                c.drawPath(p, paint("#E94F9B", 0.35))
        if k == "roll":
            xa, xb = max(t2x(t0), LANE_X), min(t2x(t1), LANE_X + LANE_W)
            if xb > xa:
                c.drawRect(skia.Rect.MakeLTRB(xa, ly, xb, ly + LANE_H), paint("#E6B84F", 0.28))
        if k == "gap" and t0 <= tf <= t1:
            c.drawRect(skia.Rect.MakeXYWH(LANE_X, ly, LANE_W, LANE_H), paint("#000000", 0.35))
        if k in ("echo", "echoverb") and tf >= t0:
            te = t0 + (t1 - 4.5 - t0) if False else t1 - 4.5
            dl = ev.get("delay", 0.35)
            for r in range(8):
                ts = te + r * dl
                age = tf - ts
                if 0 <= age < 1.6:
                    rad = 20 + 240 * age / 1.6
                    c.drawCircle(phx, ly + LANE_H / 2, rad, paint("#4FD1E9" if k == "echo" else "#B79BEA",
                                                                  (1 - age / 1.6) * 0.75 * 0.8 ** r, stroke=4))
        if k in ("reverb", "wash", "echoverb") and tf >= t0:
            age = tf - (t1 - 4.5 if k != "wash" else t0 + 1.0)
            if 0 <= age < 3.5:
                for q in range(6):
                    rr = 26 + 90 * (age / 3.5) + 12 * q
                    xx = phx + 40 + 50 * math.cos(q * 1.1) * (age / 3.5 + 0.3)
                    yy = ly + LANE_H / 2 + 30 * math.sin(q * 1.7)
                    c.drawCircle(xx, yy, rr * 0.5, paint("#D8E7F2", 0.22 * (1 - age / 3.5)))
        label, colr, icon = FX_STYLE.get(k, (k.upper(), "#6E655E", None))
        if k == "hpf":
            label = f"HPF ↑ {int(D.get('hp', 20))} Hz"
        if k == "lpf":
            label = f"LPF ↗ {int(min(D.get('lp', 20000), 20000))} Hz"
        if k == "roll":
            label = "ROLL 1/16 → 1/32"
        if slots >= 3:
            continue
        sx = phx + 150 + slots * 0 + 210 * slots
        sticker(c, sx, ly - 10 + 4 * math.sin(tf * 3 + slots), label, colr, u_in, u_out,
                rot=-4 + 8 * h1(t0, slots), size=17, icon=icon, t=tf - t0)
        slots += 1


# ------------------------------------------------------------------ header / mixer / eq / spectrum / fx / timeline
def draw_header(c, S):
    paper(c, spark_path(892, 52, 20, 8, 3.0, rot=S["tf"] * 25), "#D97757", sh=(2, 3), sh_alpha=0.25)
    text(c, "COMEON MIX", 922, 68, 40, "#2E2A28", "mark")
    text(c, "TIME", 1190, 40, 12, "#6E655E", "round")
    text(c, f"{fmt_time(min(S['tf'], S['dur']))} / {fmt_time(S['dur'])}", 1190, 72, 28, "#2E2A28", "round")
    text(c, "MASTER BPM", 1420, 40, 12, "#6E655E", "round")
    text(c, f"{S['master_bpm']:5.1f}", 1420, 76, 38, "#2E2A28", "round")
    for k in range(4):
        on = S["beat_in_bar"] == k and S["tf"] > 0
        cc = "#D97757" if k == 0 else "#3F8F8A"
        c.drawCircle(1556 + k * 20, 60, 7 if on else 5, paint(cc if on else "#CFC6BA"))
    text(c, "NEXT ▸", 1640, 40, 12, "#6E655E", "round")
    nxt = S.get("next_title", "")
    text(c, nxt or "— that's all —", 1640, 70, 20, "#2E2A28", "handb", maxw=235)


def draw_mixer(c, decks, S):
    for d, (xk, xv, xf) in enumerate(((912, 970, 1012), (1180, 1122, 1080))):
        D = decks[d]
        on = D["state"] == "playing"
        vals = []
        for k, yy in (("high", 736), ("mid", 784), ("low", 832)):
            g = D.get(k, 1.0) if on else 1.0
            knob(c, xk, yy, 18, -1 + min(g, 1.0), "#FBF5EA", DECK[d] if g < 0.97 else None)
            db = 20 * math.log10(max(g, 1e-4))
            text(c, "-∞" if db < -60 else f"{db:.0f}dB", xk + (24 if d == 0 else -24), yy + 4, 11, DECK[d] if g < 0.97 else "#6E655E", "round", "left" if d == 0 else "right")
        fv = filt_val(D.get("hp", 20), D.get("lp", 20000)) if on else 0.0
        knob(c, xk, 886, 20, fv, DECK[d], "#E6B84F" if abs(fv) > 0.02 else None)
        lab = "OFF" if abs(fv) < 0.02 else (f"HP {int(D['hp'])}" if fv > 0 else f"LP {int(D['lp'])}")
        text(c, lab, xk, 924, 11, "#2E2A28" if abs(fv) > 0.02 else "#6E655E", "round", "center")
        vu = D.get("vu", -80) if on else -80
        lit = int(clamp((vu + 42) / 40) * 20)
        for i in range(20):
            yy = 900 - i * 9
            cc = "#5BBF6A" if i < 13 else "#F2C14E" if i < 17 else "#E8483B"
            c.drawRect(skia.Rect.MakeXYWH(xv - 6, yy, 12, 7), paint(cc if i < lit else "#E3D9CB"))
        g = D.get("fader", 0.0) if on else 0.0
        db = 20 * math.log10(max(g, 1e-4))
        fy = 904 - clamp((db + 40) / 40) * 180
        paper(c, rrect_path(xf - 17, fy - 9, 34, 18, 5), DECK[d], sh=(2, 3), sh_alpha=0.35)
        c.drawLine(xf - 12, fy, xf + 12, fy, paint("#FBF5EA", 1, stroke=2))
    xx = 994 + 104 * S["xfader"]
    paper(c, rrect_path(xx - 12, 948, 24, 22, 5), "#2E2A28", sh=(2, 3), sh_alpha=0.35)
    c.drawLine(xx, 951, xx, 967, paint("#FBF5EA", 1, stroke=2))


_F = np.geomspace(20, 20000, 140)


def eq_response(gl, gm, gh, hp, lp, fader):
    f = _F
    L = 1 / (1 + (f / 180) ** 4)
    LP3 = 1 / (1 + (f / 3000) ** 4)
    Hh = gl * L + gm * (LP3 - L) + gh * (1 - LP3)
    def sec(fc, Q, hpq):
        x = f / fc
        num = x ** 2 if hpq else 1.0
        return num / np.sqrt((1 - x ** 2) ** 2 + (x / Q) ** 2)
    if hp > 25:
        Hh = Hh * sec(hp, 0.6, True) * sec(hp, 1.5, True)
    if lp < 19000:
        Hh = Hh * sec(lp, 0.6, False) * sec(lp, 1.5, False)
    return 20 * np.log10(np.maximum(Hh * fader, 1e-5))


def draw_eq(c, decks):
    x0, x1, y0, y1 = 1262, 1546, 712, 860
    xs = x0 + (np.log10(_F) - np.log10(20)) / 3 * (x1 - x0)
    c.save(); c.clipRect(skia.Rect.MakeLTRB(x0, y0, x1, y1))
    for d in range(2):
        D = decks[d]
        if D["state"] != "playing":
            continue
        r = eq_response(D["low"], D["mid"], D["high"], D["hp"], D["lp"], max(D["fader"], 1e-4))
        ys = y0 + (6 - np.clip(r, -48, 12)) / 42 * (y1 - y0)
        pts = list(zip(xs.tolist(), ys.tolist()))
        fill = poly_path([(x0, y1 + 2)] + pts + [(x1, y1 + 2)])
        c.drawPath(fill, paint(DECK[d], 0.22))
        c.drawPath(poly_path(pts, close=False), paint(DECK[d], 1, stroke=3.5))
        text(c, "AB"[d], x0 + 8 + d * 22, y0 + 18, 15, DECK[d], "handb")
    c.restore()


def draw_spectrum(c, v, caps):
    x0, y1, h = 1592, 872, 150
    for i in range(32):
        hh = max(2, h * v[i])
        t = i / 31
        col = "#E8725A" if t < 0.3 else "#F2C14E" if t < 0.6 else "#3F8F8A" if t < 0.85 else "#7B5EA7"
        x = x0 + i * 8.8
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x + 1.5, y1 - hh + 2, 6.5, hh), 2, 2), paint("#2E2A28", 0.25))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y1 - hh, 6.5, hh), 2, 2), paint(col))
        cy = y1 - max(2, h * caps[i]) - 5
        c.drawRect(skia.Rect.MakeXYWH(x, cy, 6.5, 3), paint("#2E2A28", 0.8))


def draw_fxrack(c, S):
    tf = S["tf"]
    act = [e for e in S["events"] if e["kind"] not in ("load", "play", "eject") and e["t0"] - 0.05 <= tf <= e["t1"] + 0.3]
    act = sorted(act, key=lambda e: -e["t0"])[:4]
    if not act:
        dot = 0.4 + 0.6 * (int(tf * 2) % 2)
        c.drawCircle(1370, 922, 5, paint("#5BBF6A", dot))
        text(c, "standing by… just grooving", 1384, 928, 16, "#9A918A", "hand")
    for i, e in enumerate(act):
        x, y = 1262 + i * 156, 944
        label, colr, icon = FX_STYLE.get(e["kind"], (e["kind"].upper(), "#6E655E", None))
        if e["kind"] == "impact":
            label, colr, icon = "IMPACT", "#E8483B", icon_up
        if e["kind"] == "bassswap":
            label, colr, icon = "BASS SWAP", "#E6B84F", icon_roll
        paper(c, rrect_path(x, y, 146, 46, 10), colr, sh=(2, 3), sh_alpha=0.3)
        if icon:
            icon(c, x + 20, y + 23, tf - e["t0"])
        text(c, label, x + 38, y + 21, 13, "#FBF5EA", "handb", maxw=100)
        c.drawCircle(x + 134, y + 12, 6, paint(DECK[e["deck"]]))
        c.drawCircle(x + 134, y + 12, 6, paint("#FBF5EA", 1, stroke=1.5))
        u = clamp((tf - e["t0"]) / max(e["t1"] - e["t0"], 0.01))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x + 38, y + 30, 96, 6), 3, 3), paint("#FBF5EA", 0.35))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x + 38, y + 30, 96 * u, 6), 3, 3), paint("#FBF5EA"))


def draw_timeline(c, S, tracks, acts):
    x0, x1 = 878, 1872
    dur = S["dur"]
    def tx(t):
        return x0 + clamp(t / dur) * (x1 - x0)
    for t in tracks:
        y = 1019 if t["deck"] == 0 else 1040
        cur = t["t_start"] <= S["tf"] <= t["t_end"]
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(tx(t["t_start"]), y, tx(t["t_end"]), y + 18), 4, 4),
                    paint(DECK[t["deck"]], 1.0 if cur else 0.55))
    for (ta, a, b) in acts:
        x = tx(ta)
        c.drawLine(x, 1014, x, 1064, paint("#FBF5EA", 0.5, stroke=1.5))
        text(c, a.replace("ACT ", ""), x + 4, 1033, 11, "#FBF5EA", "round", alpha=0.85)
    x = tx(S["tf"])
    c.drawRect(skia.Rect.MakeLTRB(x0, 1014, x, 1016), paint("#F2C14E"))
    c.drawLine(x, 1012, x, 1064, paint("#FBF5EA", 1, stroke=3))
    c.drawPath(poly_path([(x - 7, 1010), (x + 7, 1010), (x, 1018)]), paint("#F2C14E"))


def draw_bassswap(c, S):
    tf = S["tf"]
    for e in S["events"]:
        if e["kind"] != "bassswap" or not (e["t0"] <= tf <= e["t1"] + 0.3):
            continue
        u_in = clamp((tf - e["t0"]) / 0.25); u_out = clamp((e["t1"] + 0.3 - tf) / 0.3)
        sticker(c, LANE_X + PH_COL, 380, "BASS SWAP  A ⇄ B", "#E6B84F", u_in, u_out, rot=-3, size=18,
                tcol="#2E2A28", icon=icon_roll, t=tf - e["t0"])


# shared from scene for knob / filt_val
from vid_scene import knob, filt_val  # noqa: E402
