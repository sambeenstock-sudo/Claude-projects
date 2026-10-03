# CLAUDE.md

Guidance for AI assistants and contributors working in this repository.

## Project overview

An NFL game-prediction app built on an Elo model, with a Streamlit UI that compares model
probabilities to Vegas implied odds. See README.md for the feature list and model description.

## Repository structure

```
app.py              Streamlit entrypoint; NFL / College sport switch (segmented control) over a hidden st.navigation and a
                    custom sidebar menu of st.page_link per sport (Best bets home, Games, Players, Betting, Model &
                    research); the bet tracker page is shared and keeps the current sport; injects GLOBAL_CSS, makes
                    blank table cells show "—", creates the ordered sidebar slots
.streamlit/config.toml  theme: model blue primary, light + dark palettes
views/              one module per page (best_bets = home, this_week, model_vs_vegas, totals, alt_lines, futures, td_*,
                    yardage, fantasy, bet_tracker, odds_hub = odds refresh + budget + arbs/middles + data status,
                    scorecard, power_ratings, team_stats, injuries, backtest, how_it_works); views/explain/*.py are the
                    explainer sections run by how_it_works (runpy, only the chosen one); views/cfb/ = college pages
                    (picks = college home, week, ratings, backtest, how)
nfl_elo/
  config.py         ModelConfig (frozen dataclass) holds every tunable constant; ELO_PER_POINT = 25
  odds.py           American odds <-> prob, de-vig, spread <-> prob, EV, Kelly
  snapshots.py      locks each game's model + line at kickoff (data/snapshots.json)
  ui/               Streamlit-only helpers, re-exported as `ui.<name>` by ui/__init__.py:
    data.py         cached loaders, data_version (per result) / fit_version (per finished week) / inputs_stamp (odds,
                    manual prices, overrides, kickoffs: key for page caches), week_table(), injury_notes, week_weather,
                    line_moves, recent_values (sparklines)
    design.py       palette, GLOBAL_CSS, page_header (title + Settings/How-it-works popovers), metric_cards, chips,
                    table() (Styler formats, shading, core columns + "All columns", row selection), odds_board_html,
                    game_header_html + game_badges + confidence, line_move_chip, team colors/logos, odds_editor
    sidebar.py      init_sidebar slots (week / settings / slip), sidebar_config, season_week_picker, data_status,
                    parlay slip + parlay_popover, week_game_legs
  cfb/              college football (FBS vs FBS only), CollegeFootballData API (1,000 calls/month free):
    data.py         CFBD client (key, usage in data/cfbd_usage.json), games/schedule (week_key: postseason after the
                    last regular week), lines -> consensus_lines (median, broken moneylines dropped), talent, returning,
                    advanced (PPA, plays); past seasons cached a year, the current season CURRENT_TTL hours
    elo.py          CFBConfig + CFBElo (preseason talent/returning, early-season K, capped MOV, rolling HFA, PPA EWMA);
                    ELO_PER_POINT 23.5
    totals.py       points model (offense/defense/pace) and over_probs
    service.py      build (margin model + spread shrink fit on TRAIN), vegas_prob (spread fallback), week_table +
                    attach_picks (SU / ATS / O/U / ML picks, MODEL_WEIGHT blend, kickoff lock in data/cfb_snapshots.json),
                    backtest_frame
    ui.py           cached data/models, week picker, legs (parlay/tracker, game ids "cfb_<id>"), grading_schedule (the
                    tracker grades college bets with it), team colors/logos
  blend.py          prop edges use w·model + (1−w)·book; w re-fit on graded pre-kickoff prices (scorecard), data/blend_fit.json
  teasers.py        teaser legs (margin model at the teased number, model- and market-centered) and pricing
  scheduled.py      scheduled odds refresh + model lock CLI (scripts/refresh_odds.bat, scripts/install_windows_tasks.ps1)
  best_bets.py      every priced bet of the week (games, team totals, TD, stat props) + alerts for new +EV bets;
                    roles() = depth role / starting caliber from projected touches; categorize() = the page's five tabs
                    and their exclusions (7+ point dogs, unders on low totals, non-starters)
  arbs.py           arbitrage and middles from per-book prices (oddsapi store "books", yardage store rows)
  halves.py         1H / 1Q model: linear in full-game margin/total + empirical residuals; CLI: python -m nfl_elo.halves
  futures.py        season Monte Carlo (hot Elo updates, strength noise, 7-team playoffs) + picture(): odds if a team
                    wins / loses its next game and each game's league-wide playoff swing
  scorecard.py      this season's grading (SU / ATS / O/U, log loss, line moved toward model, TD + stat-prop leans)
  team_stats.py     season team stats from the pbp "teamstats" table
  data/
    cache.py        on-disk parquet/json TTL cache in data/cache/ (stale copy served if a fetch fails);
                    cached_pickle(name, key, loader, code=(...)) keeps fitted models on disk keyed by the version plus a
                    hash of only the listed source files; fits key on fit_version (weekly), frames on data_version;
                    cleanup_obsolete() removes superseded caches (OBSOLETE prefixes)
    nflverse.py     schedules, QB game EPA, snap counts, injury reports; FRANCHISE + STADIUMS maps
    espn.py         ESPN scoreboard/odds/injuries with defensive parsers (two odds formats)
    sgo.py          SportsGameOdds (primary odds source): one /events call per refresh (billed per event, 2,500/month
                    free), converted to The Odds API event shape and fed to the existing parsers; consensus price
                    ("Consensus" book) when the free plan omits per-book prices; refresh_week writes every store
    oddsapi.py      The Odds API game lines (h2h/spreads/totals, 3 credits per call), median consensus, data/game_odds.json
                    (also per-book "books", best_*_ml, open_* opening line, h1_/q1_ period lines); line_history.json keeps
                    every refresh's consensus line; vegas_lines priority: fresh stored lines (<24h) > ESPN > stale > nflverse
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
  yards/            stat props: model.py STATS (BASE = volume × share × rate: rush, rec, pass, recs, ints, ratt, patt, comp,
                    ptd; derived: rr = rush+rec "parts", lrec/lrush = "longest" via longest_expected and fit.gain_cdf);
                    empirical outcome ratios; negative binomial for NB_STATS; QB_ONLY stats; hist_col() for sparklines,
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
                    (td_usage, td_team, td_first, weather, Elo eff, gains, quarters, teamstats); add new pbp-derived
                    tables to _builders() and any new columns to EXTRA_COLS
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

- Test: `pytest` (tests/test_pages.py renders every page with Streamlit AppTest when the local data cache exists;
  `pytest -m pages` runs just those)
- Backtest: `python -m nfl_elo.model.backtest --seasons 2015-2025`
- Totals backtest: `python -m nfl_elo.totals.backtest --seasons 2020-2025` (RMSE ~13.21 vs Vegas 13.08)
- TD backtest: `python -m nfl_elo.td.backtest --train 2017-2023 --test 2024-2026` (log loss ~0.435)
- College: tuned on 2014-2021, checked on 2022-2025 (views/cfb/backtest.py): ~70.8% straight up, log loss 0.551 vs
  Vegas 0.520, ATS/O-U about 50%. Re-tune with the same split after changing nfl_elo/cfb logic.
- Stat props backtest: `python -m nfl_elo.yards.backtest`; halves: `python -m nfl_elo.halves`

## Conventions

- All adjustments are **home-perspective Elo points** (positive favors home). Spreads in
  `home_spread` use betting convention (negative means home favored). nflverse `spread_line` is
  the opposite sign (positive means home favored), so convert it with care.
- Team abbreviations follow nflverse (`LA` Rams, `LV`, `LAC`, `WAS`). Normalize anything else
  through `FRANCHISE` / `espn.norm_abbr`.
- New tunables go into `ModelConfig` (and into `ui.TUNABLES` if they should be user-facing).
  Keep them hashable through `ModelConfig.key()`, because the Streamlit model cache is keyed on it.
- Home field is `EloModel.hfa`, re-estimated from results when `cfg.hfa_rolling` (cfg.hfa is only the 1999 start);
  anything that needs the current home-field value (e.g. the season sim) should read `model.hfa`.
- Expensive per-week computations (td_week, totals_week, yards week_projections) are `st.cache_data`-wrapped and keyed
  on `ui.inputs_stamp(season, week)`; anything new that reads a data/*.json store should be added to INPUT_FILES.
- Snapshot stores (snapshots.py) are rewritten only when a saved value changes; seasons older than KEEP_SEASONS are pruned.
- Don't mutate the cached `EloModel` from UI code. `predict_games` deepcopies the model before
  it rolls into a new season.
- After changing model logic, run the backtest and compare log loss on 2020–2025 (default about
  0.6217; Vegas is about 0.607). Choose new defaults on 2008–2019 (the "train" seasons) and only confirm on 2020–25.
- Charts use the reference palette in `ui/design.py` (blue = model, orange = Vegas) with thin lines and
  hover tooltips. Semantic colors: GOOD_COLOR green = good for the bettor, BAD_COLOR red, WARN_COLOR amber.
- Pages follow one template: `ui.sidebar_config()`, `ui.season_week_picker()`, `ui.page_header(title, sub, how=...,
  settings=True)` (page options go in the returned popover, not the sidebar), `ui.metric_cards([...])`, then content.
  Tables go through `ui.table()` (pass `core=` to hide secondary columns, `select=True` for clickable rows). No emoji in
  titles; nav icons are `:material/...:`.
- New stat props: add to `yards.model.STATS` (+ MIN_LINE_EXP, RAIN/SNOW_EFFECT for BASE stats), `yards.service.API_MARKETS`,
  `data.sgo.ODD_IDS`/`YARD_STATS`, `bets.YARD_MARKETS`/`SD`, `parlay.YARD_MARKETS`, `arbs.PROP_SD`; then run
  `python -m nfl_elo.yards.backtest` and check the median / 10-90% calibration.
- TD model: all player-layer weights must stay non-negative (identity-link Poisson), so each one can be shown
  as "expected TDs contributed". Check any new factor with `td.backtest.factor_importance`, and drop it if it
  doesn't improve the holdout.
