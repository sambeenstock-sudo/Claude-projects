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
  data/stats.py      # nflverse weekly stats, PPR scoring, season totals, week-1 rosters
  features.py        # FEATURES list + build_dataset() (features from <= t-1, label from t)
  pipeline.py        # build_historical_dataset() (cached), build_prediction_rows()
  model.py           # LeagueWinnerModel: logistic + bagged LightGBM average
  backtest.py        # walk_forward(), summarize() with bootstrap CIs, baselines
scripts/run_backtest.py     # writes reports/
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
- Backtest: `python scripts/run_backtest.py [--refresh]`
- Predict: `python scripts/predict_season.py --season 2026 --adp <FantasyPros ADP csv>`

## Conventions

- **No leakage:** features for season t may use only ADP, stats through t-1, bio/draft data, and
  early-season rosters. `tests/test_data_integrity.py::test_no_future_leakage` enforces this. Keep
  it passing when adding features, and add new features to `FEATURES` in `features.py`.
- **No tuning on backtest seasons:** model hyperparameters in `model.py` are fixed up front. Any tuning
  must happen inside each walk-forward training window (nested), or the reported results become
  optimistic.
- Report lift versus the ADP-order baseline with bootstrap CIs, not single numbers.
