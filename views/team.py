import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import board, market, ui
from nfl_elo.config import ELO_PER_POINT
from nfl_elo.model.backtest import scored_games

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)
model = ui.get_model(cfg)
ver = ui.data_version(sched)

teams = sorted(set(sched.loc[sched["season"] == season, "home_team"]) | set(sched.loc[sched["season"] == season,
                                                                                         "away_team"]))
pick = st.session_state.get("team_pick") or st.query_params.get("team")
team = st.selectbox("Team", teams, index=teams.index(pick) if pick in teams else 0, key="team_sel",
                    label_visibility="collapsed")
st.session_state["team_pick"] = team

HOW = f"""
Everything the model thinks about one team, and how that has compared with Vegas.

- **Model vs Vegas by week**: the model's spread for {team} minus Vegas's. Below zero = the model liked {team} more
  than Vegas did. Dots show whether {team} covered.
- **When the model backed them**: games where the model's line was {market.MC.ats_gap:g}+ points better for {team}
  than Vegas's, and whether {team} covered (52.4% breaks even at −110).
- **Rating**: the Elo rating after each game (1505 = average; {ELO_PER_POINT:g} Elo ≈ 1 point).
"""
ui.page_header(f"{team} · {season}", "The model's view of one team, week by week, next to Vegas.", how=HOW)


@st.cache_data(show_spinner="Scoring the season's games…", max_entries=4)
def season_games(season: int, upto: int, cfg_key, version, _cfg) -> pd.DataFrame:
    """One row per team-game for weeks 1..upto: model and Vegas lines from that team's side, result, cover."""
    rows = []
    for wk in sorted(sched.loc[(sched["season"] == season) & (sched["week"] <= upto), "week"].unique()):
        df, _ = ui.week_table(_cfg, season, int(wk), True)
        for r in df.itertuples():
            for t, home in ((r.home_team, True), (r.away_team, False)):
                sg = 1 if home else -1
                m_line, v_line = -sg * r.model_margin, (sg * r.home_spread if pd.notna(r.home_spread) else np.nan)
                margin = sg * (r.home_score - r.away_score) if r.completed else np.nan
                cover = margin + v_line if pd.notna(margin) and pd.notna(v_line) else np.nan
                rows.append({"week": int(wk), "team": t, "opp": r.away_team if home else r.home_team, "home": home,
                             "game_id": r.game_id, "model_line": m_line, "vegas_line": v_line,
                             "gap": m_line - v_line if pd.notna(v_line) else np.nan,
                             "model_p": r.p_home if home else 1 - r.p_home,
                             "vegas_p": (r.vegas_p_home if home else 1 - r.vegas_p_home)
                             if pd.notna(r.vegas_p_home) else np.nan,
                             "score": f"{int(r.home_score if home else r.away_score)}-"
                                      f"{int(r.away_score if home else r.home_score)}" if r.completed else "",
                             "margin": margin, "covered": np.nan if pd.isna(cover) or cover == 0 else float(cover > 0),
                             "flag": bool(r.ats_signal) and (sg * r.spread_diff > 0), "completed": bool(r.completed)})
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False, max_entries=4)
def backed_history(cfg_key, version, _hist) -> pd.DataFrame:
    """Every game since 2008 where the model's line was 3+ points better for a team than the closing spread."""
    h = scored_games(_hist, sched)
    h = h[(h["season"] >= 2008) & h["spread_line"].notna()]
    h = h.assign(gap=h["elo_diff"] / ELO_PER_POINT - h["spread_line"],  # + = model likes home more
                 cover=h["home_score"] - h["away_score"] - h["spread_line"])
    d = h[(h["gap"].abs() >= market.MC.ats_gap) & (h["cover"] != 0)]
    d = d.assign(team=np.where(d["gap"] > 0, d["home_team"], d["away_team"]),
                 covered=((d["gap"] > 0) == (d["cover"] > 0)).astype(float))
    return d[["season", "week", "team", "covered"]]


g = season_games(season, week, cfg.key(), ver, cfg)
mine = g[g["team"] == team].sort_values("week")
done = mine[mine["completed"]]
ratings = model.ratings_frame().reset_index(drop=True)
row = ratings[ratings["team"] == team]
rank = int(row.index[0]) + 1 if len(row) else None
elo = float(row["elo"].iloc[0]) if len(row) else np.nan
w = int((done["margin"] > 0).sum())
lo = int((done["margin"] < 0).sum())
cov = done["covered"].dropna()
gap_avg = mine["gap"].mean()
backed = backed_history(cfg.key(), ver, model.history_frame())
bk = backed[backed["team"] == team]
early = bk[bk["week"] <= market.MC.early_weeks]
ui.metric_cards([
    ("Rating", f"{elo:.0f}" if pd.notna(elo) else "—",
     f"#{rank} of {len(ratings)} · {(elo - cfg.mean_elo) / ELO_PER_POINT:+.1f} pts vs average" if rank else ""),
    ("Record", f"{w}-{lo}" + (f"-{len(done) - w - lo}" if len(done) - w - lo else ""),
     f"against the spread {int(cov.sum())}-{int(len(cov) - cov.sum())}" if len(cov) else "no finished games"),
    ("Model vs Vegas this season", f"{abs(gap_avg):.1f} pts" if pd.notna(gap_avg) else "—",
     ("more bullish" if gap_avg < 0 else "less bullish") + f" on {team} per game" if pd.notna(gap_avg) else ""),
    ("When the model backed them", f"{early['covered'].mean():.0%}" if len(early) else "—",
     f"covered, {len(early)} games since 2008 (weeks 1-{market.MC.early_weeks}, 3+ pt gaps)" if len(early)
     else "no 3+ pt gaps since 2008"),
])

