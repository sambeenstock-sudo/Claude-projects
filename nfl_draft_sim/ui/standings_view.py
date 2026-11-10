"""Standings, playoff picture, and the computed draft order with tiebreak explanations."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from sim.picks import build_picks

from . import common


def render(world) -> None:
    st.header("🏆 Standings & Draft Order")
    s = world.standings()
    st.caption(f"Through week {s.last_week} of the 2026 regular season ({s.games_played} games played).")
    project = st.toggle("Current order tab: move current playoff teams to picks 19–32", value=False)
    order, expl = s.draft_order(project)
    table = s.table().set_index("team")
    picks = build_picks(order, world.pick_trades, world.comp)
    r1 = {p.original: p for p in picks if p.year == 2027 and p.round == 1}

    tab0, tab1, tab2, tab3 = st.tabs(["🎲 Draft order odds", "Current order", "Division standings",
                                      "Tiebreak log"])
    with tab0:
        _odds(world)
    with tab1:
        rows = []
        for i, t in enumerate(order, 1):
            r = table.loc[t]
            owner = r1[t].owner
            rows.append({"Pick": i, " ": common.team_logo(world, t), "Team": t, "Record": f"{r.W}-{r.L}" + (f"-{r['T']}" if r["T"] else ""),
                         "Win %": r.pct, "SOS": r.SOS, "Owned by": owner if owner != t else "",
                         "Tiebreak": expl.get(t, "")})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=1160,
                     column_config={" ": st.column_config.ImageColumn(width="small"),
                                    "Win %": st.column_config.NumberColumn(format="%.3f"),
                                    "SOS": st.column_config.NumberColumn(format="%.3f"),
                                    "Tiebreak": st.column_config.TextColumn(width="large")})
        comp = [p for p in picks if p.comp]
        if comp:
            st.caption("Projected compensatory picks: " +
                       ", ".join(f"{p.owner} R{p.round} #{p.overall}" for p in comp))
    with tab2:
        for conf in ("AFC", "NFC"):
            st.subheader(conf)
            cols = st.columns(4)
            divs = sorted(d for d in table["division"].unique() if d.startswith(conf))
            for col, d in zip(cols, divs):
                with col:
                    st.markdown(f"**{d}**")
                    dt = table[table.division == d].sort_values("div_rank")
                    show = dt[["W", "L", "T", "div_rec", "seed"]].rename(columns={"div_rec": "Div", "seed": "Seed"})
                    show.insert(0, "logo", [common.team_logo(world, t) for t in show.index])
                    st.dataframe(show, width="stretch",
                                 column_config={"logo": st.column_config.ImageColumn(" ", width="small")})
            seeds = table[(table.conference == conf) & (table.seed <= 7)].sort_values("seed")
            st.caption("Playoff seeds: " + ", ".join(f"{int(r.seed)}. {t}" for t, r in seeds.iterrows()))
    with tab3:
        st.write("Ties broken while building division standings and seeds:")
        for n in s.notes:
            st.write("- " + n)
        st.caption("Draft-order ties: lower strength of schedule picks first; if still tied, the division or "
                   "conference tiebreaker applies (the club that would win it picks later), then a coin toss. "
                   "Steps that need data we don't have (e.g. points-ranking, net touchdowns) are approximated "
                   "with net points.")


def _odds(world) -> None:
    proj = common.get_projection(world.games, world.meta)
    st.caption(f"{proj.n_sims:,} simulations of the remaining regular season and playoffs. Remaining games use the "
               f"Vegas spread where posted, otherwise power ratings fit to every 2026 spread so far "
               f"(home field ≈ {proj.hfa:.1f} pts). Playoff teams pick by the round they lose in.")
    p = proj.pick_probs
    df = pd.DataFrame({
        " ": [common.team_logo(world, t) for t in p.index],
        "Team": p.index,
        "Proj. pick": proj.expected_pick.round(1),
        "Proj. wins": proj.mean_wins.round(1),
        "Rating": proj.ratings.round(1),
        "Playoffs": proj.playoff_prob,
        "#1 pick": p[1],
        "Top 3": p[[1, 2, 3]].sum(axis=1),
        "Top 5": p[list(range(1, 6))].sum(axis=1),
        "Top 10": p[list(range(1, 11))].sum(axis=1),
    }).sort_values("Proj. pick")
    prob = {c: st.column_config.ProgressColumn(c, min_value=0, max_value=1, format="percent")
            for c in ("Playoffs", "#1 pick", "Top 3", "Top 5", "Top 10")}
    st.dataframe(df, hide_index=True, width="stretch", height=1160,
                 column_config={" ": st.column_config.ImageColumn(width="small"),
                                "Rating": st.column_config.NumberColumn(help="Points vs. an average team, neutral field"),
                                **prob})
    team = st.selectbox("Pick distribution for", list(df["Team"]), format_func=lambda t: common.team_label(world, t))
    dist = p.loc[team]
    st.bar_chart(pd.DataFrame({"Probability": dist.values}, index=[f"#{i}" for i in dist.index]), height=220)
