#!/usr/bin/env python3
"""Builds carmap/names.json so the screen can say where the car is without asking any online service:
Minsk street names (from the city export) and settlements of Belarus (from the country .osm.pbf).
Points are stored in the same pixels as minsk.png and belarus.png. Map data (c) OpenStreetMap contributors.
Usage: make_names.py <minsk_city.json> <belarus.osm.pbf> <out.json>
"""
import json
import math
import sys

import osmium

C_LAT0, C_LAT1, C_LON0, C_LON1 = 53.81, 53.99, 27.37, 27.76
C_KX = 111320 * math.cos(math.radians((C_LAT0 + C_LAT1) / 2)) / 11.0
C_KY = 110574 / 11.0
B_KX = 111320 * math.cos(math.radians(53.7)) / 100.0
B_KY = 110574 / 100.0
STREET_TYPES = {"primary", "secondary", "tertiary", "residential", "trunk", "unclassified", "living_street", "pedestrian"}
RANK = {"city": 0, "town": 1, "village": 2, "hamlet": 3, "isolated_dwelling": 4}


def name_ru(tags):
    return tags.get("name:ru") or tags.get("name") or ""


def streets(path):
    out = {}
    for e in json.load(open(path))["elements"]:
        t = e.get("tags", {})
        if t.get("highway") not in STREET_TYPES or not name_ru(t):
            continue
        pts = out.setdefault(name_ru(t), [])
        prev = None
        for p in e.get("geometry", []):
            x, y = round((p["lon"] - C_LON0) * C_KX), round((C_LAT1 - p["lat"]) * C_KY)
            if prev and abs(prev[0] - x) + abs(prev[1] - y) < 3:
                continue
            pts += [x, y]
            prev = (x, y)
    return out


class Places(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.out = []

        self.lakes = {}

    def area(self, a):
        t = a.tags
        if t.get("natural") != "water" or not name_ru(t) or t.get("water") in ("river", "canal", "pond", "reservoir_watershed"):
            return
        for ring in a.outer_rings():
            pts = [((n.lon - 23.0) * B_KX, (56.3 - n.lat) * B_KY) for n in ring]
            area = abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2
            if area < 150:                          # lakes over about 1.5 km2 only
                continue
            out = self.lakes.setdefault(name_ru(t), [])
            prev = None
            for x, y in pts:
                if prev and abs(prev[0] - x) + abs(prev[1] - y) < 4:
                    continue
                out += [round(x), round(y)]
                prev = (x, y)

    def node(self, n):
        t = n.tags
        kind = t.get("place")
        if kind in RANK and name_ru(t):
            self.out.append([name_ru(t), RANK[kind], round((n.location.lon - 23.0) * B_KX), round((56.3 - n.location.lat) * B_KY)])


def main():
    s = streets(sys.argv[1])
    p = Places()
    p.apply_file(sys.argv[2], locations=True)
    json.dump({"streets": s, "places": p.out, "lakes": p.lakes}, open(sys.argv[3], "w"), ensure_ascii=False, separators=(",", ":"))
    print(len(s), "streets,", len(p.out), "places,", len(p.lakes), "lakes")


if __name__ == "__main__":
    main()
