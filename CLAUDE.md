# CLAUDE.md

Guidance for AI assistants and contributors working in this repository.

## Project overview

A Python project that predicts fantasy football "league winners": players drafted at positional ADP rank
24+ who finish top 12 at their position (season-total full PPR). It includes a walk-forward backtest on
2015–2024 historical drafts. See README.md for the method and current results.

## Repository structure

```
src/leaguewinner/
  config.py          # constants: thresholds (TOP_N, ADP bands), data URLs, paths
  data/download.py   # cached HTTP downloads into data/raw/
  data/adp.py        # FantasyPros ADP CSV parser (repairs malformed rows)
  data/ids.py        # ADP name -> nflverse gsis_id matching
  data/stats.py      # nflverse weekly stats, PPR scoring, season totals, early-season rosters,
                     #   norm_team() (team-code normalization: always apply to new sources)
  data/extra.py      # depth charts, snap counts, Vegas lines/coaches, combine, college production
  features.py        # FEATURES list, Extras, build_dataset() (features from <= t-1, label from t)
  pipeline.py        # build_historical_dataset() (cached per ADP_SOURCE), build_prediction_rows()
  model.py           # LeagueWinnerModel: logit + GBM classifier + points-over-slot regression,
                     #   nested leave-one-season-out tuning
  backtest.py        # walk_forward(), summarize(), tier_eval() (equal-cost), baselines
  simulate.py        # 12-team draft + season simulation, draft policies, walk-forward policy pick
  sleeper/           # in-season Sleeper league assistant: client (read-only API, cached),
                     #   scoring (league scoring -> nflverse stats), values (dynasty + ROS),
                     #   league (rosters, picks, lineups, status), advice (trades, waivers), report
scripts/run_backtest.py     # writes reports/ (incl. BACKTEST.md)
scripts/sleeper_report.py   # league advice page -> reports/league/<id>.html (gitignored)
scripts/predict_season.py   # score an upcoming season's ADP CSV
tests/                      # parser/ID unit tests + real-data integrity and no-leakage tests
reports/                    # committed backtest outputs
data/raw/                   # download cache (gitignored)
```

## Development setup

- Python >= 3.10. Install with `pip install -e ".[dev]"`.
- The first run downloads about 150 MB from github.com / raw.githubusercontent.com (nflverse releases and
  the ADP mirror) and caches it as parquet under `data/raw/`.
- `data/raw/dataset.parquet` caches the modelling table. Pass `--refresh` to `run_backtest.py` (or
  delete the file) after changing data or feature code.

## Common commands

- Test: `pytest` (about 30s; uses real cached data)
- Backtest: `python scripts/run_backtest.py [--refresh] [--sims 0] [--no-tune]` (about 2 min)
- ADP source: `ADP_SOURCE=fantasypros` (default) or `ffc` (needs fantasyfootballcalculator.com)
- Predict: `python scripts/predict_season.py --season 2026 --adp <FantasyPros ADP csv>`
- League advice: `python scripts/sleeper_report.py --username <name> --league <id>` (needs api.sleeper.app)

## Conventions

- **No leakage:** features for season t may use only ADP, stats through t-1, bio/draft data, and
  early-season rosters. `tests/test_data_integrity.py::test_no_future_leakage` enforces this. Keep
  it passing when adding features, and add new features to `FEATURES` in `features.py`.
- **No tuning on backtest seasons:** hyperparameters are chosen by nested CV inside each walk-forward
  training window (`LeagueWinnerModel._tune`). Draft policies are likewise chosen only from
  simulations of earlier seasons (`simulate.add_selected_policy`). Never pick models, features or
  policies by looking at test-season results without saying so.
- **Team codes:** sources disagree (OAK/LV, SD/LAC, STL/LA, ARZ...). Run every new team column through
  `norm_team()`.
- Report lift versus the ADP-order baseline with bootstrap CIs, not single numbers.
