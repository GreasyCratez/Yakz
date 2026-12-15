"""The Yakz face print (0.3.0: more detail in the mouth, the letters and the print): the flat artwork that tools/render_pedal.py lays on the 3D box.

    python tools/face_paint.py            writes tools/chassis/face.png (RGBA: alpha 0 on the bare die-cast rim)

A black enamel top inside a bare silver rim, in the real envelope-filter pedal's own medium (flat poster colour on
black): six knob legends and names in one row, the SWEEP toggle with its arrows, a lamp that is printed but never lit,
the Greasy.wtf mark in white, and, where the real face carries its giant psychedelic name, ours: a magenta open mouth
(talking, the Vowel and Formant voices) and YAKZ in flared orange 1970s poster letters with a magenta shadow.
Everything is drawn from code with fixed seeds. Nothing is traced or copied. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402
import bent_board  # noqa: E402  (only its bezier helper)

K = 5                                                # texture pixels per face unit
FONT_BLOCK = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")

INK = (14, 14, 16)
WHITE = (246, 246, 242)
MAGENTA = (190, 44, 170)
MAGENTA_DK = (112, 20, 104)
MAGENTA_HI = (222, 96, 204)
ORANGE = (247, 150, 30)
ORANGE_HI = (255, 196, 96)
ORANGE_DK = (176, 92, 10)
LENS_OFF = (110, 14, 14)


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


def font(path, size):
    return ImageFont.truetype(path, int(round(size * K)))


class Canvas:
    def __init__(self):
        self.im = Image.new("RGBA", (G.FW * K, G.FH * K), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def fill_mask(self, mask, col, at=(0, 0)):
        self.im.paste(Image.new("RGBA", mask.size, tuple(col) + (255,)), at, mask)

    def disc(self, cx, cy, r, col):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=tuple(col) + (255,))

    def ring(self, cx, cy, r, w, col):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], outline=tuple(col) + (255,),
                       width=max(1, int(round(w * K))))

    def line(self, pts, w, col):
        self.d.line([(x * K, y * K) for x, y in pts], fill=tuple(col) + (255,), width=max(1, int(round(w * K))), joint="curve")

    def poly(self, pts, col):
        self.d.polygon([(x * K, y * K) for x, y in pts], fill=tuple(col) + (255,))

    def text(self, xy, s, size, col=WHITE, path=FONT_SEMI, anchor="mm", track=0.0, sx=1.0, rot=0.0):
        """Text centred on xy (face units); sx squeezes it sideways, rot turns it (degrees, anticlockwise)."""
        fnt = font(path, size)
        probe = ImageDraw.Draw(Image.new("L", (4, 4)))
        ws = [probe.textlength(ch, font=fnt) for ch in s]
        total = sum(ws) + track * K * (len(s) - 1)
        asc, desc = fnt.getmetrics()
        t = Image.new("L", (int(total) + 8 * K, asc + desc + 4 * K), 0)
        td = ImageDraw.Draw(t)
        x = 4 * K
        for ch, w_ in zip(s, ws):
            td.text((x, 2 * K), ch, font=fnt, fill=255)
            x += w_ + track * K
        bb = t.getbbox()
        if bb is None:
            return
        t = t.crop(bb)
        if sx != 1.0:
            t = t.resize((max(1, int(t.width * sx)), t.height), Image.LANCZOS)
        if rot:
            t = t.rotate(rot, Image.BICUBIC, expand=True)
        px_, py_ = xy[0] * K, xy[1] * K
        ox = px_ - t.width / 2 if anchor[0] == "m" else (px_ - t.width if anchor[0] == "r" else px_)
        oy = py_ - t.height / 2
        self.fill_mask(t, col, (int(round(ox)), int(round(oy))))


def tri(cv, cx, cy, up, s=5.0):
    d = -1 if up else 1
    cv.poly([(cx - s, cy - d * s * 0.7), (cx + s, cy - d * s * 0.7), (cx, cy + d * s * 0.9)], WHITE)


# ----------------------------------------------------------------------------------------------------------------
# The controls' printing
# ----------------------------------------------------------------------------------------------------------------
NAMES = {"Mode": "MODE", "Response": "RESPONSE", "Range": "RANGE", "Peak": "PEAK", "Gain": "GAIN", "Boost": "BOOST"}


def knob_prints(cv):
    for name, (cx, cy) in G.KNOBS.items():
        r_leg = G.KNOB_R + 17
        if name in G.DETENTS:
            for t, deg in zip(G.LEGENDS[name], G.DETENTS[name]):
                a = math.radians(deg)
                x, y = cx + r_leg * math.sin(a), cy - r_leg * math.cos(a)
                if name == "Mode":                              # the real face staggers LP / BP / HP / MIX
                    y += {"LP": 5, "BP": -1, "HP": -2, "MIX": 4}[t]
                    x += {"LP": -3, "BP": -1, "HP": 2, "MIX": 3}[t]
                cv.text((x, y), t, 9.5, WHITE, FONT_SEMI, track=0.5)
                r0 = G.KNOB_R + 3.5
                cv.disc(cx + r0 * math.sin(a), cy - r0 * math.cos(a), 1.1, WHITE)
            d0, d1 = G.DETENTS[name][0], G.DETENTS[name][-1]   # a fine arc joining the detent dots
            r0 = G.KNOB_R + 3.5
            cv.d.arc([(cx - r0) * K, (cy - r0) * K, (cx + r0) * K, (cy + r0) * K], d0 - 90, d1 - 90, fill=(150, 150, 148, 255), width=int(0.45 * K))
        else:                                                   # a pot: eleven ticks over its 300 degrees
            for i in range(11):
                a = math.radians(-150 + 30 * i)
                r0, r1 = G.KNOB_R + 4, G.KNOB_R + (9.5 if i in (0, 10) else 7)
                cv.line([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)), (cx + r1 * math.sin(a), cy - r1 * math.cos(a))], 0.9, WHITE)
            rr = G.KNOB_R + 4                                   # the scale's arc joining the ticks
            cv.d.arc([(cx - rr) * K, (cy - rr) * K, (cx + rr) * K, (cy + rr) * K], -240, 60, fill=(170, 170, 168, 255), width=int(0.5 * K))
        cv.text((cx, cy + G.KNOB_R + 16), NAMES[name], 10.5, WHITE, FONT_BLOCK, track=0.5)


def sweep_print(cv):
    tx, ty = G.TOGGLE
    cv.text((tx - 49, ty), "SWEEP", 10.5, WHITE, FONT_BLOCK, track=0.5)
    tri(cv, tx + 28, ty - 8, True)
    tri(cv, tx + 28, ty + 8, False)
    cv.ring(tx, ty, 15.5, 0.8, WHITE)
    ox, oy = G.OVERLOAD
    cv.ring(ox, oy, 11.5, 0.9, WHITE)
    cv.text((ox - 17, oy), "OVERLOAD", 8.5, WHITE, FONT_BLOCK, anchor="rm", track=0.5)
    lx, ly = G.LED
    cv.ring(lx, ly, 13.5, 0.9, WHITE)
    cv.text((lx, ly + 22), "BYPASS", 8.5, WHITE, FONT_BLOCK, track=0.5)
    fx, fy = G.FS
    cv.ring(fx, fy, 38, 1.3, WHITE)
    cv.ring(fx, fy, 35, 0.6, (150, 150, 148))


def side_labels(cv):
    for v, t in zip(G.JACKS_L, ("OUTPUT", "FX SEND")):
        cv.text((19, v), t, 8.5, WHITE, FONT_BLOCK, rot=90, track=0.6)
    for v, t in zip(G.JACKS_R, ("INPUT", "FX RETURN")):
        cv.text((G.FW - 19, v), t, 8.5, WHITE, FONT_BLOCK, rot=-90, track=0.6)


def maker_mark(cv):
    mw = 104
    m = gc_mark.mask(int(mw * K))
    cv.fill_mask(m, WHITE, (int((232 - mw / 2) * K), int((148 - mw / gc_mark.ASPECT / 2) * K)))


# ----------------------------------------------------------------------------------------------------------------
# Our name, in the real face's medium
# ----------------------------------------------------------------------------------------------------------------
class Region:
    """A pixel window of the face, with each pixel's face-unit coordinates, for shading done in numpy."""

    def __init__(self, x0, y0, x1, y1):
        self.px0, self.py0 = int(x0 * K), int(y0 * K)
        w, h = int((x1 - x0) * K), int((y1 - y0) * K)
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        self.u = (xs + self.px0 + 0.5) / K
        self.v = (ys + self.py0 + 0.5) / K

    def put(self, cv, rgb, alpha):
        rgb = np.broadcast_to(np.asarray(rgb, np.float32), self.u.shape + (3,))
        layer = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        layer.putalpha(Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8), "L"))
        cv.im.alpha_composite(layer, (self.px0, self.py0))


