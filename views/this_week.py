import pandas as pd
import streamlit as st

from nfl_elo import board, market, ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched)

HOW = f"""
Each game shows the **model** (blue) and **Vegas** (orange) side by side, every number from the same team's point of
view (Vegas's favorite): who each picks, that team's win chance, its moneyline (the model's is the fair price, no vig)
and its spread. **Gap** is how far apart they are.

Below the grid, in plain words:
- **Spread**: flagged (green) when the model is {market.MC.ats_gap:g}+ points off the line in weeks
  1-{market.MC.early_weeks}, which has covered about 57% historically; smaller or late-season gaps are leans only.
- **Moneyline**: flagged when the blended model + Vegas win chance gives EV ≥ {market.MC.min_ev:.0%} at the price,
  never on a {market.MC.max_dog:g}+ point underdog.
- **Line move**: where the spread opened vs now, and whether it moved toward the model's number.

**Badges:** rest (bye / short week), long trips, kickoff weather, QB news and injuries, and a **confidence** grade:
lower early in the season, after a QB change, with many key injuries, or without a market line.

🔒 Games that have kicked off keep the numbers saved before kickoff.
"""
pop = ui.page_header(f"Week {week} · {season}", "Every game with the model's and Vegas's win chances, moneylines "
                     "and spreads.", how=HOW, settings=True)
with pop:
    use_inj = st.toggle("Apply injury adjustments", value=True, key="tw_inj")

df, flagged, moves, info = ui.spread_ml_board(cfg, season, week, use_inj)
if df.empty:
    st.info("No games this week.")
    st.stop()
srow = sched.set_index("game_id")
wx = ui.week_weather(season, week)
notes = ui.injury_notes(cfg, season, week) if use_inj else {}
verdicts = {r.game_id: board.verdict(r, moves.get(r.game_id)) for r in df.itertuples()}

ADJ_LABELS = {
    "adj_hfa": "Home field", "adj_travel": "Travel", "adj_rest_bye": "Bye / short week",
    "adj_rest_days": "Rest-day edge", "adj_qb": "QB change vs. usual starter",
    "adj_efficiency": "Play-by-play passing efficiency", "adj_injuries": "Injuries",
    "adj_situational": "Letdown / division revenge spot",
}

# ------------------------------------------------------------------ summary
upcoming = df[~df["locked"]]
done = df[df["completed"]]
right = sum((r.home_score > r.away_score) == (r.p_home >= 0.5) for r in done.itertuples())
agree = [v["agree"] for v in verdicts.values() if v["agree"] is not None]
splits = [g for g, v in verdicts.items() if v["agree"] is False]
n_sp = int(upcoming["ats_signal"].sum())
n_ml = int(upcoming["value"].sum())
ui.metric_cards([
    ("Games", len(df), f"{len(upcoming)} not started"),
    ("Model and Vegas agree", f"{sum(agree)} of {len(agree)}" if agree else "—",
     ("split: " + ", ".join(f"{df.set_index('game_id').loc[g, 'away_team']} @ {df.set_index('game_id').loc[g, 'home_team']}"
                            for g in splits[:3])) if splits else "same winner in every game"),
    ("Flagged bets", n_sp + n_ml, f"{n_sp} spread · {n_ml} moneyline" if week <= market.MC.early_weeks
     else f"{n_ml} moneyline · spread signals off after week {market.MC.early_weeks}", "pos" if n_sp + n_ml else ""),
    ("Model picks this week", f"{right}-{len(done) - right}" if len(done) else "—", "straight up, finished games"),
])
if info.get("injury_source") and use_inj:
    st.caption(f"Injuries from {info['injury_source']} plus your overrides.")

st.markdown(ui.ODDS_BOARD_CSS, unsafe_allow_html=True)
c1, c2 = st.columns([3, 2], vertical_alignment="center")
sort = c1.segmented_control("Sort", ["Kickoff", "Flagged first", "Biggest gap"], default="Kickoff", key="tw_sort",
                            label_visibility="collapsed") or "Kickoff"
only = c2.segmented_control("Show", ["All games", "Flagged", "Split picks"], default="All games", key="tw_only",
                            label_visibility="collapsed") or "All games"
legs_by_game = ui.week_game_legs(cfg, season, week, df)
df = df.assign(_flag=df["ats_signal"].astype(int) + df["value"].astype(int),
               _gap=df["spread_diff"].abs().fillna(0))
