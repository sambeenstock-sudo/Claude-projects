
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.cfb import elo as ce
from nfl_elo.cfb import ui as cu

sched, season, wk = cu.sidebar()
ui.page_header("College power ratings", "Every FBS team's Elo rating entering its next game.", how=f"""
**Elo**: 1500 = an average FBS team; {ce.ELO_PER_POINT:g} Elo ≈ 1 point on a neutral field, so **vs avg** is the
spread against an average FBS team. **Off / Def PPA** are opponent-adjusted expected points added per play
(offense: higher is better; defense: lower is better), weighted toward recent games.
""")
m = cu.get_models()
r = m.elo.ratings()
colors, logos, conf_of = cu.team_style()
r = r[r["team"].isin(conf_of)].copy() if conf_of else r
r["conf"] = r["team"].map(conf_of)
r["vs_avg"] = (r["elo"] - 1500) / ce.ELO_PER_POINT
r.insert(0, "rank", range(1, len(r) + 1))
confs = sorted(r["conf"].dropna().unique())
pick = st.multiselect("Conferences", confs, placeholder="All FBS", key="cfbr_conf")
v = r[r["conf"].isin(pick)] if pick else r
ui.metric_cards([
    ("No. 1", v.iloc[0]["team"] if len(v) else "—", f"{v.iloc[0]['vs_avg']:+.1f} pts vs average" if len(v) else ""),
    ("Home field now", f"{m.elo.hfa / ce.ELO_PER_POINT:.1f} pts", f"{m.elo.hfa:.0f} Elo, re-estimated every game"),
    ("Teams", len(v), ", ".join(pick) if pick else "all FBS"),
])
ui.table(v[["rank", "team", "conf", "elo", "vs_avg", "off_ppa", "def_ppa", "games"]].rename(columns={
    "rank": "#", "team": "Team", "conf": "Conference", "elo": "Elo", "vs_avg": "vs avg (pts)", "off_ppa": "Off PPA",
    "def_ppa": "Def PPA", "games": "Games"}), fmt={"Elo": "f0", "vs avg (pts)": "sf1", "Off PPA": "sf3", "Def PPA": "sf3",
                                                   "Games": "int", "#": "int"},
         shade={"vs avg (pts)": 20}, height=min(900, 36 * len(v) + 40))

st.subheader("Conference strength")
cs = r.groupby("conf")["vs_avg"].agg(["mean", "max", "size"]).sort_values("mean", ascending=False).reset_index()
fig = go.Figure(go.Bar(x=cs["mean"], y=cs["conf"], orientation="h", marker_color=ui.MODEL_COLOR,
                       customdata=cs[["max", "size"]], hovertemplate="%{y}<br>avg %{x:+.1f} pts vs FBS average"
                                                                     "<br>best %{customdata[0]:+.1f} · %{customdata[1]} teams<extra></extra>"))
fig.update_yaxes(autorange="reversed")
fig.update_xaxes(title="Average team, points vs an average FBS team")
st.plotly_chart(ui.style_fig(fig, 40 + 28 * len(cs)), width="stretch")
