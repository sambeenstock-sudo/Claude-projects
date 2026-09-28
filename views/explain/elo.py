import streamlit as st

from nfl_elo import ui

cfg = globals().get("cfg") or ui.sidebar_config()

st.markdown(f"""
**Elo scale:** 25 Elo points ≈ 1 point of spread. Win probability = 1 / (1 + 10^(−diff/400)).

### 1. Team rating = preseason prior blended with this season
* **Preseason prior**: last season's final rating is pulled {cfg.regress_to_mean:.0%} of the way back
  to the league mean ({cfg.mean_elo:.0f}), then blended ({cfg.record_weight:.0%} weight) with last
  season's win % (itself regressed with {cfg.record_regress_games:.0f} phantom .500 games).
* **In-season form**: starts at the prior and moves after every game by
  K ({cfg.k:.0f}) × margin-of-victory multiplier × (result − expected). The MOV multiplier
  `ln(|MOV|+1) × 2.2 / (0.001 × Elo diff of winner + 2.2)` rewards blowouts but damps favourites'.
* **Blend**: rating = w × prior + (1 − w) × form, with w = {cfg.prior_games:g} / ({cfg.prior_games:g} + games played).
  After week 1 the prior still carries {cfg.prior_games / (cfg.prior_games + 1):.0%} of the weight;
  by week 8 it's {cfg.prior_games / (cfg.prior_games + 8):.0%}.

### 2. Per-game adjustments (never stored in the rating)
| Factor | Default |
|---|---|
| Home-field advantage (0 at neutral sites/international games) | {"re-estimated after every game: a running average of what home teams gained beyond the rating gap (half-life " + f"{cfg.hfa_halflife_games:.0f} games, starting at {cfg.hfa:.0f} Elo in 1999). It fell from ≈50 Elo (2 pts) before 2019 to ≈25-35 since 2020" if cfg.hfa_rolling else f"{cfg.hfa:.0f} Elo"} |
| Travel: away team, per 1,000 miles | {cfg.travel_per_1000mi:.0f} Elo |
| Coming off a bye (≥ 13 days) | +{cfg.bye_bonus:.0f} Elo |
| Short week (≤ 5 days) | −{cfg.short_week_penalty:.0f} Elo |
| Rest-day advantage (capped at 3 days) | {cfg.rest_per_day:.0f} Elo/day |
| Starting QB vs. the team's usual QB | {cfg.qb_scale:.0f} Elo per EPA/game |
| Passing efficiency edge (see 3b) | {cfg.eff_pass_w:.0f} Elo per EPA/play |
| Missing key players (see 4) | fitted on past injury reports |

### 3. Quarterbacks
Each QB has a value = exponentially-weighted average of his passing + rushing EPA per game
(~{cfg.qb_ewma_games:.0f}-game memory), shrunk toward replacement level for QBs with few games.
The team also tracks its *usual* QB value. When a different QB starts, the game gets
`QB scale × (starter value − usual value)`. If the listed starter is on the injury report,
the model charges `status multiplier × max(his value above replacement, {cfg.qb_injury_min_penalty:.0f} Elo)`.

### 3b. Play-by-play efficiency
Wins and margins are noisy, so the model also tracks each team's **EPA per play** from play-by-play:
offense and defense, passing and rushing, counting only plays where the win probability is between
10% and 90% (garbage time is dropped). Ratings are adjusted for the opponent, weighted toward recent games
(8-game half-life), and pulled 35% back to average each offseason. The game gets
`{cfg.eff_pass_w:.0f} × (home net passing EPA/play − away net passing EPA/play)` Elo. Rushing efficiency was tested and
adds nothing once passing is known (weight {cfg.eff_rush_w:.0f}).

### 4. Other missing key players
A player is *key* if his recent snap share ≥ {cfg.key_snap_share:.0%}. Each missing key player costs
`position weight × snap share × status multiplier` (Out {cfg.status_out:g}, Doubtful {cfg.status_doubtful:g},
Questionable {cfg.status_questionable:g}). Totals are capped per unit (OL, skill, front seven,
secondary, specialists), then multiplied by **{cfg.injury_scale:g}**, and capped at {cfg.non_qb_injury_cap:.0f} Elo per team.

The ×{cfg.injury_scale:g} scale was **fitted on history**: every official injury report since 2016 was replayed
against that week's snap shares, and the scale with the best backtest log loss was kept. The historical
penalties are part of the backtest, so its numbers include them.

### 4b. Key numbers (spread cover and push)
NFL games end on 3 and 7 far more often than a smooth bell curve says (and on 1, 2, 5, 9 less often).
Cover and push chances use a margin distribution fitted on 2008–2019 games: a normal curve around the model
margin (σ ≈ 13.6) re-weighted by how often each final margin really happens (3 ≈ 2.6×, 7 ≈ 1.9×).
That matters most around −3 and −7, where a half point changes the push chance a lot.

### 4c. Weather (tested, not used for the winner)
Wind, rain and snow shrink scoring, so they were tested as a "pull toward 50/50" on the win probability.
It made the 2020–2025 holdout worse, so weather only affects totals and props (see *Over/under explained*).

### 5. Vegas comparison
Moneylines are converted to implied probabilities and the vig is removed by normalizing both sides.
Without a moneyline, the spread is converted with a normal distribution (σ = {cfg.spread_sd} points).
**Edge** = model probability − Vegas probability; **EV** = expected profit per $100 at the posted price.

### Data
* Schedules, results, rest days, starting QBs, snap counts and historical closing lines: **nflverse**.
* Live lines and injuries: **ESPN** public endpoints, falling back to nflverse's lines and the official
  NFL injury report when ESPN can't be reached.

Defaults were tuned by minimizing log loss on 2008–2019 and checked on 2020–2025:

| 2020–2025 log loss | |
|---|---|
| Elo only (earlier version) | 0.6285 |
| + play-by-play efficiency | 0.6280 |
| + fitted injury history | 0.6265 |
| + rolling home-field advantage (2008–19 unchanged) | 0.6234 |
| + travel 0, QB value 16 (chosen on 2008–19) | **0.6217** |
| Vegas closing line | 0.6070 |

Spread cover/push with key numbers: 3-way log loss 0.7739 → 0.7696 vs a plain bell curve.
""")
