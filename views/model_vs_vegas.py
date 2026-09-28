import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched)
threshold = st.sidebar.slider("Flag edges above (win-prob points)", 0.0, 15.0, 4.0, 0.5) / 100
use_inj = st.sidebar.toggle("Apply injury adjustments", value=True)

st.title(f"💰 Model vs Vegas · {season} Week {week}")
df, info = ui.week_table(cfg, season, week, use_inj)

sources = pd.unique(df["line_source"].dropna().str.split(" (", regex=False).str[0])
if info.get("espn_error"):
    st.info("ESPN lines unavailable right now; using the lines published by nflverse. "
            f"({info['espn_error'][:160]})")
st.caption("Line source: " + (", ".join(sources) if len(sources) else "none") +
           ". Vegas probabilities have the vig removed; when no moneyline exists they are "
           f"derived from the spread (σ = {cfg.spread_sd} pts).")

if df["vegas_p_home"].isna().all():
    st.warning("No Vegas lines found for this week.")
    st.stop()

df = df.sort_values("edge", ascending=False)
df["matchup"] = df["away_team"] + " @ " + df["home_team"]

# --- dumbbell: model vs vegas home-win probability ------------------------------------------
fig = go.Figure()
for r in df.itertuples():
    fig.add_trace(go.Scatter(x=[r.vegas_p_home, r.p_home], y=[r.matchup] * 2, mode="lines",
                             line=dict(color="rgba(128,128,128,0.45)", width=2),
                             hoverinfo="skip", showlegend=False))
fig.add_trace(go.Scatter(
    x=df["vegas_p_home"], y=df["matchup"], mode="markers", name="Vegas (no-vig)",
    marker=dict(color=ui.VEGAS_COLOR, size=11, line=dict(color="white", width=2)),
    hovertemplate="%{y}<br>Vegas home win: %{x:.1%}<extra></extra>"))
fig.add_trace(go.Scatter(
    x=df["p_home"], y=df["matchup"], mode="markers", name="Model",
    marker=dict(color=ui.MODEL_COLOR, size=11, line=dict(color="white", width=2)),
    hovertemplate="%{y}<br>Model home win: %{x:.1%}<extra></extra>"))
fig.add_vline(x=0.5, line=dict(color="rgba(128,128,128,0.5)", width=1, dash="dot"))
fig.update_xaxes(tickformat=".0%", range=[0, 1], title="Home team win probability")
fig.update_yaxes(autorange="reversed", title=None)
st.plotly_chart(ui.style_fig(fig, height=max(320, 34 * len(df) + 80)), width="stretch")

# --- per-game odds board: both teams, model vs Vegas --------------------------------------------
st.subheader("Both sides, model vs Vegas")
st.markdown(ui.ODDS_BOARD_CSS, unsafe_allow_html=True)
st.caption("Win chance and moneyline for each team: **model** fair price (no vig) vs **Vegas** no-vig % and the book's "
           "moneyline, with each side's spread. Sorted by the size of the disagreement.")
legs_by_game = ui.week_game_legs(cfg, season, week, df)
cards = list(df.itertuples())
for i in range(0, len(cards), 2):
    cols = st.columns(2)
    for col, r in zip(cols, cards[i:i + 2]):
        with col.container(border=True):
            status = "🔒 Final" if r.completed else "🔒 Live" if r.locked else f"{pd.Timestamp(r.gameday):%a %m/%d} {r.gametime or ''}"
            edge = "" if pd.isna(r.edge) else f" · edge **{r.edge:.1%}** on **{r.value_side}**"
            st.markdown(f"**{r.matchup}** · {status}{edge}")
            st.markdown(ui.odds_board_html(r), unsafe_allow_html=True)
            if not r.locked:
                ui.parlay_popover(st, legs_by_game.get(r.game_id, {}), key=f"mv_{r.game_id}")

# --- table --------------------------------------------------------------------------------
table = pd.DataFrame({
    "Game": df["matchup"],
    "Status": ["🔒 Final" if c else "🔒 Live" if lk else "Upcoming"
               for c, lk in zip(df["completed"], df["locked"])],
    "Kickoff": pd.to_datetime(df["gameday"]).dt.strftime("%a %m/%d") + " " + df["gametime"].fillna(""),
    "Model home %": df["p_home"],
    "Vegas home %": df["vegas_p_home"],
    "Model ML (away / home)": [f"{ui._ml(1 - p)} / {ui._ml(p)}" for p in df["p_home"]],
    "Vegas ML (away / home)": [f"{ui._odds(a)} / {ui._odds(h)}" for a, h in zip(df["away_ml"], df["home_ml"])],
    "Model line (home)": -df["model_margin"],
    "Vegas line (home)": df["home_spread"],
    "Value side": df["value_side"],
    "Edge": df["edge"],
    "EV / $100": df["ev_per_100"],
    "Kelly": df["kelly"],
    "ATS pick": df["ats_side"], "Cover %": df["ats_cover_p"], "Push %": df["ats_push_p"],
    "Flag": ["🔥" if e >= threshold else "" for e in df["edge"].fillna(0)],
    "Source": df["line_source"],
})
st.dataframe(
    table, hide_index=True, width="stretch",
    column_config={
        "Model home %": st.column_config.NumberColumn(format="percent"),
        "Vegas home %": st.column_config.NumberColumn(format="percent"),
        "Edge": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=0.2),
        "Model line (home)": st.column_config.NumberColumn(format="%+.1f"),
        "Vegas line (home)": st.column_config.NumberColumn(format="%+.1f"),
        "EV / $100": st.column_config.NumberColumn(format="$%.2f"),
        "Kelly": st.column_config.NumberColumn(format="percent", help="Full-Kelly stake; most bettors use ¼ of this."),
        "Cover %": st.column_config.NumberColumn(format="percent",
                                                 help="Model chance the ATS pick covers (pushes excluded), using the "
                                                      "real distribution of NFL margins with key numbers 3, 7, 10, 14"),
        "Push %": st.column_config.NumberColumn(format="percent", help="Chance the game lands exactly on the spread"),
    },
)
flagged = table[(table["Flag"] != "") & (table["Status"] == "Upcoming")]
if len(flagged):
    st.success(f"{len(flagged)} upcoming game(s) where the model disagrees with Vegas by ≥ {threshold:.0%}: "
               + ", ".join(f"{g} → {s}" for g, s in zip(flagged["Game"], flagged["Value side"])))
st.caption("🔒 = kicked off: the model number and line are the last ones saved before kickoff "
           "(or nflverse's closing line if the app wasn't opened pre-game); they never change after.")
st.caption("Edge = model win % − Vegas no-vig win % for the side the model likes. EV uses that side's "
           "moneyline. Vegas lines are very efficient: expect most edges to be model error, not free money.")
