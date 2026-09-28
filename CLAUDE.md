# CLAUDE.md

Guidance for AI assistants and contributors working in this repository.

## Project overview

An NFL game-prediction app built on an Elo model, with a Streamlit UI that compares model
probabilities to Vegas implied odds. See README.md for the feature list and model description.

## Repository structure

```
app.py              Streamlit entrypoint; registers pages with st.navigation
views/              one module per page (this_week, model_vs_vegas, ..., odds_hub = refresh all sportsbook odds + credit budget)
nfl_elo/
  config.py         ModelConfig (frozen dataclass) holds every tunable constant; ELO_PER_POINT = 25
  odds.py           American odds <-> prob, de-vig, spread <-> prob, EV, Kelly
  snapshots.py      locks each game's model + line at kickoff (data/snapshots.json)
  ui.py             Streamlit-only helpers: cached loaders, sidebar config, week_table(), chart styling,
                    odds_board_html (both-team model vs Vegas cards), shared parlay slip (slip_sidebar, parlay_popover)
  data/
    cache.py        on-disk parquet/json TTL cache in data/cache/ (stale copy served if a fetch fails);
                    cached_pickle keeps fitted TD/yardage models on disk keyed by data version + code mtime
    nflverse.py     schedules, QB game EPA, snap counts, injury reports; FRANCHISE + STADIUMS maps
    espn.py         ESPN scoreboard/odds/injuries with defensive parsers (two odds formats)
    sgo.py          SportsGameOdds (primary odds source): one /events call per refresh (billed per event, 2,500/month
                    free), converted to The Odds API event shape and fed to the existing parsers; consensus price
                    ("Consensus" book) when the free plan omits per-book prices; refresh_week writes every store
    oddsapi.py      The Odds API game lines (h2h/spreads/totals, 3 credits per call), median consensus, data/game_odds.json;
                    vegas_lines priority: fresh stored lines (<24h, SportsGameOdds or Odds API) > ESPN > stale > nflverse
  model/
    elo.py          EloModel: prior/form blend, MOV multiplier, QB tracker, season rollover
    adjustments.py  HFA, travel, rest; home-perspective Elo deltas
    injuries.py     key-player detection from snap share, position-weighted penalties (unit caps, then injury_scale), overrides
    injury_history.py  replays official injury reports since 2016 into per-game penalties (used inside the Elo engine)
    efficiency.py   play-by-play EPA/play ratings (garbage time dropped, opponent-adjusted, EWMA) -> adj "efficiency"
    margins.py      key-number margin distribution: cover/push/win probabilities; weights in _margin_weights.py
    predict.py      build_model, predict_games, vegas_lines, compare_to_vegas
    backtest.py     scoring vs closing lines; CLI: python -m nfl_elo.model.backtest
  totals/           points model for over/unders (offense/defense ratings in points)
    model.py        TotalsConfig, TotalsModel engine, prob_over (pushes), lean_probs (calibrated vs lines)
    weather.py      Open-Meteo kickoff forecasts (wind, temp, rain/snow chance), cached; failures -> no adjustment.
                    Recorded rain/snow for past games: td/data.weather_table (pbp weather text) — used only for rating
                    updates, never for pre-game projections (no leakage)
    service.py      weekly game + team totals, EV with pushes, team-total odds (Odds API / manual)
    backtest.py     RMSE vs closing totals, bet simulation at real O/U prices; CLI: python -m nfl_elo.totals.backtest
    ui.py           Streamlit helpers (cached model/backtest, kickoff lock, TD-model link)
  yards/            stat props (rush/rec/pass yds, receptions "recs", QB interceptions "ints"): model.py (volume × share ×
                    rate, empirical outcome ratios; negative binomial for NB_STATS=ints; QB_ONLY stats),
                    service.py (weekly projections, injury share redistribution, Odds API / manual lines),
                    backtest.py (calibration by percentile; CLI: python -m nfl_elo.yards.backtest), ui.py (cached fit)
  fantasy.py        PPR projections = sum of stat/TD model expectations (+ passing TDs, fumbles, 2-pt), per-position
                    scale and floor/ceiling fit on history; CLI backtest: python -m nfl_elo.fantasy; fantasy_ui.py caches
  data/espn_fantasy.py  ESPN weekly fantasy projections (public API), PPR computed from ESPN's projected stat line
  parlay.py         parlay leg builders (game_legs / td_leg / yard_leg) + price(): cross-game legs multiply; same-game
                    legs use a score simulation (sides/totals), td/sgp.py (TD legs) and measured yardage lifts
  bets.py           fake-money bet tracker: storage (data/bets.json), grading, parlays, Vegas vs model multipliers/payouts,
                    paper_summary, closing lines, CLV
  td/               anytime-TD model (separate from Elo)
    data.py         play-by-play -> per player-game usage + team-game totals (cached per season). pbp_table():
                    each season's pbp is downloaded once (only needed columns) and builds every derived table
                    (td_usage, td_team, td_first, weather, Elo eff); add new pbp-derived tables to _builders()
    model.py        team layer (log-link Poisson), player layer (non-negative identity-link Poisson), calibration
    service.py      weekly predictions: roster/injury handling, redistribution, D/ST, explain_row
    odds.py         The Odds API key (DEFAULT_API_KEY, ODDS_API_KEY overrides), shared fetch_props/fetch_report/
                    credit tracking for every per-event prop fetch, manual odds, de-vig, consensus
    sgp.py          same-game parlay pricing: game simulation + pair corrections + game-leg lifts
    backtest.py     out-of-sample evaluation + factor-importance study; CLI: python -m nfl_elo.td.backtest
    ui.py           Streamlit helpers for the TD pages (cached fit, settings, odds panel)
tests/              pytest (pure functions and fixtures; no network)
data/               cache/, overrides.json, snapshots.json, td_*.json, game_odds.json, *_odds.json (all gitignored)
```

