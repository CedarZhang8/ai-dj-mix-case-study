"""Left half: act backdrops + lighting, robot with act outfits/moves, DJ controller, notes, confetti, pyro, crowd."""
import math
import numpy as np
import skia
from vid_common import *

LW = 840
CTRL = dict(x=70, y=600, w=700, h=250)
JOG = [(215, 728), (625, 728)]
JOG_R = 92
COLX = [377, 463]
KNOB_Y = dict(high=636, mid=666, low=696, filt=730)
FADER_Y = (758, 818)
XF_Y = 834
CTRL_C = (420.0, 725.0)


def ctrl_map(x, y):
    """Upright controller coords -> world (controller is rotated 180deg so its front faces the DJ)."""
    return 2 * CTRL_C[0] - x, 2 * CTRL_C[1] - y


def _rot_begin(c):
    c.save(); c.translate(2 * CTRL_C[0], 2 * CTRL_C[1]); c.rotate(180)


ACT_COL = ["#F4A259", "#7B5EA7", "#E94F9B", "#A9CFE0", "#F2C14E"]
ACT_NAME = [("ACT I", "GOLDEN HOUR"), ("ACT II", "TWILIGHT"), ("ACT III", "CLUB"), ("ACT IV", "HEAVEN"),
            ("ACT V", "FINAL PEAK")]
ACC = {0: ["sunhat", "sunglasses"], 1: ["beanie"], 2: ["cap", "visor", "chain"], 3: ["halo", "wings"],
       4: ["crown", "starglasses", "cape"]}
NEON = ["#E94F9B", "#4FD1E9", "#F2E14F", "#9B6BE9", "#5BE98B", "#FF8A3D"]


# ============================================================ backdrops (pre-rendered per act)
def _grad(c, stops, y0=0, y1=H):
    sh = skia.GradientShader.MakeLinear([skia.Point(0, y0), skia.Point(0, y1)], [argb(s) for _, s in stops],
                                        [p for p, _ in stops])
    c.drawRect(skia.Rect.MakeXYWH(0, 0, LW, H), paint("#000000", shader=sh))


def _hills(c, base, amp, color, seed, n=7, sh=True):
    pts = [(0, H)]
    for i in range(0, LW + 41, 40):
        y = base - amp * (0.5 + 0.5 * math.sin(i / LW * math.pi * n / 2 + seed)) - 10 * h1(seed, i)
        pts.append((i, y))
    pts.append((LW, H))
    paper(c, poly_path(pts), color, sh=(0, -3) if sh else None, sh_alpha=0.18)


def _cloud(c, x, y, s, color="#FBF5EA", alpha=1.0):
    p = skia.Path()
    for dx, dy, r in ((0, 0, 34), (36, -14, 42), (78, 0, 32), (40, 12, 34), (-30, 8, 24), (108, 10, 22)):
        p.addCircle(x + dx * s, y + dy * s, r * s)
    paper(c, p, color, alpha=alpha, sh=(3, 4), sh_alpha=0.15)


def _table(c):
    paper(c, rrect_path(-20, 846, LW + 40, 70, 10), "#CFAE80", sh=(0, -4), sh_alpha=0.25)
    c.drawRect(skia.Rect.MakeXYWH(0, 904, LW, H - 904), paint("#B38D5E"))
    for i in range(14):
        y = 920 + i * 12 + 6 * h1(i)
        c.drawLine(0, y, LW, y + 4 * h1(i, 2) - 2, paint("#9C784C", 0.35, stroke=1.2))
    text(c, "~ booth ~", LW / 2, 885, 18, "#8C6A42", "hand", "center", 0.6)


def make_backdrop(act):
    s = skia.Surface(LW, H)
    c = s.getCanvas()
    if act == 0:
        _grad(c, [(0, "#F6A86A"), (0.45, "#F9CF94"), (0.75, "#FCE6C2"), (1, "#FCE6C2")])
        paper(c, circle_path(420, 500, 200), "#F7B26A", sh=None)
        paper(c, circle_path(420, 500, 160), "#F59A5B", sh=(0, 0), sh_alpha=0.1)
        paper(c, circle_path(420, 500, 115), "#F3864B", sh=(0, 0), sh_alpha=0.1)
        _cloud(c, 80, 150, 1.0); _cloud(c, 600, 110, 0.8); _cloud(c, 690, 260, 0.6, alpha=0.9)
        _hills(c, 640, 60, "#E9A178", 1.0, 5)
        _hills(c, 690, 45, "#D98B5F", 2.3, 7)
        _hills(c, 740, 35, "#C46E4A", 4.1, 9)
    elif act == 1:
        _grad(c, [(0, "#2B2858"), (0.35, "#55427F"), (0.62, "#B46E8E"), (0.8, "#EBA37F"), (1, "#EBA37F")])
        p = circle_path(650, 150, 48); q = circle_path(670, 138, 44)
        moon = skia.Op(p, q, skia.PathOp.kDifference_PathOp)
        paper(c, moon, "#FBF0D0", sh=(2, 3), sh_alpha=0.3)
        for i in range(70):
            c.drawCircle(h1(i, 1) * LW, h1(i, 2) * 430, 1 + 1.5 * h1(i, 3), paint("#FFF6DA", 0.6))
        _hills(c, 620, 120, "#4E4377", 0.5, 4)
        _hills(c, 690, 70, "#3B3363", 1.8, 6)
    elif act == 2:
        _grad(c, [(0, "#17141F"), (0.5, "#231B36"), (1, "#2D2142")])
        for i in range(9):  # back wall panels
            x = i * 96 - 10
            paper(c, rrect_path(x, 170, 88, 520, 6), "#251D38", sh=(2, 3), sh_alpha=0.4, edge=False)
        paper(c, rrect_path(-10, 28, LW + 20, 22, 6), "#6E6A78", sh=(0, 4), sh_alpha=0.5)
        for i in range(0, LW, 34):
            c.drawLine(i, 30, i + 17, 48, paint("#4C4856", 1, stroke=3))
            c.drawLine(i + 17, 48, i + 34, 30, paint("#4C4856", 1, stroke=3))
        c.drawRect(skia.Rect.MakeXYWH(0, 690, LW, 160), paint("#1C1626"))
        for i in range(12):
            c.drawLine(i * 76, 690, i * 76 - 120 + i * 20, 850, paint("#2F2645", 1, stroke=2))
    elif act == 3:
        _grad(c, [(0, "#BCD6EA"), (0.45, "#E6DDF2"), (0.8, "#FFF0DE"), (1, "#FFF0DE")])
        c.drawCircle(420, -40, 260, paint("#FFF8E8", 0.6, shader=skia.GradientShader.MakeRadial(
            skia.Point(420, -40), 330, [argb("#FFFBEF", 0.95), argb("#FFFBEF", 0.0)])))
        for (x, y, s_) in ((40, 250, 1.3), (560, 210, 1.5), (300, 120, 0.9), (700, 400, 1.1), (60, 470, 1.4)):
            _cloud(c, x, y, s_, "#FFFFFF", 0.95)
        for (x, y, s_, col) in ((-40, 640, 2.4, "#F6EAF5"), (320, 660, 2.6, "#FFFFFF"), (640, 630, 2.3, "#F3E9F8")):
            _cloud(c, x, y, s_, col)
    else:
        _grad(c, [(0, "#100A1C"), (0.5, "#25102F"), (1, "#45173E")])
        for x in (30, 760):  # towers
            paper(c, rrect_path(x, 60, 50, 640, 6), "#2A2235", sh=(3, 3), sh_alpha=0.5)
            for y in range(70, 690, 40):
                c.drawLine(x + 4, y, x + 46, y + 36, paint("#4A3F58", 1, stroke=3))
        paper(c, rrect_path(150, 92, 540, 330, 26), "#1A1424", sh=(4, 6), sh_alpha=0.5)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(166, 108, 508, 298), 18, 18), paint("#0C0A12"))
        _hills(c, 700, 30, "#2A1631", 0.2, 3, sh=False)
    _table(c)
    return s.makeImageSnapshot()


