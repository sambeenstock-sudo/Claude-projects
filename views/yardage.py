import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.snapshots import lock_table
from nfl_elo.td import data as tdd
from nfl_elo.td import ui as td_ui
from nfl_elo.totals import ui as tot_ui
from nfl_elo.yards import model as ym
from nfl_elo.yards import service as ys
from nfl_elo.yards import ui as yui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)


fit, frames = yui.get_model()
games = sched[(sched["season"] == season) & (sched["week"] == week)]
use_inj = st.sidebar.toggle("Apply injury report", value=True, key="yd_inj")
injuries = ui.get_injuries(season)[0] if use_inj else None
rosters = None
if season == tdd.current_season():
    try:
        rosters = tdd.load_current_rosters(season)
    except Exception:
        pass
lines = td_ui.game_lines_for_week(cfg, season, week)
fc = tot_ui.get_forecasts(tuple(games["game_id"]), games)
p = ys.week_yards(fit, frames, sched, season, week, injuries, rosters, lines, fc)

st.title(f"📏 Player stat props · {season} Week {week}")
if p.empty:
    st.warning("No players to project this week.")
    st.stop()
stat = st.radio("Stat", list(ym.STATS), format_func=lambda k: ym.STATS[k]["label"], horizontal=True, key="yd_stat")
v = ym.STATS[stat]
d = p[p[f"exp_{stat}"] >= ym.MIN_LINE_EXP[stat] * 0.6].copy()
d = ys.attach_lines(d, ys.consensus_lines(games, season, week, stat), fit, stat)
d = lock_table(d.assign(_s=stat), games, ["game_id", "player_id", "_s"],
               [f"exp_{stat}", f"med_{stat}", f"p10_{stat}", f"p90_{stat}", "line", "p_over", "book_p_over", "lean",
                "lean_p", "edge", "ev_per_100", "lean_price", "best_over", "best_under"], ys.DATA_DIR / "yardage_snapshots.json")
num = ["line", "p_over", "book_p_over", "lean_p", "edge", "ev_per_100", "lean_price", "best_over", "best_under"]
d[num] = d[num].apply(pd.to_numeric, errors="coerce")  # snapshot round-trips can leave object dtype
d = d.sort_values(f"exp_{stat}", ascending=False)

c = st.columns(4)
c[0].metric("Players", len(d))
c[1].metric("With book lines", int(d["line"].notna().sum()))
top = d.iloc[0]
unit = v.get("unit", "yds")
fmt = ".0f" if unit == "yds" else ".1f"
c[2].metric("Top projection", top["player"], f"{top[f'exp_{stat}']:{fmt}} {unit}", delta_color="off")
wx = sum(1 for g in fc.values() if g.get("wind") is not None)
c[3].metric("Weather forecasts", wx, help="Outdoor games with an Open-Meteo kickoff forecast; wind, rain and snow "
                                           "lower passing/receiving")

td_ui.odds_notice(games, int(d["line"].notna().sum()),
                  {gid: v.get("fetched_at") for gid, v in ys.load_store().items()
                   if gid in set(games["game_id"]) and v.get("rows")},
                  "📥 Sportsbook yardage lines")
with st.expander("📥 Sportsbook yardage lines: fetch or enter", expanded="yd_fetch_msg" in st.session_state):
    td_ui.show_fetch_report("yd_fetch_msg")
    td_ui.sgo_refresh_button(games, "yd_fetch_msg")
    allm = ys.load_manual()
    mine = [m for m in allm if int(m.get("season", 0)) == season and int(m.get("week", 0)) == week]
    rest = [m for m in allm if m not in mine]
    opts = (d["player"] + " (" + d["team"] + ")").tolist()
    ed = st.data_editor(pd.DataFrame(mine, columns=["label", "stat", "line", "over", "under", "book"]), num_rows="dynamic",
                        width="stretch", key=f"yd_manual_{season}_{week}", column_config={
                            "label": st.column_config.SelectboxColumn("Player", options=sorted(set(opts)), required=True),
                            "stat": st.column_config.SelectboxColumn("Stat", options=list(ym.STATS), default=stat, required=True),
                            "line": st.column_config.NumberColumn("Line", format="%.1f", required=True),
                            "over": st.column_config.NumberColumn("Over odds", format="%+d"),
                            "under": st.column_config.NumberColumn("Under odds", format="%+d"),
                            "book": st.column_config.TextColumn("Book", default="Manual")})
    if st.button("Save yardage lines"):
        lab = dict(zip(opts, d[["player", "game_id"]].to_dict("records")))
        rows = []
        for r in ed.dropna(subset=["label", "line"]).to_dict("records"):
            info = lab.get(r["label"], {})
            rows.append({**r, "season": season, "week": week, "player": info.get("player", r["label"]),
                         "game_id": info.get("game_id")})
        ys.save_manual(rest + rows)
        st.success(f"Saved {len(rows)} line(s).")
        st.rerun()

