#!/usr/bin/env python3
"""Looping pixel animations for the Tidbyt (64x32). Needs Pillow.

Usage: make_fun.py <name|all> <out_dir> [star_dir]
Writes <name>.gif (64x32), <name>_x8.gif and <name>_sheet.png (previews) to out_dir.
With star_dir it also writes star_dir/<name>.star, the screen itself, with the animation inside.
"""
import base64
import math
import os
import random
import sys

from PIL import Image

W, H = 64, 32
T = 96        # frames per loop
DELAY = 80    # ms per frame
TAU = 2 * math.pi


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def mix(c1, c2, t):
    return tuple(a + (b - a) * t for a, b in zip(c1, c2))


def ramp(stops, v):
    v = clamp(v)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if v <= p1:
            return mix(c0, c1, (v - p0) / (p1 - p0) if p1 > p0 else 0)
    return stops[-1][1]


def add(c1, c2, k=1.0):
    return tuple(a + b * k for a, b in zip(c1, c2))


class Noise:
    """Value noise that repeats in x, y and t, so every animation loops without a seam."""

    def __init__(self, px, py, pt, seed):
        r = random.Random(seed)
        self.p = (px, py, pt)
        self.g = [[[r.random() for _ in range(pt)] for _ in range(py)] for _ in range(px)]

    def __call__(self, x, y, t):
        px, py, pt = self.p
        x0, y0, t0 = math.floor(x), math.floor(y), math.floor(t)
        fx, fy, ft = x - x0, y - y0, t - t0
        sx, sy, st = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), ft * ft * (3 - 2 * ft)
        g = self.g
        out = 0.0
        for dx, wx in ((0, 1 - sx), (1, sx)):
            gx = g[(x0 + dx) % px]
            for dy, wy in ((0, 1 - sy), (1, sy)):
                gy = gx[(y0 + dy) % py]
                out += wx * wy * (gy[t0 % pt] * (1 - st) + gy[(t0 + 1) % pt] * st)
        return out


class Canvas:
    def __init__(self, fill=(0, 0, 0)):
        self.px = [[fill for _ in range(W)] for _ in range(H)]

    def set(self, x, y, c):
        x, y = int(x), int(y)
        if 0 <= x < W and 0 <= y < H:
            self.px[y][x] = c

    def get(self, x, y):
        return self.px[int(y)][int(x)]

    def blend(self, x, y, c, a):
        x, y = int(x), int(y)
        if 0 <= x < W and 0 <= y < H:
            self.px[y][x] = mix(self.px[y][x], c, clamp(a))

    def glow(self, x, y, c, a):
        x, y = int(x), int(y)
        if 0 <= x < W and 0 <= y < H:
            self.px[y][x] = add(self.px[y][x], c, a)

    def sprite(self, rows, colors, x, y, flip=False):
        for j, row in enumerate(rows):
            if flip:
                row = row[::-1]
            for i, ch in enumerate(row):
                if ch != ".":
                    self.set(x + i, y + j, colors[ch])

    def image(self):
        img = Image.new("RGB", (W, H))
        img.putdata([tuple(int(clamp(v, 0, 255)) for v in c) for row in self.px for c in row])
        return img


# ---------------------------------------------------------------- fireplace

FIRE = [
    (0.00, (0, 0, 0)), (0.12, (30, 0, 0)), (0.30, (150, 14, 0)), (0.50, (245, 70, 0)),
    (0.72, (255, 150, 8)), (0.90, (255, 215, 60)), (1.00, (255, 245, 170)),
]


def fire():
    n1, n2 = Noise(8, 8, 4, 11), Noise(16, 16, 8, 12)
    rnd = random.Random(5)
    sparks = [(rnd.uniform(8, 56), rnd.random(), rnd.uniform(0.8, 2.2), rnd.random() * TAU) for _ in range(9)]
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(H):
            up = (29 - y) / 29.0            # 0 at the logs, 1 at the top
            for x in range(W):
                a = n1(x / 7.0, y / 9.0 + ph * 16, ph * 4)
                b = n2(x / 3.0, y / 4.0 + ph * 32, ph * 8)
                tongue = 0.78 + 0.22 * math.sin(x / 64.0 * TAU * 1.5 + 0.6) * math.sin(x / 64.0 * math.pi)
                side = 0.55 + 0.45 * math.sin(clamp(x / 63.0) * math.pi) ** 0.6
                v = (0.6 * a + 0.4 * b) * 1.45 - max(up, 0) * 0.92 / (tongue * side) + (1 - clamp(up)) ** 4 * 0.3
                c.set(x, y, ramp(FIRE, v))
        # sparks
        for x0, off, drift, p in sparks:
            life = (ph * 2 + off) % 1.0
            sy = 24 - life * 26
            sx = x0 + math.sin(life * 5 + p) * 3 * drift
            if 0 <= sy < 24:
                c.glow(sx, sy, (255, 170, 40), (1 - life) ** 1.5)
        # logs
        for x in range(W):
            for y, lo, hi in ((29, 6, 58), (30, 3, 61), (31, 4, 60)):
                if lo <= x <= hi:
                    ember = n1(x / 3.0, y * 1.7, ph * 4)
                    base = (48, 22, 10) if (x // 3 + y) % 4 else (26, 12, 6)
                    c.set(x, y, mix(base, (255, 110, 10), clamp((ember - 0.55) * 3.2)))
        for x in range(10, 54):                 # top log, slightly tilted
            y = 28 if x < 36 else 29
            ember = n1(x / 2.5, 3.3, ph * 4 + 1.7)
            c.set(x, y, mix((60, 28, 12), (255, 140, 20), clamp((ember - 0.5) * 3)))
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- winter night

TREE = [  # (y, half width)
    (8, 0), (9, 1), (10, 2), (11, 3),
    (12, 1), (13, 2), (14, 3), (15, 4), (16, 5),
    (17, 2), (18, 3), (19, 4), (20, 5), (21, 6), (22, 7),
]
BULBS = [(45, 10, 0), (48, 11, 1), (44, 14, 2), (47, 13, 3), (50, 15, 0), (42, 16, 1), (46, 17, 2),
         (44, 19, 3), (49, 19, 1), (41, 21, 0), (47, 21, 2), (52, 21, 3), (43, 22, 2), (50, 22, 0)]
BULB_COLORS = [(255, 50, 40), (255, 200, 40), (60, 140, 255), (255, 70, 200)]


def snow():
    rnd = random.Random(21)
    stars = [(rnd.randrange(W), rnd.randrange(15), rnd.random(), rnd.choice([1, 2, 3])) for _ in range(16)]
    layers = [  # speed step, brightness, sway, count
        (1, 0.45, 0.6, 14), (2, 0.75, 1.0, 12), (3, 1.0, 1.4, 9),
    ]
    flakes = [[(rnd.uniform(0, W), rnd.uniform(0, H), rnd.random() * TAU) for _ in range(n)] for _, _, _, n in layers]
    back = lambda x: 23.5 + 1.8 * math.sin(x / 10.0 + 0.8) + 0.8 * math.sin(x / 4.3)
    front = lambda x: 27.2 + 1.4 * math.sin(x / 7.0 + 3.0) + 0.6 * math.sin(x / 3.1 + 1)
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(H):
            col = ramp([(0, (3, 5, 22)), (0.7, (10, 22, 58)), (1, (22, 40, 86))], y / 24.0)
            for x in range(W):
                c.set(x, y, col)
        for x, y, p, k in stars:
            b = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(TAU * (ph * k + p)))
            c.set(x, y, mix(c.get(x, y), (235, 240, 255), b))
        # moon with a soft halo
        for y in range(0, 15):
            for x in range(0, 20):
                d = math.hypot(x - 9, y - 6)
                if d <= 3.6 and math.hypot(x - 11.2, y - 4.8) > 3.4:
                    c.set(x, y, (255, 244, 196))
                elif d < 8:
                    c.blend(x, y, (150, 170, 230), 0.16 * (1 - d / 8))
        # far snow
        step, bright, sway, _ = layers[0]
        for x0, y0, p in flakes[0]:
            c.blend(x0 + math.sin(TAU * ph + p) * sway, (y0 + step * f * H / T) % H, (255, 255, 255), bright)
        # back hill
        for x in range(W):
            top = back(x)
            for y in range(int(top), H):
                c.set(x, y, (120, 146, 198) if y > top + 1 else (176, 198, 236))
        # house
        for y in range(19, 26):
            for x in range(8, 19):
                c.set(x, y, (92, 46, 34) if (y % 2) else (104, 54, 40))
        for i in range(7):                       # roof with snow
            for x in range(6 + i, 21 - i):
                c.set(x, 18 - i, (238, 244, 255) if i >= 5 or x in (6 + i, 20 - i) or True else (120, 50, 40))
        for i in range(1, 6):
            for x in range(8 + i, 19 - i):
                c.set(x, 19 - i, (70, 32, 30))
        for x in range(6, 21):
            c.set(x, 18, (238, 244, 255))
        for y in range(11, 15):                  # chimney
            c.set(16, y, (80, 40, 36)); c.set(17, y, (64, 30, 28))
        c.set(16, 10, (238, 244, 255)); c.set(17, 10, (238, 244, 255))
        glow = 0.88 + 0.12 * math.sin(TAU * ph * 6)
        for y in range(20, 23):                  # window
            for x in range(10, 13):
                c.set(x, y, mix((0, 0, 0), (255, 196, 70), glow))
        c.set(11, 20, (120, 60, 30)); c.set(11, 21, (120, 60, 30)); c.set(11, 22, (120, 60, 30))
        for y in range(21, 26):                  # door
            c.set(15, y, (50, 24, 18)); c.set(16, y, (50, 24, 18))
        for k in range(4):                       # smoke
            life = (ph * 2 + k / 4.0) % 1.0
            c.blend(16.5 + math.sin(life * 4 + k) * 1.5 + life * 3, 9 - life * 9, (170, 180, 205), 0.55 * (1 - life))
        # tree
        for y in (23, 24, 25):
            c.set(46, y, (70, 38, 18)); c.set(47, y, (88, 48, 22))
        tiers_end = {11, 16, 22}
        for y, hw in TREE:
            for x in range(46 - hw, 48 + hw):
                edge = x == 46 - hw or x == 47 + hw
                col = (14, 82, 40) if x > 46 else (26, 118, 54)
                if y in tiers_end and (edge or (x + y) % 3 == 0):
                    col = (232, 242, 255)
                c.set(x, y, col)
        tw = 0.7 + 0.3 * math.sin(TAU * ph * 4)
        for x, y in ((46, 6), (47, 6), (46, 7), (47, 7), (45, 6), (48, 6), (46, 5), (47, 5)):
            c.set(x, y, mix((120, 90, 0), (255, 226, 70), tw))
        beat = int(ph * 12)
        for x, y, k in BULBS:
            on = (beat + k) % 2 == 0
            c.set(x, y, mix((0, 0, 0), BULB_COLORS[k], 1.0 if on else 0.3))
        # front drift
        for x in range(W):
            top = front(x)
            for y in range(int(top), H):
                c.set(x, y, (255, 255, 255) if y <= top + 1 else (214, 226, 246))
        # near snow
        for (step, bright, sway, _), fl in zip(layers[1:], flakes[1:]):
            for x0, y0, p in fl:
                c.blend((x0 + math.sin(TAU * ph * 2 + p) * sway) % W, (y0 + step * f * H / T) % H, (255, 255, 255), bright)
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- aquarium

