#!/usr/bin/env python3
"""Cuts the 64x32 map window around the car and prints pixlet args.
In Minsk the window comes from carmap/minsk.png (11 m per pixel, about 700 m across),
elsewhere in Belarus from carmap/belarus.png (100 m per pixel, about 6 km across).
Reads the car JSON ({"data": {"lat", "lon", ...}}) from stdin. Prints nothing if there is no location.
Output: map=<base64 png> zoom=city|country label=<street or nearby place>, or far=<km from Minsk>.
The car sits at (32, 11) in the window: the bottom rows are taken by the label.
The label comes from carmap/names.json (offline, built by make_names.py).
"""
import base64, io, json, math, os, sys
from PIL import Image

LAT0, LAT1 = 53.81, 53.99
LON0, LON1 = 27.37, 27.76
M_PER_PX = 11.0
KX = 111320 * math.cos(math.radians((LAT0 + LAT1) / 2))
W, H = 64, 32
CAR_Y = 11
SHORT = [("улица ", "ул. "), (" улица", " ул."), ("проспект ", "пр-т "), (" проспект", " пр-т"), ("переулок ", "пер. "),
         (" переулок", " пер."), ("бульвар ", "б-р "), (" бульвар", " б-р"), ("площадь ", "пл. "), (" площадь", " пл."),
         ("проезд ", "пр-д "), (" проезд", " пр-д"), ("шоссе", "ш."), ("тракт", "тр."), ("вуліца ", "вул. "), (" вуліца", " вул.")]
WEIGHT = [4.0, 2.5, 1.3, 1.0, 0.7]          # city, town, village, hamlet, single farm: bigger places win from further away


def label_for(zoom, x, y, lat, lon):
    names = json.load(open(os.path.join(HERE, "names.json")))
    if zoom == "city":
        best, best_d = None, 18 ** 2                  # nearest street within about 200 m
        for name, pts in names["streets"].items():
            for i in range(0, len(pts), 2):
                d = (pts[i] - x) ** 2 + (pts[i + 1] - y) ** 2
                if d < best_d:
                    best, best_d = name, d
        if best:
            for a, b in SHORT:
                best = best.replace(a, b)
            return best
        # no street nearby (edge of the city map, Minsk Sea, suburbs): name a lake or a place instead
        x = (lon - 23.0) * 111320 * math.cos(math.radians(53.7)) / 100.0
        y = (56.3 - lat) * 110574 / 100.0
    lake, lake_d = None, 15 ** 2                       # next to a big lake (shore within 1.5 km): name the lake
    for name, pts in names.get("lakes", {}).items():
        for i in range(0, len(pts), 2):
            d = (pts[i] - x) ** 2 + (pts[i + 1] - y) ** 2
            if d < lake_d:
                lake, lake_d = name, d
    if lake:
        if "водохранилище" in lake:
            return lake.replace("водохранилище", "вдхр.")
        for w in ("озеро ", "Озеро ", " озеро", "возера ", " возера"):
            lake = lake.replace(w, "")
        return "оз. " + lake.strip()
    best, best_s = None, 1e9
    for name, rank, px, py in names["places"]:
        d = math.hypot(px - x, py - y)
        if d < 150:                                # within 15 km
            score = d / WEIGHT[rank]
            if score < best_s:
                best, best_s = name, score
    return best or "Беларусь"

d = (json.load(sys.stdin) or {}).get("data") or {}
lat, lon = d.get("lat"), d.get("lon")
if lat is None or lon is None:
    sys.exit(0)
HERE = os.path.dirname(os.path.abspath(__file__))
if LAT0 < lat < LAT1 and LON0 < lon < LON1:
    zoom, src = "city", "minsk.png"
    x = (lon - LON0) * KX / M_PER_PX
    y = (LAT1 - lat) * 110574 / M_PER_PX
elif 51.2 < lat < 56.3 and 23.0 < lon < 33.0 and os.path.exists(os.path.join(HERE, "belarus.png")):
    zoom, src = "country", "belarus.png"
    x = (lon - 23.0) * 111320 * math.cos(math.radians(53.7)) / 100.0
    y = (56.3 - lat) * 110574 / 100.0
else:
    km = math.hypot((lon - 27.5615) * KX, (lat - 53.9023) * 110574) / 1000
    print("far=%d" % round(km))
    sys.exit(0)
city = Image.open(os.path.join(HERE, src)).convert("RGB")
box = (int(round(x)) - W // 2, int(round(y)) - CAR_Y)
out = Image.new("RGB", (W, H), (9, 11, 17))
out.paste(city.crop((box[0], box[1], box[0] + W, box[1] + H)), (0, 0))
b = io.BytesIO()
out.save(b, "PNG", optimize=True)
print("map=" + base64.b64encode(b.getvalue()).decode())
print("zoom=" + zoom)
print("label=" + label_for(zoom, x, y, lat, lon))