def make_controller():
    s = skia.Surface(LW, H)
    c = s.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    x, y, w, h = CTRL["x"], CTRL["y"], CTRL["w"], CTRL["h"]
    paper(c, rrect_path(x, y, w, h, 28), "#C9A877", sh=(5, 8), sh_alpha=0.4, blur=5)
    _rot_begin(c)
    paper(c, rrect_path(x + 14, y + 12, w - 28, h - 24, 20), "#3A3431", sh=(0, -2), sh_alpha=0.3)
    for d, (jx, jy) in enumerate(JOG):
        paper(c, circle_path(jx, jy, JOG_R + 6), "#26211F", sh=(-2, -4), sh_alpha=0.4)
        c.drawCircle(jx, jy, JOG_R, paint("#1B1817"))
        for r in range(46, JOG_R, 6):
            c.drawCircle(jx, jy, r, paint("#2E2A28", 0.9, stroke=1.2))
    paper(c, rrect_path(342, y + 20, 156, h - 36, 12), "#4A433E", sh=(0, -2), sh_alpha=0.3)
    for d in range(2):
        for k, nm in (("high", "HI"), ("mid", "MID"), ("low", "LOW"), ("filt", "FLT")):
            text(c, nm, COLX[d] + (-30 if d == 0 else 30), KNOB_Y[k] + 5, 11, "#CFC6BA", "round", "center", 0.8)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(COLX[d] - 4, FADER_Y[0], 8, FADER_Y[1] - FADER_Y[0]), 4, 4),
                    paint("#141110"))
        text(c, "AB"[d], JOG[d][0], y + 40, 16, DECK[d], "handb", "center", 0.9)
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(380, XF_Y - 4, 80, 8), 4, 4), paint("#141110"))
    c.restore()
    return s.makeImageSnapshot()


# ============================================================ robot
def ik(sx, sy, tx, ty, a, b, bend):
    dx, dy = tx - sx, ty - sy
    d = clamp(math.hypot(dx, dy), abs(a - b) + 1, a + b - 1)
    ang = math.atan2(dy, dx)
    cosA = clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1)
    A = math.acos(cosA) * bend
    ex, ey = sx + a * math.cos(ang - A), sy + a * math.sin(ang - A)
    hx, hy = sx + d * math.cos(ang), sy + d * math.sin(ang)
    return (ex, ey), (hx, hy)


def acc_state(name, act_idx, tf, act_times):
    """(visible, dx, dy, rot, alpha) for an accessory, with fly-off / drop-in at act changes."""
    owner = next(k for k, v in ACC.items() if name in v)
    if owner == act_idx:
        ta = act_times[act_idx]
        u = (tf - ta - 0.35) / 0.8
        if act_idx == 0 or u >= 1:
            return True, 0, 0, 0, 1.0
        if u < 0:
            return False, 0, 0, 0, 0
        e = ease_out_back(u, 2.2)
        return True, 0, -340 * (1 - e), (1 - e) * 25, clamp(u * 3)
    if owner == act_idx - 1:
        ta = act_times[act_idx]
        u = (tf - ta) / 0.7
        if 0 <= u < 1:
            sgn = -1 if h1(len(name)) < 0.5 else 1
            return True, sgn * 140 * u, -60 * u + 520 * u * u, sgn * 70 * u, 1 - u
    return False, 0, 0, 0, 0


