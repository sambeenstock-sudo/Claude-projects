import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.model.backtest import by_season, calibration, metrics, scored_games

cfg = ui.sidebar_config()
sched = ui.get_schedule()
model = ui.get_model(cfg)

ui.page_header("Backtest vs Vegas closing lines", "How the game model would have done in past seasons.",
               how="Every game is predicted with only information available before kickoff: ratings, rest, the actual "
                   "starting QB, play-by-play efficiency, and that week's official injury report (since 2016). Change "
                   "**Model settings** in the sidebar to see how each assumption changes accuracy.")

all_df = scored_games(model.history_frame(), sched)
lo, hi = int(all_df["season"].min()), int(all_df["season"].max())
a, b = st.slider("Seasons", max(lo, 2006), hi, (max(hi - 9, 2006), hi))
df = all_df[all_df["season"].between(a, b)]
m = metrics(df)

c = st.columns(4)
c[0].metric("Games", f"{m['games']:,}")
c[1].metric("Model Brier", f"{m['model_brier']:.4f}", delta=f"{m['model_brier'] - m.get('vegas_brier', float('nan')):+.4f} vs Vegas",
            delta_color="inverse")
c[2].metric("Model accuracy", f"{m['model_accuracy']:.1%}", delta=f"{(m['model_accuracy'] - m.get('vegas_accuracy', 0)) * 100:+.1f} pts vs Vegas")
c[3].metric("Against the spread", f"{m.get('ats_win_rate', float('nan')):.1%}",
            help="Model's side vs the closing spread (pushes excluded). 52.4% breaks even at -110.")

seasonal = by_season(df)
left, right = st.columns(2)
with left:
    st.subheader("Log loss by season (lower is better)")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=seasonal["season"], y=seasonal["model_logloss"], name="Model", mode="lines+markers",
                             line=dict(color=ui.MODEL_COLOR, width=2), marker=dict(size=8)))
    fig.add_trace(go.Scatter(x=seasonal["season"], y=seasonal["vegas_logloss"], name="Vegas", mode="lines+markers",
                             line=dict(color=ui.VEGAS_COLOR, width=2), marker=dict(size=8)))
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(tickformat=".3f")
    st.plotly_chart(ui.style_fig(fig), width="stretch")
with right:
    st.subheader("Calibration (favourite's view)")
    cal = calibration(df)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0.5, 1], y=[0.5, 1], mode="lines", name="Perfect",
                             line=dict(color="rgba(128,128,128,0.6)", width=1, dash="dot"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=cal["predicted"], y=cal["actual"], mode="lines+markers", name="Model",
                             line=dict(color=ui.MODEL_COLOR, width=2), marker=dict(size=9),
                             customdata=cal["games"],
                             hovertemplate="Predicted %{x:.1%}<br>Actual %{y:.1%}<br>%{customdata} games<extra></extra>"))
    fig.update_xaxes(tickformat=".0%", title="Predicted win %")
    fig.update_yaxes(tickformat=".0%", title="Actual win %")
    st.plotly_chart(ui.style_fig(fig), width="stretch")

with st.expander("Season table"):
    st.dataframe(seasonal.round(4), hide_index=True, width="stretch")

# ------------------------------------------------------------------ model vs market
st.subheader("Where the model has beaten Vegas")
st.caption("The rules the betting pages use (nfl_elo/market.py). They were chosen on 2008-19 and checked on 2020 "
           "onward. The closing line is the benchmark, so anything that beats it here is a real edge, not a lucky "
           "season.")


@st.cache_data(show_spinner="Scoring every model-vs-market rule…", max_entries=4)
def _study(cfg_key, version, _df):
    from nfl_elo import market
    d = _df.assign(model_margin=_df["elo_diff"] / 25.0)
    return market.study(d)


ms = _study(cfg.key(), ui.data_version(sched), all_df)
c1, c2 = st.container(), st.container()
with c1:
    st.markdown("**Spreads: how often the model's side covered**")
    ats = ms["ats"].assign(**{"vs break-even": ms["ats"]["Model side covered"] - 110 / 210})
    ui.table(ats, fmt={"Model side covered": "pct1", "Games": "int", "vs break-even": "spct"},
             shade={"vs break-even": 0.06})
    st.caption("52.4% breaks even at −110. The signal is 3+ point gaps in weeks 1-9; late-season and small gaps "
               "have been coin flips.")
with c2:
    st.markdown("**Moneylines flagged as value** (blended EV ≥ 2%)")
    ui.table(ms["ml"], fmt={"Bets": "int", "Won": "pct1", "ROI": "spct"}, shade={"ROI": 0.15})
    st.caption("ROI at the closing moneyline, $1 per bet. Value on 7+ point underdogs has lost in both periods, so "
               "those are never flagged.")
c3, c4 = st.container(), st.container()
with c3:
    st.markdown("**Flagged spreads by the picked team's line** (3+ pt gaps, weeks 1-9)")
    t = ms["ats_by_line"].assign(**{"vs break-even": ms["ats_by_line"]["Covered"] - 110 / 210})
    ui.table(t, fmt={"Covered": "pct1", "Games": "int", "vs break-even": "spct"}, shade={"vs break-even": 0.06})
    st.caption("The model's spreads run about 18% smaller than Vegas's (it knows less, so it hedges toward a close "
               "game), so most flags are underdogs. Big-underdog spreads have covered as often as the rest; it's their "
               "moneylines that lose, which is why those are never flagged.")
with c4:
    st.markdown("**Teams that were bad last season**: the model's side with a 3+ pt gap")
    t = ms["bad_last_year"].assign(**{"vs break-even": ms["bad_last_year"]["Covered"] - 110 / 210})
    ui.table(t, fmt={"Covered": "pct1", "Games": "int", "vs break-even": "spct"}, shade={"vs break-even": 0.06})
    st.caption("Elo rates teams on results, and pulls bad teams partly back to average each offseason, so it often likes "
               "last year's bad teams more than Vegas does. When it backs them, they've covered at least as often as "
               "its other picks.")
st.markdown("**How much weight the model deserves next to the closing line**")
ui.table(ms["blend"], fmt={"Games": "int", "Best model weight": "pct", "Model LL": "f4", "Vegas LL": "f4",
                           "Blend LL": "f4"})
st.caption("Log loss of win probabilities (lower is better). Win % for edges = blend with 25% model weight in "
           "weeks 1-9 and 5% after.")
