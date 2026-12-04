"""Clawd (Claude Code's pixel crab) as a paper cut-out DJ, with act outfits.
Local frame: origin at body top-centre; body spans x -161..161, y 0..231 (scale 1.25 of the 400px sprite)."""
import math
import skia
from vid_common import *

S = 1.25
BODY = (-161, 0, 322, 231)
ARMS = (-236, 77.5, 472, 79)          # side stubs band
EYES = [(-116, 37.5), (76, 37.5)]     # top-left of each 40x40 eye
EYE = 40
LEGS = [-161, -81, 39, 121]           # left x of each 40-wide leg
LEG_Y, LEG_H, LEG_W = 231, 84, 40
CORAL, CORAL_D, CORAL_L = "#EC6B50", "#C9533B", "#F4846A"
EYE_C = "#1D1A19"
CX, FEET_Y = 420, 592
TOP_Y = FEET_Y - (LEG_Y + LEG_H)      # 277


def world_of(st):
    """Return function mapping local (x, y) to world, matching draw transform (no squash)."""
    ox, oy = CX, TOP_Y + st["body_dy"]
    a = math.radians(st["sway"])
    px, py = 0, LEG_Y + LEG_H
    def f(x, y):
        dx, dy = x - px, y - py
        return ox + px + dx * math.cos(a) - dy * math.sin(a), oy + py + dx * math.sin(a) + dy * math.cos(a)
    return f


