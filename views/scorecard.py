import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import blend
from nfl_elo import scorecard as sc
from nfl_elo import ui
from nfl_elo.model.predict import current_week

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, _ = ui.season_week_picker(sched)

HOW = """
Grades the models on this season's finished games, using their **pre-game** numbers (locked at kickoff when the
app was open before the game; otherwise the model as of that week).

- **Straight up**: did the side the model favored win? **ATS**: the model's side against the pre-game spread.
  **Over/under**: the totals model's lean against the pre-game total. 52.4% breaks even at −110.
- **Log loss** (lower is better) compares the model's win % with Vegas's no-vig win %.
- **Line moved toward model**: of games whose spread moved between the opening line and kickoff, how often it moved
  toward the model's number. Well over 50% is the best early sign of a real edge (closing-line value).
- **TD props**: expected vs actual scorers, and log loss vs the books' no-vig prices where the app had them.
- **Stat props**: leans that had a sportsbook line saved before kickoff.
"""
ui.page_header(f"Model scorecard · {season}", "Is the model beating the market this season?", how=HOW)

weeks = sorted(sched.loc[(sched["season"] == season) & sched["completed"], "week"].unique())
if not weeks:
    st.info("No finished games this season yet.")
    st.stop()
cw = current_week(sched, season)


@st.cache_data(show_spinner="Grading every finished game…", max_entries=8)
def _games(season, weeks, version, cfg_key, _cfg):
    return sc.game_rows(_cfg, season, list(weeks))


g = _games(season, tuple(int(w) for w in weeks), ui.data_version(sched), cfg.key(), cfg)
if g.empty:
    st.info("No graded games yet.")
    st.stop()
v = g[g["vegas_p_home"].notna()]
ll_m = sc._ll(v["p_home"], v["home_win"].clip(0, 1))
ll_v = sc._ll(v["vegas_p_home"], v["home_win"].clip(0, 1))
ats = sc.rate(g.get("ats_result"))
ou = sc.rate(g.get("ou_result"))
mv = g.get("moved_toward_model")
ui.metric_cards([
    ("Straight up", sc._rec(g["su_right"]), f"{sc.rate(g['su_right']):.0%} · Vegas favorites {sc.rate(g['vegas_su_right']):.0%}"),
    ("Against the spread", sc._rec(g.get("ats_result")), f"{ats:.1%}" if pd.notna(ats) else "no lines",
     "pos" if pd.notna(ats) and ats > 0.524 else "neg" if pd.notna(ats) and ats < 0.476 else ""),
    ("Over / under", sc._rec(g.get("ou_result")), f"{ou:.1%}" if pd.notna(ou) else "no totals",
     "pos" if pd.notna(ou) and ou > 0.524 else "neg" if pd.notna(ou) and ou < 0.476 else ""),
    ("Log loss (lower = better)", f"{ll_m:.3f}", f"Vegas {ll_v:.3f} · {'model ahead' if ll_m < ll_v else 'Vegas ahead'}",
     "pos" if ll_m < ll_v else "neg"),
    ("Line moved toward model", f"{sc.rate(mv):.0%}" if mv is not None and pd.Series(mv).notna().any() else "—",
     f"{int(pd.Series(mv).notna().sum())} games whose line moved" if mv is not None else "needs opening lines (refresh odds early in the week)"),
])

wk = sc.weekly(g)
c1, c2 = st.columns([3, 2])
with c1:
    st.subheader("Week by week")
    ui.table(wk, fmt={"Model log loss": "f3", "Vegas log loss": "f3"})
with c2:
    st.subheader("Log loss by week")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=wk["Week"], y=wk["Model log loss"], name="Model", mode="lines+markers",
                             line=dict(color=ui.MODEL_COLOR, width=2)))
    fig.add_trace(go.Scatter(x=wk["Week"], y=wk["Vegas log loss"], name="Vegas", mode="lines+markers",
                             line=dict(color=ui.VEGAS_COLOR, width=2)))
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(title="Week", dtick=1)
    fig.update_yaxes(tickformat=".3f")
    st.plotly_chart(ui.style_fig(fig, 300), width="stretch")

