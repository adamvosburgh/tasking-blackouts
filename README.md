# Tasking blackouts

An interactive map of satellite imagery restrictions around the Persian Gulf, 2023 to now: what was delayed,
withheld or limited, and how well each boundary is actually known.

The site is the static `docs/` folder. View it locally with `python3 -m http.server -d docs`.
The address bar always links to the current view, for example `#date=2026-05-10&layer=s2`.

## Data

| File in `docs/data` | Made by | Contents |
| --- | --- | --- |
| `events.json` | `scripts/build_events.py` | Reported and legal restrictions, with sources. Edit the script, not the JSON |
| `s2.geojson`, `s1.geojson` | `scripts/fetch_sentinel.py`, then `scripts/build_sentinel.py` | Measured release delays, by half-month |
| `countries.geojson`, `areas.geojson` | `scripts/build_base.py` | Natural Earth 1:10m boundaries |
| `planet.geojson` | `scripts/probe_planet.py` | Image counts in Planet's catalogue by capture date, at points on a grid |

Update the measured layers (no key needed; windows already in `cache/` are skipped):

    python3 scripts/fetch_sentinel.py s2 2025-01-01 2026-12-22
    python3 scripts/fetch_sentinel.py s1 2025-01-01 2026-12-22
    python3 scripts/build_sentinel.py

## Planet

Copy `.env.example` to `.env`, add the API key, then run `python3 scripts/probe_planet.py check`
and `python3 scripts/probe_planet.py run` (about 25 minutes the first time each day). It only asks for image counts. It never orders or downloads imagery. `.env` is ignored by git.
