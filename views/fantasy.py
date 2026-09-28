import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import fantasy as ff
from nfl_elo import fantasy_ui
from nfl_elo import ui
from nfl_elo.data import espn_fantasy
from nfl_elo.model.injuries import norm_name
from nfl_elo.td import data as tdd
from nfl_elo.td import ui as tui
from nfl_elo.td.odds import link_names
from nfl_elo.totals import ui as tot_ui
from nfl_elo.yards import service as ys
from nfl_elo.yards import ui as yui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)

ui.page_header(f"Fantasy (PPR) · Week {week}", "Projections from the app's stat, TD and game models, compared with "
               "ESPN, plus matchups, start/sit and rest-of-season rankings.", how="""
**Scoring (standard PPR):** 0.04/passing yd, 4/passing TD, −2/INT, 0.1/rushing or receiving yd, 6/rushing or receiving
TD, 1/reception, −2/fumble lost, 2/two-point conversion.

**Range** = 10th to 90th percentile outcome. **Matchup** grades the opponent by PPR points it allows to the position
(this season, shrunk toward last season): A = allows 15%+ more than average, F = 15%+ less.

**Start / sit:** chance each player outscores the other, from their projections and ranges.
**Rest of season:** this week's per-game projection re-scaled for each remaining opponent.
""")

fit = fantasy_ui.get_fit()
yfit, yframes = yui.get_model()
games = sched[(sched["season"] == season) & (sched["week"] == week)]
rosters = None
if season == tdd.current_season():
    try:
        rosters = tdd.load_current_rosters(season)
    except Exception:
        rosters = None
lines = tui.game_lines_for_week(cfg, season, week)
fc = tot_ui.get_forecasts(tuple(games["game_id"]), games)
yd = ys.week_yards(yfit, yframes, sched, season, week, ui.get_injuries(season)[0], rosters, lines, fc)
players, _, _ = tui.td_week(season, week, cfg, {"use_injuries": True, "questionable": 0.85, "doubtful": 0.25,
                                                 "margin": 0.12})
if yd.empty or players.empty:
    st.warning("No players to project this week.")
    st.stop()
proj = ff.week_projections(yd, players, fit)

# ---------------------------------------------------------------- ESPN
espn, espn_err = pd.DataFrame(), None
try:
    espn = espn_fantasy.week_projections(season, week)
except Exception as e:  # network blocked, endpoint changed, projections not posted yet
    espn_err = str(e)[:200]
if not espn.empty:
    proj["name_key"] = proj["player"].map(norm_name)
    e = espn.rename(columns={"team": "espn_team"}).copy()
    # match on name within the same team (surname fallback for nicknames), then name alone for traded players
    e["game_id"] = e["espn_team"].map({t: g for g, h, a in zip(games["game_id"], games["home_team"], games["away_team"])
                                       for t in (h, a)})
    e = e[e["game_id"].notna()]
    e["name_key"] = link_names(e[["game_id", "name_key"]], proj[["game_id", "name_key"]])
    keep = ["game_id", "name_key", "espn_ppr", "pass_yds", "pass_td", "int", "rush_yds", "rec", "rec_yds", "td"]
    proj = proj.merge(e[keep].drop_duplicates(["game_id", "name_key"]).rename(
        columns={c: f"espn_{c}" for c in keep[3:]}), on=["game_id", "name_key"], how="left")
else:
    proj["espn_ppr"] = np.nan
    why = ("ESPN couldn't be reached from this computer or network" if espn_err and "HTTPSConnectionPool" in espn_err
           else (espn_err or "ESPN hasn't posted projections for this week yet"))
    st.info(f"ESPN projections aren't available right now ({why}). Model projections are shown on their own.")
proj["diff"] = proj["proj"] - proj["espn_ppr"]
allowed = ff.points_allowed(yframes["px"], season)
_ratio = allowed.set_index(["opp", "pos_group"])["ratio"].to_dict()
proj["matchup_ratio"] = [_ratio.get((o, p), np.nan) for o, p in zip(proj["opp"], proj["pos_group"])]
proj["matchup"] = proj["matchup_ratio"].map(ff.grade)

tab_proj, tab_ss, tab_ros, tab_how = st.tabs(["Projections", "Start / sit", "Rest of season", "How it works"])