# --- next game ---------------------------------------------------------------------------------------
nxt = mine[~mine["completed"]].head(1)
if len(nxt):
    wk = int(nxt["week"].iloc[0])
    df, _ = ui.week_table(cfg, season, wk, True)
    r = next(x for x in df.itertuples() if x.game_id == nxt["game_id"].iloc[0])
    st.subheader(f"Next: week {wk}")
    st.markdown(ui.ODDS_BOARD_CSS, unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(ui.game_header_html(r, [], None), unsafe_allow_html=True)
        st.markdown(ui.compare_html(board.verdict(r, ui.line_moves(df).get(r.game_id))), unsafe_allow_html=True)
        with st.expander(f"Where the model's number for {team} comes from"):
            v_line = (r.home_spread if team == r.home_team else -r.home_spread) if pd.notna(r.home_spread) else None
            parts = board.why(r, team)["parts"]
            ui.table(pd.DataFrame([{"Piece": p[0], f"Points for {team}": p[1], "Detail": p[2]} for p in parts]),
                     fmt={f"Points for {team}": "sf1"}, shade={f"Points for {team}": 4})
            st.caption(board.why_text(r, team, v_line))

# --- charts ------------------------------------------------------------------------------------------
c1, c2 = st.columns(2)
with c1:
    st.markdown(f"**Model vs Vegas by week** (below zero = model liked {team} more)")
    d = mine[mine["gap"].notna()]
    colors = [ui.MUTED_COLOR if pd.isna(c) else (ui.GOOD_COLOR if c == 1 else ui.BAD_COLOR) for c in d["covered"]]
    fig = go.Figure(go.Bar(
        x=d["week"], y=d["gap"], marker_color=colors,
        customdata=list(zip(d["opp"], d["model_line"], d["vegas_line"], d["score"])),
        hovertemplate="Week %{x} vs %{customdata[0]}<br>model %{customdata[1]:+.1f}, Vegas %{customdata[2]:+.1f}"
                      "<br>%{customdata[3]}<extra></extra>"))
    fig.add_hline(y=0, line=dict(color="rgba(128,128,128,.5)", width=1))
    fig.update_xaxes(title="Week", dtick=1)
    fig.update_yaxes(title="Model line − Vegas line (pts)")
    st.plotly_chart(ui.style_fig(fig, 300), width="stretch")
    st.caption("Green = covered, red = didn't, grey = not played yet.")
with c2:
    st.markdown("**Rating after each game**")
    log = pd.DataFrame(model.rating_log)
    lg = log[(log["team"] == team) & (log["season"] >= season - 1)].sort_values("gameday")
    fig = go.Figure(go.Scatter(x=lg["gameday"], y=lg["elo"], mode="lines+markers", name=team,
                               line=dict(color=ui.team_color(team), width=2), marker=dict(size=6),
                               hovertemplate="%{x|%b %d %Y}<br>Elo %{y:.0f}<extra></extra>"))
    fig.add_hline(y=cfg.mean_elo, line=dict(color="rgba(128,128,128,.5)", width=1, dash="dot"),
                  annotation_text="average", annotation_position="bottom right")
    st.plotly_chart(ui.style_fig(fig, 300), width="stretch")
    if len(row) and isinstance(row["qb"].iloc[0], str):
        st.caption(f"Starting QB: **{row['qb'].iloc[0]}** (value {row['qb_value'].iloc[0]:+.1f} EPA/game; "
                   f"QB value is a running average of his last ~20 starts).")

# --- games table -------------------------------------------------------------------------------------
st.markdown("**This season**")
t = mine.assign(Opponent=np.where(mine["home"], "vs ", "@ ") + mine["opp"]).rename(columns={
    "week": "Week", "model_line": "Model line", "vegas_line": "Vegas line", "gap": "Model − Vegas",
    "model_p": "Model win %", "vegas_p": "Vegas win %", "score": "Score"})
t["Covered"] = t["covered"].map({1.0: "✓", 0.0: "✗"}).fillna("")
t["Flagged"] = np.where(t["flag"], "spread bet", "")
ui.table(t[["Week", "Opponent", "Model line", "Vegas line", "Model − Vegas", "Model win %", "Vegas win %", "Score",
            "Covered", "Flagged"]],
         fmt={"Model line": "sf1", "Vegas line": "sf1", "Model − Vegas": "sf1", "Model win %": "pct1",
              "Vegas win %": "pct1"})

with st.expander(f"Every season: when the model's line was {market.MC.ats_gap:g}+ points better for {team}"):
    if bk.empty:
        st.caption("None since 2008.")
    else:
        by = bk.groupby("season")["covered"].agg(["mean", "size"]).reset_index().rename(
            columns={"season": "Season", "mean": "Covered", "size": "Games"})
        ui.table(by.sort_values("Season", ascending=False), fmt={"Covered": "pct", "Games": "int"})
        st.caption(f"All weeks: {bk['covered'].mean():.0%} of {len(bk)}. Weeks 1-{market.MC.early_weeks} (when the "
                   f"app flags them): {early['covered'].mean():.0%} of {len(early)}." if len(early) else "")
