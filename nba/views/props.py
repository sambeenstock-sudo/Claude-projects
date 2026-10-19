"""Every priced player prop for a date, with filters (no betting rules applied)."""

import pandas as pd
import streamlit as st

from nbabet.web import common as w

st.title("All props")
if w.setup_banner():
    st.stop()
day = w.day_picker()
p = w.prices(day, w.stamp())
p = p[~p["market"].isin(["moneyline", "spread", "total"])] if len(p) else p
if p.empty:
    st.info("No prop odds for this date yet. Press **Update everything** on **Today's picks**.")
    st.stop()

f1, f2, f3, f4 = st.columns([2, 2, 1, 1])
stats = f1.multiselect("Markets", sorted(p["market"].unique()), format_func=w.MARKET_NAMES.get)
who = f2.text_input("Player", placeholder="Search a name")
side = f3.segmented_control("Side", ["over", "under"], selection_mode="multi", default=["over", "under"])
best = f4.toggle("Best book only", value=True)
q = p.copy()
if stats:
    q = q[q["market"].isin(stats)]
if who:
    q = q[q["player"].str.contains(who, case=False, na=False)]
q = q[q["side"].isin(side or [])]
if best:
    q = q.sort_values("ev", ascending=False).drop_duplicates(["game_key", "player", "market", "side"])
q = q.sort_values("ev", ascending=False)
st.caption(f"{len(q):,} prices · sorted by EV")
st.dataframe(
    pd.DataFrame(
        {
            "Tip": w.tip_et(q["tip"]),
            "Player": q["player"],
            "Market": q["market"].map(w.MARKET_NAMES),
            "Bet": [w.bet_label(a, b, c) for a, b, c in zip(q["side"], q["line"], q["market"])],
            "Book": w.book(q["bookmaker"]),
            "Odds": q["odds"].map(w.american),
            "Projection": q["proj"],
            "Minutes": q["mu_min"],
            "Raw model %": 100 * q["p_model"],
            "Market %": 100 * q["p_market"],
            "Blend %": 100 * q["p"],
            "EV %": 100 * q["ev"],
        }
    ),
    hide_index=True,
    width="stretch",
    height=640,
    column_config={
        "Projection": st.column_config.NumberColumn(format="%.1f"),
        "Minutes": st.column_config.NumberColumn(format="%.1f", help="Projected minutes"),
        "Raw model %": st.column_config.NumberColumn(
            format="%.1f", help="The props model alone (before the market blend)"
        ),
        "Market %": st.column_config.NumberColumn(format="%.1f"),
        "Blend %": st.column_config.NumberColumn(format="%.1f", help="What bets are priced on"),
        "EV %": st.column_config.NumberColumn(format="%+.1f"),
    },
)