table = pd.DataFrame({
    "": ["🔒" if x else "" for x in d["locked"]],
    "Player": d["player"], "Pos": d["position"], "Team": d["team"], "Opp": d["opp"],
    "Projection": d[f"exp_{stat}"], "Median": d[f"med_{stat}"],
    "80% range": [f"{a:.0f}–{b:.0f}" for a, b in zip(d[f"p10_{stat}"], d[f"p90_{stat}"])],
    "Book line": d["line"], "Model P(over)": d["p_over"], "Book P(over)": d["book_p_over"],
    "Lean": d["lean"].fillna(""), "Edge": d["edge"], "Price": d["lean_price"].map(td_ui.american),
    "EV / $100": d["ev_per_100"], "Status": d["status"].fillna(""), "Game": d["matchup_str"],
})
st.dataframe(table, hide_index=True, width="stretch", height=min(720, 36 * len(table) + 40), column_config={
    "Projection": st.column_config.NumberColumn(format="%.1f" if unit == "yds" else "%.2f", help="Expected (mean) value"),
    "Median": st.column_config.NumberColumn(format="%.0f", help="Half the time he goes over this"),
    "Book line": st.column_config.NumberColumn(format="%.1f"),
    "Model P(over)": st.column_config.NumberColumn(format="percent"),
    "Book P(over)": st.column_config.NumberColumn(format="percent", help="No-vig, median across books"),
    "Edge": st.column_config.NumberColumn(format="percent"),
    "EV / $100": st.column_config.NumberColumn(format="$%.2f")})
st.caption("Yardage is skewed: the mean projection sits above the median, because big games pull the average up. "
           "Books set lines near the median, so compare the line with **Median**. 🔒 = kicked off, numbers frozen.")

# ---------------------------------------------------------------- drill-down
st.subheader("🔍 Player breakdown")
labels = (d["player"] + " (" + d["team"] + ")").tolist()
pick = st.selectbox("Player", labels, key="yd_pick")
r = d.iloc[labels.index(pick)]
l, rgt = st.columns([3, 2])
with rgt:
    st.dataframe(ys.explain(r, fit, stat), hide_index=True, width="stretch")
    default_line = float(r["line"]) if pd.notna(r["line"]) else float(np.floor(r[f"med_{stat}"]) + 0.5)
    custom = st.number_input("Try a line", value=default_line, step=0.5, key=f"yd_line_{pick}_{stat}")
    po = float(ym.prob_over([custom], [r[f"exp_{stat}"]], fit, stat)[0])
    st.markdown(f"**P(over {custom:g}) = {po:.1%}** · P(under) = {1 - po:.1%}")
    if not bool(r.get("locked", False)):
        from nfl_elo import parlay
        at_book = pd.notna(r["line"]) and float(r["line"]) == float(custom)
        mkt = ym.STATS[stat]["label"]
        ui.parlay_popover(st, {f"{side} {custom:g}": parlay.yard_leg(
            r, mkt, side, custom, po, (r["best_over"] if side == "Over" else r["best_under"]) if at_book else None)
            for side in ("Over", "Under")}, key=f"yd_{r['player_id']}_{stat}_{custom}", label=f"➕ Add {r['player']} to parlay")
