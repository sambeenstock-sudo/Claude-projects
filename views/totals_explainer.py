import dataclasses

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.totals import backtest as tb
from nfl_elo.totals import ui as tui
from nfl_elo.totals.model import TotalsConfig

ui.sidebar_config()
st.title("📖 How the over/under model works")
c = TotalsConfig()
model = tui.get_totals_model(c)

st.markdown(f"""
**Why the Elo model can't do this on its own:** Elo only predicts the *difference* between two teams. A 31–28 game
and a 13–10 game are the same to it. Totals need to know **how many points each team scores and allows**,
so this model rates every offense and defense separately, in points.

### The formula
> **Team points** = league average + own offense + opponent defense ± home field/2 + QB change + (dome + wind)/2
>
> **Total** = home points + away points

### Each factor
| Factor | Current value | What it means |
|---|---|---|
| **League scoring environment** | {model.league:.1f} pts per team | Weighted average of recent scoring (memory ≈ {c.league_halflife:.0f} team-games), so rule changes and scoring eras are tracked |
| **Offense rating** | ± points | How many more points than average the team scores against an average defense |
| **Defense rating** | ± points | How many more points than average it allows (negative = good defense) |
| **Rating updates** | {c.k:.3f} per point of error ({c.k_early:.2f} for a team's first {c.early_games} games) | After each game, the scoring error moves the offense of the team that scored and the defense it faced. Early-season games move ratings faster |
| **Last season as the prior** | {c.regress:.0%} regressed to average | Each offseason, ratings are pulled {c.regress:.0%} of the way back to zero. Then this season's games take over |
| **QB change** | {c.qb_scale:.1f} pts per EPA/game | If a different QB starts (injury, benching), the offense is adjusted by his value vs. the team's usual starter |
| **Home field** | {c.home:.1f} pts of margin | Splits points toward the home team. It barely changes the total |
| **Dome / closed roof** | +{c.indoor:.1f} total | Indoor games score slightly more |
| **Wind** | −{c.wind_per_mph:.2f} per mph above {c.wind_floor:.0f} mph | 20 mph wind ≈ −{c.wind_per_mph * (20 - c.wind_floor):.1f} points. Uses the live Open-Meteo forecast for outdoor games |
| **Rain** | {c.rain_total:+.1f} total × chance of rain | Measured on 129 rainy outdoor games (2016–25): −4.8 ± 1.1 pts vs. the model, and −3.7 vs. the closing line, so markets under-adjust. Uses the forecast chance of rain at kickoff |
| **Snow** | {c.snow_total:+.1f} total × chance of snow | 26 snowy games: −2.5 ± 2.2 pts (noisy) |
| **Cold** | tested, not used | Once wind is known, temperature added nothing, so it's switched off |

### From projection to over/under %
- **Pushes:** the final total is treated as a whole number around the projection (σ = {c.sd_total:.1f} pts), so a whole-number line
  like 44 gets a real push probability.
- **Calibration against the market:** the chance the model's lean wins is Φ((projection − line) / {c.sd_lean_total:.0f}), fit on
  2008–2019 closing lines. The naive σ of {c.sd_total:.1f} would make a 3-point disagreement look like 59%. History says it's
  worth about 54%, because the line already knows most of what the model knows.
- **Team totals** use the Vegas implied team total, (total ± spread) / 2, plus any team-total prices you fetch or enter.
  The calibrated scale is {c.sd_lean_team:.0f} pts: team-total leans are very weak.

### Where the numbers come from
Scores, closing totals and over/under prices, QB starters, roof type and past game-day weather all come from nflverse.
Upcoming weather comes from the Open-Meteo forecast at the home stadium at kickoff (outdoor games only). Live lines come
from ESPN, with nflverse as the fallback.
""")

st.header("Does it work? 2020–present, never used for tuning")
bt = tui.get_backtest(c.key(), ui.data_version(ui.get_schedule()), c)
m = bt["metrics"]
k = st.columns(4)
k[0].metric("Model error (RMSE)", f"{m['model_rmse']:.2f} pts", delta=f"{m['model_rmse'] - m['vegas_rmse']:+.2f} vs Vegas",
            delta_color="inverse")
