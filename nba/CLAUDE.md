# CLAUDE.md — nbabet (NBA betting model)

Self-contained Python project inside the repo (the NFL Streamlit app lives at the repo root and is unrelated).
Everything here runs from `nba/`.

## Layout

```
app.py                   Streamlit entrypoint (st.navigation over views/*.py); run_app.bat / run_app.sh start it on
                         port 8502 (.streamlit/config.toml); src/ is put on sys.path so no install is needed
views/                   today (Update button for the picked date, rules, who's out, picks + Log), props, games (Model vs
                         Vegas, Fetch Vegas lines button), bets, scorecard, power_ratings, season_odds, backtest, setup
seed/                    trimmed tables (parquet, ~18 MB, from `nbabet seed-export`) + team_calibrator.pkl: a new
                         machine runs `setup` (or the Setup page) instead of re-buying the 2026 history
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
  stats/injuries.py      ESPN NBA injury report (site.api.espn.com .../basketball/nba/injuries; same layout as the
                         NFL app's): Out / Doubtful / suspended come off expected lineups (picks.expected_out merges
                         the manual list); refreshed by Update everything into data/injuries.csv
  stats/espn.py          ESPN schedule (parse_schedule: whole season, NBA Cup "TBD" games skipped) and box scores
                         (sportsdataverse GitHub releases, every season since 2002): players with starter/DNP/position/tip time, and team box scores (possessions) -> team_game_stats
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
  models/team_model.py   TeamModel: margin and total = 0.5 LightGBM + 0.5 ridge; sigma_* = held-out RMSE; `features`
                         (default team_features.FEATURES) + `extra` per target (margin: MARGIN_EXTRA = win % so far,
                         season progress); models saved before Oct 2026 load with LEGACY_FEATURES
  models/player_ratings.py  per-player pre-game ratings (game score / plus-minus per minute, EWMA across seasons and
                         teams, shrunk to a fringe level) -> lineup strength: finished games = who played, upcoming =
                         rotation + SGO roster arrivals − out list; lag_lineups for the backtest
  models/team_pipeline.py  features(con) for finished + upcoming SGO games; fit(f, valid_season)
  models/team_pricing.py   price_game: every book price vs model and vs the market's fair chance at the same line
                         (implied mean from SGO fair odds); latest_quotes = latest pre-tip snapshot per book
  models/player_features.py  per player-game pre-game features (rolling minutes / starts, per-minute rates for the
                         last 3 / 10 / season / career, position prior from games tipped strictly earlier); rows
                         flagged `upcoming` keep NaN stats and get features from history; opponent_allowed = how much
                         a defense allows per minute to each position vs the league (EWMA of earlier games)
  models/props.py        PropsModel: LightGBM minutes (target = minutes - base) and per-stat rate multipliers;
                         negative binomial counts with one shared minutes draw -> pts/reb/ast/pra/pr/pa/ra; p_over
  models/props_pipeline.py  frame(con, out) for finished + upcoming games (upcoming players = those with prop quotes,
                         minus data/expected_out.csv), graded_lines (consensus pair at its own line), Calibrator
                         (per stat logistic on logit model + logit market), PropsBundle (data/models/props.pkl),
                         price_props (every book price vs calibrated chance, EV, Kelly)
  backtest.py            walk-forward backtest at a real book's OPENING prices (book_opens): team model refit monthly,
                         props model trained on seasons before the test one, calibrators refit monthly on earlier
                         months, availability lagged (who sat the previous game); CLV vs the de-vigged consensus close
                         at the bet's line (normal / negative binomial line moves); BetRules (min EV, 1/4 Kelly, cap);
                         write_report -> reports/backtest.md + CSVs; saves data/models/team_calibrator.pkl
  picks.py               daily picks (best book per selection, rules, stakes) and the bet log data/bets.csv:
                         log_bets, grade_log (result at the bet's own line, profit, CLV), summary
  ops.py                 operations shared by CLI and web app, each returning a summary dict: collect, close, usage,
                         sync_stats, train_team, train_props, run_backtest, grade, update (one-button daily run),
                         export_seed / import_seed, pending_games (last 4 days from events + schedule, not cancelled),
                         day_window / collect_day / fetch_odds (one Eastern day's slate), sync_schedule (ESPN schedule
                         via sportsdataverse, free), lock_pregame (model + market numbers saved before tip)
  board.py               verdict(row of picks.game_board): model vs Vegas grid rows for one team, spread side vs the
                         posted line (>= 3 pts "pick", 1-3 "lean"; display only, team markets had no backtest edge),
                         total lean, winner agree/split; game_board carries the consensus posted lines/moneylines and
                         the model's cover / over chances at them
  league.py              conferences / divisions, ELO_PER_POINT (28)
  ratings.py             power_table: current Elo, opponent-adjusted off/def/net per 100, pace (team_features.build
                         state=), this season's record / last 10, Elo history
  scorecard.py           grade a season's finished games: model numbers from `pregame` (locked before tip whenever odds
                         are fetched) else recomputed with lagged availability; Vegas = consensus close else the last
                         pre-tip line; SU / ATS / O-U / log loss / line moved toward model; weekly table
  season_sim.py          simulate_core (pure, tested): remaining schedule with the team model's mu per game, strength
                         shock per team-season + hot updates, play-in, best-of-7 series (2-2-1-1-1), Finals; summarize,
                         win_total_probs; simulate(con, s, season) wires the schedule + model
  web/design.py          NBA logos (ESPN CDN slugs) + team colors, chips, game header and compare grid (NFL look)
  web/common.py          app helpers: one cached DuckDB connection (cursor per run), prices()/games() cached on
                         stamp() (odds, box scores, model files, expected-out list), default_day, formatting
  db.py                  DuckDB schema (+ migrate() adds new columns to old files), upserts, usage rate, starters
  cli.py                 Typer CLI: collect, close, backfill, reingest, sync-stats, train-team, games, train-props,
                         props, backtest, picks, grade, update, setup, seed-export, usage,
                         status (thin wrappers over ops.py)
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
uv run nbabet train-props                             # props model + calibration -> data/models/props.pkl (~2 min)
uv run nbabet props [--out "Name,Name"] [--min-ev 0.02]   # price upcoming props (after collect)
uv run nbabet backtest [--book draftkings]           # walk-forward backtest -> reports/ (~6 min, 0 objects)
uv run nbabet picks --date today [--log]              # ranked bets (default markets ast,reb,ra; EV >= 4%)
uv run nbabet grade                                   # settle data/bets.csv after `close`: ROI and CLV
uv run nbabet usage | status
```

