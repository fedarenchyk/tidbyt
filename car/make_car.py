#!/usr/bin/env python3
"""Pixel side view of a white BMW 8 Series Gran Coupe, 30x10. Writes car/car_png.txt (base64) and a preview."""
import base64, io, os, sys
from PIL import Image

ROWS = [
    "...........#########.........",
    ".........##GGGGG#GGGG##......",
    ".......##GGGGGGG#GGGGGG##....",
    "...####WWWWWWWWWWWWWWWWWW###..",
    ".R#WWWWWWWWWWWWWWWWWWWWWWWWWHH",
    "#WWWWAAAAAWWWWWWWWWWWAAAAAWWWW",
    "#WWWATTTTTAWWWWWWWWWATTTTTAWWS",
    ".SSSTMMMMMTSSSSSSSSSTMMMMMTSS.",
    "....TMMMMMT.........TMMMMMT...",
    ".....TTTTT...........TTTTT....",
]
COLORS = {"#": (236, 238, 244), "W": (214, 218, 228), "G": (30, 40, 60), "R": (230, 30, 30), "H": (200, 230, 255),
          "S": (120, 124, 136), "T": (14, 14, 18), "M": (150, 156, 170), "A": (40, 40, 48)}
w = max(len(r) for r in ROWS)
img = Image.new("RGBA", (w, len(ROWS)), (0, 0, 0, 0))
for y, row in enumerate(ROWS):
    for x, ch in enumerate(row):
        if ch in COLORS:
            img.putpixel((x, y), COLORS[ch] + (255,))
b = io.BytesIO(); img.save(b, "PNG")
here = os.path.dirname(os.path.abspath(__file__))
open(os.path.join(here, "car_png.txt"), "w").write(base64.b64encode(b.getvalue()).decode())
if len(sys.argv) > 1:
    img.resize((w * 12, len(ROWS) * 12), Image.NEAREST).save(sys.argv[1])
print(w, "x", len(ROWS))
