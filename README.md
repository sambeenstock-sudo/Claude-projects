# League-winner model (fantasy football)

Predicts which **late-drafted** players are most likely to become league winners: players drafted at
**positional ADP rank 24 or later** (e.g. RB24+, WR24+) who finish **top 12 at their position in
season-total full-PPR points**. Backtested walk-forward on 2015–2024 drafts, both as a ranking problem and
as full simulated drafts.

## Approach

- **Unit:** one row per (player, season) in the draft market. The evaluated candidates are positional ADP
  ranks 24–60 at QB/RB/WR/TE. About 7% of them become league winners, roughly 2 per position per year.
- **Model:** three components, averaged:
  - `logit`: a regularized logistic regression on the yes/no label (top 12 or not).
  - `gbm`: a seed-bagged shallow LightGBM classifier on the same label.
  - `reg`: **points above draft slot**. The target is season PPR minus what the player's ADP slot
    historically scores (an isotonic curve per position). It trains on *every* drafted player, not just
    the ~7% who became league winners. Predicted points become P(top 12) through a per-position error
    model whose spread comes from out-of-fold residuals.
- **Nested tuning:** each component's hyperparameters are picked by leave-one-season-out CV *inside*
  each training window. I also tried learning which components to average, but the choice swung from
  year to year, so the default is a fixed equal average (`select_ensemble=True` enables it).
- **Features** (all known before week 1; `test_no_future_leakage` enforces this):
  - **Draft market:** ADP, positional rank, how much sites disagree.
  - **Bio:** age, experience, draft capital.
  - **Athletic and college profile:** combine size and speed score, plus college dominator (share of
    team yards and TDs) and age in the final college season, from cfbfastR play-level data.
  - **Last season:** PPR/game, usage shares, snap share, efficiency (EPA), second-half role growth, and
    career-best PPR/game.
  - **Team context:** vacated targets and carries, QB change, head-coach change, prior pass rate, and
    **week-1 Vegas implied team points**.
  - **Role and injury upside:** **week-1 depth-chart rank**, plus the same-position teammate drafted
    just ahead: how far ahead (ADP gap), his age, his games missed over the last 2 years, and his
    prior PPR/game.
- **Backtest:** walk-forward. To score season *Y*, train only on seasons before *Y*, then predict 2017–2024.

## Data

- **ADP:** FantasyPros consensus overall ADP 2015–2024, from a GitHub mirror
  (`jughkoop/fantasy-football-adps`, pinned commit). The parser repairs malformed rows (split
  apostrophes, letters shifted into the Team column).
  - A **Fantasy Football Calculator** loader (PPR-specific ADP, 2010+) is included: set `ADP_SOURCE=ffc`.
  - That host is blocked in the cloud environment this was built in, so the loader is written against
    FFC's documented format but untested against the live API.
- **nflverse:** weekly stats, players, weekly rosters, depth charts, snap counts, schedules (Vegas lines and
  coaches), combine, and draft picks.