with tab_proj:
    # ---------------------------------------------------------------- filters + table
    f1, f2, f3, f4 = st.columns([2, 2, 1.4, 1.6])
    pos = f1.segmented_control("Position", ["All", "QB", "RB", "WR", "TE"], default="All", key="ff_pos") or "All"
    game = f2.selectbox("Game", ["All games"] + sorted(proj["matchup_str"].dropna().unique()), key="ff_game")
    min_pts = f3.slider("Min projection", 0.0, 20.0, 4.0, 0.5, key="ff_min")
    search = f4.text_input("Search player", key="ff_search")
    v = proj[proj["proj"] >= min_pts]
    if pos != "All":
        v = v[v["pos_group"] == pos]
    if game != "All games":
        v = v[v["matchup_str"] == game]
    if search:
        v = v[v["player"].str.contains(search, case=False)]

    m = v["espn_ppr"].notna()
    cards = [("Players", len(v), pos if pos != "All" else "all positions"),
             ("Top projection", v.iloc[0]["player"] if len(v) else "—", f"{v.iloc[0]['proj']:.1f} pts" if len(v) else "")]
    if not espn.empty:
        cards += [("Matched to ESPN", f"{int(m.sum())} of {len(v)}", ""),
                  ("Avg model − ESPN", f"{v.loc[m, 'diff'].mean():+.1f} pts" if m.any() else "—",
                   "positive = model higher than ESPN")]
    ui.metric_cards(cards)


    def stat_line(r) -> str:
        parts = []
        if r["x_pass_yds"] > 1:
            parts.append(f"{r['x_pass_yds']:.0f} pass yds, {r['x_pass_td']:.1f} TD, {r['x_int']:.1f} INT")
        if r["x_rush_yds"] > 1:
            parts.append(f"{r['x_rush_yds']:.0f} rush yds")
        if r["x_rec"] > 0.3:
            parts.append(f"{r['x_rec']:.1f} rec, {r['x_rec_yds']:.0f} yds")
        parts.append(f"{r['x_td']:.2f} TD")
        return " · ".join(parts)


    v = v.reset_index(drop=True)
    table = pd.DataFrame({
        "Player": v["player"], "Pos": v["pos_group"], "Team": v["team"], "Opp": v["opp"], "Matchup": v["matchup"],
        "Model": v["proj"], "Range (10–90%)": [f"{a:.1f} – {b:.1f}" for a, b in zip(v["floor"], v["ceiling"])],
        "Last 6": ui.recent_values(yframes["px"], v["player_id"], "act_fantasy_points_ppr"),
        "ESPN": v["espn_ppr"], "Model − ESPN": v["diff"],
        "Projected stats": [stat_line(r) for _, r in v.iterrows()],
        "Status": [f"{s} ({p:.0%} to play)" if isinstance(s, str) and p < 1 else (s if isinstance(s, str) else "")
                   for s, p in zip(v["status"], v["play_prob"])],
        "Game": v["matchup_str"],
    })
    top = float(max(v["proj"].max() if len(v) else 25, 25))
    if espn.empty:
        table = table.drop(columns=["ESPN", "Model − ESPN"])
    st.caption("Click a row for the player's breakdown.")
    picked = ui.table(table, fmt={"ESPN": "f1", "Model − ESPN": "sf1"}, key="ff_tbl", select=True,
                      core=["Player", "Pos", "Team", "Opp", "Matchup", "Model", "Range (10–90%)", "Last 6", "ESPN",
                            "Model − ESPN"],
                      height=min(720, 36 * len(table) + 40), column_config={
        "Model": st.column_config.ProgressColumn("Model PPR", format="%.1f", min_value=0, max_value=top,
                                                 help="Expected PPR points (× chance he plays if questionable)"),
        "ESPN": st.column_config.Column("ESPN PPR", help="ESPN's projected stat line, scored PPR"),
        "Matchup": st.column_config.Column(help="Opponent's PPR points allowed to this position: A = easiest, F = toughest"),
        "Last 6": st.column_config.LineChartColumn("Last 6", help="PPR points in his last 6 games", y_min=0),
    })

    # ---------------------------------------------------------------- model vs ESPN chart
    if m.any():
        st.subheader("Model vs ESPN")
        colors = {"QB": ui.MODEL_COLOR, "RB": ui.VEGAS_COLOR, "WR": "#2ca58d", "TE": "#9467bd"}
        fig = go.Figure()
        vm = v[m]
        for p, d in vm.groupby("pos_group"):
            fig.add_trace(go.Scatter(x=d["espn_ppr"], y=d["proj"], mode="markers", name=p,
                                     marker=dict(color=colors.get(p), size=8, line=dict(color="white", width=1)),
                                     text=d["player"] + " (" + d["team"] + ")",
                                     hovertemplate="%{text}<br>ESPN %{x:.1f} · model %{y:.1f}<extra></extra>"))
        hi = float(max(vm["espn_ppr"].max(), vm["proj"].max())) + 2
        fig.add_trace(go.Scatter(x=[0, hi], y=[0, hi], mode="lines", line=dict(color="rgba(128,128,128,.5)", width=1, dash="dot"),
                                 hoverinfo="skip", showlegend=False))
        fig.update_xaxes(title="ESPN projected PPR", range=[0, hi])
        fig.update_yaxes(title="Model projected PPR", range=[0, hi])
        st.plotly_chart(ui.style_fig(fig, 460), width="stretch")
        st.caption("Above the dotted line = the model is higher than ESPN.")

    # ---------------------------------------------------------------- player breakdown
    st.subheader("Player breakdown")
    labels = (v["player"] + " (" + v["team"] + ", " + v["pos_group"] + ")").tolist()
    if labels:
        if picked is not None and picked < len(labels):
            st.session_state["ff_pick"] = labels[picked]
        if st.session_state.get("ff_pick") not in labels:
            st.session_state.pop("ff_pick", None)
        r = v.iloc[labels.index(st.selectbox("Player", labels, key="ff_pick"))]
        comp = pd.DataFrame([(lab, r[col], r[col] * pts) for col, (lab, pts) in ff.COMPONENTS.items()],
                            columns=["Component", "Expected", "Points"])
        comp = comp[comp["Points"].abs() > 0.05]
        left, right = st.columns([3, 2])
        with left:
            fig = go.Figure(go.Bar(x=comp["Points"], y=comp["Component"], orientation="h",
                                   marker_color=[ui.MODEL_COLOR if x >= 0 else ui.VEGAS_COLOR for x in comp["Points"]],
                                   hovertemplate="%{y}: %{x:.2f} pts<extra></extra>"))
            fig.update_xaxes(title="PPR points")
            st.plotly_chart(ui.style_fig(fig, 60 + 36 * len(comp)), width="stretch")
        with right:
            st.markdown(f"**{r['proj']:.1f} projected PPR** (floor {r['floor']:.1f}, median {r['median']:.1f}, "
                        f"ceiling {r['ceiling']:.1f})" + (f"  \nESPN: **{r['espn_ppr']:.1f}**" if pd.notna(r["espn_ppr"]) else ""))
            rows = [("Passing yards", r["x_pass_yds"], r.get("espn_pass_yds")), ("Passing TDs", r["x_pass_td"], r.get("espn_pass_td")),
                    ("Interceptions", r["x_int"], r.get("espn_int")), ("Rushing yards", r["x_rush_yds"], r.get("espn_rush_yds")),
                    ("Receptions", r["x_rec"], r.get("espn_rec")), ("Receiving yards", r["x_rec_yds"], r.get("espn_rec_yds")),
                    ("Rush + rec TDs", r["x_td"], r.get("espn_td"))]
            sl = pd.DataFrame([(a, b, c_) for a, b, c_ in rows if (b or 0) > 0.05 or (pd.notna(c_) and c_ > 0.05)],
                              columns=["Stat", "Model", "ESPN"])
            if sl["ESPN"].isna().all():
                sl = sl.drop(columns=["ESPN"])
            st.dataframe(sl, hide_index=True, width="stretch", column_config={
                "Model": st.column_config.NumberColumn(format="%.1f"), "ESPN": st.column_config.NumberColumn(format="%.1f")})
            if r["play_prob"] < 1:
                st.caption(f"{r['status']}: projection is × {r['play_prob']:.0%} chance to play "
                           f"({r['proj_if_plays']:.1f} if he plays).")


