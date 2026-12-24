# CLAUDE.md

This file gives AI assistants (and future contributors) guidance for working in this repository.

## Project overview

A collection of small standalone projects, one per folder.

- `nyc-restaurants/`: the places from the "NYC Restaurants & Bars" hype/worth poster on a real map.
  Static page with no build step; serve the folder over HTTP to run it. The places are in the `RAW`
  table at the top of the script in `index.html`: x/y are pixels on the original 959px poster (scores
  are computed from them), and lat/lng/address come from Overture Maps (release 2026-12-16.0).
  `vendor/` holds Leaflet 1.9.4 and `water.json`, a fallback shown under the street tiles. Tiles load
  from OpenStreetMap (no key; CARTO's tiles now need one). The viewer's personal list is kept in localStorage under
  `nyc-marks`, keyed by place id, so don't rename the ids.
- `index.html`: forwards the GitHub Pages base address to `nyc-restaurants/`. Pages deploys from the
  root of the `claude/nyc-restaurants-interactive-oefdha` branch.

## Conventions

TODO — capture project-specific conventions as they're established:
- Code style / formatting rules
- Naming conventions
- Directory/module organization patterns
- Commit message or branching conventions

## Notes for AI assistants

- Update this file as the codebase takes shape so it stays an accurate, comprehensive reference.