- **College:** `sportsdataverse/cfbfastR-data` play-level player stats (2014+).
- **Team codes:** normalized across sources (OAK→LV, SD→LAC, STL→LA, and 2015's ARZ/BLT/CLV/HST/SL).
- **Stale listings:** ADP entries for players who were on no NFL roster in weeks 1–4 (e.g. Tom Brady in
  2023 drafts) are excluded.

## Results (out-of-sample, 2017–2024, 32 season×position groups, 71 league winners)

**Ranking the late-round pool** (top-k per position per season):

| Method | Hits@1 | Hits@3 | vs ADP @3 (95% CI) | Mean avg. precision |
|---|---|---|---|---|
| **Ensemble** | 8 | 16 | +4 (−1, +10) | 0.310 |
| Points-over-slot regression | 7 | **19** | **+7 (0, +14)** | 0.318 |
| Logistic | **9** | 15 | +3 (−3, +8) | **0.322** |
| ADP order | 5 | 12 | — | 0.256 |
| Last-year PPR/game | 1 | 7 | −5 | 0.187 |
| Random (expected) | 2.1 | 6.2 | −5.8 | 0.165 |

**Equal-cost picking:** within each ADP tier (24–36, 37–48, 49–60) every method picks one player per
position, so no method can win by taking pricier or cheaper players. The model found 12 league winners
in 93 picks; ADP order found 7 (+5, CI −1 to +12). Its picks also averaged 117 vs 97 PPR.

**Full draft simulation** (12 teams, 15 rounds, 300 drafts per season; the test team's policy applies
from round 8):

| Test team's late-round policy | Title rate | Playoff rate |
|---|---|---|
| Drafts like everyone else (noisy ADP) | 7.1% | 31% |
| Disciplined best-available by ADP | **11.4%** | 42% |
| Model as tiebreaker among 3 best-ADP available | 11.0% | 42% |
| Model, reaching up to 30 picks | 9.6% | 40% |
| Model policy chosen walk-forward | 10.1% | 43% |

![precision at k](reports/precision_at_k.png)

### What the evidence says

1. **The model ranks late-round players better than ADP does.** This holds for its top picks, for
   average precision, and in the equal-cost test. Individual comparisons are borderline significant,
   because there are only about 70 league winners to test on.
2. **Predicting points above draft slot is the most useful change.** Across every ablation
   (`reports/ablation.csv`) the regression component is the best top-3 picker (18–19 hits vs 13–16).
3. **The new features and nested tuning did not measurably help.** Ablations land within about ±2 hits of
   each other, which is noise at this sample size. Week-1 depth-chart rank did become the
   second-most-important feature, after positional ADP rank.
4. **In a full draft, most of the edge comes from discipline, not the model.** Every policy that sticks
   to value beats a typical drafter by 3–4 points of title odds. Using the model as a tiebreaker among
   similarly priced players matches pure best-available-by-ADP but doesn't beat it. Reaching for
   high-probability players is worse.
   - Practical use: **draft by value, and use the model to break ties among players at about the same
     ADP**, not to justify reaches.

## Usage

```bash
pip install -e ".[dev]"
python scripts/run_backtest.py            # walk-forward backtest + draft simulation -> reports/
python scripts/run_backtest.py --sims 0   # skip the simulation (faster)
python scripts/predict_season.py --season 2026 --adp FantasyPros_2026_Overall_ADP_Rankings.csv
ADP_SOURCE=ffc python scripts/run_backtest.py --refresh   # PPR ADP 2010+ (needs fantasyfootballcalculator.com)
pytest
```

## Reports (`reports/`)

- `BACKTEST.md`: everything below in one readable file
- `backtest_summary.csv`, `tier_equal_cost.csv`, `backtest_by_season.csv`
- `draft_simulation.csv`, `draft_simulation_selected_policy.csv`
- `ablation.csv`: original vs new features, fixed vs tuned hyperparameters
- `model_top3_picks_by_season.csv`, `league_winners_and_model_rank.csv`, `backtest_predictions.csv`
- `calibration.csv`, `feature_importance.csv`, `chosen_hyperparameters.csv`, `precision_at_k.png`

## Sleeper league assistant (in-season)

`python scripts/sleeper_report.py --username <you> --league <league id>` reads a Sleeper league through
Sleeper's public, read-only API (no password) and writes `reports/league/<id>.html` (gitignored). The
report covers:

- **your team:** record, contender/rebuilder status, positional strength vs league average, best
  assets and picks
- **trade ideas:** deals that help both teams by their own goals (contenders gain points now,
  rebuilders gain future value), are within 15% on consensus value, and are spread across partners
- **waiver adds** with drop suggestions, and the easiest drops on your roster
- **a league table:** every team's status, rest-of-season and dynasty ranks, core age, weak and
  strong positions

Values come from DynastyProcess / FantasyPros consensus dynasty values (superflex values in 2-QB
leagues) plus rest-of-season projections. The projections apply your league's scoring to this
season's nflverse stats. Code lives in `src/leaguewinner/sleeper/`.

## Not done / blocked

- **More ADP seasons, PPR-specific ADP, best-ball (Underdog) ADP, and ADP movement during August.**
  - FFC is blocked by this environment's network policy. Allowing `fantasyfootballcalculator.com` and
    running with `ADP_SOURCE=ffc` adds 2010–2014 and 2025.
  - No public historical Underdog or ADP-movement data was found.
- **Offensive coordinator changes:** no public structured source was found; only head-coach changes
  are used.
- **Preseason win totals:** the public dataset found ends in 2022, so week-1 implied points are used
  instead.
