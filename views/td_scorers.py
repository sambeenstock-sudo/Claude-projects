import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.td import model as tdm
from nfl_elo.td import service
from nfl_elo.td import ui as tui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)
s = tui.td_settings()

st.title(f"🎯 TD scorers · {season} Week {week}")
players, dst, info = tui.td_week(season, week, cfg, s)
MARKET_NAMES = {"anytime": "Anytime TD", "first": "First TD scorer", "2plus": "2+ TDs"}
market = st.radio("Market", list(MARKET_NAMES), format_func=MARKET_NAMES.get, horizontal=True, key="td_market")
raw_players = players.copy()  # before market_view overwrites the generic odds columns
if not players.empty:
    players = tui.market_view(players, market)
    dst = tui.market_view(dst, market) if market != "2plus" else dst.iloc[0:0]
if players.empty:
    st.warning("No candidates for this week yet (players need at least one touch in their team's last 4 games).")
    st.stop()
fit, _ = tui.get_td_model()

c = st.columns(4)
c[0].metric("Players modeled", len(players))
c[1].metric("With sportsbook odds", info.get("odds_players", 0))
c[2].metric("Most likely", f"{players.iloc[0]['player']}", f"{players.iloc[0]['p_td']:.0%}", delta_color="off")
c[3].metric("Games", players["game_id"].nunique())
src = info["lines"]["source"].value_counts().to_dict()
st.caption(f"Injuries: {info['injury_source']}. Team scoring environment from: " + ", ".join(f"{k} ({v} games)" for k, v in src.items())
           + ". 🔒 = game has kicked off; numbers are frozen at their last pre-kickoff values.")

tui.odds_notice(info["games"], info.get("odds_players", 0), info.get("fetched", {}), "📥 Sportsbook odds")
tui.odds_panel(season, week, players, dst)

# ---------------------------------------------------------------- filters
f1, f2, f3, f4 = st.columns([2, 2, 1.2, 1.2])
games = ["All games"] + sorted(players["matchup_str"].unique())
game = f1.selectbox("Game", games)
pos = f2.multiselect("Positions", ["RB", "WR", "TE", "QB", "FB"], default=["RB", "WR", "TE", "QB"])
min_p = f3.slider("Min model %", 0, 60, 5, 1) / 100
search = f4.text_input("Search player")
view = players[players["position"].isin(pos) & (players["p_td"] >= min_p)]
if game != "All games":
    view = view[view["matchup_str"] == game]
if search:
    view = view[view["player"].str.contains(search, case=False)]

table = pd.DataFrame({
    "": ["🔒" if x else "" for x in view["locked"]],
    "headshot": view["headshot"],
    "Player": view["player"], "Pos": view["position"], "Team": view["team"], "Opp": view["opp"],
    "p_td": view["p_td"],
    "Model odds": view["fair_odds"].map(tui.american),
    "book_fair": view["book_fair"],
    "Best price": view["best_odds"].map(tui.american), "Book": view["best_book"].fillna(""),
    "edge": view["edge"], "ev_per_100": view["ev_per_100"],
    "Status": view["status"].fillna(""),
    "season_tds": view["season_tds"],
    "Game": view["matchup_str"],
})
st.dataframe(table, hide_index=True, width="stretch", height=min(700, 36 * len(table) + 40),
             column_config={**tui.pct_cols(), "headshot": st.column_config.ImageColumn("", width="small")})

# ---------------------------------------------------------------- D/ST
if market == "first":
    st.caption("First TD probabilities: each scorer's expected TDs ÷ the game's total expected TDs (both offenses and both "
               "D/STs) × P(at least one TD). Book prices are de-vigged by normalizing each book's full list.")
    nt = dst.drop_duplicates("game_id")[["matchup_str", "p_no_td"]].rename(columns={"matchup_str": "Game",
                                                                                    "p_no_td": "No TD scorer"})
    if game != "All games":
        nt = nt[nt["Game"] == game]
    with st.expander("\"No touchdown scorer\" by game"):
        st.dataframe(nt, hide_index=True, width="stretch",
                     column_config={"No TD scorer": st.column_config.NumberColumn(format="percent")})
if market == "2plus":
    st.caption("2+ TDs: from the player's expected TDs (Poisson), with a fitted correction because multi-TD games are "
               "slightly more common than Poisson predicts.")