order = {"Kickoff": df.sort_values(["gameday", "gametime"]),
         "Flagged first": df.sort_values(["_flag", "_gap"], ascending=False),
         "Biggest gap": df.sort_values("_gap", ascending=False)}[sort]
if only == "Flagged":
    order = order[order["_flag"] > 0]
elif only == "Split picks":
    order = order[order["game_id"].isin(splits)]
if order.empty:
    st.info("No games match." if only == "Split picks" else "No flagged games this week.")


def breakdown(r) -> None:
    rows = [("Home rating", r.home_elo, f"prior weight {r.home_prior_w:.0%}"),
            ("Away rating", -r.away_elo, f"prior weight {r.away_prior_w:.0%}")]
    for col, label in ADJ_LABELS.items():
        v = getattr(r, col, 0.0) or 0.0
        if abs(v) >= 0.05:
            rows.append((label, v, ""))
    rows.append(("Net Elo edge (home)", r.elo_diff, f"≈ {r.model_margin:+.1f} pts, home win {r.p_home:.1%}"))
    ui.table(pd.DataFrame(rows, columns=["Component", "Elo (home +)", "Note"]), {"Elo (home +)": "sf1"})
    for t in (r.away_team, r.home_team):
        if notes.get(t):
            st.caption(f"**{t} injuries:** {notes[t]}")
    if getattr(r, "qb_injury_note", None) and isinstance(r.qb_injury_note, str):
        st.warning(f"QB on injury report: {r.qb_injury_note}")
    if pd.notna(r.home_spread):
        st.caption(f"Vegas line ({r.line_source}): {r.home_team} {r.home_spread:+.1f}"
                   + (f", ML {r.home_team} {r.home_ml:+.0f} / {r.away_team} {r.away_ml:+.0f}" if pd.notna(r.home_ml) else "")
                   + (f", total {r.total:.1f}" if pd.notna(r.total) else ""))
        if pd.notna(r.ats_cover_p):
            st.caption(f"Against the spread: **{r.ats_side}** covers {r.ats_cover_p:.1%} of non-push outcomes by the "
                       f"historical record for this gap and week (push {r.ats_push_p:.1%}, key numbers included).")
    conf, why = ui.confidence(r)
    st.caption(f"**{conf} confidence:** " + "; ".join(why) + ".")
    if r.locked:
        st.caption("🔒 Pre-game numbers locked" + (f" (saved {pd.Timestamp(r.locked_at):%a %I:%M %p} ET)."
                                                  if r.locked_at else "."))


for r in order.itertuples():
    s = srow.loc[r.game_id] if r.game_id in srow.index else None
    badges = ui.game_badges(r, s, wx.get(r.game_id), "; ".join(filter(None, [notes.get(r.away_team),
                                                                                notes.get(r.home_team)])))
    v = verdicts[r.game_id]
    if r.completed:
        fav = r.home_team if r.p_home >= 0.5 else r.away_team
        winner = r.home_team if r.home_score > r.away_score else r.away_team
        pick = ui.chip(f"model pick {fav} {'✓' if winner == fav else '✗'}", "good" if winner == fav else "bad")
    elif r.ats_signal or r.value:
        pick = ui.chip("flagged: " + " · ".join(x for x in (v.get("spread_bet") if r.ats_signal else None,
                                                             f"{r.value_side} ML" if r.value else None) if x),
                       "good")
    elif v["agree"] is False:
        pick = ui.chip("model and Vegas split", "warn")
    else:
        pick = None
    with st.container(border=True):
        st.markdown(ui.game_header_html(r, badges, pick), unsafe_allow_html=True)
        st.markdown(ui.compare_html(v), unsafe_allow_html=True)
        with st.expander("Odds board, why the model says this, parlay"):
            st.markdown(ui.odds_board_html(r), unsafe_allow_html=True)
            b1, b2, b3 = st.columns([1, 1, 2])
            for col, t in ((b1, r.away_team), (b2, r.home_team)):
                if col.button(f"{t} team page", key=f"tw_team_{r.game_id}_{t}", icon=":material/shield:",
                              width="stretch"):
                    st.session_state["team_pick"] = t
                    st.switch_page("views/team.py")
            if not r.locked:
                ui.parlay_popover(b3, legs_by_game.get(r.game_id, {}), key=f"tw_{r.game_id}")
            breakdown(r)