with st.expander("Every graded game"):
    show = g.assign(**{"Model home %": g["p_home"], "Vegas home %": g["vegas_p_home"]})
    cols = ["week", "game", "Model home %", "Vegas home %", "su_right", "ats_side", "ats_result", "ou_pick", "ou_result",
            "moved_toward_model"]
    show = show[[c for c in cols if c in show]].rename(columns={
        "week": "Week", "game": "Game", "su_right": "SU ✓", "ats_side": "ATS side", "ats_result": "ATS ✓",
        "ou_pick": "O/U lean", "ou_result": "O/U ✓", "moved_toward_model": "Line → model"})
    ui.table(show, fmt={"Model home %": "pct1", "Vegas home %": "pct1", "SU ✓": "int", "ATS ✓": "int", "O/U ✓": "int",
                        "Line → model": "int"})

# ------------------------------------------------------------------ props
st.subheader("Player props")
t1, t2 = st.tabs(["TD scorers", "Stat props"])
with t1:
    if st.toggle("Grade TD predictions (takes a few seconds per week)", key="sc_td"):
        @st.cache_data(show_spinner="Grading TD predictions…", max_entries=4)
        def _td(season, weeks, version, cfg_key, _cfg):
            return sc.td_rows(_cfg, season, list(weeks))

        t = _td(season, tuple(int(w) for w in weeks), ui.data_version(sched), cfg.key(), cfg)
        if t.empty:
            st.info("No graded TD predictions.")
        else:
            ts = sc.td_summary(t)
            b = t[t["book_fair"].notna()]
            ui.metric_cards([
                ("Expected vs actual scorers", f"{t['p_td'].sum():.0f} / {int(t['scored'].sum())}",
                 f"{len(t):,} player-games"),
                ("Model log loss", f"{sc._ll(t['p_td'], t['scored']):.3f}", "all modeled players"),
                ("Priced by books", len(b), (f"model {sc._ll(b['p_td'], b['scored']):.3f} vs books "
                                              f"{sc._ll(b['book_fair'], b['scored']):.3f}") if len(b) else "no prices saved"),
            ])
            if len(b):
                blend.update("td", b["p_td"], b["book_fair"], b["scored"])
            ui.table(ts, fmt={"Expected TD scorers": "f1", "Actual": "int", "Model log loss": "f3",
                              "Model LL (priced)": "f3", "Book LL (priced)": "f3"})
with t2:
    s = sc.stat_rows(season, [int(w) for w in weeks])
    if s.empty:
        st.info("No stat-prop leans with a saved pre-game book line yet. Open **Stat props** before kickoff with odds "
                "refreshed and they'll be graded here.")
    else:
        blend.update("stat", pd.to_numeric(s["p_over"], errors="coerce"), pd.to_numeric(s["book_p_over"], errors="coerce"),
                     s["went_over"])
        by = s.groupby("stat").agg(Leans=("won", "size"), Won=("won", "sum"), Avg_edge=("edge", "mean")).reset_index()
        by["Hit rate"] = by["Won"] / by["Leans"]
        ui.metric_cards([("Stat-prop leans", f"{int(s['won'].sum())}-{int(len(s) - s['won'].sum())}",
                          f"{s['won'].mean():.1%} (52.4% breaks even at −110)",
                          "pos" if s["won"].mean() > 0.524 else "neg")])
        ui.table(by.rename(columns={"stat": "Stat", "Avg_edge": "Avg edge"}),
                 fmt={"Won": "int", "Avg edge": "spct", "Hit rate": "pct1"})
        with st.expander("Every graded lean"):
            ui.table(s.rename(columns=str.title), fmt={"Line": "f1", "Edge": "spct", "Actual": "f0", "Won": "int"})

with st.expander("How much prop edges trust the model vs the book"):
    fit = blend.load()
    rows = []
    for kind, label in (("td", "TD props"), ("stat", "Stat props")):
        f = fit.get(kind) or {}
        rows.append({"Props": label, "Weight on model now": blend.weight(kind), "Graded bets": f.get("n", 0),
                     "Best fit on those": f.get("w"), "Model log loss": f.get("model_ll"),
                     "Book log loss": f.get("book_ll")})
    ui.table(pd.DataFrame(rows), fmt={"Weight on model now": "pct", "Graded bets": "int", "Best fit on those": "pct",
                                      "Model log loss": "f3", "Book log loss": "f3"})
    st.caption(f"Prop edges use weight × model + (1 − weight) × book. It starts at {blend.DEFAULT['td']:.0%} and moves "
               f"toward the best fit on your graded pre-kickoff prices as they pile up ({blend.PRIOR_N:.0f} graded bets "
               "count as much as the starting value). Grade TD props above to update it.")
