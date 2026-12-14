#!/usr/bin/env python3
"""Draws the BMW 8 Series Gran Coupe screen art and writes car/car.star. Needs Pillow.

The car is drawn large as vector shapes and scaled down, so the edges come out smooth.
Two sets of frames: locked (lights off, a light sweep over the paint) and unlocked (lights on, pulsing).
Usage: make_car.py <side|rear> <out_dir> [preview_dir]   writes out_dir/car.star
"""
import base64
import io
import math
import os
import sys

from PIL import Image, ImageDraw

W, H = 64, 22          # art area; the bottom 10 rows of the screen are drawn by car.star
S = 8                  # supersampling
OX, OY = 3.0, 1.2      # where the car sits in the art area
GROUND = 16.5 + OY
FRAMES = 40
HERE = os.path.dirname(os.path.abspath(__file__))


def P(pts):
    return [((x + OX) * S, (y + OY) * S) for x, y in pts]


BODY = [
    (3.2, 15.1), (2.2, 13.6), (2.0, 11.6), (2.1, 9.3), (2.5, 7.9), (3.0, 7.0), (4.6, 6.75), (8.5, 6.3),
    (13.0, 4.6), (17.5, 3.0), (22.0, 1.9), (26.0, 1.25), (29.5, 1.0), (33.0, 1.3), (36.0, 2.2),
    (40.0, 4.3), (43.6, 6.3), (48.0, 6.9), (52.5, 7.6), (55.8, 8.5), (57.7, 9.6), (58.0, 11.2),
    (57.7, 13.6), (56.4, 15.1),
]
GLASS = [(13.6, 6.0), (15.5, 4.7), (19.0, 3.4), (23.0, 2.5), (27.0, 2.0), (30.0, 1.85), (33.0, 2.1),
         (35.4, 2.8), (38.6, 4.6), (41.6, 6.6), (30.0, 6.4), (18.0, 6.1)]
WHEELS = [(14.4, 12.6), (47.6, 12.6)]
TAIL = [(2.2, 8.3), (4.0, 7.9), (8.6, 7.9), (8.9, 8.5), (4.4, 8.9), (2.6, 9.4)]
HEAD = [(53.4, 8.9), (56.0, 9.1), (57.6, 9.9), (57.4, 10.4), (53.8, 9.9)]


def shade(y):
    """Paint colour by height: bright roof and shoulder, darker lower doors."""
    stops = [(0, (232, 236, 244)), (6.5, (214, 219, 230)), (8.0, (240, 243, 250)), (8.8, (206, 212, 224)),
             (12.0, (176, 183, 198)), (14.0, (128, 134, 150))]
    for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
        if y <= y1:
            t = max(0.0, (y - y0) / (y1 - y0))
            return tuple(int(a + (b - a) * t) for a, b in zip(c0, c1))
    return stops[-1][1]


