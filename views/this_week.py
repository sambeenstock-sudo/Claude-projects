import pandas as pd
import streamlit as st

from nfl_elo import ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched)

HOW = """
**Model %** is the Elo model's win chance (fair price = no vig). **Vegas %** is the sportsbook moneyline with the
vig removed. The spread column shows each side's line: model / Vegas.

**Badges:** rest (bye / short week), long trips, kickoff weather, QB news and injuries, and a **confidence** grade:
lower early in the season, after a QB change, with many key injuries, or without a market line.

🔒 Games that have kicked off keep the numbers saved before kickoff.
"""
pop = ui.page_header(f"Week {week} · {season}", "Every game with the model's and Vegas's win chances, moneylines "
                     "and spreads.", how=HOW, settings=True)
with pop:
    use_inj = st.toggle("Apply injury adjustments", value=True, key="tw_inj")

df, info = ui.week_table(cfg, season, week, use_inj)
if df.empty:
    st.info("No games this week.")
    st.stop()
srow = sched.set_index("game_id")
wx = ui.week_weather(season, week)
notes = ui.injury_notes(cfg, season, week) if use_inj else {}
moves = ui.line_moves(df)

ADJ_LABELS = {
    "adj_hfa": "Home field", "adj_travel": "Travel", "adj_rest_bye": "Bye / short week",
    "adj_rest_days": "Rest-day edge", "adj_qb": "QB change vs. usual starter",
    "adj_efficiency": "Play-by-play passing efficiency", "adj_injuries": "Injuries",
}

# ------------------------------------------------------------------ summary
upcoming = df[~df["locked"]]
big = upcoming[upcoming["edge"].fillna(0) >= 0.04]
top = upcoming.sort_values("edge", ascending=False).head(1)
done = df[df["completed"]]
right = sum((r.home_score > r.away_score) == (r.p_home >= 0.5) for r in done.itertuples())
ui.metric_cards([
    ("Games", len(df), f"{len(upcoming)} not started"),
    ("Model vs Vegas gaps ≥ 4%", len(big), ", ".join(big["value_side"].astype(str)) or "none"),
    ("Biggest edge", f"{top['edge'].iloc[0]:+.1%}" if len(top) and pd.notna(top["edge"].iloc[0]) else "—",
     f"{top['value_side'].iloc[0]} ({top['away_team'].iloc[0]} @ {top['home_team'].iloc[0]})" if len(top) else "",
     "pos" if len(top) and (top["edge"].iloc[0] or 0) > 0 else ""),
    ("Model picks this week", f"{right}-{len(done) - right}" if len(done) else "—", "straight up, finished games"),
])
if info.get("injury_source") and use_inj:
    st.caption(f"Injuries from {info['injury_source']} plus your overrides.")

st.markdown(ui.ODDS_BOARD_CSS, unsafe_allow_html=True)
c1, c2 = st.columns([3, 1], vertical_alignment="center")
mode = c2.segmented_control("Layout", ["Compact", "Full"], default="Compact", key="tw_mode",
                            label_visibility="collapsed") or "Compact"
sort = c1.segmented_control("Sort", ["Kickoff", "Biggest edge"], default="Kickoff", key="tw_sort",
                            label_visibility="collapsed") or "Kickoff"
legs_by_game = ui.week_game_legs(cfg, season, week, df)
order = df.sort_values(["gameday", "gametime"]) if sort == "Kickoff" else df.sort_values("edge", ascending=False)


def one_liner(r) -> str:
    fav_m = r.home_team if r.p_home >= 0.5 else r.away_team
    pm = max(r.p_home, 1 - r.p_home)
    s = (f'<span style="color:{ui.MODEL_COLOR}; font-weight:700">Model</span> {fav_m} {pm:.0%} '
         f'({ui._ml(pm)}) · spread {fav_m} {ui._spread(-abs(r.model_margin))}')
    if pd.notna(r.vegas_p_home):
        fav_v = r.home_team if r.vegas_p_home >= 0.5 else r.away_team
        pv = max(r.vegas_p_home, 1 - r.vegas_p_home)
        ml = r.home_ml if fav_v == r.home_team else r.away_ml
        sp = r.home_spread if fav_v == r.home_team else -r.home_spread
        s += (f' &nbsp;&nbsp; <span style="color:{ui.VEGAS_COLOR}; font-weight:700">Vegas</span> {fav_v} {pv:.0%} '
              f'({ui._odds(ml)}) · spread {fav_v} {ui._spread(sp)}')
        if pd.notna(r.total):
            s += f" · total {r.total:g}"
    else:
        s += ' &nbsp;&nbsp; <span class="muted-note">no Vegas line yet</span>'
    return f'<div style="font-size:.9rem; margin:4px 0 2px">{s}</div>'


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
            st.caption(f"Against the spread: **{r.ats_side}** covers {r.ats_cover_p:.0%} of non-push outcomes "
                       f"(push {r.ats_push_p:.1%}, key numbers included).")
    conf, why = ui.confidence(r)
    st.caption(f"**{conf} confidence:** " + "; ".join(why) + ".")
    if r.locked:
        st.caption("🔒 Pre-game numbers locked" + (f" (saved {pd.Timestamp(r.locked_at):%a %I:%M %p} ET)."
                                                  if r.locked_at else "."))


for r in order.itertuples():
    s = srow.loc[r.game_id] if r.game_id in srow.index else None
    badges = ui.game_badges(r, s, wx.get(r.game_id), "; ".join(filter(None, [notes.get(r.away_team),
                                                                                notes.get(r.home_team)])))
    mv = ui.line_move_chip(r, moves.get(r.game_id))
    if mv:
        badges.insert(0, mv)
    if r.completed:
        fav = r.home_team if r.p_home >= 0.5 else r.away_team
        winner = r.home_team if r.home_score > r.away_score else r.away_team
        pick = ui.chip(f"model pick {fav} {'✓' if winner == fav else '✗'}", "good" if winner == fav else "bad")
    elif pd.notna(r.edge):
        pick = ui.chip(f"model likes {r.value_side} {r.edge:+.1%}", "good" if r.edge >= 0.02 else "muted",
                       "Model win % minus Vegas no-vig win % on that side")
    else:
        pick = None
    with st.container(border=True):
        st.markdown(ui.game_header_html(r, badges, pick), unsafe_allow_html=True)
        if mode == "Compact":
            st.markdown(one_liner(r), unsafe_allow_html=True)
            with st.expander("Odds board, breakdown & parlay"):
                st.markdown(ui.odds_board_html(r), unsafe_allow_html=True)
                if not r.locked:
                    ui.parlay_popover(st, legs_by_game.get(r.game_id, {}), key=f"tw_{r.game_id}")
                breakdown(r)
        else:
            c1, c2 = st.columns([4, 1.1], vertical_alignment="center")
            c1.markdown(ui.odds_board_html(r), unsafe_allow_html=True)
            c2.caption(f"{r.away_qb or '?'} vs {r.home_qb or '?'}")
            if not r.locked:
                ui.parlay_popover(c2, legs_by_game.get(r.game_id, {}), key=f"tw_{r.game_id}")
            with st.expander("Why? Rating breakdown"):
                breakdown(r)