# ---------------------------------------------------------------- how well it holds up
with tab_how:
    bt = fantasy_ui.get_backtest()
    st.markdown(f"""
Each piece of the PPR score comes from a model already in the app, and the projection is the sum of their expectations:
passing / rushing / receiving yards, **receptions** (targets × catch rate) and **interceptions** (pass attempts × INT rate,
negative binomial) from the stat-prop model; rushing + receiving TDs from the TD model; passing TDs = the TD model's team
passing TDs × the QB's share of attempts; fumbles lost per touch (QB {fit.fl_rate.get('QB', 0):.4f}, RB {fit.fl_rate.get('RB', 0):.4f},
WR {fit.fl_rate.get('WR', 0):.4f}, TE {fit.fl_rate.get('TE', 0):.4f}). Floor / ceiling come from how actual scores spread around
projections of the same size.

**Out-of-sample test** (models fit on {bt['train'][0]}–{bt['train'][-1]}, tested on {bt['test'][0]}–{bt['test'][-1]}):
""")
    t = bt["table"].rename(columns={"pos": "Pos", "player_games": "Player-games", "mean_proj": "Avg projection",
                                    "mean_actual": "Avg actual", "mae": "Avg miss (pts)", "corr": "Correlation",
                                    "below_floor": "Below floor (want 10%)", "above_ceiling": "Above ceiling (want 10%)"})
    st.dataframe(t.drop(columns=["scoring_check_mae"]), hide_index=True, width="stretch", column_config={
        "Avg projection": st.column_config.NumberColumn(format="%.1f"), "Avg actual": st.column_config.NumberColumn(format="%.1f"),
        "Avg miss (pts)": st.column_config.NumberColumn(format="%.2f"), "Correlation": st.column_config.NumberColumn(format="%.2f"),
        "Below floor (want 10%)": st.column_config.NumberColumn(format="percent"),
        "Above ceiling (want 10%)": st.column_config.NumberColumn(format="percent")})
    st.caption("Fantasy scores are very noisy week to week: even good projections miss by 5-6 points on average.")

