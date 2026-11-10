"""Post-draft summary: grades, trades, and a shareable PNG card per user team."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from sim.grading import team_report
from sim.summary_card import render_card

from . import common


def render(world) -> None:
    e = common.engine()
    if e is None:
        st.info("No draft yet. Start one from Setup.")
        return
    if not e.is_complete():
        st.warning("The draft isn't finished yet. This is a partial summary.")
    st.header("Draft Summary")
    meta = world.meta.set_index("team")
    logos = dict(zip(world.board["school"], world.board["logo"]))
    tabs = st.tabs([common.team_label(world, t) for t in e.user_teams] + ["All picks"])
    for tab, team in zip(tabs, e.user_teams):
        with tab:
            rep = team_report(e, team)
            p, s = meta.at[team, "primary"], meta.at[team, "secondary"]
            common.banner(world, team, meta.at[team, "name"],
                          f"{len(rep.picks)} PICKS · {len(rep.trades)} TRADES · CLASS SCORE {rep.class_score:.0f}",
                          badge=f"GRADE: {rep.grade}")
            left, right = st.columns([3, 2])
            with left:
                if rep.picks:
                    df = pd.DataFrame(rep.picks)
                    df.insert(2, "logo", df["school"].map(logos))
                    st.dataframe(df[["round", "pick", "logo", "name", "pos", "school", "rank", "note",
                                     "grade"]].rename(columns={
                        "round": "Rd", "pick": "Pick", "logo": " ", "name": "Player", "pos": "Pos",
                        "school": "School", "rank": "Board", "note": "Value", "grade": "Grade"}), hide_index=True,
                        width="stretch", column_config={" ": st.column_config.ImageColumn(width="small")})
                else:
                    st.caption("No picks made.")
                if rep.trades:
                    st.markdown("**Trades**")
                    for t in rep.trades:
                        who = "CPU offer" if t["initiated_by"] == "cpu" else "your offer"
                        st.markdown(f"- With **{t['partner']}** ({who}): sent {', '.join(t['gave'])}; got "
                                    f"{', '.join(t['got'])}. Value {t['got_value']:,.0f} vs {t['gave_value']:,.0f}"
                                    f" → **{t['grade']}**")
                mine = [x for x in e.selections if x.team == team]
                if mine:
                    st.markdown("#### Your class")
                    for x in mine:
                        st.markdown(common.big_pick_html(world, x, logos.get(x.school)), unsafe_allow_html=True)
                st.markdown("**Shareable text**")
                st.code(_text_summary(rep, meta.at[team, "name"]), language=None)
            with right:
                png = render_card(rep, meta.at[team, "name"], p, s, team_logo=meta.at[team, "logo"],
                                  school_logos=logos)
                st.image(png, width="stretch")
                st.download_button("⬇️ Download PNG card", png, file_name=f"{team}_2027_draft.png",
                                   mime="image/png", type="primary", key=f"dl_{team}")
    with tabs[-1]:
        rows = [{"#": x.overall, "Rd": x.round, "  ": common.team_logo(world, x.team), "Team": x.team,
                 " ": logos.get(x.school), "Player": x.name, "Pos": x.pos, "School": x.school, "Board": x.rank}
                for x in e.selections]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=600,
                     column_config={" ": st.column_config.ImageColumn(width="small"),
                                    "  ": st.column_config.ImageColumn(width="small")})

    if st.button("🔁 New draft"):
        st.session_state.pop("engine", None)
        common.goto("Setup")


def _text_summary(rep, name: str) -> str:
    lines = [f"{name} 2027 mock draft: {rep.grade}"]
    for p in rep.picks:
        lines.append(f"R{p['round']} #{p['pick']}: {p['name']} ({p['pos']}, {p['school']}) {p['grade']}")
    for t in rep.trades:
        lines.append(f"Trade w/ {t['partner']}: sent {', '.join(t['gave'])}; got {', '.join(t['got'])} {t['grade']}")
    return "\n".join(lines)