## Development setup

- Python 3.11+. `pip install -r requirements.txt`
- Run the app: `streamlit run app.py`
- The first run needs network access to GitHub (nflverse releases). ESPN access is optional
  because every ESPN call has an nflverse fallback.

## Common commands

- Test: `pytest`
- Backtest: `python -m nfl_elo.model.backtest --seasons 2015-2025`
- Totals backtest: `python -m nfl_elo.totals.backtest --seasons 2020-2025` (RMSE ~13.21 vs Vegas 13.08)
- TD backtest: `python -m nfl_elo.td.backtest --train 2017-2023 --test 2024-2026` (log loss ~0.435)

## Conventions

- All adjustments are **home-perspective Elo points** (positive favors home). Spreads in
  `home_spread` use betting convention (negative means home favored). nflverse `spread_line` is
  the opposite sign (positive means home favored), so convert it with care.
- Team abbreviations follow nflverse (`LA` Rams, `LV`, `LAC`, `WAS`). Normalize anything else
  through `FRANCHISE` / `espn.norm_abbr`.
- New tunables go into `ModelConfig` (and into `ui.TUNABLES` if they should be user-facing).
  Keep them hashable through `ModelConfig.key()`, because the Streamlit model cache is keyed on it.
- Don't mutate the cached `EloModel` from UI code. `predict_games` deepcopies the model before
  it rolls into a new season.
- After changing model logic, run the backtest and compare log loss on 2020–2025 (default about
  0.6265; Vegas is about 0.607).
- Charts use the reference palette in `ui.py` (blue = model, orange = Vegas) with thin lines and
  hover tooltips.
- TD model: all player-layer weights must stay non-negative (identity-link Poisson), so each one can be shown
  as "expected TDs contributed". Check any new factor with `td.backtest.factor_importance`, and drop it if it
  doesn't improve the holdout.
