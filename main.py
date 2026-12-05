#!/usr/bin/env python3
"""Draw the cutest puppy, with code only.

A stdlib-only procedural rasteriser: soft feathered ellipses, gradients,
alpha blending, fur strokes and a hand-rolled PNG encoder (zlib/struct).
No image assets, no third-party libraries, deterministic output.

Output: 1024x1024 PNG at $MAKEFUN_OUTPUT_DIR/entry.png, else
/output/entry.png, else ./output/entry.png when /output is unwritable.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def mix(c1, c2, t):
    return (c1[0] + (c2[0] - c1[0]) * t,
            c1[1] + (c2[1] - c1[1]) * t,
            c1[2] + (c2[2] - c1[2]) * t)


class Canvas:
    """RGB bytearray canvas with alpha-blended soft shapes."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def blend_px(self, x, y, r, g, b, a):
        if a <= 0.0 or x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 3
        if a >= 1.0:
            self.px[i] = int(r)
            self.px[i + 1] = int(g)
            self.px[i + 2] = int(b)
        else:
            ia = 1.0 - a
            self.px[i] = int(r * a + self.px[i] * ia)
            self.px[i + 1] = int(g * a + self.px[i + 1] * ia)
            self.px[i + 2] = int(b * a + self.px[i + 2] * ia)

    def vertical_gradient(self, top, bottom):
        for y in range(self.h):
            c = mix(top, bottom, y / (self.h - 1))
            row = bytes((int(c[0]), int(c[1]), int(c[2]))) * self.w
            self.px[y * self.w * 3:(y + 1) * self.w * 3] = row

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, angle=0.0,
                feather=2.0, grad_to=None, radial_to=None,
                light_dx=-0.35, light_dy=-0.4):
        """Feathered ellipse; optional vertical gradient (grad_to is the
        bottom colour) or radial shading toward radial_to at the rim."""
        ca = math.cos(angle)
        sa = math.sin(angle)
        reach = max(rx, ry) + feather + 2
        x0 = max(0, int(cx - reach))
        x1 = min(self.w - 1, int(cx + reach))
        y0 = max(0, int(cy - reach))
        y1 = min(self.h - 1, int(cy + reach))
        soft = max(0.004, feather / max(1.0, min(rx, ry)))
        inner2 = (1.0 - soft) * (1.0 - soft)
        px = self.px
        w = self.w
        for y in range(y0, y1 + 1):
            dy = y - cy
            base = y * w * 3
            for x in range(x0, x1 + 1):
                dx = x - cx
                lx = dx * ca + dy * sa
                ly = -dx * sa + dy * ca
                qx = lx / rx
                qy = ly / ry
                d2 = qx * qx + qy * qy
                if d2 > 1.0:
                    # feather band just outside the rim
                    if d2 > (1.0 + soft) * (1.0 + soft):
                        continue
                    d = math.sqrt(d2)
                    a = alpha * clamp((1.0 + soft - d) / soft)
                elif d2 > inner2:
                    a = alpha * clamp((1.0 - math.sqrt(d2)) / soft + 0.5)
                else:
                    a = alpha
                if a <= 0.003:
                    continue
                if grad_to is not None:
                    c = mix(color, grad_to, clamp((qy + 1.0) * 0.5))
                elif radial_to is not None:
                    lx_n = qx - light_dx
                    ly_n = qy - light_dy
                    t = clamp(math.sqrt(lx_n * lx_n + ly_n * ly_n) / 1.55)
                    c = mix(color, radial_to, t)
                else:
                    c = color
                i = base + x * 3
                if a >= 0.999:
                    px[i] = int(c[0])
                    px[i + 1] = int(c[1])
                    px[i + 2] = int(c[2])
                else:
                    ia = 1.0 - a
                    px[i] = int(c[0] * a + px[i] * ia)
                    px[i + 1] = int(c[1] * a + px[i + 1] * ia)
                    px[i + 2] = int(c[2] * a + px[i + 2] * ia)

    def polygon(self, points, color, alpha=1.0):
        """Scanline polygon fill (used for soft background hearts)."""
        ys = [p[1] for p in points]
        y0 = max(0, int(min(ys)))
        y1 = min(self.h - 1, int(max(ys)))
        n = len(points)
        for y in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                x_a, y_a = points[i]
                x_b, y_b = points[(i + 1) % n]
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    nodes.append(x_a + (y - y_a) / (y_b - y_a) * (x_b - x_a))
            nodes.sort()
            for k in range(0, len(nodes) - 1, 2):
                xa = max(0, int(nodes[k]))
                xb = min(self.w - 1, int(nodes[k + 1]))
                for x in range(xa, xb + 1):
                    self.blend_px(x, y, color[0], color[1], color[2], alpha)

    def heart(self, cx, cy, size, color, alpha):
        pts = []
        for i in range(48):
            t = i / 48.0 * 2.0 * math.pi
            hx = 16 * math.sin(t) ** 3
            hy = (13 * math.cos(t) - 5 * math.cos(2 * t)
                  - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + hx * size / 16.0, cy - hy * size / 16.0))
        self.polygon(pts, color, alpha)

    def stroke(self, points, radius, color, alpha=1.0):
        """Thick polyline made of stamped soft discs."""
        for i in range(len(points) - 1):
            x_a, y_a = points[i]
            x_b, y_b = points[i + 1]
            steps = max(1, int(math.hypot(x_b - x_a, y_b - y_a) / max(1.0, radius * 0.55)))
            for s in range(steps + 1):
                t = s / steps
                self.ellipse(x_a + (x_b - x_a) * t, y_a + (y_b - y_a) * t,
                             radius, radius, color, alpha, feather=radius * 0.7)

    def arc(self, cx, cy, rx, ry, a0, a1, radius, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / max(1.0, radius * 0.55)))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.stroke(pts, radius, color, alpha)


