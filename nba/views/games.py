"""Team model vs market for each game: spread, total and win chance."""

import pandas as pd
import streamlit as st

from nbabet.web import common as w

st.title("Games")
if w.setup_banner():
    st.stop()
day = w.day_picker()
g = w.games(day, w.stamp())
if g.empty:
    st.info("No games with odds for this date yet. Press **Update everything** on **Today's picks**.")
    st.stop()

st.caption(
    "Spreads are from the home team's side (negative = home favored). In the backtest the team model had no edge "
    "on moneylines or spreads, so these are for context; **Today's picks** leaves team markets out by default."
)
for r in g.sort_values("tip").itertuples():
    with st.container(border=True):
        st.markdown(f"**{r.away} @ {r.home}** · {w.tip_et(pd.Series([r.tip])).iloc[0]}")
        a, b, c = st.columns(3)
        a.metric(
            "Spread (home)",
            f"{r.model_spread:+.1f}",
            help="Model",
            delta=None if pd.isna(r.market_spread) else f"market {r.market_spread:+.1f}",
            delta_color="off",
            delta_arrow="off",
        )
        b.metric(
            "Total",
            f"{r.model_total:.1f}",
            delta=None if pd.isna(r.market_total) else f"market {r.market_total:.1f}",
            delta_color="off",
            delta_arrow="off",
        )
        c.metric(
            f"{r.home} win",
            f"{100 * r.model_p_home:.0f}%",
            delta=None if pd.isna(r.market_p_home) else f"market {100 * r.market_p_home:.0f}%",
            delta_color="off",
            delta_arrow="off",
        )