def _acc(c, name, part, st):
    t = st["tq"]
    if part == "behind":
        if name == "wings":
            flap = 10 * math.sin(t * 2.6)
            for sg in (-1, 1):
                c.save(); c.translate(sg * 200, 100); c.rotate(sg * (-14 + flap))
                for k in range(4):
                    L = 170 - k * 26
                    p = skia.Path(); p.moveTo(0, 0)
                    p.cubicTo(sg * L * 0.5, -70 + k * 18, sg * L, -36 + k * 22, sg * L, 8 + k * 16)
                    p.cubicTo(sg * L * 0.6, 30 + k * 12, sg * 30, 34, 0, 18); p.close()
                    paper(c, p, "#FFF3D2" if k % 2 == 0 else "#F8E2A8", sh=(2, 3), sh_alpha=0.25)
                    c.drawPath(p, paint("#D9B25A", 0.9, stroke=2))
                c.restore()
        elif name == "cape":
            w = math.sin(t * 4.0)
            p = skia.Path(); p.moveTo(-150, 14)
            p.cubicTo(-230, 120, -250 + 24 * w, 240, -205 + 30 * w, 330)
            p.lineTo(205 + 30 * w, 330)
            p.cubicTo(250 - 24 * w, 240, 230, 120, 150, 14); p.close()
            paper(c, p, "#C8323A", sh=(4, 6), sh_alpha=0.3)
            c.drawPath(p, paint("#8E1F27", 0.4, stroke=3))
        return
    if part == "body" and name == "chain":
        for i in range(15):
            u = i / 14
            x = -125 + 250 * u
            y = 172 + 34 * math.sin(math.pi * u)
            c.drawRect(skia.Rect.MakeXYWH(x - 6, y - 6, 12, 12), paint("#E8B93A"))
            c.drawRect(skia.Rect.MakeXYWH(x - 6, y - 6, 12, 12), paint("#A47A1C", 0.8, stroke=1.5))
        paper(c, star_path(0, 222, 20, 9, 5), "#F2C14E", sh=(2, 2), sh_alpha=0.3)
        return
    if part == "top":
        if name == "sunhat":
            p = skia.Path(); p.addOval(skia.Rect.MakeXYWH(-205, -26, 410, 44))
            paper(c, p, "#E7C78E", sh=(3, 5), sh_alpha=0.3)
            paper(c, rrect_path(-104, -92, 208, 82, 40), "#E9CC96", sh=(2, 3), sh_alpha=0.25)
            c.drawRect(skia.Rect.MakeXYWH(-104, -32, 208, 18), paint("#3F8F8A"))
            for i in range(-90, 100, 15):
                c.drawLine(i, -84, i + 5, -34, paint("#C9A66A", 0.5, stroke=1.2))
        elif name == "beanie":
            p = skia.Path(); p.moveTo(-170, 22); p.cubicTo(-170, -105, 170, -105, 170, 22); p.close()
            paper(c, p, "#3F8F8A", sh=(2, 4), sh_alpha=0.3)
            for i in range(-150, 160, 22):
                c.drawLine(i, 4, i * 0.8, -62, paint("#5FAEA8", 0.7, stroke=3))
            paper(c, rrect_path(-174, -4, 348, 34, 12), "#2D6B67", sh=(0, 2), sh_alpha=0.25)
            paper(c, star_path(0, -86, 30, 22, 14), "#FBF5EA", sh=(2, 3), sh_alpha=0.3)
        elif name == "cap":
            p = skia.Path(); p.moveTo(-150, 18); p.cubicTo(-150, -88, 150, -88, 150, 18); p.close()
            paper(c, p, "#45403B", sh=(2, 4), sh_alpha=0.3)
            c.save(); c.translate(110, -38); c.rotate(-32)
            paper(c, rrect_path(-12, -15, 118, 28, 14), "#E94F9B", sh=(2, 3), sh_alpha=0.3)
            c.restore()
            paper(c, spark_path(-40, -40, 22, 8, 3.0), "#E94F9B", sh=None)
        elif name == "halo":
            bob = 6 * math.sin(t * 2.0)
            r = skia.Rect.MakeXYWH(-90, -66 + bob, 180, 38)
            c.drawOval(r, paint("#FFE9A0", 0.6, stroke=18, blur=8))
            c.drawOval(r, paint("#F2C14E", 1, stroke=9))
        elif name == "crown":
            pts = [(-92, 6), (-92, -70), (-54, -32), (-20, -90), (0, -42), (20, -90), (54, -32), (92, -70), (92, 6)]
            paper(c, poly_path(pts), "#F2C14E", sh=(3, 4), sh_alpha=0.3)
            for (x, y, col) in ((-54, -10, "#E8725A"), (0, -14, "#3F8F8A"), (54, -10, "#E8725A")):
                c.drawRect(skia.Rect.MakeXYWH(x - 8, y - 8, 16, 16), paint(col))
        return
    if part == "face":
        if name == "sunglasses":   # pixel "deal with it" shades
            c.drawRect(skia.Rect.MakeXYWH(-140, 32, 280, 14), paint(EYE_C))
            for x0 in (-130, 62):
                c.drawRect(skia.Rect.MakeXYWH(x0, 32, 68, 34), paint(EYE_C))
                c.drawRect(skia.Rect.MakeXYWH(x0 + 12, 66, 44, 12), paint(EYE_C))
                c.drawRect(skia.Rect.MakeXYWH(x0 + 10, 40, 10, 10), paint("#FFFFFF", 0.85))
                c.drawRect(skia.Rect.MakeXYWH(x0 + 22, 52, 8, 8), paint("#FFFFFF", 0.6))
        elif name == "visor":
            paper(c, rrect_path(-150, 26, 300, 64, 24), "#15121C", sh=(2, 3), sh_alpha=0.35)
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-150, 26, 300, 64), 24, 24), paint("#E94F9B", 1, stroke=3))
            sx = -128 + 256 * st["phase"]
            c.drawRect(skia.Rect.MakeXYWH(sx - 10, 34, 20, 48), paint("#4FD1E9", 0.85))
            for i in range(-126, 130, 18):
                c.drawRect(skia.Rect.MakeXYWH(i - 3, 55, 6, 6), paint("#4FD1E9", 0.5 + 0.5 * (abs(i - sx) < 24)))
        elif name == "starglasses":
            for ex, ey in EYES:
                p = star_path(ex + EYE / 2, ey + EYE / 2, 48, 23, 5)
                c.drawPath(p, paint("#F28FB0")); c.drawPath(p, paint("#F2C14E", 1, stroke=5))
            c.drawLine(-56, 50, 56, 50, paint("#F2C14E", 1, stroke=5, cap=False))


TOPS = ("sunhat", "beanie", "cap", "halo", "crown")
FACES = ("sunglasses", "visor", "starglasses")
BEHIND = ("wings", "cape")