## Model results so far (Phase 2)

- Team model on 2025-26 (validation season): margin RMSE 14.3 (residual SD 14.3, higher than the textbook 12-13:
  2025-26 was noisy, the closing spread's own error on Feb-Jun games was 14.3), total RMSE 18.9, win log loss 0.592.
- Against real closing lines (710 games, Jan 16 - Jun 2026): model margin RMSE 14.8 vs market 14.3; totals 18.6 vs
  18.1. Missing-player features cut the margin gap from 0.9 to ~0.45 points.

## Team model experiments (Oct 2026; reports/team_model_experiments.md)

Seven ideas, trained 2016-23, tuned on 2023-24, tested on 2024-26 + Vegas closes Jan-Jun 2026. Kept: player-rating
lineup strength (the big one: test margin RMSE 14.18 -> 14.12, log loss 0.5960 -> 0.5919), luck-adjusted ratings
(3-pointers at the league rate, as extra `lk_` features), season stakes for the margin model, league averages from
regular-season games only, and ESPN's injury report for live lineups (tonight's lineups vs the previous game's is worth
14.12 vs 14.37 RMSE). Dropped: faster league averages, trend/early-season inputs, game-specific SD, altitude,
team-specific home edge, playoff flag, roster continuity. Original -> final on 2024-26: margin 14.237 -> 14.124, total
18.714 -> 18.573, log loss 0.5987 -> 0.5919 (bootstrap CIs exclude 0). Early-season totals miss by a season-specific
amount (rule/ball changes) that past data can't predict.

## Props results (Phase 3)