def draw_accessory(c, name, part, tf, st):
    """Draw accessory in current local frame. part: 'behind', 'torso', 'head', 'face'."""
    if part == "behind":
        if name == "wings":
            flap = 12 * math.sin(tf * 2.6)
            for sg in (-1, 1):
                c.save(); c.translate(sg * 70, -30); c.rotate(sg * (-10 + flap))
                for k in range(4):
                    p = skia.Path()
                    L = 150 - k * 24
                    p.moveTo(0, 0)
                    p.cubicTo(sg * L * 0.5, -60 + k * 18, sg * L, -30 + k * 22, sg * L, 10 + k * 16)
                    p.cubicTo(sg * L * 0.6, 30 + k * 12, sg * 30, 30, 0, 16)
                    p.close()
                    paper(c, p, "#FFFFFF" if k % 2 == 0 else "#F4EEF8", sh=(2, 3), sh_alpha=0.18)
                c.restore()
        elif name == "cape":
            wav = math.sin(tf * 4.0)
            p = skia.Path()
            p.moveTo(-78, -60)
            p.cubicTo(-150, 20, -170 + 20 * wav, 120, -140 + 30 * wav, 190)
            p.lineTo(140 + 30 * wav, 190)
            p.cubicTo(170 - 20 * wav, 120, 150, 20, 78, -60)
            p.close()
            paper(c, p, "#C8323A", sh=(4, 6), sh_alpha=0.3)
            c.drawPath(p, paint("#8E1F27", 0.4, stroke=3))
        return
    if part == "torso" and name == "chain":
        for i in range(13):
            a = math.radians(200 + i * 140 / 12)
            c.drawCircle(70 * math.cos(a), -20 + 52 * math.sin(a) * -1 * -1, 6, paint("#E8B93A"))
            c.drawCircle(70 * math.cos(a), -20 + 52 * math.sin(a) * -1 * -1, 6, paint("#A47A1C", 0.8, stroke=1.5))
        paper(c, star_path(0, 34, 18, 8, 5), "#F2C14E", sh=(2, 2), sh_alpha=0.3)
        return
    if part == "head":
        if name == "sunhat":
            paper(c, skia.Path.Oval(skia.Rect.MakeXYWH(-160, -118, 320, 58)) if hasattr(skia.Path, "Oval") else _oval(-160, -118, 320, 58), "#E7C78E", sh=(3, 5), sh_alpha=0.3)
            paper(c, rrect_path(-84, -178, 168, 92, 44), "#E9CC96", sh=(2, 3), sh_alpha=0.25)
            c.drawRect(skia.Rect.MakeXYWH(-84, -116, 168, 18), paint("#D97757"))
            for i in range(-70, 80, 14):
                c.drawLine(i, -170, i + 6, -100, paint("#C9A66A", 0.5, stroke=1.2))
        elif name == "beanie":
            p = skia.Path()
            p.moveTo(-122, -44)
            p.cubicTo(-122, -150, 122, -150, 122, -44)
            p.close()
            paper(c, p, "#3F8F8A", sh=(2, 4), sh_alpha=0.3)
            for i in range(-100, 110, 20):
                c.drawLine(i, -60, i * 0.8, -125, paint("#5FAEA8", 0.7, stroke=3))
            paper(c, rrect_path(-126, -66, 252, 30, 12), "#2D6B67", sh=(0, 2), sh_alpha=0.25)
            paper(c, star_path(0, -140, 26, 19, 14), "#FBF5EA", sh=(2, 3), sh_alpha=0.3)
        elif name == "cap":
            p = skia.Path()
            p.moveTo(-118, -50); p.cubicTo(-116, -160, 116, -160, 118, -50); p.close()
            paper(c, p, "#45403B", sh=(2, 4), sh_alpha=0.3)
            c.save(); c.translate(80, -112); c.rotate(-35)
            paper(c, rrect_path(-10, -14, 96, 26, 13), "#E94F9B", sh=(2, 3), sh_alpha=0.3)
            c.restore()
            paper(c, spark_path(-30, -112, 20, 8, 3.0), "#E94F9B", sh=None)
        elif name == "halo":
            bob = 6 * math.sin(tf * 2.0)
            c.drawOval(skia.Rect.MakeXYWH(-72, -196 + bob, 144, 34), paint("#FFE9A0", 0.6, stroke=16, blur=8))
            c.drawOval(skia.Rect.MakeXYWH(-72, -196 + bob, 144, 34), paint("#F2C14E", 1, stroke=8))
        elif name == "crown":
            pts = [(-74, -84), (-74, -150), (-44, -118), (-16, -168), (0, -126), (16, -168), (44, -118), (74, -150), (74, -84)]
            paper(c, poly_path(pts), "#F2C14E", sh=(3, 4), sh_alpha=0.3)
            for (x, y, col) in ((-44, -100, "#E8725A"), (0, -104, "#3F8F8A"), (44, -100, "#E8725A")):
                c.drawCircle(x, y, 8, paint(col))
        return
    if part == "face":
        if name == "sunglasses":
            for sg in (-1, 1):
                c.drawCircle(sg * 38, -8, 31, paint("#2A2422"))
                c.drawCircle(sg * 38, -8, 31, paint("#E6B84F", 1, stroke=5))
                c.drawArc(skia.Rect.MakeXYWH(sg * 38 - 20, -28, 26, 26), 200, 60, False, paint("#FFFFFF", 0.7, stroke=3))
            c.drawLine(-8, -12, 8, -12, paint("#E6B84F", 1, stroke=5))
        elif name == "visor":
            paper(c, rrect_path(-94, -36, 188, 50, 22), "#15121C", sh=(2, 3), sh_alpha=0.35)
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-94, -36, 188, 50), 22, 22), paint("#E94F9B", 1, stroke=3))
            sx = -80 + 160 * st["phase"]
            c.drawRect(skia.Rect.MakeXYWH(sx - 8, -30, 16, 38), paint("#4FD1E9", 0.85))
            for i in range(-80, 90, 14):
                c.drawCircle(i, -11, 2.2, paint("#4FD1E9", 0.5 + 0.5 * (abs(i - sx) < 20)))
        elif name == "starglasses":
            for sg in (-1, 1):
                p = star_path(sg * 40, -8, 40, 19, 5)
                c.drawPath(p, paint("#F28FB0"))
                c.drawPath(p, paint("#F2C14E", 1, stroke=5))
            c.drawLine(-12, -12, 12, -12, paint("#F2C14E", 1, stroke=5))