with l:
    if stat in ym.NB_STATS:
        n_, p_ = ym._nb([r[f"exp_{stat}"]], fit, stat)
        sample = ym.nbinom.rvs(n_[0] if np.ndim(n_) else n_, p_[0], size=4000, random_state=1)
    else:
        ratios = fit.resid[stat]["ratios"][int(ym._bucket([r[f"exp_{stat}"]], fit, stat)[0])]
        sample = np.clip(ratios * r[f"exp_{stat}"], -10, None)
    fig = go.Figure(go.Histogram(x=sample, nbinsx=40 if unit == "yds" else None, marker_color=ui.MODEL_COLOR, opacity=0.85,
                                 hovertemplate="%{x} " + unit + "<br>%{y} simulated / past outcomes<extra></extra>",
                                 name="Outcomes"))
    fig.add_vline(x=custom, line=dict(color=ui.VEGAS_COLOR, width=2), annotation_text=f"line {custom:g}")
    fig.update_xaxes(title=f"{v['label']} (outcomes of similar past projections, scaled)")
    fig.update_yaxes(title="Frequency", showticklabels=False)
    st.plotly_chart(ui.style_fig(fig, 320), width="stretch")

with st.expander("📖 How the yardage model works and how well it's held up"):
    st.markdown(f"""
**Expected yards = team volume × player share × efficiency**

| Piece | How it's estimated | Fitted strength |
|---|---|---|
| **Team volume** (carries / targets / pass attempts) | team's recent volume + what the opponent usually faces + game script (spread) | carries: {fit.vol_coef['carries'][1]:.2f}×team, {fit.vol_coef['carries'][2]:.2f}×opponent, {fit.vol_coef['carries'][3]:+.2f} per TD of favoritism |
| **Share** | player's recent share of that volume (half-life {fit.cfg.player_halflife:g} games), shrunk to his position average | injured teammates' shares are handed out (receiving: to all pass catchers; rushing/passing: same position) |
| **Efficiency** | yards per carry / target / attempt, shrunk toward the position average (needs ~{int(v['prior_vol'])} {v['vol']} to count half) | player exponent {fit.eff_coef[stat][1]:.2f}, opponent {fit.eff_coef[stat][2]:.2f} |
| **Wind** | outdoor kickoff forecast (Open-Meteo) | −{fit.eff_coef[stat][3]:.1%} efficiency per mph above 10 |
| **Rain / snow** | forecast chance at kickoff × measured effect | rain −{ym.RAIN_EFFECT[stat]:.0%}, snow −{ym.SNOW_EFFECT[stat]:.0%} (passing −16%/−7%, receiving −15%/−8%, rushing ≈ 0) |

**Over/under probabilities** come from the real spread of outcomes: how actual yards compared with the projection in
thousands of past games with similar projections. That captures zero-catch games, blowouts and early exits.
""")
    bt = yui.get_backtest()
    st.markdown(f"**Holdout ({bt['test'][0]}–{bt['test'][-1]}, fit on earlier seasons only)**")
    sm = bt["summary"][["stat", "player_games", "mean_actual", "mean_pred", "mae", "below_median", "below_p10",
                        "above_p90"]].rename(columns={
        "stat": "Stat", "player_games": "Player-games", "mean_actual": "Avg actual", "mean_pred": "Avg projected",
        "mae": "Avg miss (yds)", "below_median": "Below median (want 50%)", "below_p10": "Below 10th pct (want 10%)",
        "above_p90": "Above 90th pct (want 10%)"})
    st.dataframe(sm, hide_index=True, width="stretch", column_config={
        c: st.column_config.NumberColumn(format="percent") for c in sm.columns if "pct" in c or "median" in c} | {
        "Avg actual": st.column_config.NumberColumn(format="%.1f"), "Avg projected": st.column_config.NumberColumn(format="%.1f"),
        "Avg miss (yds)": st.column_config.NumberColumn(format="%.1f")})
    cal = bt["cal"][stat].rename(columns={"line_at_percentile": "Line at model percentile",
                                          "predicted_over": "Predicted over", "actual_over": "Actually went over"})
    st.dataframe(cal, hide_index=True, width="stretch", column_config={
        c: st.column_config.NumberColumn(format="percent") for c in cal.columns})
    st.caption("Historical sportsbook yardage lines aren't freely available, so the model is checked against outcomes "
               "(calibration), not against the books. Use the Bet tracker's CLV to test real edges.")
