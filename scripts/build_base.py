#!/usr/bin/env python3
"""Clip Natural Earth 10m (public domain) to the map area. Needs shapely.

  python3 scripts/build_base.py <folder with ne_10m_*.json downloads>
"""
import json, sys
from pathlib import Path
from shapely.geometry import box, mapping, shape
from shapely.ops import unary_union

SRC, OUT = Path(sys.argv[1]), Path(__file__).resolve().parent.parent / "docs" / "data"
CLIP = box(18, 3, 82, 50)
load = lambda n: json.load(open(SRC / f"ne_10m_{n}.json"))["features"]


def rnd(c):
    return [round(c[0], 3), round(c[1], 3)] if isinstance(c[0], (int, float)) else [rnd(x) for x in c]


def feat(geom, tol, **props):
    g = mapping(geom.buffer(0).intersection(CLIP).simplify(tol))
    return {"type": "Feature", "properties": props, "geometry": {"type": g["type"], "coordinates": rnd(g["coordinates"])}}


def save(name, feats):
    (OUT / name).write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
    print(name, len(feats), (OUT / name).stat().st_size)


countries = [(f["properties"], shape(f["geometry"]).buffer(0)) for f in load("admin_0_countries")]
save("countries.geojson", [feat(g, .01, id=p["ADM0_A3"], name=p["ADMIN"]) for p, g in countries if g.intersects(CLIP)])

disputed = {}
for f in load("admin_0_disputed_areas"):
    disputed.setdefault(f["properties"]["BRK_NAME"], []).append(shape(f["geometry"]).buffer(0))
terr = {n: unary_union(disputed[n]) for n in ("Gaza", "West Bank", "Golan Heights", "East Jerusalem")}
occupied = unary_union(list(terr.values()))
israel = unary_union([g for p, g in countries if p["ADM0_A3"] == "ISR"]).difference(occupied)
marine = {f["properties"]["name"]: shape(f["geometry"]) for f in load("geography_marine_polys")}
save("areas.geojson", [
    feat(israel, .002, id="ISRAEL_CAP", name="Israel"),
    feat(occupied, .002, id="OCCUPIED", name="West Bank, East Jerusalem, Gaza, Golan Heights"),
    feat(terr["Gaza"], .001, id="GAZA", name="Gaza Strip"),
    feat(marine["Persian Gulf"], .005, id="PERSIAN_GULF", name="Persian Gulf (water)"),
])