# ---------------------------------------------------------------- start / sit
with tab_ss:
    opts = proj.sort_values("proj", ascending=False)
    lab = (opts["player"] + " (" + opts["team"] + ", " + opts["pos_group"] + ")").tolist()
    pick = st.multiselect("Compare 2-4 players", lab, default=lab[:2], max_selections=4, key="ff_ss")
    if len(pick) >= 2:
        rows = [opts.iloc[lab.index(p)] for p in pick]
        best = max(rows, key=lambda r: r["proj"])
        cols = st.columns(len(rows))
        for c, r in zip(cols, rows):
            others = [o for o in rows if o is not r]
            wins = np.mean([ff.beat_prob(r, o) for o in others])
            with c.container(border=True):
                st.markdown(f'<div style="border-left:4px solid {ui.team_color(r["team"])}; padding-left:8px">'
                            f'<b>{r["player"]}</b><br><span class="muted-note">{r["pos_group"]} · {r["team"]} vs {r["opp"]} · '
                            f'matchup {r["matchup"]}</span></div>', unsafe_allow_html=True)
                st.metric("Projection", f"{r['proj']:.1f}", f"floor {r['floor']:.1f} · ceiling {r['ceiling']:.1f}",
                          delta_color="off")
                st.markdown(ui.chip(f"beats the others {wins:.0%}", "good" if r is best else "muted")
                            + (ui.status_chip(r["status"]) if isinstance(r["status"], str) else ""),
                            unsafe_allow_html=True)
        st.success(f"**Start {best['player']}**: highest projection ({best['proj']:.1f}).")
        if len(rows) == 2:
            a, b = rows
            st.caption(f"{a['player']} outscores {b['player']} {ff.beat_prob(a, b):.0%} of the time. Need a big week? "
                       f"The higher ceiling is {max(rows, key=lambda r: r['ceiling'])['player']} "
                       f"({max(r['ceiling'] for r in rows):.1f}).")

# ---------------------------------------------------------------- rest of season
with tab_ros:
    ros = ff.rest_of_season(proj, sched, season, week, allowed)
    p2 = st.pills("Position", ["QB", "RB", "WR", "TE"], default="RB", key="ff_ros_pos") or "RB"
    r2 = ros[ros["pos_group"] == p2].head(60).rename(columns={
        "rank": "Rank", "player": "Player", "team": "Team", "games_left": "Games left", "ros_pts": "ROS points",
        "per_game": "Per game", "sos": "Schedule ease"})
    r2["Schedule"] = r2["Schedule ease"].map(ff.grade)
    ui.table(r2[["Rank", "Player", "Team", "Games left", "ROS points", "Per game", "Schedule"]],
             fmt={"ROS points": "f1", "Per game": "f1"}, height=min(760, 36 * len(r2) + 40),
             column_config={"Schedule": st.column_config.Column(help="Average remaining opponent: A = easiest")})
    st.caption("Rest of season = this week's projection per game (with a neutral opponent) × each remaining opponent's "
               "points allowed to the position. Injured players are projected as if they return next week.")
    with st.expander("PPR points each defense allows vs league average (green = easier matchup)"):
        piv = (allowed.pivot(index="opp", columns="pos_group", values="ratio") - 1).reset_index().rename(
            columns={"opp": "Defense"})
        ui.table(piv, fmt={c: "spct" for c in ("QB", "RB", "WR", "TE")},
                 shade={c: 0.3 for c in ("QB", "RB", "WR", "TE")}, height=36 * 33 + 10)