CLOWN = (
    ["....OOOO..", "T..OWOOWO.", "TTOOWOOWKO", "TTOOWOOWOO", "T..OWOOWO.", "....OOOO.."],
    ["....OOOO..", "...OWOOWO.", ".TOOWOOWKO", ".TOOWOOWOO", "...OWOOWO.", "....OOOO.."],
    {"O": (255, 120, 16), "W": (255, 255, 255), "T": (232, 86, 8), "K": (10, 10, 10)},
)
TANG = (
    ["...BBB..", "Y.BBBBB.", "YYBLBBKB", "Y.BBLLB.", "...BBB.."],
    ["...BBB..", "..BBBBB.", ".YBLBBKB", "..BBLLB.", "...BBB.."],
    {"B": (40, 110, 255), "L": (130, 190, 255), "Y": (255, 220, 40), "K": (10, 10, 10)},
)
TETRA = (
    ["R.CC.", "RCCCK", "R.CC."],
    ["..CC.", "RCCCK", "..CC."],
    {"C": (90, 235, 255), "R": (255, 70, 90), "K": (10, 10, 30)},
)
ANGEL = (
    ["...YY..", "..YYYY.", "S.YSYYY", "SSYSYKY", "S.YSYYY", "..YYYY.", "...YY.."],
    ["...YY..", "..YYYY.", "..YSYYY", ".SYSYKY", "..YSYYY", "..YYYY.", "...YY.."],
    {"Y": (255, 214, 50), "S": (70, 60, 90), "K": (10, 10, 10)},
)