- Model fit on 2016-24, validation 2024-25; graded on ~75k reliable closing prop lines (Jan 16 - Jun 2026).
  Projections track the line closely (correlation ~0.95), but on their own the probabilities are worse than the
  market (log loss ~0.70-0.73 vs ~0.68-0.69): the market knows about rest days and minutes limits the box scores don't.
- Calibrated model+market (fit before Mar 16, tested after) beats the de-vigged consensus close on every stat, but
  only slightly: assists +0.002 log loss, reb-ast +0.0016, rebounds/pa/pr +0.0007, pts/pra ~0. Overs hit 47-49%;
  the model's raw over-projection is absorbed by the calibration intercept.
- SGO's `fairOdds` for props are quoted at SGO's own fair line, which differs from the book line ~1/3 of the time.
  Never pair fair odds with a book line; de-vig a book's (or the consensus) over/under at the same line.

## Backtest results (Phase 4; reports/backtest.md)

Feb - Jun 2026 bets at DraftKings opening prices, CLV vs the consensus close, EV >= 2%, 1/4 Kelly capped at 3%:
4,180 bets, ROI -1.9%, 64% beat the close (+1.9 points of fair probability), but the close-implied value of our
prices is -1.5% (the vig eats it). By market: assists / rebounds / reb+ast have positive close-implied value
(+2.1% / +1.8% / +4.6%) and it rises with the model's EV (6%+ EV: +2.7% to +10%); points and the other combos beat
the close by a little but not by the vig; team markets have no edge at all (CLV ~0, ROI -16% / -20%: the blend
loses log loss to the open market on spreads). `picks` therefore defaults to ast,reb,ra at EV >= 4% — chosen on this
same window, so treat it as a hypothesis that live CLV (`grade`) must confirm.

- Re-run after the Oct 2026 team-model upgrade: 4,427 bets, ROI -2.0%, value at the close -1.4%; team markets still
  lose at opening prices (moneyline -18.7%, spread -17.6%, CLV ~0); ast/reb/ra unchanged (+1.9% / +1.9% / +5.7%).
- The consensus OPEN price is not bettable: ~1 prop in 6 opens at a placeholder +100/+100 and its average vig is
  2.7% vs ~6% at real books (it made an earlier run look +4.8%). Backtests bet one book's own opening pair.
- Monte Carlo seeds use zlib.crc32 of (game, player); Python's hash() is randomized per process.

## Daily workflow (Phase 5)

close -> sync-stats -> grade -> collect -> picks --log (see README). Live check 2026-10-15: `collect --days 6` used 3
objects (opening night, 3 games), `picks --date 2026-10-20` gave 11 bets (all unders, mostly assists) and logged them
to data/bets.csv for `grade` after the games. SGO lists BOS @ DET at 19:00Z (3 pm ET), likely a placeholder time.
The bet log is matched on odd_id + bookmaker + line, graded with parse.grade at the bet's own line.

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
- Props for players who didn't play are void (SGO scores them 0); graded_lines also drops pushes.
- Box scores the models read are `source IN ('espn', 'sgo_box')`: db.fill_box_from_sgo builds player and team rows
  from SportsGameOdds results for finished games ESPN doesn't have yet (the current season's ESPN file can lag or
  404 early) and drops them once ESPN has the game.
- CLI commands and web pages both call ops.py; put new behaviour there. The web app holds the DuckDB file while it
  runs (one writer), so the CLI can't write at the same time. tests/test_app.py renders every page on an empty
  install (no key, no network).
- Upcoming games = SGO events plus every unplayed `schedule` game (team_pipeline.upcoming_games), so the model has
  numbers for any date before odds exist. Odds are fetched per Eastern day (ops.day_window: midnight to 6 am next day,
  never before now); "Update everything" fetches the date picked on Today's picks.
- st.cache_data ignores parameters whose names start with "_": the cache keys in web/common.py are `stamp_`.
- Team-model changes follow the experiment protocol above: choose on 2023-24, keep only what also helps 2024-26.
- Lint/format: `uv run ruff check . && uv run ruff format .` (line length 120).
