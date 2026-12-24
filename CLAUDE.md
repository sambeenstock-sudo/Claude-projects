# CLAUDE.md

This file gives AI assistants (and future contributors) guidance for working in this repository.

## Project overview

A collection of small standalone projects, one per folder.

- `nyc-restaurants/index.html`: interactive version of the "NYC Restaurants & Bars" hype/worth poster.
  One self-contained HTML file, with no build step or dependencies; open it in a browser. The places
  are in the `RAW` table at the top of the script, with x/y in pixels on the original 959px poster.
  The viewer's personal list is kept in localStorage. If the page is published as a Claude artifact
  with the `db` and `user` capabilities, the list syncs across devices too.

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