def _with_acc(c, st, part):
    for name, dx, dy, rot, al in st["accs"]:
        ok = (part == "top" and name in TOPS) or (part == "face" and name in FACES) or \
             (part == "behind" and name in BEHIND) or (part == "body" and name == "chain")
        if not ok or al <= 0.01:
            continue
        c.save(); c.translate(dx, dy); c.rotate(rot)
        if al < 0.99:
            c.saveLayerAlpha(None, int(al * 255))
        _acc(c, name, part, st)
        if al < 0.99:
            c.restore()
        c.restore()


def draw_clawd(c, st):
    c.save()
    c.translate(CX, TOP_Y + st["body_dy"])
    piv = LEG_Y + LEG_H
    c.translate(0, piv); c.rotate(st["sway"]); c.scale(2 - st["squash"], st["squash"]); c.translate(0, -piv)
    _with_acc(c, st, "behind")
    # legs (each can lift)
    for k, lx in enumerate(LEGS):
        lift = st["legs"][k]
        p = rrect_path(lx, LEG_Y - 6, LEG_W, LEG_H + 6 - lift, 3)
        paper(c, p, CORAL_D if k in (1, 2) else CORAL, sh=(4, 5), sh_alpha=0.3)
    # body + side stubs as one paper cut-out
    body = skia.Path()
    body.addRect(skia.Rect.MakeXYWH(*BODY))
    stub = skia.Path(); stub.addRect(skia.Rect.MakeXYWH(*ARMS))
    sil = skia.Op(body, stub, skia.PathOp.kUnion_PathOp)
    paper(c, sil, CORAL, sh=(6, 8), sh_alpha=0.32, blur=4)
    c.drawRect(skia.Rect.MakeXYWH(-161, 0, 322, 10), paint(CORAL_L, 0.6))
    for sg in (-1, 1):
        c.drawLine(sg * 161, 80, sg * 161, 154, paint(CORAL_D, 0.5, stroke=2, cap=False))
    _with_acc(c, st, "body")
    # spark emblem (pulses with the kick)
    pulse = 1 + 0.2 * st["kick"]
    paper(c, spark_path(0, 140, 26 * pulse, 8, 1.0, rot=st["tq"] * 20), "#FBF5EA", sh=None)
    # headphones: band over the top, square cups on the sides
    band = skia.Path(); band.moveTo(-168, 40); band.cubicTo(-176, -78, 176, -78, 168, 40)
    c.drawPath(band, paint("#2E2A28", 1, stroke=16))
    c.drawPath(band, paint("#5A534D", 1, stroke=5))
    _with_acc(c, st, "top")
    for sg in (-1, 1):
        x0 = sg * 168 - 20
        paper(c, rrect_path(x0, 6, 40, 70, 8), "#2E2A28", sh=(3, 4), sh_alpha=0.3)
        c.drawRect(skia.Rect.MakeXYWH(x0 + (26 if sg < 0 else 4), 14, 10, 54), paint("#3F8F8A"))
        c.drawRect(skia.Rect.MakeXYWH(sg * 168 - 5, 34, 10, 10), paint(DECK[1 if sg < 0 else 0], 0.35 + 0.65 * st["kick"]))
    # eyes
    mode = st["eyes"]
    for ex, ey in EYES:
        ey2 = ey + st["look"]
        if mode == "open":
            h = max(6, EYE * st["blink"])
            c.drawRect(skia.Rect.MakeXYWH(ex, ey2 + (EYE - h) / 2, EYE, h), paint(EYE_C))
        elif mode == "happy":   # pixel ^
            for (dx, dy) in ((0, 24), (10, 14), (20, 4), (30, 14), (40, 24)):
                c.drawRect(skia.Rect.MakeXYWH(ex + dx - 5, ey2 + dy - 4, 10, 10), paint(EYE_C))
        elif mode == "closed":  # pixel v / flat
            for (dx, dy) in ((0, 16), (10, 24), (20, 28), (30, 24), (40, 16)):
                c.drawRect(skia.Rect.MakeXYWH(ex + dx - 5, ey2 + dy - 4, 10, 8), paint(EYE_C))
    _with_acc(c, st, "face")
    # hype sparkles (pixel plus signs)
    if st.get("hype", 0) > 0:
        for k in range(6):
            a = st["tq"] * 2 + k * 1.05
            x, y = 250 * math.cos(a), 110 + 150 * math.sin(a)
            s_ = 8 + 6 * abs(math.sin(st["tq"] * 8 + k))
            col = ["#F2C14E", "#FBF5EA", "#3F8F8A"][k % 3]
            c.drawRect(skia.Rect.MakeXYWH(x - s_ / 2, y - s_ * 1.5, s_, s_ * 3), paint(col, st["hype"]))
            c.drawRect(skia.Rect.MakeXYWH(x - s_ * 1.5, y - s_ / 2, s_ * 3, s_), paint(col, st["hype"]))
    c.restore()


