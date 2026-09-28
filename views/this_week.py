import pandas as pd
import streamlit as st

from nfl_elo import ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched)
use_inj = st.sidebar.toggle("Apply injury adjustments", value=True)

st.title(f"🏈 {season} · Week {week} predictions")
df, info = ui.week_table(cfg, season, week, use_inj)
if info.get("injury_source"):
    st.caption(f"Injuries: {info['injury_source']} (plus any manual overrides). "
               "Completed games show the model's pre-game numbers.")

ADJ_LABELS = {
    "adj_hfa": "Home field", "adj_travel": "Travel", "adj_rest_bye": "Bye / short week",
    "adj_rest_days": "Rest-day edge", "adj_qb": "QB change vs. usual starter",
    "adj_efficiency": "Play-by-play passing efficiency", "adj_injuries": "Injuries",
}

st.markdown(ui.ODDS_BOARD_CSS, unsafe_allow_html=True)
st.caption("Each card: both teams' win chances and moneylines from the **model** (fair price, no vig) and from **Vegas** "
           "(no-vig win % and the book's actual moneyline), plus each side's spread (model / Vegas).")

legs_by_game = ui.week_game_legs(cfg, season, week, df)

for r in df.sort_values(["gameday", "gametime"]).itertuples():
    fav, fav_p = (r.home_team, r.p_home) if r.p_home >= 0.5 else (r.away_team, 1 - r.p_home)
    with st.container(border=True):
        c1, c2 = st.columns([1.35, 4])
        at = "vs" if r.neutral else "@"
        c1.markdown(f"### {r.away_team} {at} {r.home_team}")
        c1.caption(f"{pd.Timestamp(r.gameday):%a %b %d} · {r.gametime} ET"
                   + (" · neutral site" if r.neutral else "")
                   + f"  \n{r.away_qb or '?'} vs {r.home_qb or '?'}")
        if pd.notna(r.vegas_p_home):
            d = (r.p_home - r.vegas_p_home) * 100
            side = r.home_team if d > 0 else r.away_team
            c1.markdown(f"Model is **{abs(d):.1f} pts** higher on **{side}** than Vegas" if abs(d) >= 0.5
                        else "Model and Vegas agree")
        if not r.locked:
            ui.parlay_popover(c1, legs_by_game.get(r.game_id, {}), key=f"tw_{r.game_id}")
        c2.markdown(ui.odds_board_html(r), unsafe_allow_html=True)

        lock = ("🔒 pre-game numbers locked" + (f" (saved {pd.Timestamp(r.locked_at):%a %I:%M %p} ET)"
                                                 if r.locked_at else "")) if r.locked else ""
        if r.completed:
            winner = r.home_team if r.home_score > r.away_score else r.away_team
            ok = "✅" if winner == fav else "❌"
            st.markdown(f"**Final:** {r.away_team} {int(r.away_score)} – {r.home_team} {int(r.home_score)} {ok}"
                        + (f"  \n<small>{lock}</small>" if lock else ""), unsafe_allow_html=True)
        elif r.locked:
            st.markdown(f"**🔴 In progress** · {lock}")

        with st.expander("Why? Rating breakdown"):
            rows = [
                ("Home rating", r.home_elo, f"prior weight {r.home_prior_w:.0%}"),
                ("Away rating", -r.away_elo, f"prior weight {r.away_prior_w:.0%}"),
            ]
            for col, label in ADJ_LABELS.items():
                v = getattr(r, col, 0.0) or 0.0
                if abs(v) >= 0.05:
                    rows.append((label, v, ""))
            rows.append(("Net Elo edge (home)", r.elo_diff, f"≈ {r.model_margin:+.1f} pts, home win {r.p_home:.1%}"))
            bd = pd.DataFrame(rows, columns=["Component", "Elo (home +)", "Note"])
            st.dataframe(bd, hide_index=True, width="stretch",
                         column_config={"Elo (home +)": st.column_config.NumberColumn(format="%+.1f")})
            if getattr(r, "qb_injury_note", None):
                st.warning(f"QB on injury report: {r.qb_injury_note}")
            if pd.notna(r.home_spread):
                vs = r.home_spread
                st.caption(f"Vegas line ({r.line_source}): {r.home_team} {vs:+.1f}"
                           + (f", ML {r.home_team} {r.home_ml:+.0f} / {r.away_team} {r.away_ml:+.0f}"
                              if pd.notna(r.home_ml) else "")
                           + (f", total {r.total:.1f}" if pd.notna(r.total) else ""))
                if pd.notna(r.ats_cover_p):
                    st.caption(f"Against the spread: **{r.ats_side}** covers {r.ats_cover_p:.0%} of non-push outcomes "
                               f"(push {r.ats_push_p:.1%}, key numbers included).")