def lerp(c1, c2, t):
    t = np.asarray(t, np.float32)[..., None]
    return np.asarray(c1, np.float32) * (1 - t) + np.asarray(c2, np.float32) * t


def edge(e, scale):
    """Anti-aliased inside test for a normalised ellipse distance e (1 on the edge); scale = radius in face units."""
    return np.clip((1.0 - e) * scale * K + 0.5, 0, 1)


def star(cv, cx, cy, r, col, rot=0.0):
    pts = []
    for i in range(8):
        a = math.radians(rot + 45 * i)
        rr = r if i % 2 == 0 else r * 0.24
        pts.append((cx + rr * math.sin(a), cy - rr * math.cos(a)))
    cv.poly(pts, col)


def ripples(cv):
    """Faint sound rings spreading from the mouth across the enamel, kept off the knob row."""
    cx, cy = G.MARK
    R = Region(G.RIM, 96, G.FW - G.RIM, G.FH - G.RIM)
    r = np.hypot(R.u - cx, (R.v - cy) * 1.04)
    d = np.abs(((r - 90 + 5.5) % 11.0) - 5.5)
    line = np.clip((0.55 - d) * 2.2, 0, 1)
    fade = np.clip(1 - (r - 90) / 270, 0, 1) * np.clip((R.v - 100) / 40, 0, 1) * (r > 86)
    R.put(cv, (74, 22, 70), line * fade * 0.95)


