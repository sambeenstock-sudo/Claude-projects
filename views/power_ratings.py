import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.config import ELO_PER_POINT

cfg = ui.sidebar_config()
model = ui.get_model(cfg.key(), cfg)

st.title("📈 Power ratings")
r = model.ratings_frame()
m = cfg.mean_elo
r["vs_avg_pts"] = (r["elo"] - m) / ELO_PER_POINT
st.caption(f"Ratings entering the next game, season {model.season}. "
           "Rating = prior weight × preseason prior + (1 − prior weight) × in-season form. "
           "'vs avg' is the point spread against a league-average team on a neutral field.")
st.dataframe(
    r[["team", "elo", "vs_avg_pts", "record", "point_diff", "prior", "form", "prior_weight", "qb", "qb_value"]],
    width="stretch", height=min(1200, 36 * len(r) + 40),
    column_config={
        "team": "Team", "elo": st.column_config.NumberColumn("Elo", format="%.0f"),
        "vs_avg_pts": st.column_config.NumberColumn("vs avg (pts)", format="%+.1f"),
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
