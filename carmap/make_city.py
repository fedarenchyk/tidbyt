#!/usr/bin/env python3
"""Renders one big pixel map of Minsk (about 11 m per pixel) from OpenStreetMap exports (Overpass JSON).
The screen later cuts a 64x32 window around the car out of it, so the car's position never leaves the machine
that renders the screen. Map data (c) OpenStreetMap contributors, ODbL.
Usage: make_city.py <out.png> [--country belarus.min.json] <osm.json>...
With --country, lakes and forests that are mapped as multipolygons (Minsk Sea, Chizhovka...) come from the country export.
"""
import json
import math
import sys

from PIL import Image, ImageDraw

LAT0, LAT1 = 53.81, 53.99
LON0, LON1 = 27.37, 27.76
M_PER_PX = 11.0
KX = 111320 * math.cos(math.radians((LAT0 + LAT1) / 2))
W = int((LON1 - LON0) * KX / M_PER_PX)
H = int((LAT1 - LAT0) * 110574 / M_PER_PX)
SS = 2

BG = (9, 11, 17)
GREEN = (14, 32, 22)
WATER = (22, 56, 120)
BUILDING = (36, 39, 50)
RAIL = (64, 64, 74)
ROADS = [  # (types, colour, width in metres)
    ({"service", "living_street", "pedestrian", "unclassified"}, (44, 48, 62), 9),
    ({"residential", "tertiary", "tertiary_link"}, (70, 75, 94), 12),
    ({"secondary", "secondary_link"}, (112, 116, 136), 16),
    ({"primary", "primary_link"}, (176, 150, 96), 22),
    ({"trunk", "trunk_link", "motorway", "motorway_link"}, (214, 170, 90), 28),
]


def xy(p):
    return ((p["lon"] - LON0) * KX / M_PER_PX * SS, (LAT1 - p["lat"]) * 110574 / M_PER_PX * SS)


def main():
    img = Image.new("RGB", (W * SS, H * SS), BG)
    d = ImageDraw.Draw(img)
    args = sys.argv[2:]
    country = None
    if args and args[0] == "--country":
        country, args = args[1], args[2:]
    if country:
        bkx = 111320 * math.cos(math.radians(53.7)) / 100.0
        bky = 110574 / 100.0
        data = json.load(open(country))
        for cls, col in (("forest", GREEN), ("water", WATER)):
            for flat in data.get(cls, []):
                pts = []
                for i in range(0, len(flat), 2):
                    lon = 23.0 + flat[i] / bkx
                    lat = 56.3 - flat[i + 1] / bky
                    pts.append(xy({"lat": lat, "lon": lon}))
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                if len(pts) > 2 and max(xs) > 0 and min(xs) < W * SS and max(ys) > 0 and min(ys) < H * SS:
                    d.polygon(pts, fill=col)
    ways = []
    for path in args:
        ways += [e for e in json.load(open(path))["elements"] if e.get("type") == "way" and e.get("geometry")]
    print(len(ways), "ways,", W, "x", H, "px")

    def polys(pred):
        return [[xy(p) for p in e["geometry"]] for e in ways if pred(e.get("tags", {}))]

    for pts in polys(lambda t: t.get("leisure") == "park" or t.get("landuse") in ("forest", "grass", "meadow") or t.get("natural") == "wood"):
        if len(pts) > 2:
            d.polygon(pts, fill=GREEN)
    for pts in polys(lambda t: t.get("natural") == "water"):
        if len(pts) > 2:
            d.polygon(pts, fill=WATER)
    for pts in polys(lambda t: t.get("waterway") in ("river", "canal")):
        d.line(pts, fill=WATER, width=int(24 / M_PER_PX * SS))
    for pts in polys(lambda t: "building" in t):
        if len(pts) > 2:
            d.polygon(pts, fill=BUILDING)
    for pts in polys(lambda t: t.get("railway") == "rail"):
        d.line(pts, fill=RAIL, width=max(1, int(8 / M_PER_PX * SS)))
    for types, col, width in ROADS:
        w = max(1, int(round(width / M_PER_PX * SS)))
        for pts in polys(lambda t, types=types: t.get("highway") in types):
            d.line(pts, fill=col, width=w, joint="curve")
    out = img.resize((W, H), Image.LANCZOS).quantize(colors=64, method=Image.MEDIANCUT, dither=Image.NONE)
    out.save(sys.argv[1], optimize=True)


if __name__ == "__main__":
    main()
