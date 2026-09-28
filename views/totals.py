import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.td import ui as td_ui
from nfl_elo.totals import service
from nfl_elo.totals import ui as tui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched)
pop = ui.page_header(f"Over / under · Week {week}", "Projected points for every game and team, next to the Vegas totals.",
                     how="""
Projected points come from each team's offense and defense ratings (not the Vegas line), plus QB changes, domes, wind,
rain and snow. Over/under probabilities are **calibrated against past closing lines**, so they stay close to 50%
unless the model strongly disagrees with the market.

**History at this gap** = how the model did in past seasons when it disagreed with the closing total by this much.
🔒 = kicked off, numbers frozen.
""", settings=True)
tcfg = tui.totals_settings(pop)
df, teams, info = tui.totals_week(cfg, season, week, tcfg)
if df.empty:
    st.warning("No games this week.")
    st.stop()
bt = tui.get_backtest(tcfg.key(), ui.data_version(sched), tcfg)
bets = bt["bets"]

big = df[(df["diff"].abs() >= 3) & ~df["locked"]]
ui.metric_cards([
    ("Games", len(df), f"{int(df['total_line'].notna().sum())} with Vegas totals"),
    ("Model ≥ 3 pts off Vegas", len(big), ", ".join(big["matchup"]) or "none"),
    ("Highest projected", f"{df['total'].max():.1f}", df.loc[df["total"].idxmax(), "matchup"]),
    ("Lowest projected", f"{df['total'].min():.1f}", df.loc[df["total"].idxmin(), "matchup"]),
])
if info.get("espn_error"):
    st.caption("ESPN unavailable, using nflverse lines.")
if tcfg.use_weather:
    st.caption(f"Weather forecasts loaded for {info.get('forecasts', 0)} outdoor game(s).")

# ---------------------------------------------------------------- game totals
view = df.sort_values(["gameday", "gametime"])
fig = go.Figure()
for r in view.itertuples():
    if pd.notna(r.total_line):
        fig.add_trace(go.Scatter(x=[r.total_line, r.total], y=[r.matchup] * 2, mode="lines",
                                 line=dict(color="rgba(128,128,128,.45)", width=2), hoverinfo="skip", showlegend=False))
fig.add_trace(go.Scatter(x=view["total_line"], y=view["matchup"], mode="markers", name="Vegas total",
                         marker=dict(color=ui.VEGAS_COLOR, size=11, line=dict(color="white", width=2)),
                         hovertemplate="%{y}<br>Vegas %{x}<extra></extra>"))
fig.add_trace(go.Scatter(x=view["total"], y=view["matchup"], mode="markers", name="Model",
                         marker=dict(color=ui.MODEL_COLOR, size=11, line=dict(color="white", width=2)),
                         hovertemplate="%{y}<br>Model %{x:.1f}<extra></extra>"))
fig.update_xaxes(title="Total points")
fig.update_yaxes(autorange="reversed")
st.plotly_chart(ui.style_fig(fig, height=max(300, 32 * len(view) + 80)), width="stretch")



def fmt_price(o):
    return f"{o:+.0f}" if pd.notna(o) else "–"