if not dst.empty:
    st.subheader("🛡️ Defense / special teams TD")
    dv = dst if game == "All games" else dst[dst["matchup_str"] == game]
    dtable = pd.DataFrame({
        "": ["🔒" if x else "" for x in dv["locked"]],
        "D/ST": dv["team"], "Opp": dv["opp"], "p_td": dv["p_td"], "Model odds": dv["fair_odds"].map(tui.american),
        "book_fair": dv["book_fair"],
        "Best price": dv["best_odds"].map(tui.american), "Book": dv["best_book"].fillna(""),
        "edge": dv["edge"], "ev_per_100": dv["ev_per_100"],
        "Opp giveaways/g": dv["opp_giveaways"], "Own takeaways/g": dv["team_takeaways"],
    }).sort_values("p_td", ascending=False)
    st.dataframe(dtable, hide_index=True, width="stretch",
                 column_config={**tui.pct_cols(), "p_td": st.column_config.ProgressColumn("Model %", format="percent",
                                                                                          min_value=0, max_value=0.3),
                                "Opp giveaways/g": st.column_config.NumberColumn(format="%.2f"),
                                "Own takeaways/g": st.column_config.NumberColumn(format="%.2f")})

# ---------------------------------------------------------------- drill-down
st.subheader("🔍 Why? Player breakdown")
labels = (view["player"] + " (" + view["team"] + ", " + view["position"] + ")").tolist()
if labels:
    pick = st.selectbox("Player", labels)
    r = view.iloc[labels.index(pick)]
    if not bool(r.get("locked", False)):
        from nfl_elo import parlay
        raw = raw_players[(raw_players["player_id"] == r["player_id"]) & (raw_players["game_id"] == r["game_id"])]
        if not raw.empty:
            rr = raw.iloc[0]
            ui.parlay_popover(st, {m: parlay.td_leg(rr, m) for m in ("Anytime TD", "First TD", "2+ TDs")},
                              key=f"td_{rr['player_id']}", label=f"➕ Add {rr['player']} to parlay")
    ex = service.explain_row(r, fit)
    ex = ex[ex["Expected TDs"].abs() > 1e-4].sort_values("Expected TDs")
    left, right = st.columns([3, 2])
    with left:
        fig = go.Figure(go.Bar(
            x=ex["Expected TDs"], y=ex["Factor"], orientation="h", marker_color=ui.MODEL_COLOR,
            hovertemplate="%{y}<br>%{x:.3f} expected TDs<extra></extra>"))
        fig.update_xaxes(title="Expected TDs contributed")
        st.plotly_chart(ui.style_fig(fig, height=60 + 34 * len(ex)), width="stretch")
    with right:
        if bool(r["has_line"]):
            env_line = (f"{r['team']} Vegas implied points: **{r['implied_pts']:.1f}** → expected offensive TDs "
                        f"**{r['lam_off']:.2f}**")
        else:
            env_line = (f"No Vegas total yet, so this uses {r['team']}'s recent TD form and {r['opp']}'s TDs allowed → "
                        f"expected offensive TDs **{r['lam_off']:.2f}**")
        st.markdown(f"""
**Team scoring environment**
- {env_line}
- Rushing share of those TDs: **{r['rush_frac_hat']:.0%}** → {r['lam_rush']:.2f} rush / {r['lam_pass']:.2f} receiving

**Player**
- Carry share **{r['carries_sh']:.0%}**, target share **{r['targets_sh']:.0%}**, end-zone target share **{r['targets_ez_sh']:.0%}** (recent games, weighted)
- Expected TDs if he plays: **{r['lam_final']:.2f}** → **{r['p_if_plays']:.0%}** chance to score
- Availability: **{r['play_prob']:.0%}** {('(' + r['status'] + ')') if isinstance(r['status'], str) and r['status'] else ''}
- **Model: {r['p_td']:.1%}** (fair odds {tui.american(r['fair_odds'])})
""")
        if pd.notna(r["book_fair"]):
            st.markdown(f"**Books:** fair {r['book_fair']:.1%} · best {tui.american(r['best_odds'])} at {r['best_book']} "
                        f"· edge **{r['edge']:+.1%}** · EV **${r['ev_per_100']:+.2f}** per $100")
    st.dataframe(ex.sort_values("Expected TDs", ascending=False), hide_index=True, width="stretch",
                 column_config={"Player value": st.column_config.NumberColumn(format="%.3f"),
                                "Fitted weight": st.column_config.NumberColumn(format="%.3f"),
                                "Expected TDs": st.column_config.NumberColumn(format="%.3f")})
    st.caption("Expected TDs add up across factors; P(TD) = 1 − e^(−expected TDs), then calibrated. "
               "See **TD model explained** for what each factor means.")
