import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import futures as fu
from nfl_elo import ui
from nfl_elo.odds import expected_value, prob_to_american

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, _ = ui.season_week_picker(sched)

HOW = """
The rest of the regular season is played out **10,000 times** with the Elo model's game-by-game numbers (home field,
travel, rest, current QBs). Each simulated season also draws how much better or worse every team really is than its
rating, and ratings update after each simulated game, so hot starts carry forward.

Playoffs: 4 division winners (seeds 1-4) and 3 wild cards per conference; the 1 seed gets a bye and the better seed
hosts. Standings ties are broken by a weighted coin flip (the official tiebreakers move odds by a point or two).

**Fair odds** = the price with no vig. Type a sportsbook's win total or futures price to see its expected value.
"""
pop = ui.page_header(f"Season odds · {season}", "Playoff, division, #1 seed and Super Bowl chances, and win totals.",
                     how=HOW, settings=True)
with pop:
    n = st.select_slider("Simulations", [2000, 5000, 10000, 20000], value=10000, key="fu_n")
    sd = st.slider("Team-strength uncertainty (Elo)", 0, 80, 35, 5, key="fu_sd",
                   help="How far a team's true strength can be from its rating (one draw per simulated season).")

if season not in set(sched.loc[sched["game_type"] == "REG", "season"]):
    st.info("No regular season for this year.")
    st.stop()


@st.cache_data(show_spinner="Simulating the rest of the season…", max_entries=6)
def _sim(season, n, sd, version, cfg_key, focus, _cfg):
    return fu.simulate(ui.get_model(_cfg), ui.get_schedule(), season, n=n, strength_sd=sd, k=_cfg.k,
                       hfa=ui.get_model(_cfg).hfa, focus_week=focus)


res = _sim(season, n, sd, ui.data_version(sched), cfg.key(), ui.betting_week(sched, season), cfg)
t = res["teams"].sort_values("sb", ascending=False).reset_index(drop=True)
left = int(t["left"].max())
if left == 0:
    st.info("The regular season is over; these are the final standings' playoff odds.")

top = t.iloc[0]
ui.metric_cards([
    ("Super Bowl favorite", top["team"], f"{top['sb']:.1%} · fair {prob_to_american(top['sb']):+.0f}"),
    ("Most likely #1 seeds", " · ".join(f"{c}: {t[t['division'].str.startswith(c)].nlargest(1, 'seed1')['team'].iloc[0]}"
                                         for c in ("AFC", "NFC")), "one per conference"),
    ("Games left", f"up to {left} per team", f"{res['n']:,} simulated seasons"),
])

view = st.segmented_control("View", ["Odds", "By division", "Playoff picture"], default="Odds", key="fu_view",
                            label_visibility="collapsed") or "Odds"
cols = {"team": "Team", "record": "Record", "mean_wins": "Proj. wins", "p10_wins": "Wins 10%", "p90_wins": "Wins 90%",
        "playoffs": "Playoffs", "win_div": "Win division", "seed1": "#1 seed", "conf": "Win conference", "sb": "Win Super Bowl"}
tbl = t.rename(columns=cols)
tbl["SB fair odds"] = [prob_to_american(p) if 0 < p < 1 else np.nan for p in t["sb"]]
tbl["Playoffs fair odds"] = [prob_to_american(p) if 0 < p < 1 else np.nan for p in t["playoffs"]]
fmt = {"Proj. wins": "f1", "Wins 10%": "f0", "Wins 90%": "f0", "Playoffs": "pct", "Win division": "pct",
       "#1 seed": "pct", "Win conference": "pct1", "Win Super Bowl": "pct1", "SB fair odds": "odds",
       "Playoffs fair odds": "odds"}
pcfg = {c: st.column_config.ProgressColumn(c, format="percent", min_value=0, max_value=1)
        for c in ("Playoffs", "Win division")}
if view == "Odds":
    ui.table(tbl[list(cols.values()) + ["Playoffs fair odds", "SB fair odds"]], fmt=fmt,
             core=["Team", "Record", "Proj. wins", "Playoffs", "Win division", "#1 seed", "Win Super Bowl", "SB fair odds"],
             key="fu_tbl", height=36 * 33 + 10, column_config=pcfg)