def draw_side(lights):
    big = Image.new("RGB", (W * S, H * S), (0, 0, 0))
    d = ImageDraw.Draw(big)
    # paint, row by row inside the body outline
    mask = Image.new("L", big.size, 0)
    ImageDraw.Draw(mask).polygon(P(BODY), fill=255)
    grad = Image.new("RGB", big.size)
    gd = ImageDraw.Draw(grad)
    for yy in range(H * S):
        gd.line([(0, yy), (W * S, yy)], fill=shade(yy / S - OY))
    big.paste(grad, (0, 0), mask)
    paint = mask.copy()
    pd = ImageDraw.Draw(paint)
    # black sill and lower bumpers
    d.polygon(P([(3.2, 15.1), (2.6, 14.1), (56.9, 14.1), (56.4, 15.1)]), fill=(18, 19, 24))
    d.polygon(P([(2.05, 12.4), (5.5, 12.9), (9.6, 14.1), (2.6, 14.1)]), fill=(22, 23, 28))      # rear diffuser
    d.polygon(P([(52.6, 14.1), (53.6, 12.5), (57.85, 12.2), (57.7, 13.6), (56.9, 14.1)]), fill=(16, 17, 22))  # front intake
    d.polygon(P([(57.1, 10.3), (58.0, 10.5), (57.95, 12.0), (57.0, 12.0)]), fill=(10, 10, 14))  # kidney grille
    for poly in ([(3.2, 15.1), (2.6, 14.1), (56.9, 14.1), (56.4, 15.1)], [(2.05, 12.4), (5.5, 12.9), (9.6, 14.1), (2.6, 14.1)],
                 [(52.6, 14.1), (53.6, 12.5), (57.85, 12.2), (57.7, 13.6), (56.9, 14.1)]):
        pd.polygon(P(poly), fill=0)
    # glass with a soft reflection
    d.polygon(P(GLASS), fill=(14, 19, 30))
    d.polygon(P([(24.0, 2.4), (27.5, 2.0), (22.0, 6.2), (18.5, 6.1)]), fill=(34, 46, 66))
    d.polygon(P([(33.6, 2.3), (35.0, 2.7), (31.5, 6.4), (30.4, 6.4)]), fill=(28, 38, 56))
    d.line(P([(29.9, 1.9), (30.3, 6.4)]), fill=(8, 9, 12), width=int(0.7 * S))                  # B pillar
    d.line(P([(20.2, 3.2), (19.6, 6.1)]), fill=(8, 9, 12), width=int(0.45 * S))
    pd.polygon(P(GLASS), fill=0)
    # door cuts, handles, mirror, side breather
    d.line(P([(30.5, 6.5), (30.9, 13.9)]), fill=(150, 157, 172), width=int(0.3 * S))
    d.line(P([(19.6, 6.2), (20.6, 10.5), (19.0, 13.0)]), fill=(150, 157, 172), width=int(0.3 * S))
    d.line(P([(26.6, 7.5), (28.4, 7.45)]), fill=(150, 157, 172), width=int(0.35 * S))
    d.line(P([(16.6, 7.3), (18.2, 7.25)]), fill=(150, 157, 172), width=int(0.35 * S))
    d.polygon(P([(39.6, 5.4), (41.3, 5.5), (41.6, 6.5), (40.0, 6.5)]), fill=(236, 240, 248))
    d.polygon(P([(41.3, 9.3), (42.0, 9.3), (41.0, 12.6), (40.5, 12.6)]), fill=(14, 15, 20))
    # wheels
    for cx, cy in WHEELS:
        for r, col in ((4.7, (8, 8, 10)), (3.9, (14, 14, 17)), (2.9, (30, 32, 38))):
            d.ellipse(P([(cx - r, cy - r), (cx + r, cy + r)]), fill=col)
        for k in range(5):
            a = -math.pi / 2 + k * 2 * math.pi / 5
            d.line(P([(cx, cy), (cx + math.cos(a) * 2.7, cy + math.sin(a) * 2.7)]), fill=(78, 82, 94), width=int(0.5 * S))
        d.ellipse(P([(cx - 0.7, cy - 0.7), (cx + 0.7, cy + 0.7)]), fill=(58, 60, 70))
        pd.ellipse(P([(cx - 4.7, cy - 4.7), (cx + 4.7, cy + 4.7)]), fill=0)
    # lights
    d.polygon(P(TAIL), fill=(255, 34, 26) if lights else (120, 14, 20))
    d.polygon(P(HEAD), fill=(226, 242, 255) if lights else (96, 112, 132))
    pd.polygon(P(TAIL), fill=0)
    pd.polygon(P(HEAD), fill=0)
    return big.resize((W, H), Image.LANCZOS), paint.resize((W, H), Image.LANCZOS)


def mirror(pts):
    return pts + [(64 - x, y) for x, y in reversed(pts)]


def R(pts):
    return [(x * S, y * S) for x, y in pts]


def both(d, pts, **kw):
    d.polygon(R(pts), **kw)
    d.polygon(R([(64 - x, y) for x, y in pts]), **kw)


def shade_rear(y):
    stops = [(-1, (232, 236, 246)), (5.0, (238, 242, 250)), (6.6, (250, 252, 255)), (7.5, (176, 183, 200)),
             (9.5, (224, 229, 238)), (13.0, (208, 214, 226)), (17.0, (170, 177, 193)), (22.5, (104, 110, 126))]
    for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
        if y <= y1:
            t = max(0.0, (y - y0) / (y1 - y0))
            return tuple(int(a + (b - a) * t) for a, b in zip(c0, c1))
    return stops[-1][1]


REAR_BODY = mirror([(32, -1), (12.5, -1), (9.6, 3.0), (6.2, 6.2), (3.2, 8.0), (2.2, 10.5), (2.0, 14.0), (2.6, 17.5),
                    (4.5, 20.0), (6.0, 22.5), (32, 22.5)])
REAR_GLASS = mirror([(32, -1), (16.0, -1), (13.2, 3.0), (11.6, 4.9), (20.0, 5.4), (32, 5.6)])
REAR_TAIL = [(2.8, 8.1), (26.2, 8.3), (26.9, 9.9), (15.5, 10.2), (10.0, 11.8), (4.2, 11.8), (2.4, 10.4)]


