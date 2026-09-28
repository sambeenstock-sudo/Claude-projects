import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.td import ui as tui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)
s = tui.td_settings()

st.title(f"🏆 Top TD bets · {season} Week {week}")
players, dst, info = tui.td_week(season, week, cfg, s)
MARKET_NAMES = {"anytime": "Anytime TD", "first": "First TD scorer", "2plus": "2+ TDs"}
market = st.radio("Market", list(MARKET_NAMES), format_func=MARKET_NAMES.get, horizontal=True, key="td_market")
if not players.empty:
    players = tui.market_view(players, market)
    dst = tui.market_view(dst, market) if market != "2plus" else dst.iloc[0:0]
if players.empty:
    st.warning("No predictions for this week yet.")
    st.stop()

tui.odds_notice(info["games"], info.get("odds_players", 0), info.get("fetched", {}),
                "📥 Sportsbook odds on the TD Scorers page")
allp = pd.concat([
    players.assign(kind="Player"),
    dst.assign(kind="D/ST", position="D/ST", status=None),
], ignore_index=True)

f1, f2, f3, f4 = st.columns(4)
pos = f1.multiselect("Include", ["RB", "WR", "TE", "QB", "FB", "D/ST"], default=["RB", "WR", "TE", "QB", "D/ST"])
upcoming = f2.toggle("Only games not started", value=True)
top_n = f3.slider("Show top", 5, 50, 20, 5)
min_books = f4.slider("Min books quoting", 1, 8, 1)
v = allp[allp["position"].isin(pos)]
if upcoming:
    v = v[~v["locked"]]


def show(df, caption):
    t = pd.DataFrame({
        "Player": df["player"], "Pos": df["position"], "Team": df["team"], "Opp": df["opp"],
        "p_td": df["p_td"], "Model odds": df["fair_odds"].map(tui.american), "book_fair": df["book_fair"],
        "Best price": df["best_odds"].map(tui.american), "Book": df["best_book"].fillna(""),
        "edge": df["edge"], "ev_per_100": df["ev_per_100"], "kelly": df["kelly"],
        "Status": df["status"].fillna(""), "Game": df["matchup_str"],
    })
    st.dataframe(t, hide_index=True, width="stretch", height=min(760, 36 * len(t) + 40), column_config=tui.pct_cols())
    st.caption(caption)


tab1, tab2, tab3 = st.tabs(["📈 Most likely to score", "💰 Best value vs sportsbooks", "🎲 Longshots with value"])

with tab1:
    show(v.sort_values("p_td", ascending=False).head(top_n),
         "Ranked purely by the model's probability. Short prices are expected here; see the value tab for bets.")

odds = v[v["book_fair"].notna() & (v["n_books"].fillna(0) >= min_books)]
with tab2:
    if odds.empty:
        st.info("No sportsbook odds loaded for this week yet. Open **TD Scorers → 📥 Sportsbook odds** to fetch "
                "(The Odds API key) or type prices in manually.")
    else:
        min_edge = st.slider("Minimum edge (model % − book fair %)", 0.0, 15.0, 2.0, 0.5) / 100
        best = odds[odds["edge"] >= min_edge].sort_values("edge", ascending=False).head(top_n)
        if best.empty:
            st.info("Nothing clears that edge threshold.")
        else:
            fig = go.Figure()
            lab = best["player"] + " (" + best["team"] + ")"
            for a, b, y in zip(best["book_fair"], best["p_td"], lab):
                fig.add_trace(go.Scatter(x=[a, b], y=[y, y], mode="lines", line=dict(color="rgba(128,128,128,.45)", width=2),
                                         hoverinfo="skip", showlegend=False))
            fig.add_trace(go.Scatter(x=best["book_fair"], y=lab, mode="markers", name="Books (no-vig)",
                                     marker=dict(color=ui.VEGAS_COLOR, size=11, line=dict(color="white", width=2)),
                                     hovertemplate="%{y}<br>Books %{x:.1%}<extra></extra>"))
            fig.add_trace(go.Scatter(x=best["p_td"], y=lab, mode="markers", name="Model",
                                     marker=dict(color=ui.MODEL_COLOR, size=11, line=dict(color="white", width=2)),
                                     hovertemplate="%{y}<br>Model %{x:.1%}<extra></extra>"))
            fig.update_xaxes(tickformat=".1%", title="Probability", nticks=8)
            fig.update_yaxes(autorange="reversed")
            st.plotly_chart(ui.style_fig(fig, height=max(240, 100 + 30 * len(best))), width="stretch")
            show(best, "Sorted by edge. EV and Kelly use the best available price. Books price these markets with "
                       "a large margin and sharp information (injuries, game plans), so treat edges as leads to check.")

with tab3:
    if odds.empty:
        st.info("Load sportsbook odds to see longshots.")
    else:
        long = odds[(odds["best_odds"] >= 250) & (odds["ev_per_100"] > 0)].sort_values("ev_per_100", ascending=False)
        if long.empty:
            st.info("No +250 or longer prices with positive expected value this week.")
        else:
            show(long.head(top_n), "Prices of +250 or longer where the model sees positive expected value. High variance: "
                                   "size these small.")