GUM = (210, 70, 126)
GUM_DK = (150, 34, 84)
THROAT = (22, 4, 14)
THROAT_RIM = (104, 16, 58)
ENAMEL = (240, 236, 226)
ENAMEL_DK = (196, 186, 170)


def mouth(cv):
    """A magenta open mouth, in the real pedal's medium for its Q: flat poster colour, cel-shaded lips with a halftone
    shadow, gloss streaks and black swirl lines; inside, gums, upper and lower teeth, a uvula, a shaded orange tongue."""
    cx, cy = G.MARK
    rx, ry = 72.0, 78.0
    icx, icy, irx, iry = cx, cy + 3, 49.0, 53.0
    # drop shadow
    sh = Image.new("L", cv.im.size, 0)
    ImageDraw.Draw(sh).ellipse([(cx - rx + 3.5) * K, (cy - ry + 4) * K, (cx + rx + 3.5) * K, (cy + ry + 4) * K], fill=255)
    cv.fill_mask(sh, MAGENTA_DK)
    R = Region(cx - rx - 2, cy - ry - 2, cx + rx + 2, cy + ry + 2)
    du, dv = (R.u - cx) / rx, (R.v - cy) / ry
    eo = np.hypot(du, dv)
    ei = np.hypot((R.u - icx) / irx, (R.v - icy) / iry)
    ring = edge(eo, 75) * (1 - edge(ei, 51))
    # the lip as a tube: s 0 at the outer edge, 1 at the inner; normal tilts out, up, in
    s = np.clip((1 - eo) / np.maximum((1 - eo) + (ei - 1), 1e-4), 0, 1)
    n = np.maximum(np.hypot(du, dv), 1e-4)
    lam = (du / n) * -0.62 + (dv / n) * -0.78
    diff = np.clip(0.62 * np.sin(math.pi * s) + 0.78 * np.cos(math.pi * s) * lam + 0.18, 0, 1)
    bands = [(0.0, (92, 14, 86)), (0.26, MAGENTA_DK), (0.42, MAGENTA), (0.70, (208, 70, 188)), (0.86, MAGENTA_HI)]
    col = np.zeros(R.u.shape + (3,), np.float32)
    for lo, c in bands:
        col[diff >= lo] = c
    # halftone dots in the shadow side
    gu = (R.u + (np.floor(R.v / 2.6) % 2) * 1.3) % 2.6 - 1.3
    gv = R.v % 2.6 - 1.3
    dot_r = 1.25 * np.clip((0.46 - diff) / 0.46, 0, 1)
    dots = np.clip((dot_r - np.hypot(gu, gv)) * K * 0.8, 0, 1)
    col = lerp(col, (58, 6, 54), dots)
    R.put(cv, col, ring)
    # outline round the lip
    R.put(cv, (52, 6, 48), np.clip(1 - np.abs((1 - eo) * 75) / 0.9, 0, 1) * (eo > 0.9))
    # gloss: a long streak and a short one on the top-left, a dot on the bottom-right
    ang = np.degrees(np.arctan2(dv, du))
    def streak(a0, a1, s0, s1, alpha):
        t = np.clip((ang - a0) / (a1 - a0), 0, 1)
        taper = np.clip(np.sin(math.pi * t), 0, 1) ** 0.7 * ((ang > a0) & (ang < a1))
        mid, half = (s0 + s1) / 2, (s1 - s0) / 2
        across = np.clip(1 - np.abs(s - mid) / (half * np.maximum(taper, 1e-3)), 0, 1)
        R.put(cv, (255, 246, 252), np.clip(across * 3, 0, 1) * taper * alpha * ring)
    streak(-158, -102, 0.26, 0.42, 0.95)
    streak(-172, -162, 0.28, 0.38, 0.85)
    streak(28, 52, 0.30, 0.40, 0.55)
    # swirl lines cut through the lip, as the real Q has
    for (a0, a1, r, w) in ((120, 190, 62, 1.8), (205, 250, 66, 1.4), (300, 345, 63, 1.6), (62, 96, 64, 1.2)):
        cv.d.arc([(cx - r) * K, (cy - r * 1.07) * K, (cx + r) * K, (cy + r * 1.07) * K], a0, a1, fill=INK + (255,), width=int(w * K))
    # little crease marks at the lip's corners
    for side in (-1, 1):
        x0 = cx + side * 61
        cv.line([(x0, cy - 6), (x0 + side * 4, cy + 1), (x0 + side * 3, cy + 9)], 1.1, (64, 8, 58))
        cv.line([(x0 + side * 3.5, cy - 12), (x0 + side * 6, cy - 7)], 0.9, (64, 8, 58))

    # ---- inside the mouth
    C = Region(icx - irx - 1, icy - iry - 1, icx + irx + 1, icy + iry + 1)
    ec = np.hypot((C.u - icx) / irx, (C.v - icy) / iry)
    cav = edge(ec, 51)
    throat = lerp(THROAT, THROAT_RIM, np.clip(ec, 0, 1) ** 3.2)
    C.put(cv, throat, cav)
    inside = Image.new("RGBA", cv.im.size, (0, 0, 0, 0))
    idr = ImageDraw.Draw(inside)

    def P(*xy):
        return [v * K for v in xy]

    # uvula
    idr.ellipse(P(cx - 5.5, cy - 20, cx + 5.5, cy - 3), fill=(168, 34, 84, 255))
    idr.ellipse(P(cx - 3.5, cy - 16, cx + 1.5, cy - 8), fill=(214, 84, 132, 255))
    idr.rectangle(P(cx - 3.5, cy - 30, cx + 3.5, cy - 14), fill=(150, 26, 74, 255))
    # lower teeth, half hidden by the tongue
    for i in range(5):
        tx = cx - 34 + i * 14.0
        ty = icy + 13 - 5 * math.cos((i - 2) / 2.0 * 0.9)
        idr.rounded_rectangle(P(tx, ty, tx + 12.0, ty + 16), radius=3.5 * K, fill=ENAMEL_DK + (255,))
        idr.rounded_rectangle(P(tx + 0.6, ty + 0.6, tx + 10.6, ty + 14), radius=3 * K, fill=ENAMEL + (255,))
    # the tongue: a shaded orange mound with a centre groove, papillae and a wet highlight
    tm = Image.new("L", cv.im.size, 0)
    ImageDraw.Draw(tm).ellipse(P(cx - 47, cy + 20, cx + 47, cy + 78), fill=255)
    T = Region(cx - 48, cy + 19, cx + 48, cy + 79)
    tmask = np.asarray(tm.crop((T.px0, T.py0, T.px0 + T.u.shape[1], T.py0 + T.u.shape[0])), np.float32) / 255
    tv = np.clip((T.v - (cy + 22)) / 30, 0, 1)
    tu = np.abs(T.u - (cx - 8)) / 46
    tcol = lerp(lerp(ORANGE_HI, ORANGE, np.clip(tv * 1.3, 0, 1)), ORANGE_DK, np.clip(tu ** 2 * 0.9 + tv * 0.25, 0, 1))
    tl = Image.fromarray(np.clip(tcol, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    tl.putalpha(Image.fromarray((tmask * 255).astype(np.uint8), "L"))
    inside.alpha_composite(tl, (T.px0, T.py0))
    idr = ImageDraw.Draw(inside)
    idr.ellipse(P(cx - 47, cy + 20, cx + 47, cy + 78), outline=ORANGE_DK + (255,), width=int(1.4 * K))
    idr.line([P(cx, cy + 26), P(cx - 0.6, cy + 40), P(cx, cy + 54)], fill=(160, 78, 8, 255), width=int(1.8 * K), joint="curve")
    rng = np.random.default_rng(23)
    for _ in range(46):
        px_, py_ = cx + rng.uniform(-36, 36), cy + rng.uniform(28, 52)
        if ((px_ - cx) / 44) ** 2 + ((py_ - (cy + 49)) / 27) ** 2 < 0.9 and abs(px_ - cx) > 2.5:
            rr = rng.uniform(0.6, 1.1)
            idr.ellipse(P(px_ - rr, py_ - rr, px_ + rr, py_ + rr), fill=(214, 112, 16, 255))
    idr.ellipse(P(cx - 30, cy + 27, cx - 8, cy + 34), fill=(255, 226, 168, 255))
    idr.ellipse(P(cx - 26, cy + 28.5, cx - 16, cy + 31.5), fill=(255, 248, 228, 255))
    # gums with a scalloped edge, upper teeth in front
    for i in range(5):
        tx = cx - 37 + i * 15.0
        idr.rounded_rectangle(P(tx, cy - 46, tx + 13.6, cy - 21), radius=4 * K, fill=ENAMEL_DK + (255,))
        idr.rounded_rectangle(P(tx + 0.5, cy - 46, tx + 12.2, cy - 22.6), radius=3.6 * K, fill=ENAMEL + (255,))
        idr.line([P(tx + 3, cy - 38), P(tx + 3, cy - 27)], fill=(255, 255, 255, 255), width=int(1.3 * K))
    G_ = Region(cx - 52, cy - 52, cx + 52, cy - 34)
    phase = (G_.u - (cx - 30.2)) / 15.0
    gum_edge = cy - 43 + 4.2 * (1 - np.abs(np.cos(math.pi * phase)))
    gm = np.clip((gum_edge - G_.v) * K * 0.7, 0, 1)
    gcol = lerp(GUM_DK, GUM, np.clip((G_.v - (cy - 52)) / 9, 0, 1))
    gl = Image.fromarray(np.clip(gcol, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    gl.putalpha(Image.fromarray((gm * 255).astype(np.uint8), "L"))
    inside.alpha_composite(gl, (G_.px0, G_.py0))
    # clip it all to the cavity
    cm = Image.new("L", cv.im.size, 0)
    ImageDraw.Draw(cm).ellipse(P(icx - irx, icy - iry, icx + irx, icy + iry), fill=255)
    cm = ImageChops.multiply(cm, inside.getchannel("A"))
    inside.putalpha(cm)
    cv.im.alpha_composite(inside)
    # inner rim: a dark edge and the lower lip catching the light
    cv.d.ellipse(P(icx - irx, icy - iry, icx + irx, icy + iry), outline=(70, 8, 62, 255), width=int(1.8 * K))
    cv.d.arc(P(icx - irx - 3, icy - iry - 3, icx + irx + 3, icy + iry + 3), 35, 145, fill=(232, 120, 216, 255), width=int(1.2 * K))
    # sparkles
    star(cv, 37, 193, 6.0, WHITE)
    star(cv, 172, 203, 4.2, ORANGE_HI, 12)
    star(cv, 178, 330, 3.2, WHITE, 20)


def flare_letters(k=6):
    """YAKZ in hand-drawn 1970s poster letters: fat strokes that swell at their ends into flared, curled spurs, inked
    with a round nib whose radius follows a swell profile. Returns an "L" mask, tight, in a 4 : 2.5 shape."""
    W_, H_ = 340, 196
    m = Image.new("L", (W_ * k, H_ * k), 0)
    d = ImageDraw.Draw(m)
    SX = 0.735
    state = {"ox": 0.0}

    def dot(x, y, r):
        x = (x + state["ox"]) * SX + 6
        r *= 0.80
        d.ellipse([(x - r) * k, (y + 8 - r) * k, (x + r) * k, (y + 8 + r) * k], fill=255)

    def ink(p0, p1, p2, p3, r_mid, r_a, r_b, n=90):
        for i, (x, y) in enumerate(bent_board.bezier(p0, p1, p2, p3, n)):
            t = i / n
            r = r_mid + (r_a - r_mid) * max(0.0, 1 - t / 0.22) ** 2 + (r_b - r_mid) * max(0.0, (t - 0.78) / 0.22) ** 2
            dot(x, y, r)

    def line(a, b, r_mid, r_a=None, r_b=None):
        ax, ay = a
        bx, by = b
        ink(a, (ax + (bx - ax) / 3, ay + (by - ay) / 3), (ax + 2 * (bx - ax) / 3, ay + 2 * (by - ay) / 3), b,
            r_mid, r_mid if r_a is None else r_a, r_mid if r_b is None else r_b)

    def curl(x, y, dx, dy, size=1.0):
        s_ = 14 * size
        ink((x, y), (x + dx * s_, y + dy * s_), (x + dx * s_ * 1.6 - dy * s_ * 0.7, y + dy * s_ * 1.6 + dx * s_ * 0.7),
            (x + dx * s_ * 1.1 - dy * s_ * 1.0, y + dy * s_ * 1.1 + dx * s_ * 1.0), 7 * size, 10 * size, 6.5 * size, 40)

    # Y  (x 4..100): two arms into a stem that ends in a flared foot
    state["ox"] = 0
    ink((16, 22), (30, 60), (44, 84), (54, 100), 14, 20, 14)
    ink((96, 18), (82, 60), (66, 84), (56, 100), 14, 19, 14)
    ink((55, 98), (52, 120), (53, 140), (50, 156), 15, 14, 19)
    curl(14, 18, -1, -0.2, 1.0); curl(100, 16, 1, -0.25, 1.0); curl(46, 160, -1, 0.3, 0.8)
    # A  (x 98..196)
    state["ox"] = 4
    line((104, 158), (142, 14), 15, 18, 12)
    line((142, 14), (182, 158), 16, 12, 19)
    line((118, 108), (170, 108), 9)
    curl(102, 162, -1, 0.15, 0.9); curl(186, 162, 1, 0.15, 0.9)
    # K  (x 200..290)
    state["ox"] = -90
    line((302, 18), (300, 160), 16, 14, 18)
    line((366, 20), (308, 94), 12, 14, 10)
    ink((322, 86), (340, 118), (352, 150), (372, 158), 13, 12, 17)
    curl(300, 14, -1, -0.2, 0.9); curl(368, 16, 1, -0.4, 0.9); curl(374, 162, 1, 0.1, 0.8)
    # Z  (x 292..388)
    state["ox"] = -92
    ink((384, 28), (410, 18), (444, 26), (466, 20), 13, 16, 12)
    line((462, 26), (392, 146), 14, 13, 15)
    ink((388, 150), (414, 160), (440, 146), (468, 156), 14, 13, 17)
    curl(382, 24, -1, -0.3, 0.9); curl(470, 160, 1, 0.2, 0.9)
    return m.crop(m.getbbox())


def wordmark(cv):
    """YAKZ: a stepped magenta extrusion, a black keyline, the orange face in a sunset gradient with a cream inline,
    1970s sunset stripes through the feet, and a gloss highlight on the top-left of every stroke."""
    box = (190.0, 172.0, 436.0, 304.0)                            # face units: x0, y0, x1, y1
    w, h = int((box[2] - box[0]) * K), int((box[3] - box[1]) * K)
    m = flare_letters().resize((w, h), Image.LANCZOS)

    def placed(dx=0.0, dy=0.0, mask=m):
        im = Image.new("L", cv.im.size, 0)
        im.paste(mask, (int(round((box[0] + dx) * K)), int(round((box[1] + dy) * K))))
        return im

    steps = 9
    for i in range(steps, 0, -1):                                 # extrusion, back to front
        t = i / steps
        c = tuple(int(v) for v in lerp((84, 12, 78), MAGENTA, 1 - t))
        cv.fill_mask(placed(4.6 * t, 5.0 * t).point(lambda v: 255 if v > 120 else 0), c)
    # the extrusion's lit top edges: a thin highlight where each step shows above the next
    rim = ImageChops.subtract(placed(0.9, 0.5), placed(1.3, 1.6))
    cv.fill_mask(rim.point(lambda v: 255 if v > 140 else 0), (226, 104, 210))
    full = placed()
    keyline = full.filter(ImageFilter.MaxFilter(2 * int(0.9 * K) + 1))
    cv.fill_mask(keyline, INK)
    cv.fill_mask(full, ORANGE_DK)
    inner = full.filter(ImageFilter.MinFilter(2 * int(1.0 * K) + 1))
    # sunset gradient on the face of the letters
    R = Region(box[0] - 2, box[1] - 2, box[2] + 2, box[3] + 2)
    tv = np.clip((R.v - box[1]) / (box[3] - box[1]), 0, 1)
    grad = lerp(lerp((255, 206, 102), ORANGE, np.clip(tv * 1.6, 0, 1)), (234, 104, 22), np.clip((tv - 0.55) * 2.2, 0, 1))
    crop = lambda im: np.asarray(im.crop((R.px0, R.py0, R.px0 + R.u.shape[1], R.py0 + R.u.shape[0])), np.float32) / 255
    R.put(cv, grad, crop(inner))
    # sunset stripes cut through the lower third, thickening toward the feet
    stripes = np.zeros(R.u.shape, np.float32)
    for f, wd in ((0.66, 1.0), (0.75, 1.5), (0.84, 2.0), (0.92, 2.6)):
        yc = box[1] + f * (box[3] - box[1])
        stripes = np.maximum(stripes, np.clip((wd / 2 - np.abs(R.v - yc)) * K * 0.8, 0, 1))
    R.put(cv, (150, 52, 8), stripes * crop(inner.filter(ImageFilter.MinFilter(2 * int(0.6 * K) + 1))))
    # cream inline
    e1 = inner.filter(ImageFilter.MinFilter(2 * int(2.4 * K) + 1))
    e2 = e1.filter(ImageFilter.MinFilter(2 * int(0.75 * K) + 1))
    cv.fill_mask(ImageChops.subtract(e1, e2).point(lambda v: v * 225 // 255), (255, 238, 204))
    # gloss
    core = ImageChops.offset(inner, -int(0.9 * K), -int(1.1 * K)).filter(ImageFilter.MinFilter(2 * int(1.7 * K) + 1))
    gl = ImageChops.subtract(inner, ImageChops.offset(inner, int(1.4 * K), int(1.6 * K)))
    cv.fill_mask(gl.filter(ImageFilter.GaussianBlur(0.4 * K)).point(lambda v: v * 200 // 255), (255, 244, 214))
    cv.fill_mask(core.filter(ImageFilter.GaussianBlur(0.7 * K)).point(lambda v: v * 60 // 255), (255, 250, 236))
    star(cv, 431, 178, 5.0, WHITE, 8)
    star(cv, 300, 176, 3.0, (255, 238, 204), 30)


def caption(cv):
    cv.text((192, 312), "ENVELOPE FILTER", 8.5, WHITE, FONT_BLOCK, anchor="lm", track=0.8)
    cv.text((34, 362), "GC-50  \u00b7  TALKING ENVELOPE FILTER  \u00b7  GREASY.WTF", 5.2, (150, 150, 146), FONT_SEMI, anchor="lm", track=0.9)
    cv.text((G.FW - 34, 362), "9V DC", 5.2, (150, 150, 146), FONT_SEMI, anchor="rm", track=0.9)
    for (sx, sy) in G.SCREWS:                                  # printed seat rings round the four top screws
        cv.ring(sx, sy, G.SCREW_R + 2.2, 0.6, (120, 120, 118))


# ----------------------------------------------------------------------------------------------------------------
def paint():
    """The whole top face as an RGBA image, FW*K x FH*K (alpha 0 on the bare rim)."""
    w, h = G.FW * K, G.FH * K
    cv = Canvas()
    ripples(cv)
    knob_prints(cv)
    sweep_print(cv)
    side_labels(cv)
    maker_mark(cv)
    mouth(cv)
    wordmark(cv)
    caption(cv)
    ink_layer = cv.im
    rng = np.random.default_rng(9)
    ground = np.array(INK, np.float32)[None, None, :] * (0.9 + 0.2 * value_noise(w, h, 9 * K, rng))[..., None]
    base = Image.fromarray(np.clip(ground, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    base.alpha_composite(ink_layer.filter(ImageFilter.GaussianBlur(0.16 * K)))
    field = Image.new("L", (w, h), 0)
    ImageDraw.Draw(field).rounded_rectangle([G.RIM * K, G.RIM * K, w - G.RIM * K - 1, h - G.RIM * K - 1], radius=16 * K, fill=255)
    base.putalpha(field.filter(ImageFilter.GaussianBlur(0.25 * K)))
    return base


if __name__ == "__main__":
    out_dir = os.path.join(HERE, "chassis")
    os.makedirs(out_dir, exist_ok=True)
    im = paint()
    im.save(os.path.join(out_dir, "face.png"), optimize=True)
    flat = Image.new("RGB", im.size, (192, 194, 196))
    flat.paste(im, (0, 0), im)
    flat.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(os.path.join(out_dir, "face_flat_preview.png"))
    print("face_paint: %dx%d -> %s" % (im.width, im.height, os.path.join(out_dir, "face.png")))
