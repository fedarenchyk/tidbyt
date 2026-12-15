#!/usr/bin/env python3
"""Cuts the 64x32 map window around the car out of carmap/minsk.png and prints pixlet args.
Reads the car JSON ({"data": {"lat", "lon", ...}}) from stdin. Prints nothing if there is no location.
Output: map=<base64 png> (the car is always at the centre), or far=<km from the centre of Minsk>.
"""
import base64, io, json, math, os, sys
from PIL import Image

LAT0, LAT1 = 53.81, 53.99
LON0, LON1 = 27.37, 27.76
M_PER_PX = 11.0
KX = 111320 * math.cos(math.radians((LAT0 + LAT1) / 2))
W, H = 64, 32

d = (json.load(sys.stdin) or {}).get("data") or {}
lat, lon = d.get("lat"), d.get("lon")
if lat is None or lon is None:
    sys.exit(0)
if not (LAT0 < lat < LAT1 and LON0 < lon < LON1):
    km = math.hypot((lon - 27.5615) * KX, (lat - 53.9023) * 110574) / 1000
    print("far=%d" % round(km))
    sys.exit(0)
city = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "minsk.png")).convert("RGB")
x = (lon - LON0) * KX / M_PER_PX
y = (LAT1 - lat) * 110574 / M_PER_PX
box = (int(round(x)) - W // 2, int(round(y)) - H // 2)
out = Image.new("RGB", (W, H), (9, 11, 17))
out.paste(city.crop((box[0], box[1], box[0] + W, box[1] + H)), (0, 0))
b = io.BytesIO()
out.save(b, "PNG", optimize=True)
print("map=" + base64.b64encode(b.getvalue()).decode())