_FILTER_SCORE = bytes(v if v < 128 else 256 - v for v in range(256))


def save_png(canvas, path):
    """PNG with per-row filter choice (None/Sub/Up/Average/Paeth),
    picked by minimum sum of absolute signed filtered bytes."""
    raw = bytearray()
    stride = canvas.w * 3
    prev = bytes(stride)
    for y in range(canvas.h):
        row = bytes(canvas.px[y * stride:(y + 1) * stride])
        best = None
        for ftype in (1, 2, 4):
            if ftype == 0:
                filt = row
            elif ftype == 1:
                filt = bytes((row[i] - (row[i - 3] if i >= 3 else 0)) & 0xFF
                             for i in range(stride))
            elif ftype == 2:
                filt = bytes((row[i] - prev[i]) & 0xFF for i in range(stride))
            elif ftype == 3:
                filt = bytes((row[i] - (((row[i - 3] if i >= 3 else 0)
                                         + prev[i]) >> 1)) & 0xFF
                             for i in range(stride))
            else:
                out = bytearray(stride)
                for i in range(stride):
                    a = row[i - 3] if i >= 3 else 0
                    b = prev[i]
                    c = prev[i - 3] if i >= 3 else 0
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = a if (pa <= pb and pa <= pc) else b if pb <= pc else c
                    out[i] = (row[i] - pred) & 0xFF
                filt = bytes(out)
            score = sum(filt.translate(_FILTER_SCORE))
            if best is None or score < best[0]:
                best = (score, ftype, filt)
        raw.append(best[1])
        raw.extend(best[2])
        prev = row

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ---------------------------------------------------------------- palette
CREAM = (255, 244, 226)
CREAM_SHADE = (243, 216, 184)
CREAM_DEEP = (232, 196, 158)
WHITE_FUR = (255, 252, 246)
CARAMEL = (205, 142, 90)
CARAMEL_DEEP = (172, 106, 62)
CARAMEL_DARK = (140, 82, 46)
INNER_EAR = (246, 184, 172)
PINK = (250, 150, 168)
PINK_DEEP = (240, 116, 142)
BLUSH = (255, 168, 168)
NOSE = (92, 56, 52)
NOSE_DARK = (58, 34, 34)
EYE_IRIS = (122, 74, 40)
EYE_DARK = (46, 28, 20)
LINE = (110, 72, 52)
GOLD = (252, 196, 92)

TILT = -0.095  # head tilt, radians: the universal "please?" signal
PIVOT = (512.0, 500.0)


def rot(x, y, angle=TILT, pivot=PIVOT):
    ca, sa = math.cos(angle), math.sin(angle)
    dx, dy = x - pivot[0], y - pivot[1]
    return (pivot[0] + dx * ca - dy * sa, pivot[1] + dx * sa + dy * ca)