def draw_rear(lights):
    big = Image.new("RGB", (W * S, H * S), (0, 0, 0))
    d = ImageDraw.Draw(big)
    both(d, [(2.3, 17.0), (8.5, 17.0), (8.5, 22.5), (2.9, 22.5)], fill=(16, 16, 19))            # tyres
    mask = Image.new("L", big.size, 0)
    ImageDraw.Draw(mask).polygon(R(REAR_BODY), fill=255)
    grad = Image.new("RGB", big.size)
    gd = ImageDraw.Draw(grad)
    for yy in range(H * S):
        gd.line([(0, yy), (W * S, yy)], fill=shade_rear(yy / S))
    big.paste(grad, (0, 0), mask)
    paint = mask.copy()
    pd = ImageDraw.Draw(paint)
    # rear window
    d.polygon(R(REAR_GLASS), fill=(12, 16, 26))
    d.polygon(R([(22, -1), (30, -1), (25, 5.5), (17, 5.2)]), fill=(26, 36, 54))
    d.polygon(R([(40, -1), (43, -1), (38.5, 5.5), (35.5, 5.6)]), fill=(22, 30, 46))
    pd.polygon(R(REAR_GLASS), fill=0)
    # ducktail edge and the shadow under it
    d.line(R([(5.5, 7.5), (14, 6.85), (32, 6.5), (50, 6.85), (58.5, 7.5)]), fill=(255, 255, 255), width=int(0.5 * S), joint="curve")
    # shut lines of the boot lid
    for pts in ([(27.0, 9.8), (26.2, 12.5), (24.6, 13.6), (24.2, 17.4)],):
        d.line(R(pts), fill=(146, 153, 170), width=int(0.3 * S))
        d.line(R([(64 - x, y) for x, y in pts]), fill=(146, 153, 170), width=int(0.3 * S))
    d.line(R([(24.2, 17.4), (39.8, 17.4)]), fill=(146, 153, 170), width=int(0.3 * S))
    # number plate
    d.rectangle(R([(25.6, 13.2), (38.4, 16.5)]), fill=(52, 56, 66))
    d.rectangle(R([(26.0, 13.6), (38.0, 16.1)]), fill=(232, 235, 240))
    for x in (27.3, 29.0, 30.7, 32.9, 34.6, 36.3):
        d.rectangle(R([(x, 14.2), (x + 0.9, 15.5)]), fill=(44, 48, 58))
    # roundel
    d.ellipse(R([(30.3, 9.5), (33.7, 12.9)]), fill=(24, 28, 38))
    d.ellipse(R([(30.8, 10.0), (33.2, 12.4)]), fill=(226, 231, 240))
    d.pieslice(R([(30.8, 10.0), (33.2, 12.4)]), 180, 270, fill=(40, 120, 230))
    d.pieslice(R([(30.8, 10.0), (33.2, 12.4)]), 0, 90, fill=(40, 120, 230))
    # bumper: side outlets, reflectors, diffuser, exhausts
    both(d, [(4.5, 15.2), (6.3, 14.9), (6.9, 18.3), (5.5, 18.6)], fill=(14, 15, 20))
    both(d, [(9.0, 16.4), (16.0, 16.25), (16.0, 16.95), (9.0, 17.1)], fill=(190, 26, 24) if lights else (122, 16, 20))
    d.polygon(R([(8.4, 18.0), (55.6, 18.0), (53.6, 22.5), (10.4, 22.5)]), fill=(13, 14, 18))
    both(d, [(12.0, 18.9), (22.0, 18.9), (20.8, 21.5), (13.2, 21.5)], fill=(176, 182, 194))
    both(d, [(12.9, 19.5), (21.0, 19.5), (20.2, 20.9), (13.8, 20.9)], fill=(5, 5, 7))
    for poly in ([(8.4, 18.0), (55.6, 18.0), (53.6, 22.5), (10.4, 22.5)], [(25.6, 13.2), (38.4, 13.2), (38.4, 16.5), (25.6, 16.5)]):
        pd.polygon(R(poly), fill=0)
    pd.ellipse(R([(30.3, 9.5), (33.7, 12.9)]), fill=0)
    # lights
    lens = (255, 30, 24) if lights else (116, 14, 20)
    both(d, REAR_TAIL, fill=lens)
    if lights:
        both(d, [(4.0, 8.8), (25.8, 8.95), (26.0, 9.35), (4.0, 9.3)], fill=(255, 96, 70))
    else:
        both(d, [(4.0, 8.8), (25.8, 8.95), (26.0, 9.35), (4.0, 9.3)], fill=(168, 24, 28))
    both(pd, REAR_TAIL, fill=0)
    return big.resize((W, H), Image.LANCZOS), paint.resize((W, H), Image.LANCZOS)