def _oval(x, y, w, h):
    p = skia.Path(); p.addOval(skia.Rect.MakeXYWH(x, y, w, h)); return p


def draw_robot(c, st):
    """st: dict with pose parameters computed by the renderer."""
    tf = st["tq"]
    cx, cy = 420, 512 + st["body_dy"]
    accs = st["accs"]  # list of (name, dx, dy, rot, alpha)

    def with_acc(part):
        for name, dx, dy, rot, al in accs:
            if al <= 0.01:
                continue
            if part == "head" and name in ("sunhat", "beanie", "cap", "halo", "crown"):
                pass
            elif part == "face" and name in ("sunglasses", "visor", "starglasses"):
                pass
            elif part == "behind" and name in ("wings", "cape"):
                pass
            elif part == "torso" and name == "chain":
                pass
            else:
                continue
            c.save(); c.translate(dx, dy); c.rotate(rot)
            if al < 0.99:
                c.saveLayerAlpha(None, int(al * 255))
            draw_accessory(c, name, part, tf, st)
            if al < 0.99:
                c.restore()
            c.restore()

    c.save()
    c.translate(cx, cy + 130); c.rotate(st["sway"]); c.translate(0, -130)
    c.scale(1.0 + (1 - st["squash"]) * 0.5, st["squash"])
    with_acc("behind")
    # torso
    paper(c, rrect_path(-86, -76, 172, 152, 44), "#D97757", sh=(5, 7), sh_alpha=0.3, blur=4)
    paper(c, rrect_path(-54, -40, 108, 86, 22), "#FBF5EA", sh=(0, 2), sh_alpha=0.15)
    pulse = 1 + 0.18 * st["kick"]
    paper(c, spark_path(0, 4, 26 * pulse, 8, 1.0, rot=tf * 20), "#D97757", sh=None)
    with_acc("torso")
    # neck
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-22, -104, 44, 34), 10, 10), paint("#45403B"))
    # head
    c.save()
    c.translate(0, -192 + st["head_dy"]); c.rotate(st["tilt"])
    # antenna
    wig = st["antenna"]
    c.save(); c.translate(0, -86); c.rotate(wig)
    c.drawLine(0, 0, 0, -44, paint("#45403B", 1, stroke=6))
    paper(c, spark_path(0, -56, 20 * (1 + 0.25 * st["kick"]), 8, 2.0, rot=tf * 45), "#F2C14E", sh=(2, 3), sh_alpha=0.25)
    c.restore()
    paper(c, rrect_path(-114, -88, 228, 172, 60), "#D97757", sh=(5, 7), sh_alpha=0.3, blur=4)
    # headphones band (behind hats? drawn before head-accessories so hats sit on top)
    band = skia.Path()
    band.moveTo(-124, -6); band.cubicTo(-130, -150, 130, -150, 124, -6)
    c.drawPath(band, paint("#2E2A28", 1, stroke=17))
    c.drawPath(band, paint("#5A534D", 1, stroke=5))
    with_acc("head")
    # face screen
    paper(c, rrect_path(-86, -58, 172, 112, 36), "#2E2A28", sh=(0, 2), sh_alpha=0.2)
    eyes = st["eyes"]
    for sg in (-1, 1):
        ex, ey = sg * 36, -8 + st["look"]
        if eyes == "open":
            hgt = 44 * st["blink"]
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(ex - 12, ey - hgt / 2, 24, max(hgt, 5)), 12, 12),
                        paint("#FBF5EA"))
        elif eyes == "happy":
            p = skia.Path(); p.moveTo(ex - 15, ey + 8); p.quadTo(ex, ey - 18, ex + 15, ey + 8)
            c.drawPath(p, paint("#FBF5EA", 1, stroke=7))
        elif eyes == "closed":
            p = skia.Path(); p.moveTo(ex - 15, ey - 4); p.quadTo(ex, ey + 14, ex + 15, ey - 4)
            c.drawPath(p, paint("#FBF5EA", 1, stroke=7))
    for sg in (-1, 1):
        c.drawCircle(sg * 62, 26, 11, paint("#EE7B6A", 0.55))
    if st["mouth"] == "open":
        c.drawOval(skia.Rect.MakeXYWH(-13, 22, 26, 20), paint("#FBF5EA"))
    elif st["mouth"] == "o":
        c.drawOval(skia.Rect.MakeXYWH(-9, 22, 18, 18), paint("#FBF5EA", 1, stroke=5))
    else:
        p = skia.Path(); p.moveTo(-16, 28); p.quadTo(0, 42, 16, 28)
        c.drawPath(p, paint("#FBF5EA", 1, stroke=6))
    with_acc("face")
    # ear cups
    for sg in (-1, 1):
        paper(c, rrect_path(sg * 122 - 22, -54, 44, 100, 20), "#2E2A28", sh=(3, 4), sh_alpha=0.3)
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(sg * 122 - 22 + (6 if sg < 0 else 6), -44, 32, 80), 14, 14),
                    paint("#3F8F8A"))
        c.drawCircle(sg * 122, 0, 7, paint(DECK[0 if sg < 0 else 1], 0.35 + 0.65 * st["kick"]))
    c.restore()  # head
    c.restore()  # body


