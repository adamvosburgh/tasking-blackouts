#!/usr/bin/env python3
"""Turn cached Copernicus timestamps into the map's measured layers.

A pass counts as HELD when the file reached the catalogue's origin system
normally but was published at least HOLD_H hours after that. Using
publication minus origin (not publication minus capture) keeps slow
processing from looking like a hold. Capture-to-publication is still reported.
"""
import json, statistics as st
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data"
HOLD_H = 15       # hours between origin and publication
MAX_LAG = 72      # older than this at publication = backfill or reprocessing, dropped
CELL = 0.5        # degrees, Sentinel-1 grid
BOX = (28, 10, 66, 37)
ts = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))


def rows(mission):
    for f in sorted((ROOT / "cache" / mission).glob("*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            c, o, p = ts(r["c"]), ts(r["o"]), ts(r["p"])
            yield r, r["c"][:8] + ("01" if c.day <= 15 else "16"), (p - c).total_seconds() / 3600, (p - o).total_seconds() / 3600


def outer(g):
    return max((p[0] for p in g["coordinates"]), key=area) if g["type"] == "MultiPolygon" else g["coordinates"][0]


def area(ring):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:]))) / 2


def inside(x, y, ring):
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def summarise(passes):
    """{half-month start: {orbit: [(lag, hold)]}} -> {half-month: [[orbit, passes, held, median lag], ...]}"""
    return {m: [[o, len(v), sum(h >= HOLD_H for _, h in v), round(st.median(l for l, _ in v), 1)]
                for o, v in sorted(orbs.items())] for m, orbs in sorted(passes.items())}


def feature(fid, ring, passes, held):
    return {"type": "Feature", "properties": {"id": fid, "first": min(held, default=None), "last": max(held, default=None),
                                              "m": summarise(passes)},
            "geometry": {"type": "Polygon", "coordinates": [[[round(x, 3), round(y, 3)] for x, y in ring]]}}


def save(name, feats, dropped, total):
    days = sorted(f.stem for f in (ROOT / "cache" / name).glob("*.jsonl"))
    doc = {"type": "FeatureCollection", "meta": {"queried": date.today().isoformat(), "first": days[0], "last": days[-1],
           "windows": len(days), "products": total, "dropped": dropped, "hold_hours": HOLD_H}, "features": feats}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.geojson").write_text(json.dumps(doc, separators=(",", ":")))
    print(name, len(feats), "features", doc["meta"])


def s2():
    best, data, held, dropped, total = {}, defaultdict(lambda: defaultdict(lambda: defaultdict(list))), defaultdict(list), 0, 0
    for r, m, lag, hold in rows("s2"):
        total += 1
        parts = r["n"].split("_")
        orbit, tile = parts[4], parts[5][1:]
        ring = outer(r["g"])
        if tile not in best or area(ring) > area(best[tile]):
            best[tile] = ring
        if lag > MAX_LAG:
            dropped += 1
            continue
        data[tile][m][orbit].append((lag, hold))
        if hold >= HOLD_H:
            held[tile].append(r["c"][:10])
    save("s2", [feature(t, best[t], data[t], held[t]) for t in sorted(data)], dropped, total)


def s1():
    data, held, dropped, total = defaultdict(lambda: defaultdict(lambda: defaultdict(list))), defaultdict(list), 0, 0
    for r, m, lag, hold in rows("s1"):
        total += 1
        if lag > MAX_LAG:
            dropped += 1
            continue
        ring = outer(r["g"])
        hour = int(r["c"][11:13])
        track = "descending" if hour < 9 else "ascending"  # local dawn / dusk passes here
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        for i in range(int((max(min(xs), BOX[0]) - BOX[0]) / CELL), int((min(max(xs), BOX[2]) - BOX[0]) / CELL) + 1):
            for j in range(int((max(min(ys), BOX[1]) - BOX[1]) / CELL), int((min(max(ys), BOX[3]) - BOX[1]) / CELL) + 1):
                if inside(BOX[0] + (i + .5) * CELL, BOX[1] + (j + .5) * CELL, ring):
                    data[(i, j)][m][track].append((lag, hold))
                    if hold >= HOLD_H:
                        held[(i, j)].append(r["c"][:10])
    feats = []
    for (i, j), v in sorted(data.items()):
        x, y = BOX[0] + i * CELL, BOX[1] + j * CELL
        feats.append(feature(f"{x:g}E {y:g}N", [[x, y], [x + CELL, y], [x + CELL, y + CELL], [x, y + CELL], [x, y]], v, held[(i, j)]))
    save("s1", feats, dropped, total)


if __name__ == "__main__":
    s2(); s1()