def finish(car, add=None):
    """Side view: a faint mirror image on the showroom floor. Rear view: the bottom fades into the dark."""
    out = car.copy()
    px = out.load()
    if VIEW == "side":
        g = int(GROUND)
        for r in range(H - g - 1):
            fade = 0.26 * (1 - r / 5.0)
            if fade <= 0:
                break
            for x in range(W):
                src = car.getpixel((x, g - r))
                px[x, g + 1 + r] = tuple(int(v * fade) for v in src)
    else:
        for y, k in ((H - 2, 0.75), (H - 1, 0.4)):
            for x in range(W):
                px[x, y] = tuple(int(v * k) for v in px[x, y])
    if add:
        for (x, y), (r, gg, b) in add.items():
            if 0 <= x < W and 0 <= y < H:
                c = px[x, y]
                px[x, y] = (min(255, c[0] + r), min(255, c[1] + gg), min(255, c[2] + b))
    return out


def glow(points):
    """points: (x, y, colour, strength, spread x, spread y) -> additive light."""
    add = {}
    for cx, cy, col, k, sx, sy in points:
        for y in range(H):
            for x in range(W):
                v = k * math.exp(-(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2))
                if v > 0.02:
                    a = add.get((x, y), (0, 0, 0))
                    add[(x, y)] = tuple(int(a[i] + col[i] * v) for i in range(3))
    return add


def locked_frames():
    car, paint = (draw_side if VIEW == "side" else draw_rear)(False)
    frames = []
    for f in range(FRAMES):
        if f >= 26:
            frames.append(finish(car))
            continue
        c = -10 + f * 3.4                                  # the sweep moves along the car
        img = car.copy()
        px = img.load()
        for y in range(H):
            for x in range(W):
                m = paint.getpixel((x, y)) / 255.0
                if m <= 0:
                    continue
                v = math.exp(-(((x + (y - 8) * 0.9) - c) / 3.2) ** 2) * m
                if v > 0.02:
                    p = px[x, y]
                    px[x, y] = tuple(min(255, int(p[i] + (255 - p[i]) * v + 30 * v)) for i in range(3))
        frames.append(finish(img))
    return frames


def unlocked_frames():
    car, _ = (draw_side if VIEW == "side" else draw_rear)(True)
    frames = []
    for f in range(FRAMES):
        k = 0.72 + 0.28 * math.sin(2 * math.pi * f / (FRAMES / 2.0))
        if VIEW == "side":
            add = glow([
                (56.5 + OX, 9.6 + OY, (150, 200, 255), 0.55 * k, 3.6, 2.2),
                (60.5 + OX, 10.2 + OY, (120, 170, 255), 0.30 * k, 4.5, 2.6),
                (4.6 + OX, 8.5 + OY, (255, 30, 20), 0.60 * k, 4.2, 2.4),
                (1.0 + OX, 9.0 + OY, (255, 20, 10), 0.30 * k, 3.4, 2.8),
            ])
        else:
            add = glow([
                (9.0, 9.8, (255, 26, 16), 0.55 * k, 8.0, 2.6), (20.0, 9.0, (255, 26, 16), 0.35 * k, 7.0, 1.8),
                (55.0, 9.8, (255, 26, 16), 0.55 * k, 8.0, 2.6), (44.0, 9.0, (255, 26, 16), 0.35 * k, 7.0, 1.8),
            ])
        frames.append(finish(car, add))
    return frames


def encode(frames):
    uniq, images, seq = {}, [], []
    for fr in frames:
        b = io.BytesIO()
        fr.save(b, "PNG")
        s = base64.b64encode(b.getvalue()).decode()
        if s not in uniq:
            uniq[s] = len(images)
            images.append(s)
        seq.append(uniq[s])
    return images, seq