table = pd.DataFrame({
    "": ["🔒" if x else "" for x in view["locked"]],
    "Game": view["matchup"],
    "Kickoff": pd.to_datetime(view["gameday"]).dt.strftime("%a %m/%d") + " " + view["gametime"].fillna(""),
    "Model total": view["total"], "Vegas total": view["total_line"], "Diff": view["diff"],
    "Lean": view["pick"], "Model %": view["pick_p"], "Edge": view["edge"], "EV / $100": view["ev_per_100"],
    "O / U price": [f"{fmt_price(o)} / {fmt_price(u)}" for o, u in zip(view["over_odds"], view["under_odds"])],
    "History at this gap": [tui.confidence_note(d, bets) for d in view["diff"]],
    "Weather": [tui.wx_text(r) for r in view.to_dict("records")],
    "Final": [f"{int(a + h)}" if c else "" for a, h, c in
              zip(view["away_score"].fillna(0), view["home_score"].fillna(0), view["completed"])],
})
ui.table(table, fmt={"Model total": "f1", "Vegas total": "f1", "Diff": "sf1", "Model %": "pct1", "Edge": "spct",
                     "EV / $100": "smoney"}, shade={"Edge": 0.08, "EV / $100": 15},
         core=["", "Game", "Kickoff", "Model total", "Vegas total", "Diff", "Lean", "Model %", "Edge", "EV / $100",
               "Weather", "Final"], key="tot_tbl",
         column_config={"Diff": st.column_config.Column(help="Model − Vegas"),
                        "Model %": st.column_config.Column(help="Calibrated chance the lean wins (pushes excluded)"),
                        "Edge": st.column_config.Column(help="Model % − Vegas no-vig %")})
b = bets.set_index("min_diff")
st.caption(f"Past record ({bt['test'][0]}–{bt['test'][-1]}, bets at the real closing prices): when the model disagreed by "
           f"≥3 pts it went {b.loc[3, 'win_rate']:.1%} ({int(b.loc[3, 'bets'])} bets, ROI {b.loc[3, 'roi']:+.1%}); by ≥4 pts, "
           f"{b.loc[4, 'win_rate']:.1%} ({int(b.loc[4, 'bets'])} bets, ROI {b.loc[4, 'roi']:+.1%}). Break-even at −110 is 52.4%. "
           "These samples are too small to prove an edge. Use the Bet tracker to find out.")

# ---------------------------------------------------------------- team totals
st.subheader("Team totals")
tv = teams.sort_values(["gameday", "gametime", "home"])
tt = pd.DataFrame({
    "": ["🔒" if x else "" for x in tv["locked"]],
    "Team": tv["team"], "Opp": tv["opp"], "Model pts": tv["proj"], "Vegas implied": tv["implied"],
    "Diff": tv["diff"], "Model % over implied": tv["p_over_implied"],
    "Book line": tv["tt_line"], "Over / Under": [f"{fmt_price(o)} / {fmt_price(u)}" for o, u in
                                                zip(tv["tt_over_odds"], tv["tt_under_odds"])],
    "Lean": tv["tt_pick"].fillna(""), "Edge": tv["tt_edge"], "EV / $100": tv["tt_ev"],
    "Actual": [int(a) if c and pd.notna(a) else None for a, c in zip(tv["actual"], tv["completed"])],
})
ui.table(tt, fmt={"Model pts": "f1", "Vegas implied": "f1", "Diff": "sf1", "Model % over implied": "pct1",
                  "Book line": "f1", "Edge": "spct", "EV / $100": "smoney", "Actual": "int"},
         shade={"Edge": 0.08, "EV / $100": 15},
         core=["", "Team", "Opp", "Model pts", "Vegas implied", "Diff", "Book line", "Lean", "Edge", "EV / $100", "Actual"],
         key="tt_tbl", column_config={"Vegas implied": st.column_config.Column(help="(total ± spread) / 2")})
st.caption("Vegas implied team total comes from the spread and total. In testing the model's team projections were "
           "nearly as accurate as that number but showed no betting edge, so treat team-total leans as weak.")

