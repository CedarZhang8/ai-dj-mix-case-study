"""Shared helpers for the paper-style video: palette, fonts, deterministic noise, paper drawing."""
import math
import numpy as np
import skia

W, H = 1920, 1080
FPS = 30
INTRO = 3.0
OUTRO = 4.0


def hexc(h, a=1.0):
    h = h.lstrip("#")
    return skia.Color4f(int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def argb(h, a=1.0):
    h = h.lstrip("#")
    return skia.Color(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(round(a * 255)))


PAL = dict(
    paper="#EFE4D2", kraft="#D8BE97", kraft_d="#B99B72", ink="#2E2A28", ink2="#45403B", cream="#FBF5EA",
    terra="#D97757", terra_d="#B85C3F", teal="#3F8F8A", teal_d="#2D6B67", mustard="#E6B84F",
    coral="#EE7B6A", sky="#A9CFE0", plum="#7B5EA7", green="#8DB46E", pink="#F2A7B5", gold="#F2C14E",
    red="#D9483B", white="#FFFFFF", grey="#9A918A",
)
DECK = ["#D97757", "#3F8F8A"]
DECK_D = ["#B85C3F", "#2D6B67"]
WAVE = dict(low="#E8725A", mid="#F2C14E", high="#FBF2E0")

_FM = skia.FontMgr()
_TF = {}


def tf(name):
    if name not in _TF:
        fam, bold = {
            "hand": ("Chalkboard SE", False), "handb": ("Chalkboard SE", True), "mark": ("Marker Felt", True),
            "round": ("Arial Rounded MT Bold", False), "uni": ("Arial Unicode MS", False),
            "avenir": ("Avenir Next", True),
        }[name]
        _TF[name] = _FM.matchFamilyStyle(fam, skia.FontStyle.Bold() if bold else skia.FontStyle.Normal())
    return _TF[name]


_FONTS = {}


def font(name, size):
    k = (name, round(size, 1))
    if k not in _FONTS:
        _FONTS[k] = skia.Font(tf(name), size)
    return _FONTS[k]


def needs_uni(s):
    return any(ord(ch) > 0x24F for ch in s)


def text(c, s, x, y, size, color="#2E2A28", face="hand", align="left", alpha=1.0, maxw=None):
    if needs_uni(s) and face in ("hand", "handb", "round", "avenir"):
        face = "uni"
    f = font(face, size)
    w = f.measureText(s)
    if maxw and w > maxw:
        while len(s) > 1 and f.measureText(s + "…") > maxw:
            s = s[:-1]
        s = s + "…"
        w = f.measureText(s)
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    c.drawString(s, x, y, f, skia.Paint(Color=hexc(color, alpha), AntiAlias=True))
    return w


def h1(a, b=0.0, c=0.0):
    x = math.sin(a * 12.9898 + b * 78.233 + c * 37.719) * 43758.5453
    return x - math.floor(x)


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out_back(x, s=1.70158):
    x = clamp(x) - 1
    return x * x * ((s + 1) * x + s) + 1


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def lerp(a, b, t):
    return a + (b - a) * t


def paint(color, alpha=1.0, stroke=None, cap=True, blend=None, shader=None, blur=None):
    p = skia.Paint(AntiAlias=True)
    p.setColor4f(hexc(color, alpha) if isinstance(color, str) else color)
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        if cap:
            p.setStrokeCap(skia.Paint.kRound_Cap)
            p.setStrokeJoin(skia.Paint.kRound_Join)
    if blend is not None:
        p.setBlendMode(blend)
    if shader is not None:
        p.setShader(shader)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p


SHADOW = {}


def shadow_paint(alpha=0.28, blur=2.5):
    k = (alpha, blur)
    if k not in SHADOW:
        SHADOW[k] = paint("#2E2A28", alpha, blur=blur if blur else None)
    return SHADOW[k]


def paper(c, path, color, alpha=1.0, sh=(3.0, 4.0), sh_alpha=0.28, edge=True, blur=2.5):
    """Draw a paper cut-out: soft drop shadow, flat fill, faint darker edge."""
    if sh:
        c.save(); c.translate(sh[0], sh[1]); c.drawPath(path, shadow_paint(sh_alpha * alpha, blur)); c.restore()
    c.drawPath(path, paint(color, alpha))
    if edge:
        c.drawPath(path, paint("#2E2A28", 0.18 * alpha, stroke=1.2))


def rrect_path(x, y, w, h, r):
    p = skia.Path()
    p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r))
    return p


def circle_path(x, y, r):
    p = skia.Path(); p.addCircle(x, y, r); return p


def poly_path(pts, close=True):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if close:
        p.close()
    return p


def star_path(cx, cy, r_out, r_in, n=5, rot=-90.0):
    pts = []
    for i in range(2 * n):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + i * 180.0 / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return poly_path(pts)


def spark_path(cx, cy, r, n=8, seed=0.0, rot=0.0):
    """Claude-like spark: n rounded rays of slightly uneven length."""
    p = skia.Path()
    for i in range(n):
        a = math.radians(rot + i * 360.0 / n)
        L = r * (0.78 + 0.22 * h1(seed, i))
        w = r * 0.16
        ca, sa = math.cos(a), math.sin(a)
        px, py = -sa * w, ca * w
        tipx, tipy = cx + ca * L, cy + sa * L
        p.moveTo(cx + px * 0.6, cy + py * 0.6)
        p.quadTo(cx + ca * L * 0.55 + px, cy + sa * L * 0.55 + py, tipx, tipy)
        p.quadTo(cx + ca * L * 0.55 - px, cy + sa * L * 0.55 - py, cx - px * 0.6, cy - py * 0.6)
        p.close()
    p.addCircle(cx, cy, r * 0.2)
    return p


def make_texture(seed=7):
    """Paper grain texture (gray around 128) for soft-light overlay."""
    rng = np.random.default_rng(seed)
    g = rng.normal(0, 1, (H, W)) * 9
    lo = rng.normal(0, 1, (H // 40 + 2, W // 40 + 2))
    from scipy.ndimage import zoom, gaussian_filter
    blot = zoom(gaussian_filter(lo, 1.0), 40, order=1)[:H, :W] * 10
    tex = np.clip(128 + g + blot, 0, 255).astype(np.uint8)
    # fibers
    for _ in range(900):
        x, y = rng.integers(0, W), rng.integers(0, H)
        L = rng.integers(8, 40); a = rng.uniform(0, np.pi)
        for k in range(L):
            xx, yy = int(x + k * np.cos(a)), int(y + k * np.sin(a))
            if 0 <= xx < W and 0 <= yy < H:
                tex[yy, xx] = max(0, tex[yy, xx] - 22)
    rgba = np.dstack([tex, tex, tex, np.full_like(tex, 255)])
    return skia.Image.fromarray(np.ascontiguousarray(rgba))
