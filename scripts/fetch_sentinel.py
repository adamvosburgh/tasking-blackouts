#!/usr/bin/env python3
"""Download capture/publication timestamps from the Copernicus catalogue (no key needed).

Writes one JSON-lines file per time window into cache/<mission>/, so an
interrupted run resumes where it stopped. Metadata only; no imagery.

  python3 scripts/fetch_sentinel.py s2 2025-01-01 2026-12-22
  python3 scripts/fetch_sentinel.py s1 2025-01-01 2026-12-22
"""
import json, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

BASE = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
BOX = (28, 10, 66, 37)  # west, south, east, north
STEP = {"s2": 1, "s1": 4}  # days per window
WORKERS = {"s2": 3, "s1": 1}  # the service allows about 4 connections in total
FIELDS = "Name,ContentDate,OriginDate,PublicationDate,GeoFootprint"
PAGE = 1000
ROOT = Path(__file__).resolve().parent.parent
MISSIONS = {
    "s2": "Collection/Name eq 'SENTINEL-2' and contains(Name,'MSIL1C')",
    "s1": "Collection/Name eq 'SENTINEL-1' and contains(Name,'IW_GRDH') and not contains(Name,'_COG')",
}


def get(params):
    url = BASE + "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    for attempt in range(7):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError):
            pass
        time.sleep(3 * 2 ** attempt)
    raise RuntimeError("gave up on " + url)


def window(mission, start, end):
    out = ROOT / "cache" / mission / f"{start}.jsonl"
    if out.exists():
        return 0
    w, s, e, n = BOX
    poly = f"POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))"
    flt = (f"{MISSIONS[mission]} and OData.CSC.Intersects(area=geography'SRID=4326;{poly}')"
           f" and ContentDate/Start ge {start}T00:00:00.000Z and ContentDate/Start lt {end}T00:00:00.000Z")
    rows, total = [], None
    while total is None or len(rows) < total:
        d = get({"$filter": flt, "$orderby": "ContentDate/Start,Id", "$top": PAGE, "$skip": len(rows),
                 "$count": "true", "$select": FIELDS})
        total = d["@odata.count"]
        if not d["value"]:
            break
        rows += d["value"]
    if len(rows) != total:
        raise RuntimeError(f"{start}: got {len(rows)} of {total}")
    tmp = out.with_suffix(".tmp")
    with open(tmp, "w") as f:
        for r in rows:
            f.write(json.dumps({"n": r["Name"], "c": r["ContentDate"]["Start"], "o": r["OriginDate"],
                                "p": r["PublicationDate"], "g": r["GeoFootprint"]}) + "\n")
    tmp.rename(out)
    print(mission, start, len(rows), flush=True)
    return len(rows)


def main():
    mission, a, b = sys.argv[1], date.fromisoformat(sys.argv[2]), date.fromisoformat(sys.argv[3])
    (ROOT / "cache" / mission).mkdir(parents=True, exist_ok=True)
    wins = []
    while a < b:
        nxt = min(a + timedelta(days=STEP[mission]), b)
        wins.append((a, nxt))
        a = nxt
    # First ten days of every month first, newest first: usable coverage early.
    wins.sort(key=lambda x: (x[0].day > 10, -x[0].toordinal()))
    with ThreadPoolExecutor(WORKERS[mission]) as ex:
        print("total", sum(ex.map(lambda x: window(mission, *x), wins)))


if __name__ == "__main__":
    main()