def ell(cv, cx, cy, rx, ry, color, alpha=1.0, angle=0.0, feather=2.5,
        grad_to=None, radial_to=None, tilt=True):
    """Ellipse in puppy-local coordinates (head tilt applied)."""
    if tilt:
        cx, cy = rot(cx, cy)
        angle += TILT
    cv.ellipse(cx, cy, rx, ry, color, alpha, angle, feather,
               grad_to=grad_to, radial_to=radial_to)


def fur_strokes(cv, rng, cx, cy, rx, ry, count, color, alpha,
                length=(14, 30), width=3.2, angle_base=math.pi / 2,
                spread=0.9, tilt=True):
    """Short soft strands inside an ellipse region, flowing downward."""
    for _ in range(count):
        t = rng.uniform(0, 2 * math.pi)
        r = math.sqrt(rng.uniform(0.05, 0.92))
        x = cx + rx * r * math.cos(t)
        y = cy + ry * r * math.sin(t)
        ang = angle_base + rng.uniform(-spread, spread) + (x - cx) / max(rx, 1) * 0.55
        ln = rng.uniform(*length)
        x2, y2 = x + ln * math.cos(ang), y + ln * math.sin(ang)
        if tilt:
            x, y = rot(x, y)
            x2, y2 = rot(x2, y2)
        cv.stroke([(x, y), (x2, y2)], width, color, alpha)


def draw_background(cv, rng):
    cv.vertical_gradient((255, 233, 224), (255, 199, 214))
    # warm radial glow behind the puppy
    cv.ellipse(512, 470, 560, 540, (255, 250, 238), 0.30, feather=420)
    cv.ellipse(512, 440, 380, 360, (255, 255, 250), 0.22, feather=340)
    # bokeh
    for _ in range(46):
        x = rng.uniform(20, 1004)
        y = rng.uniform(20, 1004)
        r = rng.uniform(7, 42)
        col = rng.choice([(255, 255, 255), (255, 205, 216), (255, 226, 196)])
        cv.ellipse(x, y, r, r, col, rng.uniform(0.10, 0.30), feather=r * 0.85)
    # scattered soft hearts
    hearts = [(118, 150, 30), (905, 128, 36), (86, 470, 22), (940, 430, 24),
              (170, 838, 26), (880, 700, 20), (740, 92, 20), (282, 84, 18),
              (96, 690, 16), (950, 880, 28)]
    for hx, hy, hs in hearts:
        cv.heart(hx, hy, hs, (255, 150, 172), 0.34)
        cv.heart(hx - hs * 0.22, hy - hs * 0.24, hs * 0.42, (255, 255, 255), 0.30)
    # faint paw prints in the corners
    for px, py, s, a in [(120, 940, 1.0, 0.16), (920, 950, 0.8, 0.14),
                         (70, 300, 0.7, 0.12), (960, 270, 0.65, 0.12)]:
        cv.ellipse(px, py, 26 * s, 20 * s, (232, 150, 160), a, feather=8)
        for dx, dy in [(-30, -22), (-11, -32), (11, -32), (30, -22)]:
            cv.ellipse(px + dx * s, py + dy * s, 10 * s, 13 * s,
                       (232, 150, 160), a, feather=6)
    # soft ground shadow
    cv.ellipse(512, 972, 380, 62, (214, 140, 150), 0.35, feather=55)


