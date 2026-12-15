#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

Stdlib-only editorial cartoon renderer. Draws a golden retriever sitting
proudly in the middle of an exploded sofa cushion -- fluff everywhere,
one paw raised in denial, a tilted halo of stuffing, and the calm
side-eye of a dog who is certain nothing happened.

Rendering: a small scanline rasterizer (spans with fractional-edge
anti-aliasing) over an RGB bytearray, encoded as PNG with zlib+struct.
No third-party libraries.
"""
import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- palette
INK = (58, 36, 24)          # warm dark-brown outline
CREAM_WALL_TOP = (250, 231, 196)
CREAM_WALL_BOT = (240, 203, 152)
FLOOR = (176, 118, 72)
FLOOR_DARK = (146, 94, 54)
RUG = (198, 84, 62)
RUG_DARK = (168, 64, 48)
SOFA = (31, 122, 125)
SOFA_LIGHT = (52, 150, 150)
SOFA_DARK = (22, 92, 98)
SOFA_SHADOW = (17, 72, 78)
FLUFF = (255, 252, 244)
FLUFF_SHADE = (226, 232, 238)
FLUFF_LINE = (178, 196, 208)
GOLD = (232, 168, 76)
GOLD_LIGHT = (246, 196, 110)
GOLD_DARK = (198, 128, 52)
EAR = (176, 106, 44)
CREAM_FUR = (252, 232, 196)
NOSE = (52, 34, 30)
PINK = (238, 150, 140)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def blend_px(self, x, y, color, a):
        if a <= 0:
            return
        i = (y * self.w + x) * 3
        if a >= 1:
            self.px[i:i + 3] = bytes(color)
        else:
            ia = 1.0 - a
            self.px[i] = int(self.px[i] * ia + color[0] * a)
            self.px[i + 1] = int(self.px[i + 1] * ia + color[1] * a)
            self.px[i + 2] = int(self.px[i + 2] * ia + color[2] * a)

    def span(self, y, x0, x1, color, alpha=1.0):
        """Fill horizontal span [x0, x1] on row y with fractional AA edges."""
        if y < 0 or y >= self.h or x1 < 0 or x0 > self.w - 1:
            return
        # integer interior
        ix0 = max(0, int(math.ceil(x0)))
        ix1 = min(self.w - 1, int(math.floor(x1)))
        if alpha >= 1.0:
            if ix1 >= ix0:
                i = (y * self.w + ix0) * 3
                self.px[i:i + (ix1 - ix0 + 1) * 3] = bytes(color) * (ix1 - ix0 + 1)
        else:
            for x in range(ix0, ix1 + 1):
                self.blend_px(x, y, color, alpha)
        # fractional edge pixels
        lx = int(math.floor(x0))
        if 0 <= lx < self.w and lx < ix0:
            cov = (lx + 1) - x0
            self.blend_px(lx, y, color, alpha * max(0.0, min(1.0, cov)))
        rx = int(math.ceil(x1))
        if 0 <= rx < self.w and rx > ix1:
            cov = x1 - (rx - 1) - 1 + 1  # fraction of pixel rx covered
            cov = x1 - rx + 1
            self.blend_px(rx, y, color, alpha * max(0.0, min(1.0, cov)))

    # ------------------------------------------------------------ shapes
    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
        if rot == 0.0:
            y0 = max(0, int(math.floor(cy - ry)))
            y1 = min(self.h - 1, int(math.ceil(cy + ry)))
            for y in range(y0, y1 + 1):
                dy = (y + 0.5 - cy) / ry
                if abs(dy) >= 1:
                    continue
                dx = rx * math.sqrt(1 - dy * dy)
                self.span(y, cx - dx, cx + dx, color, alpha)
        else:
            # rotated ellipse: solve quadratic per scanline
            c, s = math.cos(rot), math.sin(rot)
            ext = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
            exty = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
            y0 = max(0, int(math.floor(cy - exty)))
            y1 = min(self.h - 1, int(math.ceil(cy + exty)))
            # ((x-cx)c+(y-cy)s)^2/rx^2 + (-(x-cx)s+(y-cy)c)^2/ry^2 = 1
            A = (c / rx) ** 2 + (s / ry) ** 2
            for y in range(y0, y1 + 1):
                v = y + 0.5 - cy
                B = 2 * v * (c * s / rx ** 2 - s * c / ry ** 2)
                C = (v * s / rx) ** 2 + (v * c / ry) ** 2 - 1
                disc = B * B - 4 * A * C
                if disc < 0:
                    continue
                sq = math.sqrt(disc)
                self.span(y, cx + (-B - sq) / (2 * A), cx + (-B + sq) / (2 * A),
                          color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                    xs.append(x1 + (yc - yy1) / (yy2 - yy1) * (x2 - x1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], color, alpha)

    def rounded_rect(self, x, y, w, h, r, color, alpha=1.0):
        r = min(r, w / 2, h / 2)
        self.polygon([(x + r, y), (x + w - r, y), (x + w, y + r),
                      (x + w, y + h - r), (x + w - r, y + h), (x + r, y + h),
                      (x, y + h - r), (x, y + r)], color, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color, alpha)
        # fill the cross bands the octagon misses
        self.polygon([(x, y + r), (x + w, y + r), (x + w, y + h - r),
                      (x, y + h - r)], color, alpha)
        self.polygon([(x + r, y), (x + w - r, y), (x + w - r, y + h),
                      (x + r, y + h)], color, alpha)

    def stroke_path(self, pts, radius, color, alpha=1.0, taper=None):
        """Thick polyline via stamped circles (round caps/joins)."""
        total = len(pts)
        for i in range(total - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(dist / max(1.0, radius * 0.35)))
            for k in range(steps + 1):
                t = k / steps
                r = radius
                if taper is not None:
                    gt = (i + t) / max(1, total - 1)
                    r = radius * taper(gt)
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r,
                            color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, radius, color, alpha=1.0):
        pts = []
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.stroke_path(pts, radius, color, alpha)


def bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def blob(pts, samples=10):
    """Smooth closed shape through control points (Catmull-Rom)."""
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1 = pts[(i - 1) % n], pts[i]
        p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
        for k in range(samples):
            t = k / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[d]) + (-p0[d] + p2[d]) * t +
                       (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t2 +
                       (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t3)
                for d in (0, 1)))
    return out


def scaled(pts, cx, cy, f):
    return [(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in pts]


def outlined_blob(cv, pts, fill, lw=5.0, cx=None, cy=None):
    if cx is None:
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
    # approximate uniform expansion from mean radius
    mr = sum(math.hypot(x - cx, y - cy) for x, y in pts) / len(pts)
    f = 1.0 + lw / max(1.0, mr)
    cv.polygon(scaled(pts, cx, cy, f), INK)
    cv.polygon(pts, fill)


def outlined_ellipse(cv, cx, cy, rx, ry, fill, lw=5.0, rot=0.0, alpha=1.0):
    cv.ellipse(cx, cy, rx + lw, ry + lw, INK, alpha, rot)
    cv.ellipse(cx, cy, rx, ry, fill, alpha, rot)


def fluff(cv, cx, cy, r, seed=0, shade=True):
    """A puff of cushion stuffing: merged circles + curl lines."""
    bumps = [(0, 0, 0.72), (-0.55, 0.18, 0.5), (0.55, 0.15, 0.52),
             (-0.3, -0.38, 0.48), (0.32, -0.36, 0.5), (0.02, 0.42, 0.5),
             (-0.72, -0.12, 0.36), (0.74, -0.1, 0.38)]
    rot = seed * 0.7
    cr, sr = math.cos(rot), math.sin(rot)
    placed = []
    for dx, dy, rr in bumps:
        placed.append((cx + (dx * cr - dy * sr) * r,
                       cy + (dx * sr + dy * cr) * r, rr * r))
    for x, y, rr in placed:
        cv.circle(x, y, rr + 3.5, INK)
    for x, y, rr in placed:
        cv.circle(x, y, rr, FLUFF)
    if shade:
        cv.ellipse(cx, cy + r * 0.42, r * 0.62, r * 0.3, FLUFF_SHADE, 0.55)
        # curls
        cv.arc(cx - r * 0.25, cy - r * 0.05, r * 0.3, r * 0.22,
               math.pi * 0.9, math.pi * 2.1, max(2.0, r * 0.045), FLUFF_LINE)
        cv.arc(cx + r * 0.38, cy + r * 0.18, r * 0.24, r * 0.17,
               math.pi * 1.1, math.pi * 2.3, max(2.0, r * 0.045), FLUFF_LINE)


# ---------------------------------------------------------------- scene
def draw(cv):
    # ---- wall gradient + floor
    for y in range(H):
        if y < 812:
            c = lerp(CREAM_WALL_TOP, CREAM_WALL_BOT, y / 812)
        else:
            c = lerp(FLOOR, FLOOR_DARK, (y - 812) / 212)
        i = y * W * 3
        cv.px[i:i + W * 3] = bytes(c) * W
    # baseboard
    cv.polygon([(0, 796), (W, 796), (W, 814), (0, 814)], (255, 244, 220))
    cv.polygon([(0, 796), (W, 796), (W, 801), (0, 801)], INK)
    # floor planks
    for x in range(60, W, 170):
        cv.stroke_path([(x, 818), (x - 46, 1024)], 2.5, FLOOR_DARK, 0.6)
    cv.stroke_path([(0, 900), (W, 900)], 2.5, FLOOR_DARK, 0.45)

    # ---- tilted picture frame (the room itself is askew)
    frame = [(96, 84), (292, 118), (272, 286), (76, 252)]
    cv.polygon(scaled(frame, 184, 185, 1.045), INK)
    cv.polygon(frame, (146, 96, 58))
    inner = scaled(frame, 184, 185, 0.86)
    cv.polygon(inner, (214, 236, 232))
    # little bone portrait inside
    cv.stroke_path([(140, 196), (228, 176)], 13, INK)
    cv.stroke_path([(140, 196), (228, 176)], 9, FLUFF)
    for bx, by in ((132, 182), (138, 210), (236, 162), (230, 190)):
        cv.circle(bx, by, 15, INK)
        cv.circle(bx, by, 11, FLUFF)
    # wall clock, also tilted, other side
    cv.circle(862, 168, 66, INK)
    cv.circle(862, 168, 59, FLUFF)
    for a in range(12):
        ang = a * math.pi / 6
        cv.circle(862 + 48 * math.cos(ang), 168 + 48 * math.sin(ang), 3.5, INK)
    cv.stroke_path([(862, 168), (862, 128)], 6, INK)
    cv.stroke_path([(862, 168), (896, 184)], 6, INK)
    cv.circle(862, 168, 7, RUG)

    # ---- rug
    cv.ellipse(512, 948, 470, 86, INK)
    cv.ellipse(512, 948, 460, 78, RUG)
    cv.ellipse(512, 948, 392, 60, RUG_DARK)
    cv.ellipse(512, 948, 330, 46, RUG)

    # ---- sofa shadow
    cv.ellipse(512, 872, 430, 52, (90, 52, 30), 0.35)

    # ---- sofa back
    cv.rounded_rect(104, 318, 816, 372, 64, INK)
    cv.rounded_rect(112, 326, 800, 356, 58, SOFA)
    # back cushions
    for x in (140, 524):
        cv.rounded_rect(x, 352, 360, 300, 46, INK)
        cv.rounded_rect(x + 6, 358, 348, 288, 42, SOFA_LIGHT)
        cv.rounded_rect(x + 26, 376, 308, 120, 36, lerp(SOFA_LIGHT, FLUFF, 0.16))
    # cushion buttons
    for bx in (320, 704):
        for by in (452, 556):
            cv.circle(bx, by, 9, SOFA_DARK)
            cv.circle(bx - 2, by - 2, 3, SOFA_LIGHT)

    # ---- tail (behind body, wagging out to the right, fluff stuck on it)
    tail = bezier((640, 716), (796, 692), (852, 572), (812, 452), 44)
    cv.stroke_path(tail, 40, INK, taper=lambda t: 1 - 0.45 * t)
    cv.stroke_path(tail, 33, GOLD, taper=lambda t: 1 - 0.45 * t)
    tail2 = bezier((652, 700), (786, 672), (832, 566), (802, 472), 40)
    cv.stroke_path(tail2, 15, GOLD_LIGHT, taper=lambda t: 1 - 0.5 * t)
    # wag motion arcs
    cv.arc(838, 560, 86, 110, -0.5, 0.75, 5, INK, 0.55)
    cv.arc(838, 560, 118, 146, -0.35, 0.6, 5, INK, 0.35)

    # ---- exploded cushion: torn fabric flaps behind the dog
    # left flap
    flap_l = blob([(196, 700), (230, 566), (312, 516), (392, 580),
                   (420, 700), (330, 748), (232, 742)], 8)
    outlined_blob(cv, flap_l, SOFA_LIGHT, 5)
    flap_l2 = blob([(232, 686), (262, 588), (326, 552), (388, 600),
                    (398, 690), (318, 716)], 8)
    cv.polygon(flap_l2, lerp(SOFA_LIGHT, FLUFF, 0.22))
    for dx, dy in ((280, 620), (330, 600), (300, 668), (356, 648)):
        cv.circle(dx, dy, 7, SOFA_DARK)
    # right flap
    flap_r = blob([(828, 700), (794, 566), (712, 516), (634, 580),
                   (606, 700), (696, 750), (796, 742)], 8)
    outlined_blob(cv, flap_r, SOFA_LIGHT, 5)
    flap_r2 = blob([(792, 686), (762, 588), (698, 552), (640, 600),
                    (630, 690), (708, 718)], 8)
    cv.polygon(flap_r2, lerp(SOFA_LIGHT, FLUFF, 0.22))
    for dx, dy in ((744, 620), (694, 600), (724, 668), (668, 648)):
        cv.circle(dx, dy, 7, SOFA_DARK)
    # burst seam zigzags on the flaps
    for pts in ([(258, 640), (292, 612), (300, 652), (338, 620), (348, 660)],
                [(768, 640), (734, 612), (726, 652), (688, 620), (678, 660)]):
        cv.stroke_path(pts, 4.5, FLUFF)
        cv.stroke_path(pts, 2.2, INK)

    # ---- stuffing mound the dog sits in (behind body)
    for cx, cy, r, s in ((300, 700, 92, 1), (724, 700, 92, 2),
                         (400, 724, 84, 3), (624, 724, 84, 4),
                         (512, 736, 96, 5), (218, 726, 66, 6),
                         (806, 726, 66, 7)):
        fluff(cv, cx, cy, r, s)

    # ---- dog body: proud seated chest
    body = blob([(512, 452), (612, 486), (656, 596), (648, 716),
                 (580, 778), (444, 778), (376, 716), (368, 596),
                 (412, 486)], 12)
    outlined_blob(cv, body, GOLD, 6)
    # cream chest blaze with fur zigzag
    chest = blob([(512, 500), (574, 540), (588, 640), (556, 736),
                  (512, 762), (468, 736), (436, 640), (450, 540)], 12)
    cv.polygon(chest, CREAM_FUR)
    for i, (zx, zy) in enumerate(((470, 742), (496, 716), (512, 748),
                                  (530, 716), (554, 742))):
        cv.polygon([(zx - 14, zy - 26), (zx + 14, zy - 26), (zx, zy + 8)],
                   CREAM_FUR)
    # haunches
    outlined_ellipse(cv, 392, 726, 86, 70, GOLD, 6, rot=0.35)
    outlined_ellipse(cv, 632, 726, 86, 70, GOLD, 6, rot=-0.35)
    cv.ellipse(392, 706, 56, 40, GOLD_LIGHT, 0.8, rot=0.35)
    cv.ellipse(632, 706, 56, 40, GOLD_LIGHT, 0.8, rot=-0.35)

    # ---- front legs: left planted straight, right raised in denial
    leg_l = blob([(446, 640), (492, 640), (494, 772), (444, 772)], 8)
    outlined_blob(cv, leg_l, GOLD, 5.5)
    # planted paw
    outlined_ellipse(cv, 468, 786, 44, 26, GOLD_LIGHT, 5.5)
    for tx in (446, 468, 490):
        cv.stroke_path([(tx, 772), (tx, 792)], 3.5, INK)
    # ---- ears (behind head)
    ear_l = blob([(392, 252), (322, 282), (300, 404), (330, 516),
                  (396, 540), (428, 452), (424, 330)], 12)
    outlined_blob(cv, ear_l, EAR, 6)
    ear_l2 = blob([(380, 300), (340, 340), (336, 440), (368, 500),
                   (398, 470), (400, 356)], 10)
    cv.polygon(ear_l2, GOLD_DARK)
    ear_r = blob([(632, 252), (702, 282), (724, 404), (694, 516),
                  (628, 540), (596, 452), (600, 330)], 12)
    outlined_blob(cv, ear_r, EAR, 6)
    ear_r2 = blob([(644, 300), (684, 340), (688, 440), (656, 500),
                   (626, 470), (624, 356)], 10)
    cv.polygon(ear_r2, GOLD_DARK)

    # ---- head
    head = blob([(512, 196), (612, 226), (656, 322), (640, 440),
                 (574, 516), (450, 516), (384, 440), (368, 322),
                 (412, 226)], 14)
    outlined_blob(cv, head, GOLD, 6.5)
    # forehead sheen + cheek fluff tufts
    cv.ellipse(512, 268, 104, 56, GOLD_LIGHT, 0.85)
    # muzzle
    outlined_ellipse(cv, 512, 446, 104, 74, CREAM_FUR, 5.5)
    cv.ellipse(512, 420, 66, 34, FLUFF, 0.7)
    # nose
    nose = blob([(466, 398), (512, 384), (558, 398), (552, 434),
                 (512, 452), (472, 434)], 10)
    cv.polygon(nose, NOSE)
    cv.ellipse(492, 402, 17, 9, (255, 255, 255), 0.75, rot=-0.4)
    # a guilty speck of fluff stuck to the nose
    fluff(cv, 562, 420, 20, 9, shade=False)
    # mouth: flat line into an asymmetric smirk, chin up
    cv.stroke_path(bezier((512, 452), (512, 474), (506, 484), (486, 488), 16),
                   5, INK)
    cv.stroke_path(bezier((486, 488), (462, 492), (448, 484), (442, 470), 16),
                   5, INK)
    cv.stroke_path(bezier((512, 484), (540, 492), (568, 486), (582, 466), 16),
                   5.5, INK)
    # smirk dimple
    cv.arc(588, 458, 12, 10, 0.4, 2.4, 4, INK)
    # chin fluff beard speck
    fluff(cv, 470, 516, 24, 11, shade=False)

    # collar with a very innocent tag
    cv.stroke_path(bezier((428, 522), (470, 556), (554, 556), (596, 522), 28), 17, INK)
    cv.stroke_path(bezier((428, 522), (470, 556), (554, 556), (596, 522), 28), 12, RUG)
    cv.circle(512, 562, 17, INK)
    cv.circle(512, 562, 13, (244, 190, 72))
    cv.circle(512, 562, 5, (198, 140, 40))

    # ---- eyes: heavy-lidded side-eye, looking up-left away from the mess
    for ex in (436, 588):
        # eye white (mostly covered: smug half-lids)
        outlined_ellipse(cv, ex, 344, 34, 30, FLUFF, 5)
        # iris pushed to upper-left corner
        cv.circle(ex - 17, 331, 15, (92, 54, 28))
        cv.circle(ex - 17, 331, 8.5, INK)
        cv.circle(ex - 21, 326, 4, FLUFF)
        # heavy upper lid
        lid = blob([(ex - 38, 338), (ex - 20, 314), (ex + 22, 312),
                    (ex + 38, 336), (ex + 18, 330), (ex - 16, 332)], 8)
        cv.polygon(lid, GOLD_DARK)
        cv.stroke_path(bezier((ex - 38, 340), (ex - 10, 326),
                              (ex + 16, 326), (ex + 38, 338), 20), 5.5, INK)
        # under-eye smug crease
        cv.arc(ex, 362, 26, 14, 0.35, math.pi - 0.35, 3.5, GOLD_DARK)
    # raised innocent brows, arched high
    cv.stroke_path(bezier((396, 296), (424, 272), (462, 272), (482, 292), 24),
                   8, INK)
    cv.stroke_path(bezier((542, 292), (562, 272), (600, 272), (628, 296), 24),
                   8, INK)
    # forehead worry wrinkles (the denial is effort)
    cv.arc(512, 262, 58, 20, math.pi * 1.15, math.pi * 1.85, 4, GOLD_DARK)
    cv.arc(512, 240, 44, 16, math.pi * 1.15, math.pi * 1.85, 4, GOLD_DARK)

    # raised foreleg (dog's left, viewer right): bent, paw up by the face
    raised = bezier((600, 632), (706, 614), (742, 534), (742, 466), 36)
    cv.stroke_path(raised, 37, INK)
    cv.stroke_path(raised, 30, GOLD)
    raised_hi = bezier((612, 616), (700, 596), (728, 530), (730, 480), 30)
    cv.stroke_path(raised_hi, 12, GOLD_LIGHT)
    # raised paw pad facing viewer: "stop. wasn't me."
    outlined_ellipse(cv, 744, 416, 46, 52, GOLD_LIGHT, 6, rot=0.18)
    # toes
    for tx, ty in ((708, 380), (736, 368), (764, 374), (784, 394)):
        outlined_ellipse(cv, tx, ty, 15, 19, GOLD_LIGHT, 4.5)
    # paw pads
    cv.ellipse(744, 432, 24, 19, PINK)
    for px, py in ((716, 402), (744, 394), (772, 402)):
        cv.ellipse(px, py, 9, 11, PINK)
    # denial motion ticks by the paw
    for pts in ([(816, 348), (846, 328)], [(830, 398), (866, 392)],
                [(818, 448), (848, 466)]):
        cv.stroke_path(pts, 6, INK)


    # ---- fluff wig tuft + tilted halo of stuffing
    fluff(cv, 512, 198, 36, 13)
    fluff(cv, 452, 212, 30, 14, shade=False)
    halo_cx, halo_cy = 512, 106
    # halo ring: puffs along a tilted ellipse, back half first
    ring = []
    for i in range(12):
        a = i / 12 * 2 * math.pi
        x = halo_cx + 152 * math.cos(a)
        y = halo_cy + 38 * math.sin(a) + 20 * math.cos(a)  # tilt
        ring.append((x, y, math.sin(a)))
    # golden ring under the puffs so the halo reads at a glance
    ring_pts = [(halo_cx + 152 * math.cos(i / 48 * 2 * math.pi),
                 halo_cy + 38 * math.sin(i / 48 * 2 * math.pi)
                 + 20 * math.cos(i / 48 * 2 * math.pi)) for i in range(49)]
    cv.stroke_path(ring_pts, 13, INK)
    cv.stroke_path(ring_pts, 9, (244, 190, 72))
    for x, y, s in sorted(ring, key=lambda p: p[2]):
        fluff(cv, x, y, 19, int(x) % 7, shade=False)
    # halo sparkle ticks
    for pts in ([(356, 66), (338, 46)], [(668, 60), (688, 42)],
                [(512, 38), (512, 14)]):
        cv.stroke_path(pts, 6, (240, 180, 60))

    # ---- sofa arms (front, over flaps' outer edges)
    for x in (64, 820):
        cv.rounded_rect(x, 520, 140, 320, 56, INK)
        cv.rounded_rect(x + 7, 527, 126, 306, 50, SOFA)
        cv.rounded_rect(x + 7, 527, 126, 92, 46, SOFA_LIGHT)
        cv.ellipse(x + 70, 574, 46, 26, lerp(SOFA_LIGHT, FLUFF, 0.2))
    # seat front band
    cv.rounded_rect(150, 764, 724, 96, 34, INK)
    cv.rounded_rect(157, 771, 710, 82, 30, SOFA_DARK)
    cv.rounded_rect(157, 771, 710, 30, 16, SOFA)
    # sofa legs
    for x in (150, 838):
        cv.polygon([(x, 852), (x + 36, 852), (x + 30, 896), (x + 6, 896)], INK)
        cv.polygon([(x + 5, 854), (x + 31, 854), (x + 26, 892), (x + 10, 892)],
                   (120, 76, 44))

    # torn cushion cover draped over the left arm, zigzag rip at the hem
    cover = [(92, 556), (196, 544), (204, 648), (176, 622), (160, 668),
             (136, 630), (118, 672), (100, 626), (84, 656)]
    cv.polygon(scaled(cover, 144, 606, 1.05), INK)
    cv.polygon(cover, SOFA_LIGHT)
    for dx, dy in ((122, 588), (162, 580), (142, 616)):
        cv.circle(dx, dy, 7, SOFA_DARK)
    cv.stroke_path([(104, 566), (188, 556)], 4, FLUFF)

    # ---- stuffing spilling over the seat front + drifts on floor
    for cx, cy, r, s in ((330, 792, 62, 21), (452, 812, 70, 22),
                         (586, 806, 66, 23), (700, 790, 58, 24),
                         (512, 838, 62, 25), (392, 852, 52, 26),
                         (640, 856, 50, 27)):
        fluff(cv, cx, cy, r, s)
    # floor drifts
    for cx, cy, r, s in ((196, 920, 58, 31), (318, 956, 48, 32),
                         (716, 950, 54, 33), (838, 912, 60, 34),
                         (512, 972, 44, 35), (120, 852, 40, 36),
                         (904, 848, 42, 37)):
        fluff(cv, cx, cy, r, s)
    # fluff on the arms
    fluff(cv, 134, 540, 40, 41)
    fluff(cv, 890, 536, 44, 42)
    # fluff stuck to tail tip + haunch
    fluff(cv, 812, 444, 32, 43, shade=False)
    fluff(cv, 368, 664, 30, 44, shade=False)

    # ---- airborne fluff + burst lines (the explosion is still settling)
    for cx, cy, r, s in ((212, 430, 34, 51), (872, 292, 26, 52),
                         (268, 300, 24, 53), (756, 238, 22, 54),
                         (150, 620, 28, 55), (878, 640, 26, 56),
                         (340, 168, 20, 57), (700, 150, 18, 58)):
        fluff(cv, cx, cy, r, s, shade=False)
    for cx, cy, r in ((180, 520, 12), (300, 392, 10), (408, 120, 9)):
        cv.circle(cx, cy, r + 3, INK)
        cv.circle(cx, cy, r, FLUFF)

    # ---- vignette corners for editorial finish
    for y in range(H):
        for x in (0, W - 1):
            pass
    # (kept flat: bold shapes read better at thumbnail size)


# ---------------------------------------------------------------- PNG out
def write_png(cv, path):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas(W, H)
    draw(cv)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(cv, path)
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
