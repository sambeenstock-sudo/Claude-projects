import streamlit as st

from nfl_elo import ui

cfg = ui.sidebar_config()

st.title("📖 How the model works")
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
| Home-field advantage (0 at neutral sites/international games) | {cfg.hfa:.0f} Elo |
| Travel: away team, per 1,000 miles | {cfg.travel_per_1000mi:.0f} Elo |
| Coming off a bye (≥ 13 days) | +{cfg.bye_bonus:.0f} Elo |
| Short week (≤ 5 days) | −{cfg.short_week_penalty:.0f} Elo |
| Rest-day advantage (capped at 3 days) | {cfg.rest_per_day:.0f} Elo/day |
| Starting QB vs. the team's usual QB | {cfg.qb_scale:.0f} Elo per EPA/game |

### 3. Quarterbacks
Each QB has a value = exponentially-weighted average of his passing + rushing EPA per game
(~{cfg.qb_ewma_games:.0f}-game memory), shrunk toward replacement level for QBs with few games.
The team also tracks its *usual* QB value. When a different QB starts, the game gets
`QB scale × (starter value − usual value)`. If the listed starter is on the injury report,
the model charges `status multiplier × max(his value above replacement, {cfg.qb_injury_min_penalty:.0f} Elo)`.

### 4. Other missing key players
A player is *key* if his recent snap share ≥ {cfg.key_snap_share:.0%}. Each missing key player costs
`position weight × snap share × status multiplier` (Out {cfg.status_out:g}, Doubtful {cfg.status_doubtful:g},
Questionable {cfg.status_questionable:g}). Totals are capped per unit (OL, skill, front seven,
secondary, specialists) and at {cfg.non_qb_injury_cap:.0f} Elo per team.

### 5. Vegas comparison
Moneylines are converted to implied probabilities and the vig is removed by normalizing both sides.
Without a moneyline, the spread is converted with a normal distribution (σ = {cfg.spread_sd} points).
**Edge** = model probability − Vegas probability; **EV** = expected profit per $100 at the posted price.

### Data
* Schedules, results, rest days, starting QBs, snap counts and historical closing lines: **nflverse**.
* Live lines and injuries: **ESPN** public endpoints, falling back to nflverse's lines and the official
  NFL injury report when ESPN can't be reached.

Defaults were tuned by minimizing log loss on 2008–2019 and checked on 2020–2025.
""")