def draw_ear(cv, rng, side):
    """side=-1 viewer-left, +1 viewer-right. Long floppy caramel ear."""
    cx = 512 + side * 348
    # warm rim-light crescent behind the ear
    ell(cv, cx + side * 9, 500, 100, 222, (255, 206, 158), 0.65,
        angle=side * 0.34, feather=14)
    ell(cv, cx, 506, 98, 220, CARAMEL, angle=side * 0.34, feather=5,
        grad_to=CARAMEL_DEEP)
    # darker wavy tip
    ell(cv, cx + side * 58, 676, 74, 76, CARAMEL_DEEP, 0.85,
        angle=side * 0.34, feather=28)
    # inner ear, soft pink-cream, toward the face
    ell(cv, cx - side * 26, 516, 46, 150, INNER_EAR, 0.92,
        angle=side * 0.30, feather=16, grad_to=(240, 158, 152))
    ell(cv, cx - side * 32, 534, 27, 102, (252, 205, 196), 0.8,
        angle=side * 0.30, feather=18)
    fur_strokes(cv, rng, cx, 510, 76, 196, 44, CARAMEL_DARK, 0.08,
                length=(30, 52), width=2.4, spread=0.3,
                angle_base=math.pi / 2 + side * 0.34)
    fur_strokes(cv, rng, cx, 492, 68, 182, 26, (236, 184, 130), 0.10,
                length=(28, 46), width=2.2, spread=0.3,
                angle_base=math.pi / 2 + side * 0.34)
    # fluffy ear edge tufts
    for i in range(9):
        t = i / 8.0
        ex = cx + side * (52 + 62 * t)
        ey = 330 + 380 * t
        ell(cv, ex, ey, 27, 44, CARAMEL, 0.8, angle=side * 0.45, feather=20)


def draw_eye(cv, cx, cy, side):
    # soft shadow socket
    ell(cv, cx, cy + 8, 66, 80, CREAM_DEEP, 0.55, feather=20)
    # sclera barely visible at the corners
    ell(cv, cx, cy, 60, 74, (255, 255, 255), feather=3)
    # iris: warm amber-brown, darker at the rim
    ell(cv, cx, cy + 2, 56, 70, (168, 106, 58), feather=3, radial_to=EYE_DARK)
    ell(cv, cx, cy + 16, 44, 52, EYE_IRIS, 0.85, feather=18)
    # pupil
    ell(cv, cx, cy + 4, 30, 40, (24, 14, 12), feather=4)
    # glossy highlights: one big, one small, one sparkle
    ell(cv, cx - 18, cy - 26, 17, 21, (255, 255, 255), 0.98, feather=5)
    ell(cv, cx + 20, cy + 26, 9, 11, (255, 244, 230), 0.9, feather=4)
    ell(cv, cx + 24, cy - 34, 5, 6, (255, 255, 255), 0.95, feather=3)
    # upper eyelid line + lashes
    pts = []
    for i in range(25):
        a = math.pi * (1.04 + 0.92 * i / 24.0)
        pts.append(rot(cx + 61 * math.cos(a), cy + 75 * math.sin(a)))
    cv.stroke(pts, 6.5, LINE, 0.9)
    for k, da in enumerate((0.0, 0.22, 0.44)):
        a = math.pi * (1.92 - da) if side > 0 else math.pi * (1.08 + da)
        x1, y1 = cx + 60 * math.cos(a), cy + 74 * math.sin(a)
        x2 = x1 + side * (16 + 5 * k)
        y2 = y1 - 13 + 4 * k
        cv.stroke([rot(x1, y1), rot(x2, y2)], 4.2, LINE, 0.85)
    # pleading brow: inner end raised
    bx0, by0 = cx - side * 52, cy - 108
    bx1, by1 = cx + side * 48, cy - 88
    pts = []
    for i in range(17):
        t = i / 16.0
        pts.append(rot(bx0 + (bx1 - bx0) * t,
                       by0 + (by1 - by0) * t - 14 * math.sin(t * math.pi)))
    cv.stroke(pts, 5.0, CARAMEL_DARK, 0.38)