with st.expander("Team-total prices: fetch or enter", icon=":material/download:",
                 expanded="tt_fetch_msg" in st.session_state):
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    td_ui.show_fetch_report("tt_fetch_msg")
    td_ui.sgo_refresh_button(games, "tt_fetch_msg")
    allm = service.load_team_manual()
    mine = [m for m in allm if int(m.get("season", 0)) == season and int(m.get("week", 0)) == week]
    rest = [m for m in allm if m not in mine]
    grouped = {}
    for m in mine:
        g = grouped.setdefault((m["team"], m.get("point"), m.get("book")), {"team": m["team"], "line": m.get("point"),
                                                                             "book": m.get("book")})
        g["over" if m["side"] == "Over" else "under"] = m["price"]
    ed = st.data_editor(pd.DataFrame(list(grouped.values()), columns=["team", "line", "over", "under", "book"]),
                        num_rows="dynamic", width="stretch", key=f"tt_manual_{season}_{week}", column_config={
                            "team": st.column_config.SelectboxColumn("Team", options=sorted(teams["team"]), required=True),
                            "line": st.column_config.NumberColumn("Line", format="%.1f", required=True),
                            "over": st.column_config.NumberColumn("Over odds", format="%+d"),
                            "under": st.column_config.NumberColumn("Under odds", format="%+d"),
                            "book": st.column_config.TextColumn("Book", default="Manual")})
    if st.button("Save team-total prices"):
        gid = dict(zip(teams["team"], teams["game_id"]))
        rows = []
        for r in ed.dropna(subset=["team", "line"]).to_dict("records"):
            for side, col in (("Over", "over"), ("Under", "under")):
                if pd.notna(r.get(col)):
                    rows.append({"season": season, "week": week, "game_id": gid.get(r["team"]), "team": r["team"],
                                 "side": side, "price": float(r[col]), "point": float(r["line"]),
                                 "book": r.get("book") or "Manual"})
        service.save_team_manual(rest + rows)
        st.success(f"Saved {len(rows)} price(s).")
        st.rerun()

# ---------------------------------------------------------------- breakdown
st.subheader("Why? Game breakdown")
pick = st.selectbox("Game", view["matchup"].tolist())
r = view[view["matchup"] == pick].iloc[0]
rows = [
    ("League average (per team)", r["league_avg"] * 2, "both teams"),
    (f"{r['home_team']} offense", r["home_off"], "points above average it scores"),
    (f"{r['away_team']} defense", r["away_def"], "points above average it allows"),
    (f"{r['away_team']} offense", r["away_off"], ""),
    (f"{r['home_team']} defense", r["home_def"], ""),
    ("QB change vs. usual starter", r["qb_home"] + r["qb_away"], f"{r['home_team']} {r['qb_home']:+.1f}, "
                                                                  f"{r['away_team']} {r['qb_away']:+.1f}"),
    ("Dome / closed roof", r["wx_indoor"], ""),
    ("Wind", r["wx_wind"], f"{r['wind']:.0f} mph" if pd.notna(r.get("wind")) else "no data"),
    ("Rain", r.get("wx_rain", 0.0), f"{r.get('rain_p', 0) or 0:.0%} chance at kickoff"),
    ("Snow", r.get("wx_snow", 0.0), f"{r.get('snow_p', 0) or 0:.0%} chance at kickoff"),
]
bd = pd.DataFrame(rows, columns=["Component", "Points", "Note"])
bd = bd[(bd["Points"].abs() > 0.05) | (bd.index == 0)]
c1, c2 = st.columns([3, 2])
with c1:
    st.dataframe(pd.concat([bd, pd.DataFrame([("Projected total", r["total"], f"{r['home_team']} {r['home_pts']:.1f} – "
                                                                             f"{r['away_team']} {r['away_pts']:.1f}")],
                                             columns=bd.columns)]), hide_index=True, width="stretch",
                 column_config={"Points": st.column_config.NumberColumn(format="%+.1f")})
with c2:
    if pd.notna(r["total_line"]):
        st.metric("Vegas total", f"{r['total_line']:.1f}", delta=f"model {r['diff']:+.1f}", delta_color="off")
        st.markdown(f"**P(over) {r['p_over']:.1%} · P(under) {r['p_under']:.1%}**"
                    + (f" · push {r['p_push']:.1%}" if r["p_push"] > 0.001 else ""))
        st.caption(tui.confidence_note(r["diff"], bets))
    st.markdown(f"Weather: {tui.wx_text(r.to_dict())}")