def aquarium():
    rnd = random.Random(8)
    sand_top = lambda x: 27.5 + math.sin(x / 6.0) * 0.9 + math.sin(x / 2.7 + 1) * 0.4
    speck = [[rnd.random() for _ in range(W)] for _ in range(H)]
    weeds = [(4, 11, 0.0, 0), (8, 8, 1.3, 1), (27, 13, 2.2, 0), (31, 7, 0.4, 1), (52, 10, 3.1, 0), (58, 14, 1.9, 1)]
    bubbles = [(13, 0.0, 2), (14, 0.37, 2), (41, 0.6, 1), (40, 0.15, 3), (60, 0.8, 2)]
    span = W + 16
    fish = [  # sprite, start x, base y, loops per cycle (sign = direction), bob phase
        (CLOWN, 6, 6, 1, 0.0), (TANG, 40, 15, -1, 0.3), (ANGEL, 30, 9, -2, 0.6),
        (TETRA, 10, 20, 2, 0.1), (TETRA, 3, 22, 2, 0.45), (TETRA, 16, 23, 2, 0.8), (TETRA, 8, 18, 2, 0.25),
    ]
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(H):
            base = ramp([(0, (26, 138, 186)), (0.5, (10, 78, 150)), (1, (4, 30, 84))], y / 28.0)
            for x in range(W):
                r1 = max(0.0, math.sin((x + y * 0.7) / 4.5 + TAU * ph)) ** 4
                r2 = max(0.0, math.sin((x + y * 0.7) / 7.3 - TAU * ph + 1.7)) ** 4
                c.set(x, y, add(base, (120, 200, 210), (r1 * 0.22 + r2 * 0.16) * (1 - y / 30.0)))
        # rocks
        for cx, cy, r, col in ((22, 27, 3.2, (70, 78, 96)), (45, 28, 4.0, (58, 64, 84)), (47, 26, 2.2, (84, 92, 112))):
            for y in range(H):
                for x in range(W):
                    if math.hypot((x - cx), (y - cy) * 1.3) <= r:
                        c.set(x, y, mix(col, (150, 160, 180), 0.5 if y < cy - 1 else 0))
        # coral
        for x, y in ((36, 27), (36, 26), (36, 25), (35, 24), (37, 24), (34, 23), (38, 23), (36, 23), (36, 22), (38, 22), (34, 22)):
            c.set(x, y, (255, 92, 130) if (x + y) % 2 else (230, 60, 110))
        # weeds
        for x0, h, p, kind in weeds:
            for i in range(h):
                sway = math.sin(TAU * ph * 2 + i / 3.0 + p) * (i / float(h)) * 2.2
                col = ((36, 180, 84), (22, 124, 60))[(i + kind) % 2]
                c.set(round(x0 + sway), 28 - i, col)
                if kind and i % 3 == 1:
                    c.set(round(x0 + sway) + 1, 28 - i, (60, 200, 100))
        # sand
        for x in range(W):
            top = sand_top(x)
            for y in range(int(top), H):
                s = speck[y][x]
                col = (214, 190, 126) if s > 0.25 else (176, 150, 96)
                if s > 0.93:
                    col = (240, 226, 180)
                c.set(x, y, (232, 210, 150) if y == int(top) else col)
        # fish
        for (a, b, colors), x0, y0, loops, p in fish:
            w = len(a[0])
            x = (x0 + abs(loops) * f * span / T) % span - w - 4
            if loops < 0:
                x = W - x - w
            y = y0 + round(math.sin(TAU * (ph * 3 + p)) * 1.4)
            c.sprite(a if (f // 4) % 2 == 0 else b, colors, round(x), y, flip=loops < 0)
        # bubbles
        for x0, off, k in bubbles:
            life = (ph * k + off) % 1.0
            y = 27 - life * 30
            x = x0 + math.sin(life * 9 + off * 7) * 1.3
            if y >= 0:
                c.blend(x, y, (210, 245, 255), 0.85)
                if life > 0.5:
                    c.blend(x + 1, y, (170, 220, 245), 0.4)
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- retro sunset

def sunset():
    rnd = random.Random(3)
    stars = [(rnd.randrange(W), rnd.randrange(11), rnd.random()) for _ in range(18)]
    HZ = 19
    left = [(0, 11), (5, 8), (9, 12), (13, 10), (18, 15), (22, 17), (24, HZ)]
    right = [(40, HZ), (43, 16), (47, 13), (51, 15), (55, 9), (59, 12), (63, 10)]

    def ridge(points, x):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            if x0 <= x <= x1:
                return y0 + (y1 - y0) * (x - x0) / float(x1 - x0)
        return None

    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(HZ):
            col = ramp([(0, (8, 2, 34)), (0.45, (46, 8, 84)), (0.8, (150, 24, 120)), (1, (255, 96, 110))], y / float(HZ - 1))
            for x in range(W):
                c.set(x, y, col)
        for x, y, p in stars:
            c.blend(x, y, (255, 240, 255), 0.25 + 0.6 * (0.5 + 0.5 * math.sin(TAU * (ph * 2 + p))))
        # sun
        shift = ph * 6
        for y in range(2, HZ):
            for x in range(18, 46):
                d = math.hypot(x - 31.5, y - 12.5)
                if d <= 10.2:
                    band = (y + shift) % 3.0
                    gap = y >= 11 and band < (y - 10) * 0.22
                    if not gap:
                        col = ramp([(0, (255, 240, 110)), (0.55, (255, 150, 60)), (1, (255, 50, 130))], (y - 2) / 16.0)
                        c.set(x, y, col)
                elif d <= 12.5:
                    c.glow(x, y, (255, 80, 120), 0.18 * (12.5 - d) / 2.3)
        # mountains
        for pts in (left, right):
            for x in range(W):
                top = ridge(pts, x)
                if top is None:
                    continue
                for y in range(int(round(top)), HZ):
                    c.set(x, y, (120, 30, 150) if y == int(round(top)) else (22, 6, 50))
        # ground and grid
        for y in range(HZ, H):
            for x in range(W):
                c.set(x, y, (10, 2, 30))
        depth = H - HZ - 0.5
        for m in range(-6, 7):
            for y in range(HZ + 1, H):
                near = (y - HZ) / depth
                if near < 0.3 and m % 2:
                    continue                     # too dense near the horizon
                xa = round(31.5 + m * 15.0 * (y - HZ) / depth)
                xb = round(31.5 + m * 15.0 * (y - HZ + 1) / depth)
                lo, hi = (xa, xb) if xa <= xb else (xb, xa)
                for x in range(lo, max(hi, lo + 1)):
                    c.blend(x, y, (235, 50, 205), clamp(0.12 + near * 1.2))
        frac = (ph * 12) % 1.0
        for k in range(1, 7):
            z = k - frac
            y = round(HZ + depth / z)
            if y >= H or y <= HZ:
                continue
            a = clamp(1.3 / z) * clamp((6 - z) / 1.5)
            for x in range(W):
                c.blend(x, y, (255, 80, 225), a)
        for x in range(W):
            c.set(x, HZ, (255, 140, 230))
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- aurora

def aurora():
    rnd = random.Random(14)
    stars = [(rnd.randrange(W), rnd.randrange(24), rnd.random(), rnd.choice([1, 2])) for _ in range(26)]
    na, nb = Noise(8, 4, 4, 31), Noise(32, 4, 8, 32)
    trees = [(3, 10), (9, 6), (14, 8), (22, 5), (27, 7), (38, 5), (44, 8), (49, 6), (55, 9), (61, 11)]
    SHORE = 26
    curtains = [  # base y, wave phase, colour stops by height, strength
        (17, 0.0, [(0, (70, 255, 140)), (0.5, (40, 210, 190)), (1, (150, 70, 230))], 1.0),
        (12, 2.4, [(0, (60, 230, 170)), (0.5, (110, 110, 240)), (1, (220, 70, 200))], 0.6),
    ]
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(H):
            col = ramp([(0, (2, 3, 16)), (1, (6, 18, 44))], y / float(SHORE))
            for x in range(W):
                c.set(x, y, col)
        for x, y, p, k in stars:
            c.blend(x, y, (230, 236, 255), 0.25 + 0.6 * (0.5 + 0.5 * math.sin(TAU * (ph * k + p))))
        for base, wp, stops, strength in curtains:
            for x in range(W):
                yb = base + 4.0 * math.sin(x / 10.0 + TAU * ph + wp) + 2.0 * math.sin(x / 4.6 - TAU * ph * 2 + wp)
                power = na(x / 8.0, wp, ph * 4) ** 1.5 * 1.9
                rays = 0.55 + 0.45 * nb(x / 2.0, wp, ph * 8)
                for y in range(SHORE):
                    d = yb - y
                    fall = math.exp(-d / 6.5) if d >= 0 else math.exp(d * 1.6)
                    c.glow(x, y, ramp(stops, d / 13.0), clamp(power * rays * fall * strength, 0, 1.2))
        # lake: a dim mirror of the sky
        for y in range(SHORE, H):
            src = SHORE - 1 - (y - SHORE) * 2
            for x in range(W):
                sx = (x + round(math.sin(y * 2.1 + TAU * ph * 2) * 1.2)) % W
                c.set(x, y, mix((2, 6, 20), c.get(sx, max(src, 0)), 0.42))
        # far ridge and pines
        for x in range(W):
            top = 23.5 + 1.6 * math.sin(x / 9.0 + 2) + 0.8 * math.sin(x / 3.7)
            for y in range(int(top), SHORE):
                c.set(x, y, (6, 12, 26))
        for x0, h in trees:
            for i in range(h):
                hw = 0 if i == h - 1 else (0, 1, 1, 2, 1, 2, 3, 2, 3, 3, 3)[i]
                for x in range(x0 - hw, x0 + hw + 1):
                    c.set(x, SHORE - h + i, (1, 4, 10))
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- fireworks

def fireworks():
    rnd = random.Random(77)
    stars = [(rnd.randrange(W), rnd.randrange(20), rnd.random()) for _ in range(14)]
    bursts = [  # start frame, x, y, colour, particles
        (0, 14, 9, (255, 200, 60), 46), (17, 46, 8, (255, 60, 90), 44), (36, 28, 12, (70, 200, 255), 40),
        (52, 54, 13, (255, 80, 230), 36), (66, 9, 13, (90, 255, 120), 36), (80, 36, 8, (255, 236, 200), 46),
    ]
    parts = {}
    for b in bursts:
        r = random.Random(b[0] + 5)
        parts[b[0]] = [(i / float(b[4]) * TAU * 3 + r.uniform(-0.1, 0.1), (0.42, 0.72, 1.0)[i % 3] * r.uniform(0.92, 1.0)) for i in range(b[4])]
    skyline = [3, 3, 5, 5, 5, 2, 2, 7, 7, 7, 4, 4, 4, 6, 6, 3, 3, 3, 8, 8, 8, 5, 5, 2, 2, 4, 4, 4, 9, 9, 6, 6,
               6, 3, 3, 5, 5, 5, 7, 7, 2, 2, 4, 4, 6, 6, 6, 3, 3, 8, 8, 5, 5, 5, 2, 2, 7, 7, 4, 4, 4, 6, 6, 3]
    windows = [(x, H - 1 - rnd.randrange(skyline[x])) for x in range(W) if rnd.random() < 0.22]
    RISE, LIFE = 10, 34
    frames = []
    for f in range(T):
        c = Canvas()
        flash = (0, 0, 0)
        for start, bx, by, col, _ in bursts:
            age = (f - start) % T - RISE
            if 0 <= age < 6:
                flash = add(flash, col, 0.09 * (1 - age / 6.0))
        for y in range(H):
            base = add(ramp([(0, (2, 2, 14)), (1, (10, 8, 34))], y / 31.0), flash)
            for x in range(W):
                c.set(x, y, base)
        for x, y, p in stars:
            c.blend(x, y, (220, 225, 255), 0.2 + 0.4 * (0.5 + 0.5 * math.sin(TAU * (f / T * 2 + p))))
        for start, bx, by, col, _ in bursts:
            t = (f - start) % T
            if t < RISE:                                  # rocket going up
                k = t / float(RISE)
                y = 30 - (30 - by) * (1 - (1 - k) ** 2)
                for i in range(3):
                    c.glow(bx + math.sin(t + i) * 0.4, y + i * 1.2, (255, 220, 150), 0.9 - i * 0.3)
                continue
            age = t - RISE
            if age >= LIFE:
                continue
            fade = clamp(1.25 * (1 - age / float(LIFE)) ** 0.9)
            for ang, sp in parts[start]:
                for back, dim in ((0, 1.0), (2, 0.6), (4, 0.35), (6, 0.18)):
                    a = max(age - back, 0)
                    rad = 12.5 * sp * (1 - math.exp(-a / 6.0))
                    x = bx + math.cos(ang) * rad
                    y = by + math.sin(ang) * rad * 0.9 + 0.006 * a * a
                    tw = 1.0 if age < LIFE * 0.6 else (0.4 + 0.6 * ((int(ang * 50) + f) % 2))
                    c.glow(x, y, col if back or age > 3 else (255, 255, 255), fade * dim * tw)
        for x in range(W):                                # city
            for y in range(H - skyline[x], H):
                c.set(x, y, (6, 6, 16))
        for x, y in windows:
            c.set(x, y, (200, 150, 60) if (x * 7 + y) % 5 else (90, 150, 200))
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- digital rain

def rain():
    rnd = random.Random(42)
    COLS, ROWS, CYCLE = 16, 8, 16
    glyphs = [[rnd.random() < 0.55 for _ in range(9)] for _ in range(40)]
    for g in glyphs:
        g[4] = True
    cols = [(rnd.randrange(CYCLE), rnd.choice([2, 2, 3, 3, 4]), rnd.randrange(1000)) for _ in range(COLS)]
    frames = []
    for f in range(T):
        c = Canvas((0, 3, 1))
        for cx, (off, loops, seed) in enumerate(cols):
            head = (off + loops * f * CYCLE / float(T)) % CYCLE
            for cy in range(ROWS):
                d = (head - cy) % CYCLE                   # cells behind the head
                if d > 9:
                    continue
                g = glyphs[(seed + cy * 7 + (f // 6 if (seed + cy) % 3 else 0) * 13) % len(glyphs)]
                if d < 1:
                    col = (200, 255, 215)
                else:
                    col = mix((40, 255, 90), (0, 40, 12), clamp(d / 9.0) ** 0.7)
                for i, on in enumerate(g):
                    if on:
                        c.set(cx * 4 + i % 3, cy * 4 + i // 3, col)
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- cat at the window

CAT = [
    "..#.....#..",
    "..##...##..",
    "..#######..",
    "..#######..",
    "..#######..",
    "...#####...",
    "..#######..",
    ".#########.",
    ".#########.",
    "###########",
    "###########",
    "###########",
    "###########",
]
TAILS = [  # tail pixels relative to the cat's bottom right corner, four poses
    [(1, 0), (2, 0), (3, 0), (4, 0), (5, -1), (6, -2), (6, -3)],
    [(1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (6, -1), (7, -2)],
    [(1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (7, -1)],
    [(1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (6, -1), (7, -2)],
]


def cat():
    rnd = random.Random(9)
    flakes = [(rnd.uniform(9, 55), rnd.uniform(0, 24), rnd.random() * TAU, rnd.choice([1, 2, 3])) for _ in range(26)]
    stars = [(rnd.randrange(10, 54), rnd.randrange(3, 13), rnd.random()) for _ in range(9)]
    houses = [(10, 5), (15, 3), (20, 6), (26, 4), (50, 5)]
    X0, X1, Y0, Y1 = 8, 55, 2, 24                        # glass area
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        lamp = 0.9 + 0.1 * math.sin(TAU * ph * 3)
        for y in range(H):
            for x in range(W):
                d = math.hypot(x - 60, y - 30)
                c.set(x, y, mix((50, 30, 44), (118, 70, 60), clamp(1 - d / 62.0) * lamp))
        for y in range(Y0, Y1 + 1):                       # the night outside
            col = ramp([(0, (4, 7, 30)), (1, (20, 34, 78))], (y - Y0) / float(Y1 - Y0))
            for x in range(X0, X1 + 1):
                c.set(x, y, col)
        for x, y, p in stars:
            c.blend(x, y, (235, 240, 255), 0.3 + 0.6 * (0.5 + 0.5 * math.sin(TAU * (ph * 2 + p))))
        for y in range(3, 12):                            # moon
            for x in range(40, 52):
                if math.hypot(x - 45.5, y - 7) <= 2.9:
                    c.set(x, y, (255, 246, 205))
                elif math.hypot(x - 45.5, y - 7) <= 5.5:
                    c.blend(x, y, (150, 170, 230), 0.12)
        for hx, hh in houses:                             # far roofs
            for y in range(Y1 - hh, Y1 + 1):
                for x in range(hx, hx + 5):
                    c.set(x, y, (28, 38, 78))
            c.set(hx + 1 + hh % 3, Y1 - hh + 2, (255, 200, 90))
        for x in range(X0, X1 + 1):                       # snow on the outer sill
            c.set(x, Y1, (214, 226, 246))
        for x0, y0, p, k in flakes:
            x = x0 + math.sin(TAU * ph * 2 + p) * 1.2
            y = Y0 + (y0 + k * f * 23 / float(T)) % 23
            if X0 <= x <= X1:
                c.blend(x, y, (255, 255, 255), 0.5 + 0.17 * k)
        FR = (226, 208, 178)                              # frame
        for x in range(X0 - 2, X1 + 3):
            for y in (Y0 - 2, Y0 - 1, Y1 + 1):
                c.set(x, y, FR)
        for y in range(Y0 - 2, Y1 + 2):
            for x in (X0 - 2, X0 - 1, X1 + 1, X1 + 2, 31, 32):
                c.set(x, y, FR)
        for x in range(X0, X1 + 1):
            c.set(x, 9, FR)
        for i, x in enumerate(range(X0, X1 + 1, 4)):      # garland on the frame
            on = (int(ph * 12) + i) % 3 == 0
            c.set(x, Y0 - (1 if i % 2 else 0), mix((0, 0, 0), BULB_COLORS[i % 4], 1.0 if on else 0.35))
        for x in range(4, 60):                            # inner sill
            c.set(x, Y1 + 2, (244, 232, 208)); c.set(x, Y1 + 3, (196, 176, 148))
        # plant
        for x, y in ((12, 25), (13, 25), (14, 25), (12, 24), (13, 24), (14, 24)):
            c.set(x, y, (170, 84, 50))
        for x, y in ((13, 23), (13, 22), (12, 21), (14, 21), (11, 20), (15, 20), (13, 20), (13, 19), (11, 22), (15, 22)):
            c.set(x, y, (46, 150, 70))
        # cat
        cx, cy = 37, Y1 + 2 - len(CAT)
        ear = (f % 48) in (20, 21, 22)
        for j, row in enumerate(CAT):
            for i, ch in enumerate(row):
                if ch == "#":
                    if ear and j == 0 and i > 5:
                        continue
                    rim = i == 0 or row[i - 1] == "."
                    c.set(cx + i, cy + j, (96, 104, 150) if rim else (16, 14, 24))
        pose = TAILS[(f // 6) % 4]
        for dx, dy in pose:
            c.set(cx + 10 + dx, Y1 + 1 + dy, (16, 14, 24))
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- night drive

CAR = [
    "........BBBBBBBBB.......",
    ".......BGGGBGGGGGB......",
    "......BGGGGBGGGGGGB.....",
    ".BBBBBBBBBBBBBBBBBBBBBB.",
    "RBLLLLLLLLLLLLLLLLLLLLBY",
    "RBBBBBBBBBBBBBBBBBBBBBBY",
    ".BBB....BBBBBBBB....BBB.",
]
CAR_COLORS = {"B": (36, 96, 214), "L": (110, 170, 255), "G": (150, 215, 240), "R": (255, 40, 40), "Y": (255, 240, 170)}
WHEEL = ([".KK.", "KSKK", "KKSK", ".KK."], [".KK.", "KKSK", "KSKK", ".KK."])


def drive():
    rnd = random.Random(33)
    stars = [(rnd.randrange(W), rnd.randrange(13), rnd.random()) for _ in range(16)]
    far = [10 + 2.5 * math.sin(x / 64.0 * TAU) + 2 * math.sin(x / 64.0 * TAU * 3 + 1) for x in range(W)]
    town = [rnd.choice([2, 3, 3, 4, 5, 6]) for _ in range(32)]
    lit = [(rnd.randrange(64), rnd.randrange(1, 5)) for _ in range(14)]
    ROAD = 24
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(ROAD):
            col = ramp([(0, (4, 4, 22)), (0.7, (24, 18, 60)), (1, (70, 34, 80))], y / float(ROAD - 1))
            for x in range(W):
                c.set(x, y, col)
        for x, y, p in stars:
            c.blend(x, y, (235, 235, 255), 0.25 + 0.6 * (0.5 + 0.5 * math.sin(TAU * (ph * 2 + p))))
        for y in range(2, 9):                             # moon
            for x in range(48, 56):
                if math.hypot(x - 51.5, y - 5) <= 2.6:
                    c.set(x, y, (255, 246, 205))
        s1 = int(f * 64 / T)                              # hills, one screen per loop
        for x in range(W):
            for y in range(int(far[(x + s1) % 64] + 6), ROAD):
                c.set(x, y, (20, 16, 50))
        s2 = int(f * 128 / T)                             # town, two screens per loop
        for x in range(W):
            wx = (x + s2) % 64
            h = town[wx // 2]
            for y in range(ROAD - h, ROAD):
                c.set(x, y, (10, 9, 30))
        for wx, wy in lit:
            if wy < town[wx // 2]:
                c.set((wx - s2) % 64, ROAD - wy, (255, 200, 90))
        for y in range(ROAD, H):                          # road
            for x in range(W):
                c.set(x, y, (26, 26, 38) if y > ROAD else (70, 70, 90))
        s3 = int(f * 384 / T)
        for x in range(W):
            if (x + s3) % 12 < 6:
                c.set(x, 29, (230, 230, 200))
        for x in range(W):                                # lamp posts every 32 px
            wx = (x + s3) % 32
            if wx == 0:
                for y in range(11, ROAD):
                    c.set(x, y, (60, 60, 80))
                for i in range(1, 4):
                    c.set(x - i, 11, (60, 60, 80))
                c.set(x - 3, 12, (255, 236, 160))
                for y in range(13, ROAD + 1):
                    for dx in range(-8, 9):
                        if abs(dx) <= (y - 12) * 0.5:
                            c.glow(x - 3 + dx, y, (255, 220, 130), 0.10)
        bob = 1 if (f // 12) % 4 == 0 else 0
        cx, cy = 14, 18 - bob
        for i in range(1, 22):                            # headlight beam
            for dy in range(-1, 3):
                if abs(dy - 0.5) <= 0.6 + i * 0.09:
                    c.glow(cx + 23 + i, cy + 5 + dy, (255, 240, 170), 0.5 * (1 - i / 22.0))
        for x in range(cx + 1, cx + 23):                  # shadow
            c.blend(x, 27, (0, 0, 0), 0.5)
        c.sprite(CAR, CAR_COLORS, cx, cy)
        wheel = WHEEL[(f // 2) % 2]
        for wx in (cx + 4, cx + 16):
            c.sprite(wheel, {"K": (8, 8, 12), "S": (170, 176, 190)}, wx, cy + 5 + bob)
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- space

ROCKET = [
    "R...WWW...",
    "RR.WWWWW..",
    ".RWWWBBWW.",
    ".RWWWBBWWW",
    ".RWWWWWWW.",
    "RR.WWWWW..",
    "R...WWW...",
]


def space():
    rnd = random.Random(61)
    layers = [(1, 0.35, 22), (2, 0.65, 14), (4, 1.0, 8)]
    stars = [[(rnd.uniform(0, W), rnd.randrange(H)) for _ in range(n)] for _, _, n in layers]
    PX, PY, PR = 44, 18, 9
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(H):
            for x in range(W):
                neb = max(0.0, math.sin(x / 13.0 + 1) * math.sin(y / 7.0 + 2))
                c.set(x, y, add((3, 2, 14), (46, 10, 70), neb * 0.5))
        for (loops, bright, _), ss in zip(layers, stars):
            for x0, y in ss:
                c.blend((x0 - loops * f * W / float(T)) % W, y, (240, 240, 255), bright)

        def ring(front):
            ct, st = math.cos(-0.36), math.sin(-0.36)
            for i in range(360):
                a = i / 360.0 * TAU
                if (math.sin(a) > 0) != front:
                    continue
                for k in range(11):
                    rr = 12.5 + k * 0.5
                    if k in (5, 6):
                        continue                          # gap between the rings
                    col = (226, 204, 168) if k < 5 else (168, 146, 130)
                    ex, ey = math.cos(a) * rr, math.sin(a) * rr * 0.27
                    c.set(round(PX + ex * ct - ey * st), round(PY + ex * st + ey * ct), col)

        ring(False)
        for y in range(H):                                # planet
            for x in range(W):
                dx, dy = x - PX, y - PY
                d = math.hypot(dx, dy)
                if d <= PR:
                    band = math.sin((dy + dx * 0.25) / 1.9 + math.sin(dx / 5.0 + TAU * ph) * 0.8)
                    col = mix((232, 150, 80), (250, 206, 140), 0.5 + 0.5 * band)
                    light = clamp(0.25 + 0.95 * ((-dx * 0.7 - dy * 0.7) / PR * 0.5 + 0.5))
                    c.set(x, y, mix((14, 6, 26), col, light))
        ring(True)
        a = TAU * ph                                      # moon
        mx, my = PX + math.cos(a) * 24, PY - 12 + math.sin(a) * 3
        if math.sin(a) > 0 or math.hypot(mx - PX, my - PY) > PR + 1:
            for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                c.set(mx + dx, my + dy, (200, 204, 220) if dx + dy < 2 else (120, 124, 150))
        rx = -14 + f * 92.0 / T                           # rocket
        ry = 6 + math.sin(TAU * ph * 2) * 2
        flame = (4, 6, 5, 7)[f % 4]
        for i in range(flame):
            for dy in ((0,), (-1, 0, 1))[i < 2]:
                c.glow(rx - 1 - i, ry + 3 + dy, (255, 200, 60) if i < 2 else (255, 90, 20), 1.0 - i * 0.12)
        c.sprite(ROCKET, {"W": (236, 238, 246), "R": (230, 50, 50), "B": (70, 170, 255)}, round(rx), round(ry))
        frames.append(c.image())
    return frames


# ================================================================ personal scenes

FONT = {
    "A": [".#.", "#.#", "###", "#.#", "#.#"], "B": ["##.", "#.#", "##.", "#.#", "##."],
    "D": ["##.", "#.#", "#.#", "#.#", "##."], "E": ["###", "#..", "##.", "#..", "###"],
    "F": ["###", "#..", "##.", "#..", "#.."], "G": [".##", "#..", "#.#", "#.#", ".##"],
    "I": ["#", "#", "#", "#", "#"], "K": ["#.#", "#.#", "##.", "#.#", "#.#"],
    "L": ["#..", "#..", "#..", "#..", "###"], "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#"],
    "N": ["#..#", "##.#", "#.##", "#..#", "#..#"], "O": [".#.", "#.#", "#.#", "#.#", ".#."],
    "R": ["##.", "#.#", "##.", "#.#", "#.#"], "S": [".##", "#..", ".#.", "..#", "##."],
    "Б": ["###", "#..", "##.", "#.#", "##."], "И": ["#..#", "#..#", "#.##", "##.#", "#..#"],
    "Л": [".##", "#.#", "#.#", "#.#", "#.#"], "Д": [".##.", ".#.#", ".#.#", "####", "#..#"],
    "С": [".##", "#..", "#..", "#..", ".##"], "Н": ["#.#", "#.#", "###", "#.#", "#.#"],
    "К": ["#.#", "#.#", "##.", "#.#", "#.#"], "М": ["#...#", "##.##", "#.#.#", "#...#", "#...#"],
    "О": [".#.", "#.#", "#.#", "#.#", ".#."], "А": [".#.", "#.#", "###", "#.#", "#.#"],
    " ": ["..", "..", "..", "..", ".."],
}


def text_width(s):
    return sum(len(FONT[ch][0]) + 1 for ch in s) - 1


def text(c, x, y, s, color):
    """color is one colour or a function row -> colour."""
    for ch in s:
        g = FONT[ch]
        for j, row in enumerate(g):
            for i, bit in enumerate(row):
                if bit == "#":
                    c.set(x + i, y + j, color(j) if callable(color) else color)
        x += len(g[0]) + 1
    return x


def eland_color(row):
    return (176, 181, 188) if row < 2 else (255, 150, 40)


# ---------------------------------------------------------------- Grandfar pump

def pump():
    rnd = random.Random(4)
    PIPE, PIPE_HI, WATER, WATER_HI = (120, 128, 142), (176, 184, 198), (30, 120, 230), (150, 215, 255)
    # pipe centre line: pool -> pump (suction), pump -> spout (pressure)
    suction = [(x, 28) for x in range(43, 23, -1)] + [(23, y) for y in range(28, 25, -1)]
    pressure = [(23, y) for y in range(16, 8, -1)] + [(x, 9) for x in range(23, 40)]
    drops = [(rnd.random(), rnd.uniform(-1.0, 1.0)) for _ in range(10)]
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(H):
            for x in range(W):
                c.set(x, y, ramp([(0, (6, 10, 26)), (1, (12, 20, 44))], y / 31.0))
        text(c, 31, 1, "GRANDFAR", (90, 170, 255))
        for x in range(W):
            c.set(x, 31, (40, 44, 60))
        # pipes with moving water marks
        for path, phase in ((suction, 0), (pressure, 3)):
            for i, (x, y) in enumerate(path):
                horiz = (i + 1 < len(path) and path[i + 1][1] == y) or (i and path[i - 1][1] == y)
                flow = ((i - f * 24 * 8 // T) + phase) % 8 < 3
                core = WATER_HI if flow else WATER
                if horiz:
                    c.set(x, y - 1, PIPE_HI); c.set(x, y, core); c.set(x, y + 1, PIPE)
                else:
                    c.set(x - 1, y, PIPE_HI); c.set(x, y, core); c.set(x + 1, y, PIPE)
        # pool
        for x in range(42, 63):
            c.set(x, 30, (90, 96, 110))
        for y in range(22, 31):
            c.set(41, y, (120, 128, 142)); c.set(63, y, (120, 128, 142))
        for x in range(42, 63):
            top = 24 + (1 if math.sin(x / 2.0 + TAU * ph * 4) > 0.3 else 0)
            for y in range(top, 30):
                c.set(x, y, mix((40, 140, 240), (14, 60, 160), (y - 24) / 6.0))
            c.set(x, top, (170, 225, 255))
        # spout and falling stream
        for x in (40, 41, 42, 43):
            c.set(x, 8, PIPE_HI); c.set(x, 9, WATER); c.set(x, 10, PIPE)
        for y in range(10, 25):
            for dx in (0, 1):
                streak = (y - f * 3 + dx * 2) % 5 < 2
                c.set(44 + dx, y, WATER_HI if streak else (60, 150, 245))
        for life0, dirx in drops:                         # splash
            life = (ph * 6 + life0) % 1.0
            c.blend(44.5 + dirx * life * 6, 24 - math.sin(life * math.pi) * 4, (200, 235, 255), 1 - life)
        # motor
        for y in range(17, 27):
            for x in range(3, 17):
                rib = (x % 2 == 0)
                c.set(x, y, (24, 70, 160) if rib else (36, 96, 206))
            c.set(3, y, (16, 46, 110))
        for x in range(3, 17):
            c.set(x, 17, (86, 150, 255))
        for y in range(18, 26):                           # fan cover
            c.set(1, y, (70, 76, 96)); c.set(2, y, (104, 112, 136) if (y + f // 2) % 2 else (70, 76, 96))
        for x in (5, 6, 12, 13):                          # feet
            c.set(x, 27, (70, 76, 96)); c.set(x, 28, (70, 76, 96))
        for x in range(4, 15):
            c.set(x, 29, (90, 96, 116))
        for x in range(8, 13):                            # terminal box
            c.set(x, 15, (255, 150, 40)); c.set(x, 16, (226, 120, 20))
        # volute with a spinning impeller
        CX, CY = 23, 21
        for y in range(14, 29):
            for x in range(16, 31):
                d = math.hypot(x - CX, y - CY)
                if d <= 5.4:
                    c.set(x, y, (44, 110, 226) if d > 4.2 else (10, 30, 70))
        ang = TAU * ph * 6
        for b in range(4):
            a = ang + b * TAU / 4
            for r in (1.2, 2.2, 3.2):
                c.set(round(CX + math.cos(a + r * 0.25) * r), round(CY + math.sin(a + r * 0.25) * r), (150, 215, 255))
        c.set(CX, CY, (255, 150, 40))
        # gauge
        for y in range(4, 11):
            for x in range(7, 14):
                d = math.hypot(x - 10, y - 7)
                if d <= 3.2:
                    c.set(x, y, (230, 234, 240) if d <= 2.4 else (120, 128, 142))
        for y in (11, 12, 13, 14):
            c.set(10, y, (120, 128, 142))
        na = -2.2 + 0.35 * math.sin(TAU * ph * 4) + 0.15 * math.sin(TAU * ph * 9)
        for r in (0.8, 1.6, 2.2):
            c.set(round(10 + math.cos(na) * r), round(7 + math.sin(na) * r), (230, 40, 40))
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- ELAND truck

# mini ELAND logo for the truck: open gear, then the word, grey on top and orange below, slanted
MINI_GEAR = [
    "..##..",
    ".####.",
    "##..#.",
    "#.....",
    "#.....",
    "##..#.",
    ".####.",
    "..##..",
]
MINI_WORD = {
    "E": ["####", "#...", "###.", "#...", "#...", "####"],
    "L": ["#...", "#...", "#...", "#...", "#...", "####"],
    "A": [".##.", "#..#", "#..#", "####", "#..#", "#..#"],
    "N": ["#..#", "##.#", "##.#", "#.##", "#.##", "#..#"],
    "D": ["###.", "#..#", "#..#", "#..#", "#..#", "###."],
}


def eland_logo(c, x0, y0, f=0):
    for j, row in enumerate(MINI_GEAR):
        col = mix((255, 180, 60), (226, 70, 26), j / 7.0)
        for i, ch in enumerate(row):
            if ch == "#":
                c.set(x0 + i, y0 + j, col)
    x = x0 + 6
    for ch in "ELAND":
        for j, row in enumerate(MINI_WORD[ch]):
            shift = 1 if j < 3 else 0                     # grey half leans right, like the logo
            col = mix((118, 124, 132), (70, 75, 82), j / 2.0) if j < 3 else mix((255, 173, 61), (228, 74, 26), (j - 3) / 2.0)
            for i, bit in enumerate(row):
                if bit == "#":
                    c.set(x + i + shift, y0 + 1 + j, col)
        x += 5


# store signs, 28x10, in the colours and shapes of the real logos
SIGN_W, SIGN_H = 28, 10
SIGNS = {
    "mile": ((236, 110, 0), None, [
        "...........##.#####",
        "...........##.##...",
        ".#####..##.##.##...",
        "#######.##.##.####.",
        "##.#.##.##.##.##...",
        "##.#.##.##.##.##...",
        "##.#.##.##.##.##...",
        "##.#.##.##.##.#####",
    ]),
    "oma": ((0, 94, 173), None, [
        "..####......##..#....#...",
        ".######....###.##...###..",
        "######....###.###...###..",
        "######...###.####..##.##.",
        "#####...###.#####..##.##.",
        ".####..###.######.#######",
        "..##..###.#######.##...##",
    ]),
    "bild": ((226, 4, 13), (120, 0, 6), [
        "...#.....................",
        "..#.#....................",
        ".#...#..###.#..#..##..##.",
        "#.###.#.#...#..#.#.#.#.#.",
        ".#...#..###.#.##.#.#.#.#.",
        ".#.#.#..#.#.##.#.#.#.####",
        ".#.#.#..###.#..#.#.#.#..#",
    ]),
    "ksk": ((255, 100, 18), None, [
        ".......#####........",
        "##..##.##..##.##..##",
        "##.##..##.....##.##.",
        "####...######.####..",
        "####.......##.####..",
        "##.##..##..##.##.##.",
        "##..##.######.##..##",
    ]),
}
SHOPS = ["mile", "oma", "bild", "ksk"]


def sign(c, key, x0, y0):
    bg, shadow, rows = SIGNS[key]
    for y in range(SIGN_H):
        for x in range(SIGN_W):
            col = bg
            if key == "ksk":                              # the KSK logo is a gradient
                col = mix((255, 140, 40), (255, 50, 8), (x + y) / float(SIGN_W + SIGN_H))
            c.set(x0 + x, y0 + y, col)
    ox = x0 + (SIGN_W - len(rows[0])) // 2
    oy = y0 + (SIGN_H - len(rows)) // 2
    if shadow:
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == "#":
                    c.set(ox + i + 1, oy + j + 1, shadow)
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == "#":
                c.set(ox + i, oy + j, (255, 255, 255))


def truck():
    rnd = random.Random(12)
    stars = []
    ROAD = 24
    STEP = 40                                             # px between shops
    span = STEP * len(SHOPS)
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(ROAD):
            col = ramp([(0, (10, 10, 44)), (0.55, (70, 40, 110)), (0.85, (220, 110, 90)), (1, (255, 180, 100))], y / float(ROAD - 1))
            for x in range(W):
                c.set(x, y, col)
        for x, y, p in stars:
            c.blend(x, y, (240, 235, 255), 0.2 + 0.5 * (0.5 + 0.5 * math.sin(TAU * (ph * 2 + p))))
        scroll = f * span / float(T)
        for i, key in enumerate(SHOPS):                   # shops go by
            x0 = round((i * STEP - scroll) % span) - 30
            for y in range(0, ROAD):
                for x in range(x0, x0 + 28):
                    c.set(x, y, (44, 38, 72))
            sign(c, key, x0, 0)
            for wx in (x0 + 3, x0 + 12, x0 + 21):         # windows
                for y in (11, 12, 13, 17, 18, 19):
                    for x in (wx, wx + 1, wx + 2, wx + 3):
                        c.set(x, y, (255, 214, 120))
        for y in range(ROAD, H):                          # road
            for x in range(W):
                c.set(x, y, (60, 60, 78) if y == ROAD else (24, 24, 36))
        dash = int(f * span * 3 / float(T))
        for x in range(W):
            if (x + dash) % 12 < 6:
                c.set(x, 30, (220, 220, 190))
        # truck
        bob = 1 if (f // 8) % 3 == 0 else 0
        tx, ty = 5, 11 - bob
        BW = 33                                           # box width
        for y in range(ty, ty + 12):                      # white box
            for x in range(tx, tx + BW):
                c.set(x, y, (238, 240, 245))
            c.set(tx + BW - 1, y, (190, 194, 206))
        for x in range(tx, tx + BW):
            c.set(x, ty, (255, 255, 255)); c.set(x, ty + 11, (190, 194, 206))
        eland_logo(c, tx + 1, ty + 2, f)
        cab = tx + BW + 1
        for y in range(ty + 4, ty + 12):                  # cab
            for x in range(cab, cab + 9):
                c.set(x, y, (255, 140, 30))
        for x in range(cab, cab + 7):
            c.set(x, ty + 3, (255, 140, 30))
        for y in (ty + 4, ty + 5, ty + 6):
            for x in range(cab + 3, cab + 8):
                c.set(x, y, (150, 220, 250))
        c.set(cab + 8, ty + 9, (255, 246, 190)); c.set(cab + 8, ty + 10, (255, 246, 190))
        for x in range(tx, cab + 9):                      # chassis
            c.set(x, ty + 12, (40, 40, 52))
        for i in range(1, 14):                            # headlight beam
            for dy in (0, 1, 2):
                c.glow(cab + 8 + i, ty + 9 + dy, (255, 240, 170), 0.35 * (1 - i / 14.0))
        wheel = WHEEL[(f // 2) % 2]
        for wx in (tx + 3, tx + 9, cab + 2):
            c.sprite(wheel, {"K": (8, 8, 12), "S": (170, 176, 190)}, wx, ty + 11 + bob)
        for k in range(3):                                # exhaust
            life = (ph * 4 + k / 3.0) % 1.0
            c.blend(tx - 1 - life * 6, ty + 11 - life * 4, (170, 170, 190), 0.5 * (1 - life))
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- tablets -> cloud -> Tidbyt

def network():
    import base64 as b64, io, re
    here = os.path.dirname(os.path.abspath(__file__))
    src = open(os.path.join(here, "..", "tablets", "tablets.star"), encoding="utf-8").read()
    png = Image.open(io.BytesIO(b64.b64decode(re.search(r'MAP_PNG = "([^"]+)"', src).group(1)))).convert("RGBA")
    stores = [(16, 12, 0), (19, 13, 24), (11, 17, 48), (30, 21, 72)]     # x, y, frame when it reports
    CLOUD, TID = (53, 8), (53, 24)
    FLY = 22
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas((4, 6, 16))
        for y in range(png.height):
            for x in range(png.width):
                r, g, b, a = png.getpixel((x, y))
                if a:
                    c.blend(x, y + 1, (r, g, b), a / 255.0)
        hit = 0.0
        lit = []
        for sx, sy, _ in stores:                          # faint routes
            for k in range(1, 24):
                k = k / 24.0
                mx, my = (sx + CLOUD[0]) / 2.0, min(sy + 1, CLOUD[1]) - 9
                x = (1 - k) ** 2 * sx + 2 * (1 - k) * k * mx + k * k * (CLOUD[0] - 4)
                y = (1 - k) ** 2 * (sy + 1) + 2 * (1 - k) * k * my + k * k * (CLOUD[1] + 1)
                c.blend(x, y, (70, 110, 160), 0.45)
        for y in range(CLOUD[1] + 4, TID[1] - 4, 2):
            c.set(CLOUD[0], y, (110, 80, 40))
        for i, (sx, sy, t0) in enumerate(stores):
            age = (f - t0) % T
            sy += 1
            ring = age / 10.0
            if age < 10:                                  # ping ring at the store
                for k in range(16):
                    a = k / 16.0 * TAU
                    c.glow(sx + math.cos(a) * ring * 3.2, sy + math.sin(a) * ring * 3.2, (60, 255, 120), 0.7 * (1 - ring))
            c.set(sx, sy, (60, 255, 120))
            if age < FLY:                                 # packet flies to the cloud
                for back in range(5):
                    k = clamp((age - back * 0.7) / float(FLY))
                    k = k * k * (3 - 2 * k)
                    mx, my = (sx + CLOUD[0]) / 2.0, min(sy, CLOUD[1]) - 9
                    x = (1 - k) ** 2 * sx + 2 * (1 - k) * k * mx + k * k * (CLOUD[0] - 4)
                    y = (1 - k) ** 2 * sy + 2 * (1 - k) * k * my + k * k * (CLOUD[1] + 1)
                    c.glow(x, y, (120, 255, 170) if back else (255, 255, 255), 1.0 - back * 0.2)
            elif age < FLY + 6:
                hit = max(hit, 1 - (age - FLY) / 6.0)
            if FLY + 4 <= age < FLY + 12:                 # cloud -> Tidbyt
                k = (age - FLY - 4) / 8.0
                c.glow(CLOUD[0], CLOUD[1] + 4 + k * 8, (255, 200, 90), 1.0)
                c.glow(CLOUD[0], CLOUD[1] + 3 + k * 8, (255, 200, 90), 0.5)
            lit.append(clamp(1.0 - max(age - FLY - 12, 0) / 60.0) if age >= FLY + 12 else 0.35)
        # cloud
        cx, cy = CLOUD
        col = mix((255, 150, 40), (255, 236, 190), hit)
        for y in range(cy - 5, cy + 4):
            for x in range(cx - 9, cx + 9):
                inside = (math.hypot(x - cx + 4, y - cy) <= 3.2 or math.hypot(x - cx, y - cy + 1.5) <= 4.2
                          or math.hypot(x - cx - 4.5, y - cy) <= 3.0 or (cy <= y <= cy + 2 and cx - 5 <= x <= cx + 5))
                if inside and y <= cy + 2:
                    c.set(x, y, col if y < cy + 2 else mix(col, (150, 70, 10), 0.4))
        # Tidbyt
        tx, ty = TID
        for y in range(ty - 4, ty + 5):
            for x in range(tx - 9, tx + 10):
                edge = x in (tx - 9, tx + 9) or y in (ty - 4, ty + 4)
                c.set(x, y, (150, 100, 56) if edge else (8, 8, 12))
        for x in range(tx - 9, tx + 10):
            c.set(x, ty - 4, (186, 130, 76))
        for i, v in enumerate(lit):
            c.set(tx - 6 + i * 4, ty, mix((20, 60, 30), (60, 255, 120), v))
            c.set(tx - 5 + i * 4, ty, mix((20, 60, 30), (60, 255, 120), v))
            c.set(tx - 6 + i * 4, ty + 1, mix((20, 60, 30), (60, 255, 120), v))
            c.set(tx - 5 + i * 4, ty + 1, mix((20, 60, 30), (60, 255, 120), v))
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- night coding

CODE = [  # (indent, [(length, colour index), ...])
    (0, [(3, 0), (5, 1)]), (2, [(4, 2), (2, 3), (4, 1)]), (2, [(2, 0), (6, 3)]),
    (4, [(5, 1), (3, 2)]), (2, [(6, 3)]), (0, [(4, 0), (3, 2), (2, 1)]),
]
CODE_COLORS = [(255, 120, 200), (120, 200, 255), (255, 210, 100), (150, 240, 150)]


def desk():
    rnd = random.Random(2)
    flakes = [(rnd.uniform(3, 12), rnd.uniform(0, 12), rnd.choice([1, 2])) for _ in range(8)]
    total = sum(sum(n for n, _ in segs) for _, segs in CODE)
    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(H):
            for x in range(W):
                d = math.hypot(x - 46, y - 12)
                c.set(x, y, mix((14, 12, 28), (40, 44, 84), clamp(1 - d / 40.0)))
        for y in range(29, H):
            for x in range(W):
                c.set(x, y, (30, 22, 30))
        # window
        for y in range(3, 16):
            for x in range(2, 14):
                edge = x in (2, 13, 7) or y in (3, 15, 9)
                c.set(x, y, (120, 110, 130) if edge else (6, 12, 40))
        c.set(10, 5, (255, 246, 205)); c.set(11, 5, (255, 246, 205)); c.set(10, 6, (255, 246, 205)); c.set(11, 6, (255, 246, 205))
        for x0, y0, k in flakes:
            x, y = round(x0), 4 + int((y0 + k * f * 11 / float(T)) % 11)
            if x not in (2, 13, 7) and y not in (9,):
                c.blend(x, y, (255, 255, 255), 0.8)
        # shelf with a Tidbyt on it
        for x in range(26, 40):
            c.set(x, 7, (120, 84, 50))
        for y in range(1, 7):
            for x in range(27, 39):
                edge = x in (27, 38) or y in (1, 6)
                c.set(x, y, (170, 116, 66) if edge else (6, 6, 10))
        mode = (f // 24) % 4
        if mode == 0:                                     # tiny weather
            for x, y in ((29, 3), (30, 3), (29, 4), (30, 4)):
                c.set(x, y, (255, 210, 60))
            for x in (33, 34, 36):
                c.set(x, 3, (255, 255, 255)); c.set(x, 4, (255, 255, 255))
        elif mode == 1:                                   # tiny traffic
            for x in range(28, 38):
                c.set(x, 4, (70, 70, 80))
            c.set(28 + (f // 2) % 10, 3, (60, 255, 120)); c.set(28 + (f // 2 + 5) % 10, 3, (255, 80, 60))
        elif mode == 2:                                   # tiny rates
            for i, h in enumerate((1, 2, 1, 3, 2, 3, 4, 3)):
                for k in range(h):
                    c.set(29 + i, 5 - k, (60, 220, 120))
        else:                                             # tiny map dots
            for x, col in ((29, (60, 255, 120)), (32, (60, 255, 120)), (35, (255, 200, 40)), (37, (60, 255, 120))):
                c.set(x, 3 + (x % 2), col)
        # desk
        for x in range(30, 64):
            c.set(x, 22, (150, 104, 60)); c.set(x, 23, (110, 74, 42))
        for y in range(24, 29):
            c.set(32, y, (90, 60, 36)); c.set(61, y, (90, 60, 36))
        # monitor
        for y in range(5, 19):
            for x in range(40, 59):
                edge = x in (40, 58) or y in (5, 18)
                c.set(x, y, (70, 74, 90) if edge else (8, 10, 22))
        for y in (19, 20):
            c.set(49, y, (70, 74, 90)); c.set(50, y, (70, 74, 90))
        for x in range(46, 54):
            c.set(x, 21, (70, 74, 90))
        typed = min(int(f / 78.0 * total), total) if f < 84 else total
        n = 0
        for li, (indent, segs) in enumerate(CODE):
            x = 42 + indent
            for length, ci in segs:
                for k in range(length):
                    if n < typed:
                        c.set(x, 7 + li * 2, CODE_COLORS[ci] if f < 84 else (90, 255, 140))
                    elif n == typed and (f // 4) % 2 == 0:
                        c.set(x, 7 + li * 2, (255, 255, 255))
                    n += 1
                    x += 1
                x += 1
        # keyboard and mug
        for x in range(35, 44):
            c.set(x, 21, (190, 194, 206) if x % 2 else (150, 154, 170))
        for y in (19, 20, 21):
            for x in (60, 61, 62):
                c.set(x, y, (236, 236, 240))
        c.set(63, 20, (236, 236, 240))
        for k in range(3):
            life = (ph * 3 + k / 3.0) % 1.0
            c.blend(61 + math.sin(life * 6 + k) * 1.2, 18 - life * 6, (200, 200, 220), 0.6 * (1 - life))
        # chair
        for y in range(12, 26):
            c.set(15, y, (50, 54, 70)); c.set(16, y, (70, 74, 94))
        for x in range(15, 28):
            c.set(x, 25, (70, 74, 94))
        for y in range(26, 29):
            c.set(21, y, (50, 54, 70))
        for x in range(17, 26):
            c.set(x, 29, (50, 54, 70))
        # me
        HOOD, HOOD_HI, SKIN, HAIR, JEANS = (46, 74, 170), (86, 124, 230), (238, 190, 150), (52, 36, 28), (40, 46, 78)
        for y in range(14, 25):                           # body
            for x in range(18, 26):
                c.set(x, y, HOOD_HI if x == 25 else HOOD)
        for y in range(7, 14):                            # head
            for x in range(19, 26):
                if math.hypot(x - 22, y - 10.3) <= 3.4:
                    c.set(x, y, HAIR if (y <= 8 or x <= 20) else SKIN)
        for x, y in ((19, 8), (20, 7), (21, 6), (22, 6), (23, 6), (24, 7), (21, 10), (21, 11), (20, 10), (20, 11)):
            c.set(x, y, (210, 214, 226))                  # headphones
        tap = (f // 3) % 2
        for i in range(10):                               # arm to the keyboard
            x = 25 + i
            y = 16 + round(i * 0.45)
            c.set(x, y, HOOD_HI); c.set(x, y + 1, HOOD)
        c.set(35, 20 - tap, SKIN); c.set(36, 20 - (1 - tap), SKIN)
        for x in range(22, 33):                           # legs
            c.set(x, 24, JEANS); c.set(x, 25, JEANS)
        for y in range(25, 29):
            c.set(31, y, JEANS); c.set(32, y, JEANS)
        c.set(31, 28, (230, 230, 236)); c.set(32, 28, (230, 230, 236)); c.set(33, 28, (230, 230, 236))
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- night Minsk

def minsk():
    rnd = random.Random(53)
    stars = [(rnd.randrange(W), rnd.randrange(10), rnd.random()) for _ in range(14)]
    ROAD, CITY = 24, 128
    blocks = [rnd.choice([3, 4, 4, 5, 6, 7, 8]) for _ in range(CITY // 4)]
    lit = [(rnd.randrange(CITY), rnd.randrange(1, 7)) for _ in range(40)]
    LIB = 70                                              # library position in the city strip

    def library(c, x0, f):
        cx = x0 + 9
        for y in range(8, 21):                            # the diamond
            half = (4 + (y - 8)) if y < 12 else (8 if y < 17 else 8 - (y - 16))
            for x in range(cx - half, cx + half + 1):
                k = (x * 3 + y * 5 + f // 4) % 7
                col = [(30, 60, 200), (60, 120, 255), (140, 60, 220), (30, 60, 200), (255, 80, 160), (40, 90, 230), (80, 200, 255)][k]
                c.set(x, y, mix((8, 10, 30), col, 0.85) if (x + y) % 2 == 0 else (10, 14, 44))
        for y in range(21, ROAD):                         # podium
            for x in range(cx - 10, cx + 11):
                c.set(x, y, (20, 22, 52))
        for x in range(cx - 10, cx + 11, 3):
            c.set(x, 22, (255, 220, 140))

    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        for y in range(ROAD):
            col = ramp([(0, (4, 4, 22)), (0.7, (22, 16, 58)), (1, (60, 30, 80))], y / float(ROAD - 1))
            for x in range(W):
                c.set(x, y, col)
        for x, y, p in stars:
            c.blend(x, y, (235, 235, 255), 0.25 + 0.6 * (0.5 + 0.5 * math.sin(TAU * (ph * 2 + p))))
        s2 = int(f * CITY / float(T))
        for x in range(W):
            wx = (x + s2) % CITY
            for y in range(ROAD - blocks[wx // 4], ROAD):
                c.set(x, y, (12, 11, 34))
        for wx, wy in lit:
            if wy < blocks[wx // 4]:
                c.set((wx - s2) % CITY, ROAD - wy, (255, 200, 90))
        lx = (LIB - s2) % CITY
        library(c, lx - 20 if lx < CITY - 44 else lx - CITY - 20, f)
        for y in range(ROAD, H):
            for x in range(W):
                c.set(x, y, (26, 26, 38) if y > ROAD else (70, 70, 90))
        s3 = int(f * 384 / T)
        for x in range(W):
            if (x + s3) % 12 < 6:
                c.set(x, 29, (230, 230, 200))
        for x in range(W):
            if (x + s3) % 32 == 0:
                for y in range(11, ROAD):
                    c.set(x, y, (60, 60, 80))
                for i in range(1, 4):
                    c.set(x - i, 11, (60, 60, 80))
                c.set(x - 3, 12, (255, 236, 160))
                for y in range(13, ROAD + 1):
                    for dx in range(-8, 9):
                        if abs(dx) <= (y - 12) * 0.5:
                            c.glow(x - 3 + dx, y, (255, 220, 130), 0.10)
        bob = 1 if (f // 12) % 4 == 0 else 0
        cx, cy = 14, 18 - bob
        for i in range(1, 22):
            for dy in range(-1, 3):
                if abs(dy - 0.5) <= 0.6 + i * 0.09:
                    c.glow(cx + 23 + i, cy + 5 + dy, (255, 240, 170), 0.5 * (1 - i / 22.0))
        for x in range(cx + 1, cx + 23):
            c.blend(x, 27, (0, 0, 0), 0.5)
        c.sprite(CAR, CAR_COLORS, cx, cy)
        wheel = WHEEL[(f // 2) % 2]
        for wx in (cx + 4, cx + 16):
            c.sprite(wheel, {"K": (8, 8, 12), "S": (170, 176, 190)}, wx, cy + 5 + bob)
        frames.append(c.image())
    return frames


# ---------------------------------------------------------------- me on the balcony

def balcony(night=False):
    """night: False (day), True (New Year's night with fireworks) or \"evening\"."""
    evening = night == "evening"
    rnd = random.Random(19)
    FRAME, FRAME_HI = (16, 17, 22), (34, 36, 44)
    PANES = [(2, 20), (23, 42), (45, 61)]                 # glass, x from..to
    SILL = 21
    flakes = [(rnd.uniform(0, W), rnd.uniform(0, SILL), rnd.random() * TAU, rnd.choice([1, 1, 2])) for _ in range(34)]
    wires = [3, 9, 15, 19, 25, 31, 37, 41, 47, 53, 58]
    bulbs = [(x, y, rnd.random()) for x in wires for y in range(3, SILL, 4 + x % 2)]
    near = [(rnd.uniform(0, W), rnd.uniform(0, SILL), rnd.random() * TAU, rnd.choice([2, 3])) for _ in range(22)]
    far = [(rnd.uniform(0, W), rnd.uniform(0, SILL), rnd.random() * TAU, 1) for _ in range(40)]
    cars = [(0.0, (200, 40, 40), 1), (0.35, (40, 80, 200), 1), (0.6, (230, 230, 235), -1), (0.85, (60, 60, 70), -1)]

    def inside(x):
        return any(a <= x <= b for a, b in PANES)

    def dim(col):                                         # the room is darker at night
        return tuple(v * (0.72 if evening else 0.5) for v in col) if night else col

    # night: which windows are lit, fireworks
    lit = {}
    for key in [(x, y) for x in range(2, 10) for y in range(6, 17, 2)] + [(x, y) for x in range(14, W) for y in range(11, 15, 2)]:
        r = rnd.random()
        lit[key] = (255, 186, 90) if r < 0.26 else (255, 222, 150) if r < 0.34 else (110, 160, 255) if r < 0.38 else None
    blink = {k: rnd.random() for k in lit}
    bursts = [(0, 32, 7, (255, 90, 200)), (24, 53, 7, (255, 70, 110)), (48, 13, 6, (90, 220, 255)),
              (72, 40, 6, (140, 255, 140))]
    sparks = {b[0]: [(i / 28.0 * TAU, (0.5, 1.0)[i % 2]) for i in range(28)] for b in bursts}

    frames = []
    for f in range(T):
        ph = f / T
        c = Canvas()
        if night:
            for y in range(SILL):
                if evening:
                    col = ramp([(0, (22, 30, 78)), (0.6, (60, 66, 120)), (1, (120, 100, 140))], y / float(SILL - 4))
                else:
                    col = ramp([(0, (4, 5, 22)), (1, (24, 22, 58))], y / float(SILL))
                for x in range(W):
                    c.set(x, y, col)
            for start, bx, by, col in ([] if evening else bursts):   # fireworks over the roofs
                t = (f - start) % T
                if t < 7:
                    c.glow(bx, 10 - (10 - by) * t / 7.0, (255, 220, 150), 0.9)
                    continue
                age = t - 7
                if age >= 22:
                    continue
                fade = clamp(1.2 * (1 - age / 22.0))
                for ang, sp in sparks[start]:
                    for back, k in ((0, 1.0), (2, 0.45)):
                        a = max(age - back, 0)
                        rad = 9.0 * sp * (1 - math.exp(-a / 4.5))
                        c.glow(bx + math.cos(ang) * rad, by + math.sin(ang) * rad * 0.85 + 0.01 * a * a,
                               col if age > 2 else (255, 255, 255), fade * k)
            for y in range(4, 17):                        # yellow tower, lit windows
                for x in range(2, 10):
                    win = (x % 2 == 1) and (y % 2 == 0) and y > 4
                    c.set(x, y, ((54, 50, 58) if win else (120, 104, 84)) if evening else (46, 40, 34))
            for y in range(9, 17):                        # long building
                for x in range(14, W):
                    win = (x % 3 != 0) and (y % 2 == 1) and y < 15
                    c.set(x, y, ((48, 46, 58) if win else (112, 102, 98)) if evening else (40, 36, 36))
            if evening:
                for x in range(14, W):
                    c.set(x, 9, (96, 88, 90))
            for (x, y), col in lit.items():
                if evening and not ((x % 2 == 1 and y > 4 and x < 10) or (x >= 14 and x % 3 != 0)):
                    continue                              # only real window cells light up
                if col and (x, y) in blink and not (blink[(x, y)] > 0.9 and (f // 16) % 2):
                    c.set(x, y, col if col[2] < 200 else mix(col, (180, 200, 255), 0.5 + 0.5 * math.sin(f * 1.3 + x)))
            for x in range(30, 44):                       # the sign glows
                c.set(x, 15, (230, 230, 90))
                c.glow(x, 16, (230, 230, 90), 0.25)
            for y in range(17, SILL):                     # snow and road under street lights
                for x in range(W):
                    c.set(x, y, ((176, 182, 210) if evening else (120, 130, 170)) if y not in (18, 19) else ((70, 72, 88) if evening else (34, 36, 48)))
            for lx in (20, 46):
                for y in range(12, 17):
                    c.set(lx, y, (70, 70, 80))
                c.set(lx, 11, (255, 200, 110))
                for y in range(12, SILL):
                    for dx in range(-5, 6):
                        if abs(dx) <= (y - 11) * 0.6:
                            c.glow(lx + dx, y, (255, 190, 100), 0.12)
            for x0, h in ((5, 4), (8, 3), (12, 5), (50, 3), (54, 4)):  # firs with lights
                for i in range(h):
                    for dx in range(-(i // 2), i // 2 + 1):
                        c.set(x0 + dx, 20 - h + i + 1, (14, 34, 28))
                c.set(x0, 21 - h, (255, 220, 90))
                c.set(x0 + (1 if (f // 6) % 2 else -1), 19, BULB_COLORS[(x0 + f // 6) % 4])
            for k0, col, d in cars:                       # cars with head and tail lights
                k = (ph * 2 + k0) % 1.0
                x = -4 + k * (W + 8) if d > 0 else W + 4 - k * (W + 8)
                y = 18 if d > 0 else 19
                for dx in range(3):
                    c.set(x + dx, y, tuple(v * 0.4 for v in col))
                front, back = (x + 3, x - 1) if d > 0 else (x - 1, x + 3)
                c.set(front, y, (255, 240, 180)); c.glow(front + d, y, (255, 240, 180), 0.5)
                c.set(back, y, (255, 40, 40))
            snow = [(fl, 0.75, 1.2) for fl in flakes + far[:14]] if evening else [(fl, 0.6, 1.2) for fl in flakes[:20]]
            for (x0, y0, p, k), alpha, sway in snow:
                x = x0 + math.sin(TAU * ph * 2 + p) * sway
                y = (y0 + k * f * SILL / float(T)) % SILL
                c.blend(x, y, (230, 234, 255), alpha)
        else:
            # outside: overcast sky
            for y in range(SILL):
                col = ramp([(0, (176, 182, 192)), (1, (206, 210, 216))], y / float(SILL))
                for x in range(W):
                    c.set(x, y, col)
            for y in range(4, 17):                            # yellow tower on the left
                for x in range(2, 10):
                    win = (x % 2 == 1) and (y % 2 == 0) and y > 4
                    c.set(x, y, (150, 140, 120) if win else (226, 196, 130))
            for y in range(9, 17):                            # long beige building
                for x in range(14, W):
                    win = (x % 3 != 0) and (y % 2 == 1) and y < 15
                    c.set(x, y, (120, 112, 104) if win else (222, 204, 182))
            for x in range(14, W):
                c.set(x, 9, (196, 180, 160))
            for x in range(30, 44):                           # the yellow-green sign over the entrance
                c.set(x, 15, (190, 190, 70))
            for y in range(17, SILL):                         # snow and the road
                for x in range(W):
                    c.set(x, y, (236, 240, 246) if y != 18 and y != 19 else (150, 152, 160))
            for x0, h in ((5, 4), (8, 3), (12, 5), (50, 3), (54, 4)):   # firs
                for i in range(h):
                    for dx in range(-(i // 2), i // 2 + 1):
                        c.set(x0 + dx, 20 - h + i + 1, (40, 80, 60))
            for k0, col, d in cars:                           # traffic
                k = (ph * 2 + k0) % 1.0
                x = -4 + k * (W + 8) if d > 0 else W + 4 - k * (W + 8)
                y = 18 if d > 0 else 19
                for dx in range(3):
                    c.set(x + dx, y, col)
            for x0, y0, p, k in flakes:                       # snow outside
                x = x0 + math.sin(TAU * ph * 2 + p) * 1.2
                y = (y0 + k * f * SILL / float(T)) % SILL
                c.blend(x, y, (255, 255, 255), 0.85)
        # window frames
        for y in range(SILL):
            for x in range(W):
                if not inside(x) or y < 2:
                    c.set(x, y, FRAME)
        for a, b in PANES:
            for y in range(2, SILL):
                c.set(a, y, mix(c.get(a, y), FRAME_HI, 0.5))
        # curtain lights
        for x in wires:
            for y in range(1, SILL):
                c.blend(x, y, (220, 220, 220), 0.1 if night else 0.25)
        for x in range(W):
            c.blend(x, 1, (220, 220, 220), 0.3)
        for n, (x, y, p) in enumerate(bulbs):
            if night and not evening and n % 2:
                continue                                  # fewer bulbs so the fireworks show
            tw = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(TAU * (ph * 3 + p)))
            c.set(x, y, mix((90, 70, 30), (255, 210, 110), tw * (0.7 if (night and not evening) else 1)))
        # desk
        for x in range(W):
            c.set(x, SILL + 1, dim((206, 162, 108)))
            c.set(x, SILL + 2, dim((178, 134, 84)))
            c.set(x, SILL + 3, dim((150, 110, 66)))
            c.set(x, SILL, (12, 12, 16))
        for y in range(SILL + 4, H):
            for x in range(W):
                c.set(x, y, dim((22, 22, 28)))
        for x in range(W):                                # fairy lights along the sill
            if x % 4 == (f // 8) % 4:
                c.set(x, SILL, (255, 200, 90))
            elif x % 4 == 2:
                c.set(x, SILL, (120, 90, 40))
        # star lamp
        SX, SY = 13, 10
        glow = 0.85 + 0.15 * math.sin(TAU * ph * 2)
        for y in range(SY + 1, SILL + 1):                 # white stand
            c.set(SX, y, dim((226, 226, 230)))
        for x in range(SX - 3, SX + 4):
            c.set(x, SILL, dim((236, 236, 240)))
        star = []                                         # 9-point paper star, outer 9.4, inner 4.3
        for k in range(18):
            a = -math.pi / 2 + k * math.pi / 9
            rr = 9.4 if k % 2 == 0 else 4.3
            star.append((SX + 0.5 + math.cos(a) * rr, SY + 0.5 + math.sin(a) * rr))

        def in_star(px, py):
            hit = False
            for (x1, y1), (x2, y2) in zip(star, star[1:] + star[:1]):
                if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
                    hit = not hit
            return hit

        for y in range(0, 21):
            for x in range(2, 25):
                cover = sum(in_star(x + (i + 0.5) / 3, y + (j + 0.5) / 3) for i in range(3) for j in range(3)) / 9.0
                if cover < 0.4:
                    continue
                dx, dy = x + 0.5 - SX - 0.5, y + 0.5 - SY - 0.5
                r = math.hypot(dx, dy)
                a = math.atan2(dy, dx) + math.pi / 2
                spike = 1 - abs(((a / TAU * 9) % 1.0) - 0.5) * 2
                base = (150, 22, 34) if spike < 0.8 else (184, 36, 44)
                if 2.5 < r < 7 and 0.35 < spike < 0.8 and round(r) % 2 == 1:
                    base = mix(base, (255, 120, 50), glow * 0.9)     # cut-out pattern lit from inside
                if r < 1.6:
                    base = mix((255, 170, 80), (255, 230, 150), glow)
                c.set(x, y, mix(c.get(x, y), base, clamp((cover - 0.4) / 0.4)))
        # mug
        for y in range(SILL - 3, SILL + 1):
            for x in (3, 4, 5):
                c.set(x, y, dim((60, 44, 40)) if y > SILL - 2 else dim((110, 90, 84)))
        for k in range(2):
            life = (ph * 3 + k / 2.0) % 1.0
            c.blend(4 + math.sin(life * 6 + k), SILL - 4 - life * 5, (230, 230, 236), 0.35 * (1 - life))
        # monitor
        MX0, MX1, MY0, MY1 = 40, 61, 9, 19
        for y in range(MY0, MY1 + 1):
            for x in range(MX0, MX1 + 1):
                edge = x in (MX0, MX1) or y in (MY0, MY1)
                c.set(x, y, (14, 14, 18) if edge else ((196, 200, 210) if night else (236, 238, 242)))
        for y in range(MY0 + 2, MY0 + 5):                 # the Tidbyt picture in the chat
            for x in range(MX0 + 7, MX0 + 14):
                c.set(x, y, (40, 40, 70) if y > MY0 + 2 else (0, 94, 173) if x < MX0 + 11 else (226, 4, 13))
        c.set(MX0 + 8, MY0 + 4, (236, 238, 244)); c.set(MX0 + 9, MY0 + 4, (236, 238, 244)); c.set(MX0 + 10, MY0 + 4, (255, 140, 30))
        lines = min(int(f / 16), 5)
        for li in range(lines):
            ln = 6 + (li * 5) % 7
            for x in range(MX0 + 5, MX0 + 5 + ln):
                c.set(x, MY0 + 6 + li % 3, (150, 154, 166) if li < 3 else (90, 130, 230))
        for x in range(MX0 + 2, MX0 + 4):
            for y in range(MY0 + 1, MY1):
                c.set(x, y, (214, 216, 222))
        c.set(51, MY1 + 1, dim((30, 30, 36))); c.set(52, MY1 + 1, dim((30, 30, 36)))
        for x in range(47, 57):
            c.set(x, SILL, dim((30, 30, 36)))
        # laptop
        for y in range(14, 20):
            for x in range(27, 37):
                edge = x in (27, 36) or y == 14
                c.set(x, y, dim((60, 62, 70)) if edge else dim((200, 204, 212)))
        for x in range(29, 35):
            c.set(x, 16, (110, 114, 126))
        c.set(30, 15, (90, 160, 230)); c.set(31, 15, (230, 140, 120))
        for x in range(25, 39):
            c.set(x, 20, dim((70, 72, 80))); c.set(x, SILL, dim((50, 52, 60)))
        # me, from behind
        bob = 1 if (f // 24) % 2 == 0 else 0
        HAIR, TOP, TOP_HI = dim((40, 30, 26)), dim((54, 58, 70)), dim((78, 84, 100))
        hx, hy = 41, 14 + bob
        for y in range(hy, hy + 5):
            for x in range(hx - 3, hx + 3):
                if math.hypot(x - hx + 0.5, y - hy - 2) <= 2.9:
                    c.set(x, y, HAIR)
        c.set(hx - 4, hy + 3, dim((210, 170, 140))); c.set(hx + 3, hy + 3, dim((210, 170, 140)))    # ears
        c.set(hx - 1, hy + 5, dim((210, 170, 140))); c.set(hx, hy + 5, dim((210, 170, 140)))       # neck
        for y in range(hy + 6, H):
            half = min(3 + (y - hy - 6) * 2, 7)
            for x in range(hx - half, hx + half):
                c.set(x, y, TOP_HI if x == hx - half else TOP)
        for y in range(24, H):                            # white chair back
            c.set(hx + 9, y, dim((226, 226, 230))); c.set(hx + 10, y, dim((190, 190, 196)))
        frames.append(c.image())
    return frames


SCENES = {
    "fire": fire, "snow": snow, "aquarium": aquarium, "sunset": sunset, "aurora": aurora,
    "fireworks": fireworks, "rain": rain, "cat": cat, "drive": drive, "space": space,
    "pump": pump, "truck": truck, "network": network, "desk": desk, "minsk": minsk,
    "balcony": balcony, "balcony_night": lambda: balcony(True), "balcony_evening": lambda: balcony("evening"),
}


def main():
    which, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for name in (SCENES if which == "all" else [which]):
        frames = SCENES[name]()
        frames[0].save(os.path.join(out, name + ".gif"), save_all=True, append_images=frames[1:], duration=DELAY, loop=0)
        big = [fr.resize((W * 8, H * 8), Image.NEAREST) for fr in frames]
        big[0].save(os.path.join(out, name + "_x8.gif"), save_all=True, append_images=big[1:], duration=DELAY, loop=0)
        sheet = Image.new("RGB", ((W + 1) * 2, (H + 1) * 2), (60, 60, 60))
        for i, k in enumerate((0, T // 4, T // 2, 3 * T // 4)):
            sheet.paste(frames[k], ((i % 2) * (W + 1), (i // 2) * (H + 1)))
        sheet.resize((sheet.width * 6, sheet.height * 6), Image.NEAREST).save(os.path.join(out, name + "_sheet.png"))
        print(name, len(frames), "frames", os.path.getsize(os.path.join(out, name + ".gif")) // 1024, "KB")
        if len(sys.argv) > 3:
            os.makedirs(sys.argv[3], exist_ok=True)
            data = base64.b64encode(open(os.path.join(out, name + ".gif"), "rb").read()).decode()
            with open(os.path.join(sys.argv[3], name + ".star"), "w") as star:
                star.write("# Animation \"%s\". Generated by fun/make_fun.py, do not edit by hand.\n" % name)
                star.write('load("encoding/base64.star", "base64")\nload("render.star", "render")\n\n')
                star.write('GIF = "%s"\n\n' % data)
                star.write("def main(config):\n    return render.Root(delay = %d, child = render.Image(src = base64.decode(GIF)))\n" % DELAY)


if __name__ == "__main__":
    main()
