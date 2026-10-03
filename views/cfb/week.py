import pandas as pd
import streamlit as st

from nfl_elo import ui
from nfl_elo.cfb import ui as cu

sched, season, wk = cu.sidebar()

HOW = """
Every FBS-vs-FBS game this week.

- **Model %** is the college Elo model's win chance (fair price, no vig). **Vegas %** is the consensus moneyline
  with the vig removed (from the spread when the moneyline is missing or broken).
- **Spread pick** is the side the model likes against the consensus spread; **cover %** includes the market's view
  (on 2014-2025 the closing line was as good or better than the model), so it stays near 50%.
- **Over / under** is the points model's projection vs the consensus total.
- Lines come from CollegeFootballData (median across books). 🔒 = kicked off: numbers frozen at their last
  pre-kickoff values.
"""
ui.page_header(f"College · {cu.week_label(sched, season, wk)} · {season}",
               "Winners, spreads and totals for every FBS game, model vs Vegas.", how=HOW)
df = cu.week(season, wk)
if df.empty:
    st.info("No FBS games this week.")
    st.stop()
_, _, conf_of = cu.team_style()

c1, c2, c3 = st.columns([2, 1.4, 1], vertical_alignment="bottom")
confs = sorted({conf_of.get(t) for t in pd.concat([df["home_team"], df["away_team"]]) if conf_of.get(t)})
pick_conf = c1.multiselect("Conferences", confs, placeholder="All conferences", key="cfbw_conf")
sort = c2.segmented_control("Sort", ["Kickoff", "Biggest gap"], default="Kickoff", key="cfbw_sort") or "Kickoff"
mode = c3.segmented_control("Layout", ["Compact", "Full"], default="Compact", key="cfbw_mode") or "Compact"
if pick_conf:
    df = df[df["home_team"].map(conf_of).isin(pick_conf) | df["away_team"].map(conf_of).isin(pick_conf)]
df = df.assign(gap=(df["p_home"] - df["vegas_p_home"]).abs())
df = df.sort_values(["kickoff", "game_id"]) if sort == "Kickoff" else df.sort_values("gap", ascending=False)

done = df[df["completed"]]
right = int(((done["home_score"] > done["away_score"]) == (done["p_home"] >= 0.5)).sum())
ats = done[done["home_spread"].notna() & (done["home_score"] - done["away_score"] + done["home_spread"] != 0)]
ats_right = int((((ats["home_score"] - ats["away_score"] + ats["home_spread"]) > 0) == (ats["spread_diff"] >= 0)).sum())
ui.metric_cards([
    ("Games", len(df), f"{int((~df['locked']).sum())} not started"),
    ("Model picks (straight up)", f"{right}-{len(done) - right}" if len(done) else "—", "finished games"),
    ("Spread picks", f"{ats_right}-{len(ats) - ats_right}" if len(ats) else "—", "vs the pre-game line"),
    ("Data", "CFBD", cu.usage_caption().split(": ", 1)[-1]),
])

st.markdown(ui.ODDS_BOARD_CSS, unsafe_allow_html=True)
for _, r in df.iterrows():
    v = cu._RowView(r)
    chips = []
    su = r["home_team"] if r["p_home"] >= 0.5 else r["away_team"]
    chips.append(ui.chip(f"SU: {su} {max(r['p_home'], 1 - r['p_home']):.0%}", "info"))
    if pd.notna(r["home_spread"]):
        chips.append(ui.chip(f"ATS: {r['ats_side']} {r['ats_line']:+g}", "good" if abs(r["spread_diff"]) >= 3 else "muted",
                             f"Model margin {r['model_margin']:+.1f} (home) vs line {r['home_spread']:+g}; "
                             f"cover {r['ats_p']:.0%}"))
    if pd.notna(r["total"]):
        chips.append(ui.chip(f"{r['ou_pick']} {r['total']:g} (model {r['model_total']:.0f})",
                             "good" if abs(r["total_diff"]) >= 4 else "muted"))
    if r["completed"]:
        win = r["home_team"] if r["home_score"] > r["away_score"] else r["away_team"]
        pick = ui.chip(f"pick {su} {'✓' if win == su else '✗'}", "good" if win == su else "bad")
    else:
        pick = None
    with st.container(border=True):
        st.markdown(cu.header_html(r, chips, pick), unsafe_allow_html=True)
        if mode == "Full":
            st.markdown(ui.odds_board_html(v), unsafe_allow_html=True)
        with st.expander("Odds board, numbers & parlay" if mode == "Compact" else "Numbers & parlay"):
            if mode == "Compact":
                st.markdown(ui.odds_board_html(v), unsafe_allow_html=True)
            c1, c2, c3 = st.columns(3)
            c1.markdown(f"**Ratings**  \n{r['away_team']} {r['away_elo']:.0f} · {r['home_team']} {r['home_elo']:.0f}  \n"
                        f"home field {r['adj_hfa']:+.0f} Elo · efficiency {r['adj_eff']:+.0f} Elo  \n"
                        f"model margin **{r['home_team']} {-r['model_margin']:+.1f}**")
            c2.markdown(f"**Spread**  \nVegas {r['home_team']} {r['home_spread']:+g}" if pd.notna(r["home_spread"])
                        else "**Spread**  \nno line yet")
            if pd.notna(r["home_spread"]):
                c2.markdown(f"pick **{r['ats_side']} {r['ats_line']:+g}** · cover {r['ats_p']:.1%} · push "
                            f"{r['push_p']:.1%}")
            c3.markdown(f"**Total**  \nmodel {r['model_total']:.1f} ({r['away_team']} {r['away_pts']:.0f}, "
                        f"{r['home_team']} {r['home_pts']:.0f})" + (f"  \nVegas {r['total']:g} · **{r['ou_pick']}** "
                                                                     f"{r['ou_p']:.1%}" if pd.notna(r["total"]) else ""))
            if not r["locked"]:
                ui.parlay_popover(st, cu.legs(r, season, wk), key=f"cfbw_{r['game_id']}")
