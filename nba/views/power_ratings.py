"""Power ratings: every team's rating entering its next game, plus Elo history."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nbabet import ops
from nbabet.league import ELO_PER_POINT
from nbabet.web import common as w
from nbabet.web import design as d

st.title("Power ratings")
if w.setup_banner():
    st.stop()
with st.expander("How to read this", icon=":material/help:"):
    st.markdown(
        f"""
Ratings entering each team's next game, from the same one-pass history the team model uses (every game since
2015-16; each new season keeps 60% of last season's distance from average).

- **Net rating** = offense − defense, in points per 100 possessions against an average team, adjusted for the
  opponents faced. **Offense** above zero scores more than average; **defense** below zero allows less.
- **Elo** carries margin of victory; **vs avg** turns it into points against an average team on a neutral court
  ({ELO_PER_POINT:.0f} Elo ≈ 1 point).
- Records are this season's regular season. Ratings don't know about trades or injuries until games are played.
"""
    )

season = ops.current_season()
r, hist = w.power(season, w.stamp())
prev = f"{int(season[:4]) - 1}-{season[2:4]}"
from nbabet import ratings as rt  # noqa: E402

last = rt.season_records(w.con(), prev)[["team", "record"]].rename(columns={"record": "last_season"})
r = r.merge(last, on="team", how="left")
conf = st.segmented_control("Conference", ["League", "East", "West"], default="League", label_visibility="collapsed")
view = r if conf in (None, "League") else r[r["conf"] == conf]
st.dataframe(
    pd.DataFrame(
        {
            "#": view["rank"],
            "Team": view["team"],
            "Conf": view["conf"],
            "Net rating": view["net"],
            "Offense": view["off"],
            "Defense": view["def"],
            "Pace": view["pace"],
            "Elo": view["elo"],
            "vs avg (pts)": view["vs_avg_pts"],
            "Record": view["record"],
            "Pt diff / g": view["pt_diff"],
            "Last 10": view["last10"],
            f"{prev}": view["last_season"],
        }
    ),
    hide_index=True,
    width="stretch",
    height=36 * len(view) + 40,
    column_config={
        "Net rating": st.column_config.NumberColumn(format="%+.1f", help="Points per 100 possessions vs average"),
        "Offense": st.column_config.NumberColumn(format="%+.1f", help="Points scored per 100 above average"),
        "Defense": st.column_config.NumberColumn(
            format="%+.1f", help="Points allowed per 100 vs average; below 0 = good"
        ),
        "Pace": st.column_config.NumberColumn(format="%.1f", help="Possessions per 48 minutes"),
        "Elo": st.column_config.NumberColumn(format="%.0f"),
        "vs avg (pts)": st.column_config.NumberColumn(format="%+.1f"),
        "Pt diff / g": st.column_config.NumberColumn(format="%+.1f"),
    },
)

st.subheader("Rating history")
seasons = sorted(hist["season"].unique(), reverse=True)
a, b = st.columns([1, 3])
since = a.selectbox("From season", seasons, index=min(2, len(seasons) - 1))
pick = b.multiselect("Teams (up to 4)", sorted(r["team"]), default=list(r["team"].head(2)), max_selections=4)
colors = [d.MODEL_COLOR, d.VEGAS_COLOR, d.GOOD_COLOR, "#8b5cf6"]  # fixed order, never cycled
v = hist[hist["season"] >= since]
fig = go.Figure()
for i, t in enumerate(pick):
    x = v[v["team"] == t]
    fig.add_trace(
        go.Scatter(
            x=x["tip"],
            y=x["elo"],
            name=t,
            mode="lines",
            line=dict(color=colors[i], width=2, shape="hv"),
            hovertemplate=f"{t}<br>%{{x|%b %d %Y}}<br>Elo %{{y:.0f}}<extra></extra>",
        )
    )
fig.add_hline(
    y=1505,
    line=dict(color="rgba(128,128,128,.5)", width=1, dash="dot"),
    annotation_text="league avg",
    annotation_position="bottom right",
)
fig.update_layout(
    height=420, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified", legend=dict(orientation="h", y=1.08)
)
st.plotly_chart(fig, width="stretch")