def draw_arms(c, st):
    cx, cy = 420, 512 + st["body_dy"]
    rot = math.radians(st["sway"])
    for side, (tx, ty) in zip((-1, 1), st["hands"]):
        lx, ly = side * 80, -38
        # rotate shoulder around pivot (cx, cy+130)
        px, py = lx, ly - 130
        sx = cx + px * math.cos(rot) - py * math.sin(rot)
        sy = cy + 130 + px * math.sin(rot) + py * math.cos(rot)
        (ex, ey), (hx, hy) = ik(sx, sy, tx, ty, 118, 108, -side * 1.0 if ty > sy else side * 1.0)
        arm = skia.Path(); arm.moveTo(sx, sy); arm.lineTo(ex, ey); arm.lineTo(hx, hy)
        c.save(); c.translate(4, 6); c.drawPath(arm, paint("#2E2A28", 0.25, stroke=30, blur=3)); c.restore()
        c.drawPath(arm, paint("#D97757", 1, stroke=30))
        c.drawPath(arm, paint("#B85C3F", 0.5, stroke=2))
        c.drawCircle(ex, ey, 13, paint("#B85C3F", 0.6))
        paper(c, circle_path(hx, hy, 22), "#FBF5EA", sh=(3, 4), sh_alpha=0.3)
        c.drawCircle(hx + side * -16, hy - 6, 9, paint("#FBF5EA"))
        c.drawCircle(hx + side * -16, hy - 6, 9, paint("#2E2A28", 0.2, stroke=1.2))
        if st.get("snap") and side == 1 and st["snap"] > 0:
            for k in range(6):
                a = math.radians(k * 60 + 15)
                r0, r1 = 28, 28 + 18 * st["snap"]
                c.drawLine(hx + r0 * math.cos(a), hy + r0 * math.sin(a), hx + r1 * math.cos(a), hy + r1 * math.sin(a),
                           paint("#F2C14E", st["snap"], stroke=4))


# ============================================================ controller dynamic parts
def knob(c, x, y, r, val, color="#FBF5EA", ring=None, shy=2):
    """val in [-1,1]: -1 full left, 0 center, 1 full right."""
    c.drawCircle(x, y + shy, r, paint("#000000", 0.35))
    c.drawCircle(x, y, r, paint(color))
    if ring:
        c.drawArc(skia.Rect.MakeXYWH(x - r - 5, y - r - 5, 2 * r + 10, 2 * r + 10), -90, 135 * val, False,
                  paint(ring, 0.95, stroke=3))
    a = math.radians(-90 + 135 * val)
    c.drawLine(x, y, x + (r - 3) * math.cos(a), y + (r - 3) * math.sin(a), paint("#2E2A28", 1, stroke=3))


def filt_val(hp, lp):
    if hp > 25:
        return clamp(math.log(hp / 20) / math.log(1000 / 20))
    if lp < 19000:
        return -clamp(math.log(20000 / lp) / math.log(20000 / 600))
    return 0.0


def fader_y(g):
    db = 20 * math.log10(max(g, 1e-4))
    u = clamp((db + 40) / 40)
    return FADER_Y[1] - u * (FADER_Y[1] - FADER_Y[0])


def draw_controller_dynamic(c, decks, st):
    _rot_begin(c)
    for d in range(2):
        D = decks[d]
        jx, jy = JOG[d]
        playing = D["state"] == "playing"
        ang = D.get("jog_angle", 0.0)
        c.save(); c.translate(jx, jy); c.rotate(ang)
        c.drawCircle(0, 0, 40, paint(DECK[d]))
        c.drawPath(spark_path(0, 0, 22, 8, 5.0 + d), paint("#FBF5EA"))
        c.drawRect(skia.Rect.MakeXYWH(-3, -40, 6, 16), paint("#FBF5EA"))
        c.restore()
        bi = st["beat_i"]
        for k in range(16):
            a = math.radians(-90 + k * 22.5)
            on = playing and (bi % 16 == k)
            c.drawCircle(jx + 82 * math.cos(a), jy + 82 * math.sin(a), 3.2,
                         paint(DECK[d] if on else "#4A433E", 1.0 if on else 0.8))
        # buttons
        bx = 120 if d == 0 else 720
        cue_x = bx + 36 if d == 0 else bx - 36
        play_on = playing
        cue_on = D["state"] in ("ready",)
        load_on = D["state"] == "loading" and (int(st["tf"] * 6) % 2 == 0)
        c.drawCircle(bx, 822, 13, paint("#5BBF6A" if play_on else "#5A534D"))
        c.drawPath(poly_path([(bx - 4, 815), (bx - 4, 829), (bx + 7, 822)]), paint("#FBF5EA"))
        c.drawCircle(cue_x, 822, 13, paint("#F2C14E" if cue_on else "#5A534D"))
        text(c, "CUE", cue_x, 826, 9, "#2E2A28", "round", "center")
        lx = 286 if d == 0 else 514
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(lx, 812, 40, 20), 6, 6),
                    paint("#E94F9B" if load_on else "#5A534D"))
        text(c, "LOAD", lx + 20, 826, 9, "#FBF5EA", "round", "center")
        # knobs
        col = COLX[d]
        for k in ("high", "mid", "low"):
            g = D.get(k, 1.0)
            knob(c, col, KNOB_Y[k], 10.5, -1 + g if g <= 1 else 0, "#FBF5EA", ring=DECK[d] if g < 0.97 else None, shy=-2)
        knob(c, col, KNOB_Y["filt"], 12.5, filt_val(D.get("hp", 20), D.get("lp", 20000)), DECK[d], shy=-2)
        fy = fader_y(D.get("fader", 0.0) if D["state"] == "playing" else 0.0)
        paper(c, rrect_path(col - 14, fy - 7, 28, 14, 4), "#FBF5EA", sh=(-1, -2), sh_alpha=0.4)
        c.drawLine(col - 10, fy, col + 10, fy, paint("#2E2A28", 1, stroke=2))
        # VU
        vu = D.get("vu", -80) if D["state"] == "playing" else -80
        lit = int(clamp((vu + 42) / 40) * 10)
        vx = 402 if d == 0 else 438
        for i in range(10):
            yy = 732 - i * 10
            colr = "#5BBF6A" if i < 6 else "#F2C14E" if i < 8 else "#E8483B"
            c.drawRect(skia.Rect.MakeXYWH(vx - 4, yy, 8, 7), paint(colr if i < lit else "#2A2522"))
    xf = st["xfader"]
    xx = 386 + 68 * xf
    paper(c, rrect_path(xx - 9, XF_Y - 9, 18, 18, 4), "#FBF5EA", sh=(-1, -2), sh_alpha=0.4)
    c.restore()


