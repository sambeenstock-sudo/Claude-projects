"""Season odds: projected wins, play-in / playoff / #1 seed / Finals / title chances, and a win-total tool."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nbabet import ops, pricing
from nbabet import season_sim as ss
from nbabet.league import DIVISIONS, TEAMS
from nbabet.web import common as w
from nbabet.web import design as d

st.title("Season odds")
if w.setup_banner():
    st.stop()
season = ops.current_season()
with st.expander("How this works", icon=":material/help:"):
    st.markdown(
        """
The rest of the regular season is played out thousands of times with the team model's number for every game (home
court, rest, back-to-backs, travel). Each simulated season also draws how much better or worse every team really is
than its rating, and ratings move with simulated results, so hot starts carry forward.

Then the **play-in** (7 v 8, 9 v 10, then the 7-8 loser v the 9-10 winner) and four rounds of **best-of-7** series,
the higher seed hosting games 1, 2, 5 and 7. Standings ties are broken by a weighted coin flip. NBA Cup knockout games
aren't on the schedule until the teams are known, so teams play 80-81 games here.

**Fair odds** = the price with no vig. Type a sportsbook's win total and prices to see its expected value. Ratings
don't know about trades, injuries or rest plans, which is where futures prices often move.
"""
    )
with st.popover("Settings", icon=":material/tune:"):
    n = st.select_slider("Simulations", [2000, 5000, 10000, 20000], value=10000)
    sd = st.slider(
        "Team-strength uncertainty (points)",
        0.0,
        5.0,
        2.5,
        0.5,
        help="How far a team's true strength can be from its rating (one draw per simulated season).",
    )

if not w.con().execute("SELECT count(*) FROM schedule WHERE season = ?", [season]).fetchone()[0]:
    st.info(f"No {season} schedule loaded yet. Press **Update everything** on Today's picks (it's free to download).")
    st.stop()
res = w.season_odds(season, n, sd, w.stamp())
t = res["teams"].sort_values("title", ascending=False).reset_index(drop=True)
top = t.iloc[0]
c = st.columns(4)
c[0].metric(
    "Title favorite",
    top["team"],
    f"{top['title']:.1%} · fair {pricing.prob_to_american(top['title']):+.0f}",
    delta_color="off",
    delta_arrow="off",
)
for col, cf in zip(c[1:3], ("East", "West")):
    best = t[t["conf"] == cf].nlargest(1, "seed1").iloc[0]
    col.metric(f"Likeliest {cf} #1 seed", best["team"], f"{best['seed1']:.0%}", delta_color="off", delta_arrow="off")
c[3].metric(
    "Games left",
    f"{res['games_left']:,}",
    f"{res['n']:,} simulated seasons",
    delta_color="off",
    delta_arrow="off",
)


def fair(p):
    return [pricing.prob_to_american(x) if 0 < x < 1 else np.nan for x in p]


view = st.segmented_control("View", ["Odds", "By conference"], default="Odds", label_visibility="collapsed") or "Odds"
cols_pct = {
    "Top 6": "top6",
    "Play-in": "playin",
    "Playoffs": "playoffs",
    "#1 seed": "seed1",
    "Finals": "finals",
    "Title": "title",
}
if view == "Odds":
    tbl = pd.DataFrame(
        {
            "Team": t["team"],
            "Conf": t["conf"],
            "Record": t["record"],
            "Proj. wins": t["mean_wins"],
            "Wins 10%": t["p10_wins"],
            "Wins 90%": t["p90_wins"],
            **{k: 100 * t[v] for k, v in cols_pct.items()},
            "Title fair odds": fair(t["title"]),
        }
    )
    st.dataframe(
        tbl,
        hide_index=True,
        width="stretch",
        height=36 * 30 + 40,
        column_config={
            "Proj. wins": st.column_config.NumberColumn(format="%.1f"),
            "Wins 10%": st.column_config.NumberColumn(format="%.0f"),
            "Wins 90%": st.column_config.NumberColumn(format="%.0f"),
            "Playoffs": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
            **{k: st.column_config.NumberColumn(format="%.0f%%") for k in ("Top 6", "Play-in", "#1 seed")},
            **{k: st.column_config.NumberColumn(format="%.1f%%") for k in ("Finals", "Title")},
            "Title fair odds": st.column_config.NumberColumn(format="%+d"),
        },
    )
else:
    for cf, divs in (("East", ("Atlantic", "Central", "Southeast")), ("West", ("Northwest", "Pacific", "Southwest"))):
        st.markdown(f"#### {cf}")
        cs = st.columns(3)
        for col, div in zip(cs, divs):
            with col.container(border=True):
                st.markdown(f"**{div}**")
                for r in t[t["team"].isin(DIVISIONS[div])].sort_values("mean_wins", ascending=False).itertuples():
                    st.markdown(
                        f'<div style="display:flex; justify-content:space-between; gap:8px; border-left:4px solid '
                        f'{d.team_color(r.team)}; padding-left:8px; margin:3px 0"><b>{r.team}</b><span>'
                        f"{r.mean_wins:.1f} W · PO {r.playoffs:.0%} · title {r.title:.1%}</span></div>",
                        unsafe_allow_html=True,
                    )

st.subheader("Win total")
a, b = st.columns([1, 2])
team = a.selectbox("Team", sorted(TEAMS))
i = TEAMS.index(team)
wins = res["wins"][:, i]
line = a.number_input("Book's win total", value=float(np.floor(wins.mean()) + 0.5), step=0.5, key=f"wt_{team}")
po, pp, pu = ss.win_total_probs(res["wins"], i, line)
a.markdown(
    f"**Over {line:g}: {po:.1%}** (fair {pricing.prob_to_american(po) if 0 < po < 1 else float('nan'):+.0f})  \n"
    f"**Under {line:g}: {pu:.1%}** (fair {pricing.prob_to_american(pu) if 0 < pu < 1 else float('nan'):+.0f})"
    + (f"  \nPush {pp:.1%}" if pp > 0 else "")
)
oo = a.number_input("Over price (optional)", value=0, step=5, key=f"wo_{team}")
uo = a.number_input("Under price (optional)", value=0, step=5, key=f"wu_{team}")
if abs(oo) >= 100:
    a.markdown(f"Over EV **{100 * pricing.ev(po, oo, pp):+.1f}%** per unit")
if abs(uo) >= 100:
    a.markdown(f"Under EV **{100 * pricing.ev(pu, uo, pp):+.1f}%** per unit")
vals, counts = np.unique(wins, return_counts=True)
with b:
    fig = go.Figure(
        go.Bar(
            x=vals,
            y=counts / len(wins),
            marker_color=[d.MODEL_COLOR if v > line else d.VEGAS_COLOR for v in vals],
            hovertemplate="%{x:.0f} wins<br>%{y:.1%}<extra></extra>",
        )
    )
    fig.add_vline(
        x=line, line=dict(color="rgba(128,128,128,.7)", width=1, dash="dot"), annotation_text=f"line {line:g}"
    )
    fig.update_xaxes(title=f"{team} regular-season wins")
    fig.update_yaxes(tickformat=".0%", title=None)
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.caption("Blue = over the line, orange = under.")
