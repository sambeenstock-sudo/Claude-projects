"""Model scorecard: how the team model has done against Vegas on a season's finished games."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nbabet import ops
from nbabet import picks as pk
from nbabet import scorecard as sc
from nbabet.web import common as w
from nbabet.web import design as d

st.title("Model scorecard")
if w.setup_banner():
    st.stop()
season = st.selectbox("Season", w.seasons(), index=0)
with st.expander("How this is graded", icon=":material/help:"):
    st.markdown(
        """
Each finished game is graded with the model's **pre-game** numbers: the ones saved before tip-off whenever odds were
fetched. Games the app never saw before tip-off are recomputed from pre-game information only (injuries as of the
team's previous game). If the model was retrained after those games, they make it look better than it was live.

- **Straight up**: did the team the model favored win? Compared with Vegas's favorites.
- **Against the spread**: the model's side of the Vegas spread (closing line). 52.4% breaks even at −110.
- **Over / under**: the model's side of the Vegas total.
- **Log loss** (lower is better): the model's win % vs Vegas's no-vig win %.
- **Line moved toward model**: of games whose spread moved between the open and the close, how often it moved toward
  the model's number. Well over 50% is the best early sign of a real edge (closing-line value).
"""
    )

g = w.scorecard_rows(season, w.stamp())
if g.empty:
    st.info(
        f"No finished {season} games yet. The scorecard fills in as games are played: press **Update everything** on "
        "Today's picks each day (it fetches last night's results and closing lines). Pick an earlier season above to "
        "see how the model did last year."
    )
    st.stop()
if season != ops.current_season():
    st.caption(
        f"{season} was used to train the current model, so these grades are flattering. Vegas lines exist only from "
        "mid-January 2026, when SportsGameOdds started keeping real closing prices."
    )

sm = sc.summary(g)
c = st.columns(5)
c[0].metric(
    "Straight up",
    sm["su"],
    f"{sm['su_rate']:.0%} · Vegas favorites {sm['vegas_su_rate']:.0%}",
    delta_color="off",
    delta_arrow="off",
)
c[1].metric(
    "Against the spread",
    sm["ats"],
    "no lines" if pd.isna(sm["ats_rate"]) else f"{sm['ats_rate']:.1%}",
    delta_color="normal" if pd.notna(sm["ats_rate"]) and abs(sm["ats_rate"] - 0.5) > 0.024 else "off",
    delta_arrow="off",
)
c[2].metric(
    "Over / under",
    sm["ou"],
    "no totals" if pd.isna(sm["ou_rate"]) else f"{sm['ou_rate']:.1%}",
    delta_color="off",
    delta_arrow="off",
)
c[3].metric(
    "Log loss (lower = better)",
    "—" if pd.isna(sm["ll_model"]) else f"{sm['ll_model']:.3f}",
    "" if pd.isna(sm["ll_vegas"]) else f"Vegas {sm['ll_vegas']:.3f}",
    delta_color="off",
    delta_arrow="off",
)
c[4].metric(
    "Line moved toward model",
    "—" if pd.isna(sm["moved"]) else f"{sm['moved']:.0%}",
    f"{sm['moved_n']} games whose line moved" if sm["moved_n"] else "needs opening lines",
    delta_color="off",
    delta_arrow="off",
)
st.caption(
    f"{sm['games']:,} finished games · {sm['locked']:,} graded with numbers locked before tip-off, the rest recomputed."
)

wk = sc.weekly(g)
a, b = st.columns([3, 2])
with a:
    st.subheader("Week by week")
    st.dataframe(
        wk,
        hide_index=True,
        width="stretch",
        height=min(560, 36 * len(wk) + 40),
        column_config={
            "Model log loss": st.column_config.NumberColumn(format="%.3f"),
            "Vegas log loss": st.column_config.NumberColumn(format="%.3f"),
        },
    )
with b:
    st.subheader("Log loss by week")
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=wk["Week of"],
            y=wk["Model log loss"],
            name="Model",
            mode="lines+markers",
            line=dict(color=d.MODEL_COLOR, width=2),
            marker=dict(size=8),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=wk["Week of"],
            y=wk["Vegas log loss"],
            name="Vegas",
            mode="lines+markers",
            line=dict(color=d.VEGAS_COLOR, width=2),
            marker=dict(size=8),
        )
    )
    fig.update_layout(
        height=320, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified", legend=dict(orientation="h", y=1.1)
    )
    fig.update_yaxes(tickformat=".3f")
    st.plotly_chart(fig, width="stretch")

with st.expander("Every graded game"):
    show = pd.DataFrame(
        {
            "Date": pd.to_datetime(g["tip"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%b %d"),
            "Game": g["game"],
            "Score": g["away_pts"].astype(int).astype(str) + "–" + g["home_pts"].astype(int).astype(str),
            "Model home %": 100 * g["model_p_home"],
            "Vegas home %": 100 * g["v_p_home"],
            "Model line": g["model_spread"],
            "Vegas line": g["v_spread"],
            "SU ✓": g["su_right"],
            "ATS side": g["ats_side"],
            "ATS ✓": g["ats_result"],
            "O/U lean": g["ou_pick"],
            "O/U ✓": g["ou_result"],
            "Line → model": g["moved_toward_model"],
            "Locked": g["locked"],
        }
    ).iloc[::-1]
    st.dataframe(
        show,
        hide_index=True,
        width="stretch",
        column_config={
            "Model home %": st.column_config.NumberColumn(format="%.0f"),
            "Vegas home %": st.column_config.NumberColumn(format="%.0f"),
            "Model line": st.column_config.NumberColumn(format="%+.1f"),
            "Vegas line": st.column_config.NumberColumn(format="%+.1f"),
            "SU ✓": st.column_config.NumberColumn(format="%d"),
            "ATS ✓": st.column_config.NumberColumn(format="%d"),
            "O/U ✓": st.column_config.NumberColumn(format="%d"),
            "Line → model": st.column_config.NumberColumn(format="%d"),
        },
    )

st.subheader("Your logged bets")
log = pk.read_log(ops.bet_log_path(w.cfg()))
s = pk.summary(log) if len(log) else {}
if not s.get("graded"):
    st.caption("No graded bets yet. Log picks on **Today's picks**; **My bets** shows the full record.")
else:
    c = st.columns(4)
    c[0].metric("Record", s["record"])
    c[1].metric("ROI", f"{100 * s['roi']:+.1f}%")
    c[2].metric("Closing-line value", "—" if s.get("clv") is None else f"{100 * s['clv']:+.2f} pts")
    c[3].metric("Beat the close", "—" if s.get("beat_close") is None else f"{100 * s['beat_close']:.0f}%")
