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
    tabs = st.tabs([common.team_label(world, t) for t in e.user_teams] + ["All picks"])
    for tab, team in zip(tabs, e.user_teams):
        with tab:
            rep = team_report(e, team)
            p, s = meta.at[team, "primary"], meta.at[team, "secondary"]
            common.banner(world, team, f"{meta.at[team, 'name']} — Grade: {rep.grade}",
                          f"{len(rep.picks)} picks · {len(rep.trades)} trades · class score {rep.class_score:.0f}")
            left, right = st.columns([3, 2])
            with left:
                if rep.picks:
                    st.dataframe(pd.DataFrame(rep.picks)[["round", "pick", "name", "pos", "school", "rank", "note",
                                                          "grade"]].rename(columns={
                        "round": "Rd", "pick": "Pick", "name": "Player", "pos": "Pos", "school": "School",
                        "rank": "Board", "note": "Value", "grade": "Grade"}), hide_index=True,
                        width="stretch")
                else:
                    st.caption("No picks made.")
                if rep.trades:
                    st.markdown("**Trades**")
                    for t in rep.trades:
                        who = "CPU offer" if t["initiated_by"] == "cpu" else "your offer"
                        st.markdown(f"- With **{t['partner']}** ({who}): sent {', '.join(t['gave'])}; got "
                                    f"{', '.join(t['got'])}. Value {t['got_value']:,.0f} vs {t['gave_value']:,.0f}"
                                    f" → **{t['grade']}**")
                st.markdown("**Shareable text**")
                st.code(_text_summary(rep, meta.at[team, "name"]), language=None)
            with right:
                png = render_card(rep, meta.at[team, "name"], p, s)
                st.image(png, width="stretch")
                st.download_button("⬇️ Download PNG card", png, file_name=f"{team}_2027_draft.png",
                                   mime="image/png", type="primary", key=f"dl_{team}")
    with tabs[-1]:
        rows = [{"#": x.overall, "Rd": x.round, "Team": x.team, "Player": x.name, "Pos": x.pos,
                 "School": x.school, "Board": x.rank} for x in e.selections]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=600)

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
