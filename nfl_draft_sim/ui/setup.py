"""Setup page: choose teams, rounds, difficulty and sim options."""
from __future__ import annotations

import streamlit as st

from sim.engine import Settings
from sim.world import new_engine

from . import common


def render(world) -> None:
    st.header("2027 NFL Draft Simulator")
    st.write("Pick your team(s), set the rules, and run the draft. CPU teams draft from a consensus big "
             "board weighted by their roster needs, and they evaluate every trade you propose.")

    standings = world.standings()
    teams = sorted(world.meta["team"])

    c1, c2 = st.columns([3, 2])
    with c1:
        user_teams = st.multiselect("Your team(s) — you're the GM", teams,
                                    default=st.session_state.get("cfg_teams", []),
                                    format_func=lambda t: common.team_label(world, t),
                                    placeholder="Choose one or more teams")
        rounds = st.slider("Rounds", 1, 7, st.session_state.get("cfg_rounds", 3))
        order_mode = st.radio("Draft order", ["Current standings", "Project playoff teams to picks 19-32"],
                              horizontal=True,
                              help="Current standings ranks all 32 teams by record (worst picks first). "
                                   "The projection moves teams currently in playoff position to the back.")
    with c2:
        difficulty = st.select_slider("Trade difficulty", options=["Easy", "Realistic", "Hard", "Brutal"],
                                      value="Realistic",
                                      help="How much extra value CPU teams demand to accept a trade.")
        randomness = st.slider("CPU draft randomness", 0.0, 1.0, 0.35, 0.05,
                               help="0 = CPU always takes its top-scored player. Higher = more surprises.")
        speed = st.radio("Sim speed", ["Instant", "Fast", "Pick-by-pick"], horizontal=True, index=1)
        seed = st.number_input("Random seed", 1, 99999, 2027, help="Same seed + same settings = same draft.")

    if user_teams:
        order, _ = standings.draft_order(order_mode != "Current standings")
        from sim.picks import build_picks
        picks = build_picks(order, world.pick_trades, world.comp)
        for t in user_teams:
            mine = [p for p in picks if p.owner == t and p.year == 2027 and p.round <= rounds]
            st.caption(f"**{t}** picks in rounds 1–{rounds}: " + (", ".join(p.label() for p in mine) or "none"))

    diff_val = {"Easy": 0.0, "Realistic": 0.4, "Hard": 0.7, "Brutal": 1.0}[difficulty]
    if st.button("🏈 Start draft", type="primary", disabled=not user_teams):
        st.session_state.cfg_teams = user_teams
        st.session_state.cfg_rounds = rounds
        st.session_state.speed = speed
        st.session_state.engine = new_engine(
            world, user_teams, Settings(rounds=rounds, difficulty=diff_val, randomness=randomness, seed=int(seed)),
            project_playoffs=order_mode != "Current standings")
        st.session_state.trade_msg = None
        common.goto("Draft Room")
    if not user_teams:
        st.info("Select at least one team to start.")

    with st.expander("How it works"):
        st.markdown("""
- **Draft order** comes from live 2026 results (nflverse), with NFL tiebreakers: strength of schedule first,
  then division/conference tiebreakers, then a coin toss. Already-traded picks and projected comp picks come
  from editable CSVs in `data/`.
- **CPU picks**: score = consensus value × (0.75 + 0.5 × need) × positional value, sampled among the top few.
  Needs come from each roster's projected 2027 starters (ratings use snap share, draft capital, age and QB EPA).
- **Trades**: values come from a Fitzgerald–Spielberger-style pick chart. Future picks are discounted 15% per year, and players
  are converted to pick-equivalent value. CPU teams want a premium that depends on difficulty, value their own needs,
  and prefer one great asset to several lesser ones.
- **Big board**: every CSV in `data/boards/` is averaged into a consensus. Drop in more boards to improve it.
""")