k[1].metric("Vegas closing total error", f"{m['vegas_rmse']:.2f} pts")
k[2].metric("Correlation with the line", f"{m['corr_model_vs_line']:.2f}")
k[3].metric("Team points error", f"{m['team_rmse']:.2f} pts")
st.caption(f"{m['games']:,} games. The model never sees the Vegas line, yet lands within ~{m['model_rmse'] - m['vegas_rmse']:.1f} pts "
           "RMSE of the closing number. Closing totals are very efficient, so expect the model to lose to the line on average.")

left, right = st.columns(2)
with left:
    st.markdown("**Betting the model's lean at the real closing prices**")
    b = bt["bets"].rename(columns={"min_diff": "Model vs line ≥ (pts)", "bets": "Bets", "win_rate": "Win rate", "roi": "ROI"})
    st.dataframe(b, hide_index=True, width="stretch", column_config={
        "Win rate": st.column_config.NumberColumn(format="percent"), "ROI": st.column_config.NumberColumn(format="percent")})
    st.caption("Break-even at −110 is 52.4%. Bigger disagreements have done better, but the samples are too small "
               "to separate skill from luck.")
with right:
    cal = bt["calibration"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0.35, 0.65], y=[0.35, 0.65], mode="lines", name="Perfect",
                             line=dict(color="rgba(128,128,128,.6)", dash="dot", width=1), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=cal["predicted"], y=cal["actual"], mode="lines+markers", name="Model", customdata=cal["n"],
                             line=dict(color=ui.MODEL_COLOR, width=2), marker=dict(size=9),
                             hovertemplate="Predicted %{x:.1%}<br>Actual %{y:.1%}<br>%{customdata} games<extra></extra>"))
    fig.update_xaxes(tickformat=".0%", title="Predicted P(over)")
    fig.update_yaxes(tickformat=".0%", title="Went over")
    st.markdown("**Calibration of P(over)**")
    st.plotly_chart(ui.style_fig(fig, 320), width="stretch")


@st.cache_data(show_spinner="Measuring each factor…")
def ablation(version):
    sched = ui.get_schedule()
    qb = ui.get_qb_games(int(sched["season"].max()))
    test = bt["test"]
    base = tb.metrics(tb.run(sched, qb, c, test)[1])["model_rmse"]
    rows = []
    for name, ch in {"QB changes": {"qb_scale": 0.0}, "Wind": {"wind_per_mph": 0.0}, "Dome / closed roof": {"indoor": 0.0},
                     "Last-season prior (no regression)": {"regress": 0.0},
                     "Faster early-season updates": {"k_early": c.k}, "Home field": {"home": 0.0}}.items():
        r = tb.metrics(tb.run(sched, qb, dataclasses.replace(c, **ch), test)[1])["model_rmse"]
        rows.append({"Factor removed": name, "RMSE change": r - base})
    return pd.DataFrame(rows).sort_values("RMSE change", ascending=False)


st.subheader("What each factor is worth")
imp = ablation(ui.data_version(ui.get_schedule()))
fig = go.Figure(go.Bar(x=imp["RMSE change"], y=imp["Factor removed"], orientation="h",
                       marker_color=[ui.MODEL_COLOR if v > 0.005 else "rgba(128,128,128,.5)" for v in imp["RMSE change"]],
                       hovertemplate="%{y}<br>%{x:+.3f} pts RMSE when removed<extra></extra>"))
fig.update_yaxes(autorange="reversed")
fig.update_xaxes(title="Out-of-sample error increase when removed (pts)")
st.plotly_chart(ui.style_fig(fig, 60 + 36 * len(imp)), width="stretch")

st.header("Limitations")
st.markdown("""
- Non-QB injuries (e.g. a missing left tackle or top receiver) aren't applied to totals yet.
- A normal distribution ignores "key numbers" (41, 44, 47, 51), where NFL totals cluster slightly.
- Weather forecasts more than ~3 days out are unreliable, so check again closer to kickoff.
- Past games' ratings are corrected for recorded rain and snow, but the pre-game projection only ever uses the
  *forecast*, so the backtest never sees weather that wasn't known before kickoff.
""")