elif view == "Playoff picture":
    pt, pg = res["picture_teams"], res["picture_games"]
    if pt.empty:
        st.info("No games left to simulate.")
    else:
        st.markdown(f"#### Week {res['picture_week']}: what each result does to the playoff race")
        c1, c2 = st.columns([1, 1])
        with c1:
            st.markdown("**Biggest games** (total change in all 32 teams' playoff chances)")
            g = pg.sort_values("leverage", ascending=False)
            ui.table(pd.DataFrame({"Game": g["game"], "Swing": g["leverage"], "Home win %": g["home_win_p"],
                                   "Also moves": g["also_moves"]}),
                     fmt={"Swing": "pct", "Home win %": "pct"}, height=36 * len(g) + 40,
                     column_config={"Swing": st.column_config.ProgressColumn(
                         "Swing", format="percent", min_value=0, max_value=float(max(g["leverage"].max(), 0.01)),
                         help="Sum over every team of |P(playoffs if home wins) − P(playoffs if away wins)|")})
        with c2:
            st.markdown("**Each team's next game**")
            tt = pt.sort_values("leverage", ascending=False)
            ui.table(pd.DataFrame({"Team": tt["team"], "vs": [("vs " if h else "@ ") + o for h, o in zip(tt["home"], tt["opp"])],
                                   "Win %": tt["p_win"], "Playoffs now": tt["po_now"], "If win": tt["po_win"],
                                   "If loss": tt["po_loss"], "At stake": tt["leverage"],
                                   "Division if win": tt["div_win"], "Division if loss": tt["div_loss"]}),
                     fmt={"Win %": "pct", "Playoffs now": "pct", "If win": "pct", "If loss": "pct", "At stake": "pct",
                          "Division if win": "pct", "Division if loss": "pct"},
                     shade={"At stake": 0.4}, core=["Team", "vs", "Win %", "Playoffs now", "If win", "If loss", "At stake"],
                     key="fu_pic", height=36 * len(tt) + 40)
        st.caption("From the same simulated seasons: playoff chances in the seasons where the team won that game vs "
                   "lost it. Early in the season every game moves a team by 15-25 points.")
else:
    for conf in ("AFC", "NFC"):
        st.markdown(f"#### {conf}")
        cs = st.columns(4)
        for c, (div, teams) in zip(cs, [(d, ts) for d, ts in fu.DIVISIONS.items() if d.startswith(conf)]):
            with c.container(border=True):
                st.markdown(f"**{div}**")
                d = t[t["team"].isin(teams)].sort_values("win_div", ascending=False)
                for r in d.itertuples():
                    st.markdown(f'<div style="display:flex; justify-content:space-between; border-left:4px solid '
                                f'{ui.team_color(r.team)}; padding-left:8px; margin:3px 0"><b>{r.team}</b> '
                                f'<span>{r.record} · {r.mean_wins:.1f} W · div {r.win_div:.0%} · PO {r.playoffs:.0%}</span></div>',
                                unsafe_allow_html=True)

st.subheader("Win total")
c1, c2 = st.columns([1, 2])
team = c1.selectbox("Team", sorted(fu.TEAMS), key="fu_team")
i = fu.TEAMS.index(team)
w = res["wins"][:, i]
line = c1.number_input("Book's win total", value=float(np.floor(w.mean()) + 0.5), step=0.5, key=f"fu_line_{team}")
po, pp, pu = fu.win_total_probs(res["wins"], i, line)
c1.markdown(f"**Over {line:g}: {po:.1%}** (fair {prob_to_american(po) if 0 < po < 1 else float('nan'):+.0f})  \n"
            f"**Under {line:g}: {pu:.1%}** (fair {prob_to_american(pu) if 0 < pu < 1 else float('nan'):+.0f})"
            + (f"  \nPush {pp:.1%}" if pp > 0 else ""))
oo = c1.number_input("Over price (optional)", value=0, step=5, key=f"fu_oo_{team}")
uo = c1.number_input("Under price (optional)", value=0, step=5, key=f"fu_uo_{team}")
if abs(oo) >= 100:
    c1.markdown(f"Over EV **${expected_value(po / max(po + pu, 1e-9), oo):+.2f}** per $100")
if abs(uo) >= 100:
    c1.markdown(f"Under EV **${expected_value(pu / max(po + pu, 1e-9), uo):+.2f}** per $100")
vals, counts = np.unique(w, return_counts=True)
with c2:
    fig = go.Figure(go.Bar(x=vals, y=counts / len(w),
                           marker_color=[ui.MODEL_COLOR if v > line else ui.VEGAS_COLOR for v in vals],
                           hovertemplate="%{x} wins<br>%{y:.1%}<extra></extra>"))
    fig.add_vline(x=line, line=dict(color="rgba(128,128,128,.7)", width=1, dash="dot"),
                  annotation_text=f"line {line:g}")
    fig.update_xaxes(title=f"{team} regular-season wins", dtick=1)
    fig.update_yaxes(tickformat=".0%", title=None)
    st.plotly_chart(ui.style_fig(fig, 300), width="stretch")
