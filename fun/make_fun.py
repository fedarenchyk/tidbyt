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


SCENES = {"fire": fire, "snow": snow, "aquarium": aquarium, "sunset": sunset, "aurora": aurora}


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
