# League-winner model (fantasy football)

Predicts which **late-drafted** players are most likely to become league winners: players drafted at
**positional ADP rank 24 or later** (e.g. RB24+, WR24+) who finish **top 12 at their position in
season-total full-PPR points**. Backtested walk-forward on 10 seasons of historical drafts.

## Approach

- **Unit:** one row per (player, season) in the draft market. The evaluated candidates are positional ADP
  ranks 24–60 at QB/RB/WR/TE (about 34 per position per season). About 6% of them become league winners,
  roughly 2 per position per year.
- **Label:** season-total regular-season PPR ≥ the 12th-best total at the player's ADP position.
- **Features** (all known before week 1; a test enforces this):
  - draft market: ADP, positional ADP rank, how much sites disagree
  - age, experience, draft capital
  - last season's production and usage: PPR/game, target/carry/air-yards share, WOPR, efficiency (EPA)
  - in-season role growth: second-half vs first-half PPR/game and opportunity
  - career-best PPR/game
  - team change
  - **vacated targets and carries** on the player's week-1 team
  - QB change
  - **same-team, same-position competition as priced by ADP** (how many teammates are drafted ahead,
    and their age)
- **Model:** the average of an L2-regularized logistic regression and a seed-bagged shallow LightGBM.
  Hyperparameters were fixed up front, not tuned on the backtest years.
- **Backtest:** walk-forward. To score season *Y*, train only on seasons before *Y*, then predict 2017–2024.
  The model trains on positional ranks 13–72, for more positive examples, and is evaluated on 24–60.
- **Baselines:** ADP order (the earliest-drafted late player first), last season's PPR/game, and random.

## Data

- **ADP:** FantasyPros consensus overall ADP 2015–2024, from a GitHub mirror
  (`jughkoop/fantasy-football-adps`, pinned commit). The files are partly malformed: split apostrophe
  names, and letters shifted into the Team column. The parser repairs both; see `data/adp.py` and
  `data/ids.py`. Over 97% of QB/RB/WR/TE in range are matched to nflverse IDs, including every RB and WR
  in the evaluation band.
- **Stats, players, rosters:** [nflverse](https://github.com/nflverse/nflverse-data) release files.
- Stale ADP listings of players who were on no NFL roster in weeks 1–4 (e.g. Tom Brady in 2023 drafts)
  are excluded from training and evaluation.

All downloads are cached under `data/raw/` (gitignored).

## Results (out-of-sample, 2017–2024, 32 season×position groups)

| Method | Hits in top-3/pos | Precision@3 | Hits in top-5/pos | Mean avg. precision |
|---|---|---|---|---|
| **Model** | **16** | **16.7%** | 21 | **0.337** |
| Logistic only | 17 | 17.7% | 20 | 0.352 |
| ADP order | 12 | 12.5% | 22 | 0.256 |
| Last-year PPR/game | 8 | 8.3% | 13 | 0.196 |
| Random | 4 | 4.2% | 12 | 0.169 |

![precision at k](reports/precision_at_k.png)

**Reading the results honestly:**
- The model's **#1 pick per position per year hit 25% of the time, vs 16% for ADP order**. Its edge is
  concentrated in its top 1–3 picks. By the top 4–5 it is no better than ADP order.
- Versus ADP: +4 league winners at top-3 (95% bootstrap CI −1 to +9) and an average-precision gain of
  +0.08 (CI −0.003 to +0.18). The edge is consistent with being real, but with ~70 league winners in
  the test set it is **not statistically conclusive**.
- ADP is a strong baseline: the market already prices most of the signal. Naive "last year's
  production" does much worse than ADP.
- Probabilities are reasonably calibrated (Brier 0.058), except in the top bin: it predicts about 20%,
  and about 12% happened.
- The top features are positional ADP rank, team vacated carries, second-half PPR/game last season,
  ADP, career-best PPR/game, and ADP disagreement between sites (`reports/feature_importance.csv`).

## Usage

```bash
pip install -e ".[dev]"
python scripts/run_backtest.py            # walk-forward backtest -> reports/
python scripts/predict_season.py --season 2026 --adp FantasyPros_2026_Overall_ADP_Rankings.csv
pytest                                    # parsing, scoring, labels, and no-leakage tests
```

`predict_season.py` takes a FantasyPros "Overall ADP Rankings" CSV export for the upcoming season. It
trains on all historical seasons and writes `reports/predictions_<season>.csv`.

## Reports (`reports/`)

- `backtest_summary.csv`: pooled metrics with bootstrap CIs
- `backtest_by_season.csv`: top-3 hits by season
- `model_top3_picks_by_season.csv`: the model's picks each year and how they finished
- `league_winners_and_model_rank.csv`: every actual league winner and where the model ranked them
- `calibration.csv`, `feature_importance.csv`, `backtest_predictions.csv`, `precision_at_k.png`

## Known limitations / next steps

- The ADP is a multi-site consensus, not PPR-specific, and the Team column in the source files is stale.
  A PPR-specific ADP feed (e.g. Fantasy Football Calculator, which this environment can't reach) would
  be an upgrade.
- No 2025 ADP in the mirror, so 2025 is not backtested yet. nflverse 2025 stats are already available
  for 2026 predictions.
- Ideas: depth-chart and injury data, offensive coordinator changes, Vegas win totals and implied team
  points, and rookie college production / NFL Combine metrics.