# ============================================================ act lighting
def draw_lights(c, act, w, st):
    """Draw lighting for `act` with weight w (0..1)."""
    if w <= 0.01:
        return
    tf, e, kick, bphase = st["tq"], st["energy"], st["kick"], st["bar_phase"]
    scr = skia.BlendMode.kScreen
    if act == 0:
        c.save(); c.clipRect(skia.Rect.MakeXYWH(0, 0, LW, 846)); c.translate(420, 500); c.rotate(tf * 3)
        for i in range(14):
            a0 = math.radians(i * 360 / 14)
            p = poly_path([(0, 0), (900 * math.cos(a0 - 0.07), 900 * math.sin(a0 - 0.07)),
                           (900 * math.cos(a0 + 0.07), 900 * math.sin(a0 + 0.07))])
            c.drawPath(p, paint("#FFF1C9", w * (0.10 + 0.08 * e), blend=scr))
        c.restore()
        # string lights
        p = skia.Path(); p.moveTo(-10, 70); p.quadTo(420, 170, 850, 70)
        c.drawPath(p, paint("#4A3B30", w * 0.9, stroke=2.5))
        for i in range(15):
            u = (i + 0.5) / 15
            x = lerp(-10, 850, u); y = 70 + 4 * u * (1 - u) * 100 * 0.5 * 2 * 0.5 * 2 * 0.5 * 2 * 0.5 + 0 * u
            y = (1 - u) ** 2 * 70 + 2 * u * (1 - u) * 170 + u * u * 70 + 12
            col = ["#F2C14E", "#EE7B6A", "#5FB3AE", "#FBF5EA"][i % 4]
            on = (i % 2) == (st["beat_i"] % 2)
            gl = (0.35 + 0.65 * on) * (0.5 + 0.5 * e)
            c.drawCircle(x, y, 26, paint(col, w * 0.35 * gl, blend=scr, shader=skia.GradientShader.MakeRadial(
                skia.Point(x, y), 26, [argb(col, 1), argb(col, 0)])))
            c.drawCircle(x, y, 7, paint(col, w))
    elif act == 1:
        for i in range(36):
            x, y = h1(i, 11) * LW, 20 + h1(i, 12) * 400
            on = ((st["beat_i"] + i) % 9 == 0)
            s = 5 + 6 * h1(i, 13) + (8 * math.exp(-st["phase"] * 4) if on else 0)
            c.drawPath(star_path(x, y, s, s * 0.42, 4, rot=tf * 20 + i * 7), paint("#FFF3C4", w * (0.55 + 0.45 * on)))
        for i in range(14):
            x = 420 + 330 * math.sin(tf * 0.23 + i * 1.7) * (0.6 + 0.4 * h1(i, 3))
            y = 520 + 160 * math.sin(tf * 0.31 + i * 2.3)
            fl = 0.5 + 0.5 * math.sin(tf * 3 + i)
            c.drawCircle(x, y, 16, paint("#E9F59B", w * 0.5 * fl, blend=scr, shader=skia.GradientShader.MakeRadial(
                skia.Point(x, y), 16, [argb("#F4FFB0", 1), argb("#F4FFB0", 0)])))
            c.drawCircle(x, y, 3, paint("#FAFFD8", w * fl))
        for k, x0 in enumerate((60, 780)):
            a = math.radians(90 + (1 if k == 0 else -1) * (22 + 14 * math.sin(tf * 0.5 + k * 2)))
            p = poly_path([(x0, -20), (x0 + 900 * math.cos(a - 0.12), 900 * math.sin(a - 0.12)),
                           (x0 + 900 * math.cos(a + 0.12), 900 * math.sin(a + 0.12))])
            c.drawPath(p, paint("#7FD6D0", w * (0.08 + 0.08 * e), blend=scr))
    elif act == 2:
        # disco ball
        bx, by, r = 420, 118, 52
        c.drawLine(bx, 40, bx, by - r, paint("#9A918A", w, stroke=2))
        c.save(); c.clipPath(circle_path(bx, by, r), doAntiAlias=True)
        c.drawCircle(bx, by, r, paint("#8C8796", w))
        for iy in range(-6, 7):
            for ix in range(-6, 7):
                fx, fy = bx + ix * 9 + ((tf * 30) % 9), by + iy * 9
                br = 0.4 + 0.6 * h1(ix + math.floor(tf * 30 / 9), iy)
                c.drawRect(skia.Rect.MakeXYWH(fx - 4, fy - 4, 8, 8), paint("#E9E6F2", w * br))
        c.restore()
        c.drawCircle(bx, by, r, paint("#2E2A28", w * 0.5, stroke=2))
        for i in range(26):
            a = tf * 0.6 + i * 0.9
            rr = 160 + 260 * h1(i, 4)
            x, y = bx + rr * math.cos(a), by + 80 + rr * 0.6 * math.sin(a) + 200
            col = NEON[(i + st["bar_i"]) % 4]
            c.drawCircle(x, y, 6 + 4 * h1(i), paint(col, w * (0.35 + 0.4 * e), blend=scr))
        for k, x0 in enumerate((110, 270, 570, 730)):
            ang = math.radians(90 + 32 * math.sin(2 * math.pi * (bphase + k / 4)))
            col = NEON[(k + st["bar_i"]) % len(NEON)]
            p = poly_path([(x0, 40), (x0 + 1000 * math.cos(ang - 0.05), 40 + 1000 * math.sin(ang - 0.05)),
                           (x0 + 1000 * math.cos(ang + 0.05), 40 + 1000 * math.sin(ang + 0.05))])
            c.drawPath(p, paint(col, w * (0.10 + 0.22 * kick * e), blend=scr))
            c.drawCircle(x0, 44, 9, paint(col, w))
    elif act == 3:
        c.save(); c.translate(420, -120); c.rotate(4 * math.sin(tf * 0.3))
        for i in range(8):
            a = math.radians(90 + (i - 3.5) * 11)
            p = poly_path([(0, 0), (1300 * math.cos(a - 0.04), 1300 * math.sin(a - 0.04)),
                           (1300 * math.cos(a + 0.04), 1300 * math.sin(a + 0.04))])
            c.drawPath(p, paint("#FFFBEA", w * (0.14 + 0.08 * math.sin(tf + i)), blend=scr))
        c.restore()
        for i in range(10):
            per = 9 + 5 * h1(i, 1)
            u = ((tf / per) + h1(i, 2)) % 1
            x = 60 + 720 * h1(i, 3) + 40 * math.sin(tf * 1.2 + i)
            y = -40 + u * 950
            c.save(); c.translate(x, y); c.rotate(30 * math.sin(tf * 1.5 + i))
            p = skia.Path(); p.moveTo(0, -22); p.quadTo(14, 0, 0, 22); p.quadTo(-14, 0, 0, -22); p.close()
            paper(c, p, "#FFFFFF", alpha=w, sh=(2, 3), sh_alpha=0.15)
            c.drawLine(0, -22, 0, 26, paint("#D8D0E8", w, stroke=1.5))
            c.restore()
    else:
        encore = st["encore"]
        # LED screen content
        c.save(); c.clipPath(rrect_path(166, 108, 508, 298, 18), doAntiAlias=True)
        spec = st["spec"]
        for i in range(32):
            v = spec[i]
            hh = 280 * v
            col = NEON[i * len(NEON) // 32] if not encore else NEON[(i + st["beat_i"]) % len(NEON)]
            c.drawRect(skia.Rect.MakeXYWH(172 + i * 15.8, 400 - hh, 12, hh), paint(col, w * 0.55))
        c.drawPath(spark_path(420, 250, 70 * (1 + 0.3 * kick), 8, 9.0, rot=tf * 30), paint("#FBF5EA", w * 0.9))
        c.restore()
        n = 12
        for i in range(n):
            a = math.radians(90 + (i - (n - 1) / 2) * (9 + 4 * math.sin(tf * (1.4 if encore else 0.8))))
            hue = NEON[(i + (st["beat_i"] if encore else st["bar_i"])) % len(NEON)]
            c.drawLine(420, 420, 420 + 1400 * math.cos(a), 420 - 1400 * math.sin(a) * -1,
                       paint(hue, w * (0.25 + 0.45 * kick * e), stroke=3, blend=scr))
        for x0 in (55, 785):
            col = "#FF6AD5" if encore else "#4FD1E9"
            ang = math.radians(90 + (1 if x0 < 400 else -1) * (25 + 20 * math.sin(2 * math.pi * bphase)))
            p = poly_path([(x0, 60), (x0 + 1000 * math.cos(ang - 0.06), 60 + 1000 * math.sin(ang - 0.06)),
                           (x0 + 1000 * math.cos(ang + 0.06), 60 + 1000 * math.sin(ang + 0.06))])
            c.drawPath(p, paint(col, w * (0.12 + 0.2 * kick), blend=scr))


def draw_pyro(c, st):
    for (t0, strength) in st["pyro"]:
        u = st["tq"] - t0
        if not (0 <= u < 1.4):
            continue
        hgt = 340 * strength * (ease_out(u / 0.18) if u < 0.18 else math.exp(-(u - 0.18) * 2.2))
        for x0 in (95, 745):
            for layer, (col, sc) in enumerate((("#E8483B", 1.0), ("#F28C28", 0.72), ("#F9D24A", 0.45))):
                p = skia.Path()
                wob = [math.sin(st["tq"] * 18 + k + layer) * 10 for k in range(4)]
                base = 650
                p.moveTo(x0 - 38 * sc, base)
                p.cubicTo(x0 - 50 * sc + wob[0], base - hgt * 0.4 * sc, x0 - 20 * sc + wob[1], base - hgt * 0.8 * sc,
                          x0 + wob[2], base - hgt * sc)
                p.cubicTo(x0 + 20 * sc + wob[3], base - hgt * 0.8 * sc, x0 + 50 * sc + wob[0], base - hgt * 0.4 * sc,
                          x0 + 38 * sc, base)
                p.close()
                c.drawPath(p, paint(col, 0.92))
            c.drawCircle(x0, 640, 120, paint("#FF8A3D", 0.25 * clamp(hgt / 300), blend=skia.BlendMode.kScreen,
                                             shader=skia.GradientShader.MakeRadial(skia.Point(x0, 600), 200,
                                                                                   [argb("#FFB060", 1), argb("#FFB060", 0)])))


def draw_speakers(c, st):
    k = st["kick"]
    for x in (18, 712):
        paper(c, rrect_path(x, 420, 110, 222, 14), "#3A3431", sh=(4, 6), sh_alpha=0.35)
        c.drawCircle(x + 55, 470, 18, paint("#1E1A18"))
        c.drawCircle(x + 55, 470, 9 * (1 + 0.15 * k), paint("#6E655E"))
        r = 38 * (1 + 0.10 * k)
        c.drawCircle(x + 55, 570, 44, paint("#1E1A18"))
        c.drawCircle(x + 55, 570, r, paint("#57504A"))
        c.drawCircle(x + 55, 570, r * 0.42, paint("#2E2A28"))
        c.drawCircle(x + 55, 570, r, paint("#000000", 0.4, stroke=2))


def draw_crowd(c, st, amount):
    if amount <= 0.02:
        return
    n = 22
    for i in range(n):
        x = 20 + i * (LW - 40) / (n - 1) + 10 * (h1(i, 1) - 0.5)
        ph = st["phase"] + h1(i, 2) * 0.3
        bob = 10 * math.exp(-(ph % 1) * 5) * st["energy"]
        hy = 1010 - 30 * h1(i, 3) + bob
        col = "#1A1420" if st["act"] in (2, 4) else "#3B2E36"
        c.drawCircle(x, hy, 20 + 4 * h1(i, 4), paint(col, amount))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x - 26, hy + 14, 52, 80), 20, 20), paint(col, amount))
        up = st["hands_up_crowd"] * (h1(i, 5) > 0.35)
        if up:
            for sg in (-1, 1):
                wav = 8 * math.sin(st["tq"] * 4 + i + sg)
                c.drawLine(x + sg * 18, hy + 22, x + sg * 34 + wav, hy - 60 + bob, paint(col, amount, stroke=11))
                c.drawCircle(x + sg * 34 + wav, hy - 64 + bob, 8, paint(col, amount))


