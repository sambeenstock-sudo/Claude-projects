# CLAUDE.md — nbabet (NBA betting model)

Self-contained Python project inside the repo (the NFL Streamlit app lives at the repo root and is unrelated).
Everything here runs from `nba/`.

## Layout

```
pyproject.toml           uv project (Python 3.11+); console script `nbabet` -> nbabet.cli:app; ruff + pytest config
.env.example             SPORTSGAMEODDS_API_KEY (copy to .env; .env and data/ are gitignored)
config/player_id_overrides.csv   manual SGO playerID -> nba_api ID fixes (committed)
src/nbabet/
  config.py              Settings from env (.env loaded): key, data dir, request spacing, monthly object cap;
                         CLOSE_RELIABLE_SINCE = 2026-01-01
  sgo/client.py          HTTP client: x-api-key auth, 10 req/min throttle, retries (429 Retry-After, 5xx backoff),
                         raw JSON cache (data/raw/), object counting + Budget caps, cursor pagination, /account/usage
  sgo/parse.py           oddID parser and event -> rows (events, teams, players, odds snapshots, closing lines,
                         results, box scores); NICKNAMES maps team names -> NBA abbreviations; game_key; grade()
  stats/espn.py          ESPN box scores (sportsdataverse GitHub releases, every season since 2002): players with
                         starter/DNP/position/tip time, and team box scores (possessions) -> team_game_stats
  stats/nba.py           nba_api LeagueGameLog (one call per season); used first by `sync-stats --source auto`
  players.py             SGO/ESPN player -> nba_api ID: override > unique name > name+team > initial+team
  ingest.py              ingest_events (rows -> tables), refresh_player_map
  pricing.py             American odds, devig, normal over/under/cover/win with pushes, EV, fractional Kelly
  models/geo.py          arena lat/lon/time zone; travel miles, time-zone change
  models/team_features.py  one chronological pass -> pre-game features (Elo w/ MOV, home court, back-to-back;
                         opponent-adjusted off/def per 100, pace, rest, 3-in-4, travel); TeamConfig defaults chosen on
                         2016-23; add_availability joins missing-player features; FEATURES = model inputs
  models/availability.py team_missing: usual minutes/points of rotation players who don't play (ESPN drops long-term
                         absentees from box scores, so absence is judged against the team's last 15 games)
  models/team_model.py   TeamModel: margin and total = 0.5 LightGBM + 0.5 ridge; sigma_* = held-out RMSE
  models/team_pipeline.py  features(con) for finished + upcoming SGO games; fit(f, valid_season)
  models/team_pricing.py   price_game: every book price vs model and vs the market's fair chance at the same line
                         (implied mean from SGO fair odds); latest_quotes = latest pre-tip snapshot per book
  db.py                  DuckDB schema (+ migrate() adds new columns to old files), upserts, usage rate, starters
  cli.py                 Typer CLI: collect, close, backfill, reingest, sync-stats, train-team, games, usage, status
tests/                   pytest; fixtures/sgo_*.json are trimmed REAL API responses
data/                    nbabet.duckdb, raw/ API + download cache, usage_log.jsonl (gitignored)
reports/                 backtest reports (Phase 4)
```

## Setup and commands

```
cd nba && uv sync                     # or: python -m venv .venv && pip install -e . pytest ruff
cp .env.example .env                  # add SPORTSGAMEODDS_API_KEY
uv run pytest && uv run ruff check .
uv run nbabet sync-stats 2023-24 2024-25 2025-26     # box scores (no SGO objects)
uv run nbabet collect [--days 2] [--dry-run]          # pre-tip odds snapshot (1 object per game)
uv run nbabet close [--days 3] [--dry-run]            # closing lines, results, box scores of finished games
uv run nbabet backfill --start 2026-01-01 --end 2026-06-20 --dry-run   # estimate first; asks before large pulls
uv run nbabet reingest                                # rebuild derived tables from data/raw (0 objects)
uv run nbabet train-team                              # fit team model -> data/models/team.pkl
uv run nbabet games                                   # model vs market for upcoming games (after collect)
uv run nbabet usage | status
```

## Model results so far (Phase 2)

- Team model on 2025-26 (validation season): margin RMSE 14.3 (residual SD 14.3, higher than the textbook 12-13:
  2025-26 was noisy, the closing spread's own error on Feb-Jun games was 14.3), total RMSE 18.9, win log loss 0.592.
- Against real closing lines (710 games, Jan 16 - Jun 2026): model margin RMSE 14.8 vs market 14.3; totals 18.6 vs
  18.1. Missing-player features cut the margin gap from 0.9 to ~0.45 points.

## What the SportsGameOdds API actually returns (verified Oct 2026, free "amateur" key)

- Billing: 1 object per event returned, however many markets/books; 2,500/month, **10 requests/minute**;
  /account/usage is free. Historical (finished) events DO come back on the free key, but with a notice
  "Response is missing N bookmaker odds" (some books withheld).
- Per-player results (`results.game.<playerID>`, with expandResults=true): minutesPlayed, secondsPlayed, points,
  rebounds (off/def), assists, FG/3P/FT made+attempted, turnovers, steals, blocks, fouls, plusMinus. No starter flag,
  no position. `odds.<oddID>.score` is the settled value for grading.
- **Leakage trap**: on started/finished events, `fairOdds`/`bookOdds`/lines and `byBookmaker.odds` are LIVE in-game
  values (ML -100000 at the buzzer). Only pre-tip snapshots are stored (parse.snapshot_rows enforces it, tested).
- `open*`/`close*` (event level, and per book with includeOpenCloseOdds=true) are true pre-tip values only when
  books report their own open/close (from ~2026-01-16); before that the consensus "close" is the final in-game line
  (closing spread RMSE 2.8!). parse.close_reliable requires per-book open/close; closing_rows/grading skip others.
- Market types seen for NBA: ml, sp, ou (game, team totals, player props incl. combos like points+rebounds+assists),
  yn (doubleDouble, firstBasket), ml3way. Player IDs look like `AJ_GREEN_1_NBA`.

## Conventions

- **No leakage**: features for a game may only use data from before its tip (`tip` / `starts_at`). Odds snapshots are
  pre-tip only; never read live price fields of started events. Add a test for any new feature source.
- game_key = `<Eastern date>_<away>_<home>` with NBA abbreviations; it joins SGO events, ESPN and nba_api rows.
- Never spend large shares of the 2,500 monthly objects without asking: use `--dry-run` and `--max-objects`.
- Lint/format: `uv run ruff check . && uv run ruff format .` (line length 120).
