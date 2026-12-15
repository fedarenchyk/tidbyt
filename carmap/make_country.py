#!/usr/bin/env python3
"""Renders one big pixel map of Belarus at 100 m per pixel from shrunken OpenStreetMap exports
(files made by the download step: {class: [[x, y, x, y, ...], ...]} already in map pixels).
Used by crop.py when the car is outside Minsk. Map data (c) OpenStreetMap contributors, ODbL.
Usage: make_country.py <out.png> <chunk.min.json>...
"""
import json
import math
import sys

from PIL import Image, ImageDraw

LON0, LON1, LAT0, LAT1 = 23.0, 33.0, 51.2, 56.3
KX = 111320 * math.cos(math.radians(53.7)) / 100.0
KY = 110574 / 100.0
W, H = int((LON1 - LON0) * KX), int((LAT1 - LAT0) * KY)

BG = (9, 11, 17)
STYLE = [  # class, fill or line colour, line width (0 = filled area)
    ("forest", (14, 32, 22), 0),
    ("town", (40, 42, 54), 0),
    ("water", (22, 56, 120), 0),
    ("river", (22, 56, 120), 2),
    ("rail", (64, 64, 74), 1),
    ("r4", (54, 58, 74), 1),
    ("r3", (96, 100, 120), 1),
    ("r2", (176, 150, 96), 2),
    ("r1", (214, 170, 90), 3),
]


def main():
    data = {}
    for path in sys.argv[2:]:
        for k, v in json.load(open(path)).items():
            data.setdefault(k, []).extend(v)
    print(W, "x", H, {k: len(v) for k, v in data.items()})
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for cls, col, width in STYLE:
        for flat in data.get(cls, []):
            pts = list(zip(flat[0::2], flat[1::2]))
            if width == 0:
                if len(pts) > 2:
                    d.polygon(pts, fill=col)
            elif len(pts) > 1:
                d.line(pts, fill=col, width=width, joint="curve" if width > 1 else None)
    img.quantize(colors=32, method=Image.MEDIANCUT, dither=Image.NONE).save(sys.argv[1], optimize=True)


if __name__ == "__main__":
    main()