STAR = '''# BMW 840i Gran Coupe for Tidbyt: is the car locked, and how much fuel is left.
# Art comes from make_car.py (do not edit the image lists by hand).
# Data comes from the Worker through update.sh: url= key= (GET url/car with the read key).
load("encoding/base64.star", "base64")
load("http.star", "http")
load("render.star", "render")

LOCKED = [
__LOCKED__
]
LOCKED_SEQ = __LOCKED_SEQ__
UNLOCKED = [
__UNLOCKED__
]
UNLOCKED_SEQ = __UNLOCKED_SEQ__

LOCK = [".###.", "#...#", "#...#", "#####", "##.##", "##.##", "#####"]
OPEN = [".###.", "#...#", "#....", "#####", "##.##", "##.##", "#####"]
PUMP = ["###..", "#.#.#", "#.#.#", "###.#", "####.", "###..", "###.."]

def px(x, y, c, w = 1, h = 1):
    return render.Padding(pad = (x, y, 0, 0), child = render.Box(width = w, height = h, color = c))

def icon(rows, x, y, c):
    return [px(x + i, y + j, c) for j, r in enumerate(rows) for i, ch in enumerate(r.elems()) if ch == "#"]

def fetch(config):
    if config.get("fuel"):
        return {"fuel": int(config.get("fuel")), "range": int(config.get("range", "0")), "lock": config.get("lock", "")}
    url = config.get("url", "")
    key = config.get("key", "")
    if not url or not key:
        return None
    resp = http.get(url + "/car", headers = {"Authorization": "Bearer " + key}, ttl_seconds = 60)
    if resp.status_code != 200:
        return None
    d = resp.json().get("data") or {}
    if d.get("fuel") == None:
        return None
    return {"fuel": int(d["fuel"]), "range": int(d.get("range") or 0), "lock": d.get("lock") or ""}

def main(config):
    d = fetch(config)
    if d == None:
        return render.Root(child = render.Box(child = render.Column(cross_align = "center", children = [
            render.Text("BMW", font = "tb-8", color = "#9aa"),
            render.Text("нет данных", font = "tb-8", color = "#666"),
        ])))
    fuel = max(0, min(100, d["fuel"]))
    locked = d["lock"] in ("SECURED", "LOCKED", "DOUBLE_LOCKED")
    tint = "#e8eef8" if fuel >= 25 else ("#ffb43c" if fuel >= 12 else "#ff4a3c")
    images = [render.Image(src = base64.decode(s)) for s in (LOCKED if locked else UNLOCKED)]
    seq = LOCKED_SEQ if locked else UNLOCKED_SEQ

    # slim fuel bar across the screen, then percent on the left and range on the right
    fill = max(1, fuel * 62 // 100)
    base = [px(1, 22, "#1c1f28", 62, 2), px(1, 22, tint, fill, 2)]
    base.extend(icon(PUMP, 1, 24, "#8a93a6"))
    base.append(render.Padding(pad = (8, 24, 0, 0), child = render.Text("%d%%" % fuel, font = "tb-8", color = tint)))
    base.append(render.Padding(pad = (0, 24, 1, 0), child = render.Row(expanded = True, main_align = "end", children = [
        render.Text("%d км" % d["range"], font = "tb-8", color = "#9fb4d6"),
    ])))

    frames = []
    for i, k in enumerate(seq):
        kids = [images[k]] + base
        if locked:
            kids.extend(icon(LOCK, __LOCK_X__, 1, "#7d8799"))
        elif (i // 10) % 2 == 0:
            kids.extend(icon(OPEN, __LOCK_X__, 1, "#ff5a3c"))
        else:
            kids.extend(icon(OPEN, __LOCK_X__, 1, "#7a2a1c"))
        frames.append(render.Stack(children = kids))
    return render.Root(delay = 80, child = render.Animation(children = frames))
'''


def main():
    global VIEW
    VIEW, out = sys.argv[1], sys.argv[2]
    locked, unlocked = locked_frames(), unlocked_frames()
    li, ls = encode(locked)
    ui, us = encode(unlocked)
    star = (STAR.replace("__LOCKED__", "\n".join('    "%s",' % s for s in li)).replace("__LOCKED_SEQ__", str(ls))
            .replace("__UNLOCKED__", "\n".join('    "%s",' % s for s in ui)).replace("__UNLOCKED_SEQ__", str(us))
            .replace("__LOCK_X__", "58" if VIEW == "side" else "30"))
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "car.star"), "w").write(star)
    print(VIEW, "locked", len(li), "unlocked", len(ui), "star", len(star) // 1024, "KB")
    if len(sys.argv) > 3:
        sheet = Image.new("RGB", (W, H * 2 + 1), (60, 60, 60))
        sheet.paste(locked[-1], (0, 0))
        sheet.paste(unlocked[5], (0, H + 1))
        sheet.resize((W * 12, (H * 2 + 1) * 12), Image.NEAREST).save(os.path.join(sys.argv[3], "car_art_%s.png" % VIEW))


VIEW = "side"

if __name__ == "__main__":
    main()
