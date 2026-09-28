import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched)

HOW = f"""
**Edge** = model win % − Vegas no-vig win % for the side the model likes. **EV** uses that side's moneyline;
**Kelly** is the full-Kelly stake (most bettors use ¼).

Vegas probabilities have the vig removed; with no moneyline they come from the spread (σ = {cfg.spread_sd} pts).
**Cover %** uses the real distribution of NFL margins (key numbers 3, 7, 10, 14).

**Line move** compares the opening line with the current one: ↗ means the market moved toward the model.
**Best ML** is the best moneyline at any book on the last refresh.

Vegas lines are very efficient; expect most edges to be model error, not free money. 🔒 = kicked off, frozen.
"""
pop = ui.page_header(f"Model vs Vegas · Week {week}", "Where the model and the market disagree, biggest gaps first.",
                     how=HOW, settings=True)
with pop:
    threshold = st.slider("Flag edges above (win-prob points)", 0.0, 15.0, 4.0, 0.5, key="mv_thr") / 100
    use_inj = st.toggle("Apply injury adjustments", value=True, key="mv_inj")

df, info = ui.week_table(cfg, season, week, use_inj)
if info.get("espn_error"):
    st.caption("ESPN lines unavailable right now; using stored or nflverse lines.")
if df["vegas_p_home"].isna().all():
    st.warning("No Vegas lines found for this week. Refresh odds on the Sportsbook odds page.")
    st.stop()

df = df.sort_values("edge", ascending=False)
df["matchup"] = df["away_team"] + " @ " + df["home_team"]
moves = ui.line_moves(df)
store = ui.oddsapi.load_store()

flagged = df[(df["edge"].fillna(0) >= threshold) & ~df["locked"]]
ui.metric_cards([
    ("Games with lines", int(df["vegas_p_home"].notna().sum()), f"of {len(df)}"),
    (f"Edges ≥ {threshold:.0%}", len(flagged), ", ".join(flagged["value_side"].astype(str)) or "none", "pos" if len(flagged) else ""),
    ("Avg gap", f"{(df['p_home'] - df['vegas_p_home']).abs().mean():.1%}", "model vs Vegas home win %"),
    ("Lines moved toward model", sum(1 for r in df.itertuples() if (c := ui.line_move_chip(r, moves.get(r.game_id))) and "good" in c),
     f"of {sum(1 for r in df.itertuples() if ui.line_move_chip(r, moves.get(r.game_id)))} that moved"),
])

# --- dumbbell: model vs vegas home-win probability ------------------------------------------
fig = go.Figure()
for r in df.itertuples():
    fig.add_trace(go.Scatter(x=[r.vegas_p_home, r.p_home], y=[r.matchup] * 2, mode="lines",
                             line=dict(color="rgba(128,128,128,0.45)", width=2), hoverinfo="skip", showlegend=False))
fig.add_trace(go.Scatter(x=df["vegas_p_home"], y=df["matchup"], mode="markers", name="Vegas (no-vig)",
                         marker=dict(color=ui.VEGAS_COLOR, size=11, line=dict(color="white", width=2)),
                         hovertemplate="%{y}<br>Vegas home win: %{x:.1%}<extra></extra>"))
fig.add_trace(go.Scatter(x=df["p_home"], y=df["matchup"], mode="markers", name="Model",
                         marker=dict(color=ui.MODEL_COLOR, size=11, line=dict(color="white", width=2)),
                         hovertemplate="%{y}<br>Model home win: %{x:.1%}<extra></extra>"))
fig.add_vline(x=0.5, line=dict(color="rgba(128,128,128,0.5)", width=1, dash="dot"))
fig.update_xaxes(tickformat=".0%", range=[0, 1], title="Home team win probability")
fig.update_yaxes(autorange="reversed", title=None)
st.plotly_chart(ui.style_fig(fig, height=max(300, 30 * len(df) + 80)), width="stretch")

view = st.segmented_control("View", ["Cards", "Table"], default="Cards", key="mv_view",
                            label_visibility="collapsed") or "Cards"

if view == "Cards":
    st.markdown(ui.ODDS_BOARD_CSS, unsafe_allow_html=True)
    legs_by_game = ui.week_game_legs(cfg, season, week, df)
    cards = list(df.itertuples())
    for i in range(0, len(cards), 2):
        cols = st.columns(2)
        for col, r in zip(cols, cards[i:i + 2]):
            with col.container(border=True):
                badges = [c for c in [ui.line_move_chip(r, moves.get(r.game_id))] if c]
                pick = ui.edge_chip(r.edge, r.value_side) if pd.notna(r.edge) else None
                st.markdown(ui.game_header_html(r, badges, pick), unsafe_allow_html=True)
                st.markdown(ui.odds_board_html(r), unsafe_allow_html=True)
                if not r.locked:
                    ui.parlay_popover(st, legs_by_game.get(r.game_id, {}), key=f"mv_{r.game_id}")
else:
    def best_ml(gid, side):
        s = store.get(gid) or {}
        o, b = s.get(f"best_{side}_ml"), s.get(f"best_{side}_ml_book")
        return f"{o:+.0f} {b}" if o is not None else None

    def move(r):
        mv = moves.get(r.game_id)
        if not mv or mv.get("open_spread") is None or mv.get("now_spread") is None:
            return None
        return f"{mv['open_spread']:+.1f} → {mv['now_spread']:+.1f}"

    table = pd.DataFrame({
        "Game": df["matchup"],
        "Status": ["🔒 Final" if c else "🔒 Live" if lk else "Upcoming" for c, lk in zip(df["completed"], df["locked"])],
        "Kickoff": pd.to_datetime(df["gameday"]).dt.strftime("%a %m/%d") + " " + df["gametime"].fillna(""),
        "Value side": df["value_side"], "Edge": df["edge"], "EV / $100": df["ev_per_100"],
        "Model home %": df["p_home"], "Vegas home %": df["vegas_p_home"],
        "Model ML (away / home)": [f"{ui._ml(1 - p)} / {ui._ml(p)}" for p in df["p_home"]],
        "Vegas ML (away / home)": [f"{ui._odds(a)} / {ui._odds(h)}" for a, h in zip(df["away_ml"], df["home_ml"])],
        "Best ML away": [best_ml(g, "away") for g in df["game_id"]],
        "Best ML home": [best_ml(g, "home") for g in df["game_id"]],
        "Model line (home)": -df["model_margin"], "Vegas line (home)": df["home_spread"],
        "Line move (home)": [move(r) for r in df.itertuples()],
        "Kelly": df["kelly"], "ATS pick": df["ats_side"], "Cover %": df["ats_cover_p"], "Push %": df["ats_push_p"],
        "Source": df["line_source"],
    })
    ui.table(table, fmt={"Edge": "spct", "EV / $100": "smoney", "Model home %": "pct1", "Vegas home %": "pct1",
                         "Model line (home)": "sf1", "Vegas line (home)": "sf1", "Kelly": "pct1", "Cover %": "pct",
                         "Push %": "pct1"},
             shade={"Edge": 0.10, "EV / $100": 20},
             core=["Game", "Status", "Value side", "Edge", "EV / $100", "Model home %", "Vegas home %",
                   "Model line (home)", "Vegas line (home)", "Line move (home)", "ATS pick", "Cover %"],
             key="mv_table")

if len(flagged):
    st.success(f"{len(flagged)} upcoming game(s) where the model disagrees with Vegas by ≥ {threshold:.0%}: "
               + ", ".join(f"{a} @ {h} → {s}" for a, h, s in zip(flagged["away_team"], flagged["home_team"],
                                                               flagged["value_side"])))
