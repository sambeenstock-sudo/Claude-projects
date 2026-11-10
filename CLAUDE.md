# CLAUDE.md

Guidance for AI assistants and contributors working in this repository.

## Project overview

- **Purpose:** a collection of projects. The current one is `nfl_draft_sim/`, a local Streamlit 2027 NFL mock
  draft simulator. It has a live draft order with tiebreakers, CPU drafting driven by needs and a big board, a
  trade engine, and grades with a shareable PNG summary.
- **Language/runtime:** Python 3.11+ (developed on 3.13), Streamlit ≥ 1.50, pandas, numpy, Pillow.

## Repository structure

```
/
├── CLAUDE.md
└── nfl_draft_sim/
    ├── app.py              # Streamlit entry: sidebar nav -> ui/* pages
    ├── requirements.txt
    ├── README.md           # user-facing docs, data sources, model explanations
    ├── data/
    │   ├── boards/*.csv    # big boards (rank,name,pos,school); all are averaged into a consensus
    │   ├── cache/*.csv     # slimmed nflverse snapshots (offline fallback; refreshed on live fetch)
    │   ├── team_meta.csv, positional_value.json
    │   ├── pick_trades.csv, comp_picks_2027.csv, expiring_contracts_2026.csv   # hand-maintained
    ├── sim/                # pure Python, no Streamlit imports
    │   ├── data_sources.py # nflverse fetch + cache, seeded CSV loaders, combine_boards()
    │   ├── standings.py    # records, NFL tiebreakers, seeds, draft order (+ explanations)
    │   ├── picks.py        # Pick dataclass, build_picks() incl. comp picks, trades, conditions
    │   ├── players.py      # roster build, heuristic ratings, player trade value
    │   ├── needs.py        # NeedsModel (incremental per team/position) + QB situations
    │   ├── bios.py         # prospect height/weight/class/injury (ESPN rosters + curated CSV)
    │   ├── projection.py   # spread-based power ratings + Monte Carlo season/playoffs -> draft order odds
    │   ├── trade_value.py  # pick value charts (market / analytics)
    │   ├── cpu_drafter.py  # CPU pick scoring + sampling
    │   ├── trade_ai.py     # evaluation, counter-offers, shop/what-it-takes, CPU offers, CPU-to-CPU trades
    │   ├── engine.py       # DraftEngine state machine (picks, trades, offers)
    │   ├── grading.py      # pick/trade/class grades
    │   ├── summary_card.py # Pillow PNG card
    │   └── world.py        # load_world() + new_engine()
    ├── ui/                 # Streamlit pages: setup, standings_view, draft_room, summary_view, board_lab, common
    └── tests/test_sim.py   # pytest, synthetic fixtures + cached-snapshot integration test
```

## Common commands (run from `nfl_draft_sim/`)

- Install: `pip install -r requirements.txt`
- Run: `streamlit run app.py`
- Test: `pytest tests`

## Conventions

- Keep `sim/` free of Streamlit so it stays testable. The UI holds one `DraftEngine` in `st.session_state.engine`.
- Team abbreviations follow nflverse (`LA` for the Rams, `LV`, `LAC`, `JAX`, `WAS`). Normalize them with `data_sources.norm_team`.
- Position groups: QB, RB, WR, TE, OT, IOL, EDGE, IDL, LB, CB, S (+ K, P).
- Values are in pick-chart points everywhere (picks and players), so trades compare like with like.
  `trade_value.pick_value(overall, chart)` has two charts. `"market"` (Jimmy Johnson-style) is the default
  for trades via `Settings.chart`. `"analytics"` is the default for grading and CPU board value. Pass the
  engine's chart (`Pick.value(e.s.chart)` / `engine.asset_value`) in any trade logic.
- UI styling lives in `ui/common.py` (`CSS`, `banner`, `ticker`, `big_pick_html`, `logo_strip`). The dark
  theme is in `.streamlit/config.toml`. Queue effects (`flash`, `toast`, `balloons`, `big_pick` in session
  state) before `st.rerun()`. Calling them directly before a rerun drops them.
- Logos are ESPN CDN URLs. They load in the user's browser, but the cloud sandbox can't reach that CDN, so
  e2e checks stub `espncdn.com` with Playwright routes. The PNG card downloads logos via
  `summary_card.fetch_logo`, caches them in `data/cache/logos/` (gitignored), and skips them if unreachable.
- CPU teams draft from their own noisy view of the board (`DraftEngine._team_boards`). The noise comes from
  multi-board spread and injury severity. Grades always use the true consensus rank.
- The pick clock is an `st.fragment(run_every=1)` in `ui/draft_room.py`. Its start time lives in
  `st.session_state["clock_<pick pid>"]`. When it expires it auto-picks and calls `st.rerun()` for the whole app.
- `DraftEngine.cpu_pick()` may run `maybe_cpu_trade()` first, which can change the current pick's owner.
  Read `current_pick().owner` after it, never before.
- The nav radio owns `st.session_state.page`. Navigate with `ui.common.goto()`, which stages `nav_target`.
- The draft room uses a keyed horizontal radio rather than `st.tabs`, so the selected view survives reruns.
- Streamlit hot-reload can keep stale `ui/`/`sim/` modules. Restart the server when verifying changes.

## Notes for AI assistants

- The nflverse GitHub release assets are the only live sources reachable from cloud sessions. Other sites
  (ESPN, OTC, NFLMDD) are blocked there, which is why traded picks, comp picks and expiring contracts are
  hand-maintained CSVs.
- The seeded big board has real names in the top ~200 and labeled `Depth Prospect` filler below that.
  Don't present filler as real players.
