"""Reads the Belarus .osm.pbf (download.geofabrik.de/europe/belarus-latest.osm.pbf) and writes the same compact class lists as the Overpass step (100 m/px)."""
import json, math, sys
import osmium

LON0, LAT1 = 23.0, 56.3
KX = 111320 * math.cos(math.radians(53.7)) / 100.0
KY = 110574 / 100.0
ROADS = {"motorway": "r1", "trunk": "r1", "motorway_link": "r1", "trunk_link": "r1", "primary": "r2", "primary_link": "r2",
         "secondary": "r3", "tertiary": "r4"}
AREA = {"forest": "forest", "wood": "forest", "residential": "town", "water": "water"}
out = {}


def put(c, nodes):
    flat = []
    for n in nodes:
        try:
            flat += [round((n.lon - LON0) * KX, 1), round((LAT1 - n.lat) * KY, 1)]
        except osmium.InvalidLocationError:
            pass
    if len(flat) >= 4:
        out.setdefault(c, []).append(flat)


class H(osmium.SimpleHandler):
    def way(self, w):
        t = w.tags
        hw = t.get("highway")
        if hw in ROADS:
            put(ROADS[hw], w.nodes)
        elif t.get("railway") == "rail":
            put("rail", w.nodes)
        elif t.get("waterway") == "river":
            put("river", w.nodes)

    def area(self, a):
        t = a.tags
        c = AREA.get(t.get("landuse")) or AREA.get(t.get("natural"))
        if t.get("landuse") == "water":
            c = "water"
        if not c:
            return
        for ring in a.outer_rings():
            put(c, ring)


H().apply_file(sys.argv[1], locations=True)
json.dump(out, open(sys.argv[2], "w"), separators=(",", ":"))
print({k: len(v) for k, v in out.items()})