def draw_puppy(cv, rng):
    # body hint + chest, mostly cropped by the frame bottom
    ell(cv, 512, 1010, 350, 240, CREAM_SHADE, feather=8, grad_to=CREAM_DEEP)
    ell(cv, 512, 960, 215, 165, WHITE_FUR, 0.95, feather=30)

    draw_ear(cv, rng, -1)
    draw_ear(cv, rng, 1)

    # soft drop shadow, then warm rim light behind the head
    ell(cv, 522, 472, 352, 312, (206, 138, 138), 0.30, feather=34)
    ell(cv, 498, 440, 350, 310, (255, 210, 164), 0.5, feather=16)
    # head
    ell(cv, 512, 452, 344, 304, CREAM, feather=5, grad_to=CREAM_SHADE)
    # cheek fluff: overlapping soft lobes along the jaw
    for side in (-1, 1):
        for i, (dx, dy, r) in enumerate([(300, 560, 86), (282, 650, 80),
                                         (238, 722, 72), (172, 768, 62)]):
            ell(cv, 512 + side * dx, dy, r, r * 0.92,
                (250, 233, 209), alpha=0.85, feather=62)
    # forehead tuft
    for dx, dy, rx, ry, ang in [(-58, 168, 52, 66, -0.5), (0, 150, 56, 76, 0.0),
                                (58, 168, 52, 66, 0.5)]:
        ell(cv, 512 + dx, dy, rx, ry, CREAM, angle=ang, feather=14)
    # caramel patch over the viewer-left eye (identity spot)
    ell(cv, 378, 440, 104, 102, (216, 160, 106), 0.82, angle=-0.25,
        feather=66, grad_to=CARAMEL)
    ell(cv, 338, 386, 62, 52, (216, 160, 106), 0.72, angle=-0.4, feather=60)

    # blush
    ell(cv, 292, 596, 64, 40, BLUSH, 0.5, angle=0.15, feather=40)
    ell(cv, 732, 596, 64, 40, BLUSH, 0.5, angle=-0.15, feather=40)

    # muzzle
    ell(cv, 512, 622, 158, 112, WHITE_FUR, feather=18, grad_to=(250, 232, 210))
    ell(cv, 512, 596, 118, 78, (255, 255, 252), 0.9, feather=26)
    # freckle dots on the muzzle
    for dx, dy in [(-72, 612), (-50, 632), (-88, 636), (72, 612),
                   (50, 632), (88, 636)]:
        ell(cv, 512 + dx, dy, 4.5, 4.5, CARAMEL_DEEP, 0.55, feather=3)

    # tongue first (mouth line drawn over its top edge)
    ell(cv, 512, 692, 46, 52, PINK, feather=6, grad_to=PINK_DEEP)
    ell(cv, 512, 682, 31, 36, (253, 172, 188), 0.9, feather=14)
    cv.stroke([rot(512, 664), rot(512, 722)], 4.0, PINK_DEEP, 0.6)

    # nose: glossy chocolate, heart-ish rounded shape
    ell(cv, 512, 572, 56, 42, NOSE, feather=4, radial_to=NOSE_DARK)
    ell(cv, 512, 592, 34, 24, NOSE, feather=10)
    ell(cv, 492, 556, 18, 11, (255, 226, 220), 0.95, angle=-0.35, feather=6)
    ell(cv, 530, 552, 7, 5, (255, 255, 255), 0.9, feather=3)
    for side in (-1, 1):  # nostrils
        ell(cv, 512 + side * 26, 580, 10, 7, NOSE_DARK, 0.85,
            angle=side * 0.4, feather=4)
    # philtrum + smiling mouth arcs
    cv.stroke([rot(512, 606), rot(512, 634)], 5.0, LINE, 0.85)
    for side in (-1, 1):  # two small smiling arcs (the classic puppy "w")
        pts = []
        for i in range(19):
            a = math.pi * i / 18.0
            pts.append(rot(512 + side * 38 - side * 38 * math.cos(a),
                           634 + 27 * math.sin(a)))
        cv.stroke(pts, 5.5, LINE, 0.88)

    draw_eye(cv, 388, 462, -1)
    draw_eye(cv, 636, 462, 1)

    # pink bow on the viewer-right ear
    bx, by = 742, 238
    for side in (-1, 1):
        ell(cv, bx + side * 52, by, 56, 38, PINK, angle=side * 0.42,
            feather=5, grad_to=PINK_DEEP)
        ell(cv, bx + side * 46, by - 10, 34, 20, (253, 184, 198), 0.9,
            angle=side * 0.42, feather=10)
        ell(cv, bx + side * 30, by + 52, 20, 40, PINK_DEEP, 0.95,
            angle=side * 0.3, feather=6)
    ell(cv, bx, by, 24, 24, PINK_DEEP, feather=4)
    ell(cv, bx - 7, by - 8, 9, 9, (255, 214, 224), 0.95, feather=4)

    # gold heart tag on the chest, hanging from a tiny ring
    tx, ty = rot(512, 892)
    cv.ellipse(tx, ty - 42, 11, 11, GOLD, 1.0, feather=3)
    cv.ellipse(tx, ty - 42, 6, 6, WHITE_FUR, 1.0, feather=3)
    cv.heart(tx, ty, 34, GOLD, 1.0)
    cv.heart(tx - 8, ty - 9, 13, (255, 238, 190), 0.9)


