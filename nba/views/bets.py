"""The bet log: record, ROI, closing-line value, profit over time; grade or remove bets."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nbabet import ops
from nbabet import picks as pk
from nbabet.web import common as w

st.title("My bets")
if w.setup_banner():
    st.stop()
s, c = w.cfg(), w.con()
path = ops.bet_log_path(s)

if st.button(
    "Grade now",
    icon=":material/fact_check:",
    help="Uses results already downloaded (no API objects). "
    "**Update everything** on Today's picks fetches new results first.",
):
    r = ops.grade(s, c)
    st.toast(f"{r.get('newly_graded', 0)} bet(s) graded")
log = pk.read_log(path)
if log.empty:
    st.info("No bets logged yet. Log picks from **Today's picks**.")
    st.stop()

sm = pk.summary(log)
m = st.columns(5)
m[0].metric("Record (W-L-P)", sm.get("record", "0-0-0"))
m[1].metric("Profit", f"{sm.get('profit', 0):+.2f} u")
m[2].metric("ROI", "—" if "roi" not in sm else f"{100 * sm['roi']:+.1f}%")
m[3].metric(
    "Closing-line value",
    "—" if sm.get("clv") is None else f"{100 * sm['clv']:+.2f} pts",
    help="Average move of the fair closing chance toward your bet. Positive over many bets is the best early "
    "sign of a real edge; ROI takes far longer to mean anything.",
)
m[4].metric("Beat the close", "—" if sm.get("beat_close") is None else f"{100 * sm['beat_close']:.0f}%")

g = log[(log["status"] == "graded") & (log["result"] != "void")].copy()
if len(g):
    g["day"] = g["game_key"].str[:10]
    daily = g.groupby("day").agg(profit=("profit", "sum"), clv=("clv_ev", "mean")).reset_index()
    daily["cum"] = daily["profit"].cumsum()
    fig = go.Figure(
        go.Scatter(
            x=daily["day"],
            y=daily["cum"],
            mode="lines+markers",
            line=dict(color=w.MODEL_BLUE, width=2),
            marker=dict(size=8),
            hovertemplate="%{x}<br>%{y:+.2f} units<extra></extra>",
        )
    )
    fig.add_hline(y=0, line=dict(color="rgba(128,128,128,0.5)", width=1))
    fig.update_layout(
        title="Cumulative profit (units)",
        height=300,
        margin=dict(l=10, r=10, t=40, b=10),
        hovermode="x unified",
        showlegend=False,
    )
    st.plotly_chart(fig, width="stretch")

st.subheader("Bets")
show = log.sort_values("placed_at", ascending=False).reset_index(drop=True)
view = pd.DataFrame(
    {
        "Game": show["game_key"].str[:10],
        "Player / game": show["player"],
        "Market": show["market"].map(w.MARKET_NAMES),
        "Bet": [w.bet_label(a, b, c) for a, b, c in zip(show["side"], show["line"], show["market"])],
        "Book": w.book(show["bookmaker"]),
        "Odds": show["odds"].map(w.american),
        "Stake": show["stake"],
        "Status": show["status"],
        "Result": show["result"],
        "Profit": show["profit"],
        "CLV": 100 * show["clv"].astype(float),
    }
)
sel = st.dataframe(
    view,
    hide_index=True,
    width="stretch",
    on_select="rerun",
    selection_mode="multi-row",
    column_config={
        "Stake": st.column_config.NumberColumn(format="%.2f"),
        "Profit": st.column_config.NumberColumn(format="%+.2f"),
        "CLV": st.column_config.NumberColumn(format="%+.1f", help="Points of fair probability"),
    },
)
rows = sel.selection.rows
if st.button(f"Remove {len(rows)} selected", disabled=not rows, icon=":material/delete:"):
    keep = show.drop(index=rows)
    keep.to_csv(path, index=False)
    st.rerun()
st.download_button(
    "Download bet log (CSV)", log.to_csv(index=False), "bets.csv", "text/csv", icon=":material/download:"
)
