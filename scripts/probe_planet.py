#!/usr/bin/env python3
"""Trace Planet's restriction from gaps in its own catalogue. Counts only: no orders, no downloads.

  python3 scripts/probe_planet.py check     one small search: does the key work?
  python3 scripts/probe_planet.py run       write docs/data/planet.geojson

At the centre of each cell, ask the Data API how many PSScene images cover that point on each capture
day since 1 Jan 2026. Start with 1-degree cells and split only those next to a cell of a different class.
The result is what the catalogue holds TODAY, by capture date. It cannot show images that were
withheld at first and released later. Reads PL_API_KEY from .env or the environment. Answers are
cached in cache/planet/<query date>/, so a stopped run resumes and other dates keep their own snapshot.
"""
import base64, json, os, sys, threading, time, urllib.error, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.planet.com/data/v1/"
BOX = (32, 12, 65, 40)      # west, south, east, north
SIZES = (1, .5, .25)        # cell sizes in degrees, coarse to fine
SINCE = date(2026, 1, 1)
BASE = ("2026-01-01", "2026-03-01")   # before the restrictions
AFTER = "2026-03-16"                  # well after the 9 March cut-off
RATE = 4                    # requests a second; the documented search limit is 5
_lock, _next = threading.Lock(), [0.0]


def key():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() == "PL_API_KEY" and v.strip():
                return v.strip().strip("\"'")
    if os.environ.get("PL_API_KEY"):
        return os.environ["PL_API_KEY"]
    sys.exit("No PL_API_KEY. Copy it from planet.com/account (My Settings) into .env")


def call(path, body):
    auth = base64.b64encode((key() + ":").encode()).decode()
    req = urllib.request.Request(API + path, json.dumps(body).encode(),
                                 {"Authorization": "Basic " + auth, "Content-Type": "application/json"})
    for attempt in range(7):
        with _lock:
            wait = max(0, _next[0] - time.monotonic())
            _next[0] = max(_next[0], time.monotonic()) + 1 / RATE
        time.sleep(wait)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise RuntimeError(f"Planet answered HTTP {e.code}: {e.read()[:300].decode(errors='replace')}")
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(2 ** attempt)
    raise RuntimeError("Planet did not answer after 7 tries")


def query(geometry, start, end):
    return {"item_types": ["PSScene"], "filter": {"type": "AndFilter", "config": [
        {"type": "GeometryFilter", "field_name": "geometry", "config": geometry},
        {"type": "DateRangeFilter", "field_name": "acquired",
         "config": {"gte": f"{start}T00:00:00Z", "lt": f"{end}T00:00:00Z"}}]}}


def classify(days, today):
    """none: too little imagery before March to judge. dark / thin / normal: rate since, against before."""
    n0 = (date.fromisoformat(BASE[1]) - date.fromisoformat(BASE[0])).days
    n1 = (date.fromisoformat(today) - date.fromisoformat(AFTER)).days
    before = sum(v for d, v in days.items() if BASE[0] <= d < BASE[1]) / n0
    after = sum(v for d, v in days.items() if AFTER <= d < today) / n1
    if before < .15:
        return "none", None
    ratio = after / before
    return ("dark" if ratio < .1 else "thin" if ratio < .5 else "normal"), round(ratio, 3)


def run():
    today = date.today().isoformat()
    snap = ROOT / "cache" / "planet" / today
    snap.mkdir(parents=True, exist_ok=True)
    store = snap / "points.jsonl"
    seen = {}
    if store.exists():
        for line in open(store):
            r = json.loads(line)
            seen[tuple(r["c"])] = r["d"]
    w, s, e, n = BOX

    def count(cell):
        if cell not in seen:
            x, y, size = cell
            q = query({"type": "Point", "coordinates": [x + size / 2, y + size / 2]}, SINCE, today)
            d = {b["start_time"][:10]: b["count"] for b in call("stats", {**q, "interval": "day"})["buckets"] if b["count"]}
            with _lock:
                seen[cell] = d
                with open(store, "a") as f:
                    f.write(json.dumps({"c": cell, "d": d}) + "\n")
        return cell

    leaves = {(float(x), float(y), float(SIZES[0])) for x in range(w, e) for y in range(s, n)}
    with ThreadPoolExecutor(8) as ex:
        for level, size in enumerate(SIZES):
            todo = [c for c in leaves if c[2] == size]
            print(f"{size} degree: {len(todo)} cells", flush=True)
            list(ex.map(count, todo))
            if level + 1 == len(SIZES):
                break
            fine = SIZES[-1]                       # compare neighbours on the finest grid
            grid = {}
            for c in leaves:
                k, cls = round(c[2] / fine), classify(seen[c], today)[0]
                i0, j0 = round((c[0] - w) / fine), round((c[1] - s) / fine)
                for i in range(k):
                    for j in range(k):
                        grid[(i0 + i, j0 + j)] = (cls, c)
            split = set()
            for (i, j), (cls, c) in grid.items():
                for nb in ((i + 1, j), (i, j + 1)):
                    if nb in grid and grid[nb][0] != cls and "dark" in (cls, grid[nb][0]) or nb in grid and {cls, grid[nb][0]} == {"thin", "normal"}:
                        split |= {q for q in (c, grid[nb][1]) if q[2] == size}
            for x, y, z in split:
                leaves.remove((x, y, z))
                h = z / 2
                leaves |= {(x, y, h), (x + h, y, h), (x, y + h, h), (x + h, y + h, h)}
    write(leaves, seen, today)


def write(leaves, seen, today):
    feats = []
    for x, y, z in sorted(leaves):
        days, m = seen[(x, y, z)], defaultdict(int)
        for d, v in days.items():
            m[d[:8] + ("01" if int(d[8:]) <= 15 else "16")] += v
        cls, ratio = classify(days, today)
        before = [d for d in days if d < AFTER]
        feats.append({"type": "Feature", "properties": {"id": f"{x + z / 2:g}E {y + z / 2:g}N", "size": z, "cls": cls, "ratio": ratio,
                      "last": max(before, default=None), "m": m},
                      "geometry": {"type": "Polygon", "coordinates": [[[x, y], [x + z, y], [x + z, y + z], [x, y + z], [x, y]]]}})
    out = ROOT / "docs/data/planet.geojson"
    out.write_text(json.dumps({"type": "FeatureCollection", "meta": {"queried": today, "since": SINCE.isoformat(), "points": len(seen)},
                               "features": feats}, separators=(",", ":")))
    print("wrote", len(feats), "cells from", len(seen), "points")


def check():
    today = date.today()
    q = query({"type": "Point", "coordinates": [32.5, 39]}, today - timedelta(days=30), today)
    print("Key works. Images over a control point in the last 30 days:",
          sum(b["count"] for b in call("stats", {**q, "interval": "day"})["buckets"]))


if __name__ == "__main__":
    {"check": check, "run": run}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