def draw_paws(cv, rng):
    # resting paw, bottom-left
    ell(cv, 238, 976, 122, 72, CREAM, angle=0.14, feather=8,
        grad_to=CREAM_SHADE, tilt=False)
    for dx in (-56, -19, 19, 56):
        ell(cv, 238 + dx, 950, 24, 28, WHITE_FUR, 0.75, feather=12,
            tilt=False)
    for dx in (-38, 0, 38):
        cv.stroke([(238 + dx, 938), (238 + dx, 960)], 3.2, CREAM_DEEP, 0.55)

    # THE twist: one paw raised and pressed toward the viewer, bottom-right.
    # soft shadow it casts on the body/background
    ell(cv, 786, 862, 158, 172, (214, 140, 150), 0.38, angle=-0.18,
        feather=48, tilt=False)
    # foreleg reaching up from the body
    ell(cv, 712, 946, 92, 150, CREAM_SHADE, angle=0.5, feather=10,
        grad_to=CREAM_DEEP, tilt=False)
    fur_strokes(cv, rng, 712, 946, 70, 120, 16, CREAM_DEEP, 0.07,
                length=(30, 50), width=2.4, spread=0.35, tilt=False)
    # big foreground paw pad facing the camera
    ell(cv, 798, 838, 136, 152, CREAM, angle=-0.14, feather=6,
        grad_to=CREAM_SHADE, tilt=False)
    ell(cv, 798, 830, 112, 128, WHITE_FUR, 0.92, angle=-0.14, feather=24,
        tilt=False)
    # paw fur stays clean so the pink pads pop
    # toe beans, nestled into the paw rather than perched on top
    toes = [(-84, -74, 27, 34, -0.4), (-29, -98, 30, 38, -0.12),
            (29, -98, 30, 38, 0.12), (84, -74, 27, 34, 0.4)]
    for dx, dy, rx, ry, ang in toes:
        ell(cv, 798 + dx, 838 + dy, rx, ry, PINK, angle=ang, feather=5,
            grad_to=PINK_DEEP, tilt=False)
        ell(cv, 798 + dx - 9, 838 + dy - 13, rx * 0.38, ry * 0.3,
            (255, 214, 224), 0.95, angle=ang, feather=5, tilt=False)
    # main pad: rounded heart-ish blob
    ell(cv, 798, 884, 66, 54, PINK, feather=6, grad_to=PINK_DEEP, tilt=False)
    ell(cv, 762, 856, 34, 30, PINK, feather=10, tilt=False)
    ell(cv, 834, 856, 34, 30, PINK, feather=10, tilt=False)
    ell(cv, 776, 864, 22, 14, (255, 214, 224), 0.9, angle=-0.3, feather=7,
        tilt=False)
    # (toe beans sit in the fur; no crease lines needed)


def draw_sparkles(cv, rng):
    for _ in range(26):
        x = rng.uniform(40, 984)
        y = rng.uniform(40, 760)
        if 190 < x < 834 and 130 < y < 830:
            continue  # keep the face clean
        s = rng.uniform(7, 17)
        cv.stroke([(x - s, y), (x + s, y)], 2.6, (255, 255, 255), 0.75)
        cv.stroke([(x, y - s), (x, y + s)], 2.6, (255, 255, 255), 0.75)
        cv.ellipse(x, y, 3.4, 3.4, (255, 240, 200), 0.95, feather=2)


def render():
    rng = random.Random(20261206)
    cv = Canvas(W, H)
    draw_background(cv, rng)
    draw_puppy(cv, rng)
    draw_paws(cv, rng)
    draw_sparkles(cv, rng)
    return cv


def output_path():
    env_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env_dir:
        os.makedirs(env_dir, exist_ok=True)
        return os.path.join(env_dir, "entry.png")
    try:
        os.makedirs("/output", exist_ok=True)
        probe = "/output/.write-probe"
        with open(probe, "wb") as fh:
            fh.write(b"ok")
        os.remove(probe)
        return "/output/entry.png"
    except OSError:
        os.makedirs("output", exist_ok=True)
        return os.path.join("output", "entry.png")


def main():
    path = output_path()
    size = save_png(render(), path)
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
