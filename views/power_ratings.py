import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.config import ELO_PER_POINT

cfg = ui.sidebar_config()
model = ui.get_model(cfg)

ui.page_header("Power ratings", "Every team's Elo rating entering its next game, with offense/defense in points.",
               how="Rating = prior weight × preseason prior + (1 − prior weight) × in-season form. **vs avg** is the point "
                   "spread against a league-average team on a neutral field. Offense/defense (points above average) come "
                   "from the over/under model; pass EPA from play-by-play.")
r = model.ratings_frame()
from nfl_elo.totals import ui as tot_ui  # noqa: E402

pts = tot_ui.get_totals_model().ratings_frame()
r = r.merge(pts, on="team", how="left")
_eff = ui.get_efficiency(ui.data_version(ui.get_schedule()))
if not _eff.empty:
    _cur = _eff[_eff["game_id"].isin(ui.get_schedule().query("not completed")["game_id"])]
    _last = (_cur if not _cur.empty else _eff).groupby("team").head(1)[["team", "off_pass", "def_pass"]]
    r = r.merge(_last, on="team", how="left")
r.index = range(1, len(r) + 1)
m = cfg.mean_elo
r["vs_avg_pts"] = (r["elo"] - m) / ELO_PER_POINT
st.dataframe(
    r[["team", "elo", "vs_avg_pts", "off_pts", "def_pts"] + [c for c in ("off_pass", "def_pass") if c in r] + ["record", "point_diff", "prior", "form", "prior_weight",
       "qb", "qb_value"]],
    width="stretch", height=min(1200, 36 * len(r) + 40),
    column_config={
        "team": "Team", "elo": st.column_config.NumberColumn("Elo", format="%.0f"),
        "vs_avg_pts": st.column_config.NumberColumn("vs avg (pts)", format="%+.1f"),
        "off_pts": st.column_config.NumberColumn("Offense (pts)", format="%+.1f",
                                                 help="Points scored above an average offense (from the over/under model)"),
        "def_pts": st.column_config.NumberColumn("Defense (pts)", format="%+.1f",
                                                 help="Points allowed above average; negative = good defense"),
        "off_pass": st.column_config.NumberColumn("Pass off. EPA", format="%+.3f",
                                                  help="Passing EPA/play vs average (opponent-adjusted, no garbage time)"),
        "def_pass": st.column_config.NumberColumn("Pass def. EPA", format="%+.3f",
                                                  help="Passing EPA/play allowed vs average; negative = good"),
        "record": "Record", "point_diff": st.column_config.NumberColumn("Pt diff", format="%+d"),
        "prior": st.column_config.NumberColumn("Preseason prior", format="%.0f"),
        "form": st.column_config.NumberColumn("In-season form", format="%.0f"),
        "prior_weight": st.column_config.ProgressColumn("Prior weight", format="percent", min_value=0, max_value=1),
        "qb": "Last QB", "qb_value": st.column_config.NumberColumn("QB EPA/g", format="%.1f",
                                                                  help="Shrunk EWMA of passing+rushing EPA per game"),
    },
)

st.subheader("Rating history")
log = pd.DataFrame(model.rating_log)
seasons = sorted(log["season"].unique(), reverse=True)
c1, c2 = st.columns([1, 3])
span = c1.selectbox("From season", seasons, index=min(2, len(seasons) - 1))
teams = c2.multiselect("Teams (up to 4)", sorted(r["team"]), default=list(r["team"].head(2)), max_selections=4)
view = log[log["season"] >= span]
fig = go.Figure()
for i, t in enumerate(teams):
    d = view[view["team"] == t]
    fig.add_trace(go.Scatter(
        x=d["gameday"], y=d["elo"], name=t, mode="lines",
        line=dict(color=ui.TEAM_COLORS[i], width=2, shape="hv"),
        hovertemplate=f"{t}<br>%{{x|%b %d %Y}}<br>Elo %{{y:.0f}}<extra></extra>"))
fig.add_hline(y=m, line=dict(color="rgba(128,128,128,0.5)", width=1, dash="dot"),
              annotation_text="league avg", annotation_position="bottom right")
fig.update_layout(hovermode="x unified")
st.plotly_chart(ui.style_fig(fig, 420), width="stretch")
