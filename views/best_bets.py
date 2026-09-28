import pandas as pd
import streamlit as st

from nfl_elo import best_bets as bb
from nfl_elo import bets as bk
from nfl_elo import ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)

HOW = """
Every bet the models can price this week, ranked by **expected value** at the best available price:
moneylines, spreads, totals and team totals (Elo + points models), anytime / first / 2+ TD (TD model) and every
stat prop (stat model).

- **Model %**: the model's chance the bet wins. For props it is shrunk toward the book (half and half until the
  Scorecard has graded enough of your saved prices to fit the weight); the raw model % is shown next to it.
  **Book %**: the sportsbooks' price with the vig removed.
- **Edge** = model − book. **EV / $100**: average profit per $100 at the listed price. **Kelly**: full-Kelly stake.
- Only games that haven't kicked off, and only bets with a sportsbook price.

Books are sharp: most big edges are model blind spots (late injury news, role changes). Use this as a
shortlist to check, and track results in the Bet tracker.
"""
pop = ui.page_header(f"Best bets · Week {week}", "The biggest model edges across every market, in one place.",
                     how=HOW, settings=True)
with pop:
    min_ev = st.slider("Minimum EV per $100", 0.0, 30.0, 3.0, 0.5, key="bb_min_ev")
    min_edge = st.slider("Minimum edge (points)", 0.0, 15.0, 2.0, 0.5, key="bb_min_edge") / 100
    max_odds = st.slider("Longest price", 100, 2000, 1000, 50, key="bb_max_odds",
                         help="Hide longshots above this price (e.g. +1000)")
    top_n = st.slider("Show", 6, 60, 18, 6, key="bb_n")

with st.spinner("Pricing every market for this week…"):
    df, errors = bb.collect(cfg, season, week)
for e in errors:
    st.caption(f"Couldn't load {e}")
if df.empty:
    st.info("No priced bets yet for this week. Refresh sportsbook odds on the **Sportsbook odds** page (props usually "
            "post a few days before kickoff), or pick another week in the sidebar.")
    st.page_link("views/odds_hub.py", label="Go to Sportsbook odds", icon=":material/download:")
    st.stop()

al = bb.alerts(df, min_ev=5.0)
if al["new"]:
    names = [k.split("|", 1)[1] for k in al["new"]]
    st.success(f"**{len(names)} new bet{'s' if len(names) != 1 else ''} over +$5 EV since the previous odds refresh**"
               + (f" ({str(al['since'])[5:16].replace('T', ' ')})" if al.get("since") else "") + ": "
               + ", ".join(names[:8]) + ("…" if len(names) > 8 else ""), icon=":material/notifications_active:")

groups = st.pills("Markets", ["Game", "TD", "Stat prop"], selection_mode="multi", default=["Game", "TD", "Stat prop"],
                  key="bb_groups", label_visibility="collapsed") or ["Game", "TD", "Stat prop"]
v = df[df["group"].isin(groups) & (df["ev"] >= min_ev) & (df["edge"].fillna(0) >= min_edge)
       & (df["odds"] <= max_odds)]

ui.metric_cards([
    ("Bets priced", f"{len(df):,}", f"{df['game_id'].nunique()} games · {df['group'].value_counts().to_dict()}"),
    ("Pass your filters", len(v), f"EV ≥ ${min_ev:g}, edge ≥ {min_edge:.0%}, price ≤ +{max_odds}"),
    ("Best EV", f"+${v['ev'].max():.2f}" if len(v) else "—", v.iloc[0]["bet"] if len(v) else "", "pos" if len(v) else ""),
    ("Avg edge shown", f"{v.head(top_n)['edge'].mean():+.1%}" if len(v) else "—", f"top {min(top_n, len(v))}"),
])
if v.empty:
    st.info("Nothing passes these filters. Loosen them under **Settings**.")
    st.stop()

unit = float(bk.load_bankroll()["unit"] or 10.0)
tab_cards, tab_table = st.tabs(["Cards", "Table"])
with tab_cards:
    show = v.head(top_n).reset_index(drop=True)
    for i in range(0, len(show), 3):
        cols = st.columns(3)
        for col, (j, r) in zip(cols, show.iloc[i:i + 3].iterrows()):
            with col:
                tc = ui.team_color(r["team"]) if isinstance(r["team"], str) else ui.MODEL_COLOR
                book = f" at {r['book']}" if isinstance(r["book"], str) and r["book"] else ""
                note = f" · {r['note']}" if isinstance(r["note"], str) and r["note"] else ""
                raw = (f' <span class="g">(raw {r["raw_p"]:.0%})</span>'
                       if pd.notna(r.get("raw_p")) and abs(r["raw_p"] - r["model_p"]) >= 0.005 else "")
                chips = (ui.chip(f"EV +${r['ev']:.2f}", "good") + ui.edge_chip(r["edge"], "edge")
                         + (ui.chip(f"Kelly {r['kelly']:.1%}", "muted") if pd.notna(r["kelly"]) else ""))
                st.markdown(
                    f'<div class="bb" style="--tc:{tc}"><div class="g">{r["market"]} · {r["game"]}{note}</div>'
                    f'<div class="t">{r["bet"]}</div>'
                    f'<div class="n"><span><b class="v">{r["odds"]:+.0f}</b>{book}</span>'
                    f'<span>model <b class="m">{r["model_p"]:.0%}</b>{raw} vs book {r["book_p"]:.0%}</span></div>'
                    f'<div class="n">{chips}</div></div>',
                    unsafe_allow_html=True)
                b1, b2 = st.columns(2)
                if b1.button("Parlay slip", key=f"bb_add_{j}_{r['bet']}", icon=":material/add:", width="stretch"):
                    ui.add_to_slip(r["leg"])
                    st.rerun()
                if b2.button(f"Track ${unit:g}", key=f"bb_bet_{j}_{r['bet']}", icon=":material/receipt_long:",
                             width="stretch", help="Add as a single bet in the Bet tracker at this price (unit size "
                                                   "from the tracker's bankroll settings)"):
                    bk.add_bet({**r["leg"], "stake": float(unit), "odds": r["odds"], "vegas_odds": float(r["odds"])})
                    st.toast(f"Tracked ${unit:g} on {r['bet']}", icon="🧾")

with tab_table:
    t = v.drop(columns=["leg", "group", "game_id"]).rename(columns={"raw_p": "Model raw %",
        "market": "Market", "bet": "Bet", "game": "Game", "team": "Team", "model_p": "Model %", "book_p": "Book %",
        "odds": "Price", "book": "Book", "line": "Line", "edge": "Edge", "ev": "EV / $100", "kelly": "Kelly",
        "note": "Note"})
    ui.table(t, fmt={"Model raw %": "pct1", "Model %": "pct1", "Book %": "pct1", "Price": "odds", "Line": "f1", "Edge": "spct",
                     "EV / $100": "smoney", "Kelly": "pct1"},
             shade={"Edge": 0.10, "EV / $100": 25},
             core=["Market", "Bet", "Game", "Price", "Book", "Model %", "Book %", "Edge", "EV / $100"], key="bb_table",
             height=min(760, 36 * len(t) + 40))
    st.download_button("Download CSV", t.to_csv(index=False), f"best_bets_{season}_wk{week}.csv", "text/csv",
                       icon=":material/download:")

st.caption("Same-game bets on the slip are priced with their correlation in the sidebar. Place them in the "
           "**Bet tracker** to track results and closing-line value.")