# ============================================================ notes / confetti
def note_path(kind, s):
    p = skia.Path()
    if kind == 0:  # eighth
        p.addOval(skia.Rect.MakeXYWH(-14 * s, 6 * s, 20 * s, 14 * s))
        p.addRect(skia.Rect.MakeXYWH(3 * s, -26 * s, 4 * s, 38 * s))
        p.moveTo(7 * s, -26 * s); p.cubicTo(20 * s, -18 * s, 22 * s, -8 * s, 16 * s, 0); p.cubicTo(18 * s, -10 * s, 12 * s, -14 * s, 7 * s, -16 * s); p.close()
    else:  # beamed pair
        p.addOval(skia.Rect.MakeXYWH(-24 * s, 8 * s, 18 * s, 13 * s))
        p.addOval(skia.Rect.MakeXYWH(6 * s, 4 * s, 18 * s, 13 * s))
        p.addRect(skia.Rect.MakeXYWH(-9 * s, -22 * s, 4 * s, 36 * s))
        p.addRect(skia.Rect.MakeXYWH(21 * s, -26 * s, 4 * s, 36 * s))
        p.moveTo(-9 * s, -22 * s); p.lineTo(25 * s, -26 * s); p.lineTo(25 * s, -18 * s); p.lineTo(-9 * s, -14 * s); p.close()
    return p


