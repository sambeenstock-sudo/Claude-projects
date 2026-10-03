import streamlit as st

from nfl_elo import ui
from nfl_elo.cfb import elo as ce
from nfl_elo.cfb import service as svc
from nfl_elo.cfb import totals as ct
from nfl_elo.cfb import ui as cu

sched, season, wk = cu.sidebar()
ui.page_header("How the college model works", "FBS-vs-FBS games only, data from CollegeFootballData.")
c, t = ce.CFBConfig(), ct.CFBTotalsConfig()
m = cu.get_models()
st.markdown(f"""
### Data
CollegeFootballData.com: every FBS game since {svc.cd.FIRST_SEASON} (scores, venues, neutral sites), betting lines
from several books since {svc.cd.FIRST_LINES} (the app uses the median across books), the recruiting talent composite,
returning production, and per-game efficiency (expected points added per play, plays run). Past seasons are downloaded
once; the current season refreshes every {svc.cd.CURRENT_TTL:g} hours (3 API calls) or with the refresh button on Best
picks. The free plan allows 1,000 calls a month.

### Win probabilities: college Elo
| Piece | Setting |
|---|---|
| Rating scale | 1500 = average FBS team, {ce.ELO_PER_POINT:g} Elo ≈ 1 point (fit on {svc.TRAIN[0]}-{svc.TRAIN[1]}) |
| Preseason: pull toward average | {c.regress:.0%} of last season's distance from 1500 |
| Preseason: roster talent | {c.talent_w:.0f} Elo per standard deviation of the 247 talent composite |
| Preseason: returning production | {c.returning_w:.0f} Elo per 100% of last year's offensive PPA returning (vs 50%) |
| In-season K | {c.k:.0f}, ×{1 + c.k_early:.0f} for a team's first games (fades over ~{c.k_early_games:.0f} games) |
| Margin of victory | log(margin + 1), capped at {c.mov_cap:.0f} points, damped for heavy favorites |
| Home field | running average of what home teams gained beyond the rating gap: now {m.elo.hfa / ce.ELO_PER_POINT:.1f} pts |
| Efficiency | {c.eff_w:.0f} Elo per point of net PPA/play edge (opponent-adjusted, half-life {c.eff_halflife:g} games, {c.eff_carry:.0%} carried into the next season) |
| Win % | 1 / (1 + 10^(−gap / {c.scale:.0f})) |

Every setting was chosen on {svc.TRAIN[0]}-{svc.TRAIN[1]} and checked on {svc.TEST[0]}-{svc.TEST[1]}: 70% of winners,
log loss 0.573 vs Vegas 0.556 on games with a moneyline (see **Backtest**).

### Spreads
The margin distribution is fit on college games (σ = {m.margin.sigma:.1f} points, with its own frequencies for 3, 7,
10 and 14). The **pick** is the side the model's margin favors against the line. The **cover %** centers the
distribution {svc.MAX_SHRINK:.0%} on the Vegas line and {1 - svc.MAX_SHRINK:.0%} on the model, because on
{svc.TRAIN[0]}-{svc.TRAIN[1]} the closing line was the better guide (the fit wanted 100% Vegas).

### Over / under: points model
Each team has offense and defense ratings in points and a pace (plays per game). Expected points =
(league average + offense + opponent's defense) × pace factor ± home field / 2, pace factor = average pace^{t.pace_exp:g}.
Ratings learn from every game (rate {t.lr:g}) and are pulled {t.regress:.0%} toward average between seasons. Over %
is calibrated against closing totals and stays close to 50%: holdout RMSE 16.1 points vs 15.7 for the closing total.

### What it can and can't do
- **Good at:** picking winners and fair moneylines for every game, including small-conference games no one models.
- **Not shown to beat the market:** spread and total picks went about 50% against closing (and opening) lines on
  {svc.TEST[0]}-{svc.TEST[1]}, at every size of disagreement. Moneyline EV is shown with only {svc.MODEL_WEIGHT:.0%}
  weight on the model by default.
- Not included yet: injuries and opt-outs (no free college injury feed), weather, coaching changes, FCS games.
""")
