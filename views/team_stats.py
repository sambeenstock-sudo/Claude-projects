import plotly.graph_objects as go
import streamlit as st

from nfl_elo import team_stats as tst
from nfl_elo import ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, _ = ui.season_week_picker(sched)

HOW = """
From play-by-play (runs and passes only, two-point tries excluded):

- **EPA/play**: expected points added per play. Offense: higher is better. Defense: lower is better.
- **Success**: share of plays with positive EPA. **Neutral** pace and pass rate use only plays with win probability
  between 20% and 80%, so blowouts don't distort them. **Sec/play**: seconds between snaps on the same drive.
- **Red zone TD %**: drives that reached the opponent's 20 and ended in a touchdown.
- **ATS / O/U**: record against nflverse closing spreads and totals.
"""
ui.page_header(f"Team stats · {season}", "Efficiency, pace, situational stats and betting records for every team.",
               how=HOW)


@st.cache_data(ttl=3 * 3600, show_spinner="Crunching play-by-play…")
def _table(season, version):
    return tst.season_table(ui.get_schedule(), season)


try:
    t = _table(season, ui.data_version(sched))
except Exception as e:
    st.warning(f"Play-by-play for {season} isn't available yet ({type(e).__name__}).")
    st.stop()
if t.empty:
    st.info("No finished games with play-by-play yet this season.")
    st.stop()

view = st.segmented_control("View", ["Overview", "Offense", "Defense", "Betting records"], default="Overview",
                            key="ts_view", label_visibility="collapsed") or "Overview"
COLS = {
    "Overview": ["Team", "Record", "Net EPA/play", "Off EPA/play", "Def EPA/play", "Pts for/g", "Pts allowed/g", "ATS", "O/U"],
    "Offense": ["Team", "Off EPA/play", "Off success", "Off yds/play", "Plays/game", "Sec/play (neutral)",
                "Pass rate (neutral)", "3rd down %", "Red zone TD %", "Pts for/g"],
    "Defense": ["Team", "Def EPA/play", "Def success", "Def 3rd down %", "Def red zone TD %", "Pts allowed/g"],
    "Betting records": ["Team", "Record", "ATS", "O/U", "Pts for/g", "Pts allowed/g", "Games"],
}
FMT = {"Net EPA/play": "sf3", "Off EPA/play": "sf3", "Def EPA/play": "sf3", "Off success": "pct1", "Def success": "pct1",
       "Off yds/play": "f2", "Plays/game": "f1", "Sec/play (neutral)": "f1", "Pass rate (neutral)": "pct",
       "3rd down %": "pct1", "Red zone TD %": "pct", "Def 3rd down %": "pct1", "Def red zone TD %": "pct",
       "Pts for/g": "f1", "Pts allowed/g": "f1"}
shown = t[COLS[view]]
# defense: negative EPA is good, so shade the negated value
ui.table(shown, fmt=FMT, shade={"Net EPA/play": 0.2, "Off EPA/play": 0.2}, height=36 * len(shown) + 40,
         column_config={"Team": st.column_config.TextColumn(width="small")})

st.subheader("Team trend")
c1, c2 = st.columns([1, 3])
team = c1.selectbox("Team", sorted(t["Team"]), key="ts_team")
g = tst.team_games(sched, season)
g = g[g["team"] == team].sort_values("week")
w = tst.weekly_epa(season, team)
with c2:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=g["week"], y=g["pf"], name="Points for", marker_color=ui.MODEL_COLOR,
                         hovertemplate="Week %{x}<br>%{y} points<extra></extra>"))
    fig.add_trace(go.Bar(x=g["week"], y=g["pa"], name="Points allowed", marker_color=ui.VEGAS_COLOR,
                         hovertemplate="Week %{x}<br>%{y} allowed<extra></extra>"))
    fig.update_layout(barmode="group", hovermode="x unified")
    fig.update_xaxes(title="Week", dtick=1)
    st.plotly_chart(ui.style_fig(fig, 280), width="stretch")
if len(w):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=w["week"], y=w["off"], name="Offense EPA/play", mode="lines+markers",
                             line=dict(color=ui.MODEL_COLOR, width=2), customdata=w["opp"],
                             hovertemplate="Week %{x} vs %{customdata}<br>%{y:+.3f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=w["week"], y=w["de"], name="Defense EPA/play allowed", mode="lines+markers",
                             line=dict(color=ui.VEGAS_COLOR, width=2), customdata=w["opp"],
                             hovertemplate="Week %{x} vs %{customdata}<br>%{y:+.3f}<extra></extra>"))
    fig.add_hline(y=0, line=dict(color="rgba(128,128,128,.5)", width=1))
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(title="Week", dtick=1)
    st.plotly_chart(ui.style_fig(fig, 280), width="stretch")