def draw_notes(c, st, beats_t, energy_at):
    tq = st["tq"]
    i1 = int(np.searchsorted(beats_t, tq, "right"))
    i0 = int(np.searchsorted(beats_t, tq - 4.0, "left"))
    srcs = [(73, 420), (767, 420), (252, 300), (588, 300)]
    for i in range(i0, i1):
        tb = beats_t[i]
        e = energy_at(tb)
        n = (1 if e > 0.25 else 0) + (1 if e > 0.55 else 0) + (1 if e > 0.8 and h1(i, 9) > 0.5 else 0)
        for j in range(n):
            if h1(i, j, 1) > 0.85:
                continue
            age = tq - tb
            life = 3.2 + 0.8 * h1(i, j, 2)
            if age > life:
                continue
            sx, sy = srcs[int(h1(i, j, 3) * 4) % 4]
            vy = 70 + 60 * h1(i, j, 4)
            amp = 14 + 26 * h1(i, j, 5)
            x = sx + (h1(i, j, 6) - 0.5) * 60 + amp * math.sin(age * (1.6 + h1(i, j, 7)) + i)
            y = sy - vy * age
            sc = 0.9 + 0.5 * h1(i, j, 8)
            pop = ease_out_back(age / 0.25, 2.5)
            alpha = clamp((life - age) / 0.9)
            col = ["#E8725A", "#F2C14E", "#3F8F8A", "#7B5EA7", "#FBF5EA", "#EE7B6A"][int(h1(i, j, 10) * 6) % 6]
            c.save(); c.translate(x, y); c.rotate(18 * math.sin(age * 2 + i)); c.scale(pop * sc, pop * sc)
            p = note_path(int(h1(i, j, 11) * 2), 1.0)
            paper(c, p, col, alpha=alpha, sh=(2, 3), sh_alpha=0.3)
            c.drawPath(p, paint("#2E2A28", alpha * 0.5, stroke=1.5))
            c.restore()


def draw_confetti(c, st):
    tq = st["tq"]
    for (t0, ox, oy) in st["confetti"]:
        age = tq - t0
        if not (0 <= age < 2.4):
            continue
        for k in range(40):
            a = math.radians(-90 + (h1(t0, k, 1) - 0.5) * 160)
            v = 380 + 420 * h1(t0, k, 2)
            x = ox + v * math.cos(a) * age
            y = oy + v * math.sin(a) * age + 0.5 * 900 * age * age
            col = ["#E8725A", "#F2C14E", "#3F8F8A", "#7B5EA7", "#F2A7B5", "#8DB46E"][k % 6]
            c.save(); c.translate(x, y); c.rotate(age * 400 * (h1(t0, k, 3) - 0.5) + k * 20)
            sq = abs(math.cos(age * 8 + k))
            c.drawRect(skia.Rect.MakeXYWH(-7, -4 * sq, 14, 8 * sq + 1), paint(col, clamp(2.4 - age)))
            c.restore()


def draw_banner(c, st, act_times):
    tf = st["tf"]
    act = st["act"]
    ta = act_times[act]
    u = (tf - ta + 0.4) / 0.8
    show = act
    sy = 1.0
    if 0 <= u < 1 and act > 0:
        sy = abs(math.cos(math.pi * u))
        if u < 0.5:
            show = act - 1
    col = ACT_COL[show]
    a, b = ACT_NAME[show]
    c.save(); c.translate(26, 26); c.scale(1, max(sy, 0.02))
    p = poly_path([(0, 0), (330, 0), (310, 38), (330, 76), (0, 76)])
    paper(c, p, "#FBF5EA", sh=(4, 6), sh_alpha=0.3)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 12, 76), paint(col))
    text(c, a, 26, 30, 20, col if show not in (3,) else "#5C8FB0", "handb")
    text(c, b, 26, 64, 30, "#2E2A28", "handb")
    c.restore()