def _ik(sx, sy, tx, ty, a, b, bend):
    dx, dy = tx - sx, ty - sy
    d = clamp(math.hypot(dx, dy), abs(a - b) + 1, a + b - 1)
    ang = math.atan2(dy, dx)
    A = math.acos(clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1)) * bend
    ex, ey = sx + a * math.cos(ang - A), sy + a * math.sin(ang - A)
    return (ex, ey), (sx + d * math.cos(ang), sy + d * math.sin(ang))


def draw_clawd_arms(c, st):
    W_ = world_of(st)
    for side, (tx, ty) in zip((-1, 1), st["hands"]):
        sx, sy = W_(side * 226, 117)           # outer end of the side stub
        seg = 140.0
        dist = math.hypot(tx - sx, ty - sy)
        if dist > 0.96 * 2 * seg:              # cartoon stretch: arm telescopes to reach far knobs
            seg = dist / (2 * 0.96)
        cands = [_ik(sx, sy, tx, ty, seg, seg, bnd) for bnd in (1.0, -1.0)]
        (ex, ey), (hx, hy) = max(cands, key=lambda r: abs(r[0][0] - CX) + 0.3 * (sy - r[0][1]))
        q = lambda v: round(v / 3) * 3          # snap to a 3px grid for a pixel feel
        pts = [(q(sx), q(sy)), (q(ex), q(ey)), (q(hx), q(hy))]
        arm = poly_path(pts, close=False)
        p_sh = paint("#2E2A28", 0.25, stroke=26, blur=3); p_sh.setStrokeCap(skia.Paint.kSquare_Cap); p_sh.setStrokeJoin(skia.Paint.kMiter_Join)
        c.save(); c.translate(4, 6); c.drawPath(arm, p_sh); c.restore()
        p_arm = paint(CORAL_D, 1, stroke=24); p_arm.setStrokeCap(skia.Paint.kSquare_Cap); p_arm.setStrokeJoin(skia.Paint.kMiter_Join)
        c.drawPath(arm, p_arm)
        p_in = paint(CORAL, 1, stroke=14); p_in.setStrokeCap(skia.Paint.kSquare_Cap); p_in.setStrokeJoin(skia.Paint.kMiter_Join)
        c.drawPath(arm, p_in)
        c.drawRect(skia.Rect.MakeXYWH(q(ex) - 15, q(ey) - 15, 30, 30), paint(CORAL_D))
        paper(c, rrect_path(q(hx) - 19, q(hy) - 19, 38, 38, 4), CORAL, sh=(3, 4), sh_alpha=0.35)
        c.drawRect(skia.Rect.MakeXYWH(q(hx) - 19, q(hy) - 19, 38, 8), paint(CORAL_L, 0.7))
        if st.get("snap") and side == 1 and st["snap"] > 0:
            for k in range(6):
                a = math.radians(k * 60 + 15)
                r0, r1 = 30, 30 + 18 * st["snap"]
                c.drawLine(hx + r0 * math.cos(a), hy + r0 * math.sin(a), hx + r1 * math.cos(a), hy + r1 * math.sin(a),
                           paint("#F2C14E", st["snap"], stroke=5, cap=False))


REST = [(222, 650), (618, 650)]   # image-left hand on deck B jog, image-right on deck A
UP = [(118, 178), (722, 178)]
SNAP = (735, 300)
NOTE_SRC = [(73, 420), (767, 420), (252, 300), (588, 300)]
