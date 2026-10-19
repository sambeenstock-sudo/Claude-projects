# Team model experiments (October 2026)

Seven ideas for the team model (home margin and game total), each tested the same way:

- **Train** 2016-17 to 2022-23, **tune** settings on 2023-24, **test** on 2024-25 + 2025-26 (2,643 games no setting
  was chosen on), plus the 710 games of Jan-Jun 2026 that have a reliable Vegas closing line.
- Metrics: margin RMSE, total RMSE, win log loss (normal margin), Gaussian log-likelihood of the margin (NLL: rewards
  right-sized uncertainty). Lower is better for all.
- An idea is kept only if it helps on the tuning season **and** the test seasons.

## Results

| # | Idea | Tuning 2023-24 (margin / total / log loss) | Test 2024-26 (margin / total / log loss) | Verdict |
|---|---|---|---|---|
| — | Original model | 14.150 / 18.625 / 0.6060 | 14.237 / 18.714 / 0.5987 | |
| 4 | League scoring/pace averages from regular-season games only | 14.161 / 18.608 / 0.6065 | 14.239 / 18.683 / 0.5986 | **kept** (small, totals) |
| 4 | Faster league averages (half-life 100 / 50 / 25 / 12 games) | best 18.578 total at 100 | totals worse (18.75+) | dropped |
| 4 | League scoring trend, early-season inputs | ≈ | ≈ or worse | dropped |
| 3 | Shooting luck: ratings re-built on scores with 3-pointers at the league rate (added alongside) | 14.151 / 18.542 / 0.6064 | 14.182 / 18.664 / 0.5963 | **kept** |
| 6 | Season stakes (win % so far, season progress), margin model only | 14.130 / 18.542 / 0.6051 | 14.183 / 18.664 / 0.5960 | **kept** |
| 6 | Altitude, team-specific home edge, playoff flag | ≈ or worse | ≈ or worse | dropped |
| 5 | Game-specific margin SD (fit on 2023-24 or shaped on 2016-23) | — | NLL 4.0750 → 4.0750 / 4.0780 | dropped |
| 1 | **Player ratings → lineup strength** | **14.036 / 18.384 / 0.5946** | **14.124 / 18.573 / 0.5919** | **kept** |
| 2 | Roster continuity (share of minutes from last season's roster) | worse on 2023-24 (alone and with #1) | slightly better | dropped |
| 7 | Knowing tonight's lineups vs only the previous game's | — | 14.124 / 0.5919 vs 14.374 / 0.6050 | **live injury feed added** |

Final model vs the original on the test seasons (paired bootstrap, 2,643 games, 95% intervals all exclude zero):
margin RMSE 14.237 → 14.124, total RMSE 18.714 → 18.573, win log loss 0.5987 → 0.5919. On the 2026 games with closing
lines the gap to Vegas shrank: margin RMSE 14.83 → 14.70 (Vegas 14.33), log loss 0.5665 → 0.5593 (Vegas 0.5386).

## Notes

- **Early-season totals.** In the first 10 games of 2024-25 and 2025-26 actual totals ran 3-9 points above the model.
  The size and sign of that gap change from season to season (+10 in 2018-19, −6.6 in 2021-22: rule and ball changes),
  so no input built from past seasons fixes it. Early in a season, trust Vegas's totals over the model's.
- **Player ratings** (models/player_ratings.py): minutes-weighted, recency-weighted game score and plus-minus per
  minute, carried across seasons (80%) and teams, shrunk toward a fringe-player level (400 minutes). Half-life and
  shrinkage settings barely mattered on 2023-24 (all within noise), so the first-guess values stayed.
- **Who plays** is the most valuable input: the model without tonight's lineups (only the previous game's) loses more
  than all the other improvements add. Hence ESPN's injury report feeds the expected lineups (Out / Doubtful /
  suspended removed), plus the manual list. ESPN's report itself can't be backtested (no history).
- Roster continuity, altitude and home-edge ideas sounded sensible but didn't survive the tuning season.
