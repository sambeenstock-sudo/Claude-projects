"""Setup page: choose teams, rounds, difficulty and sim options."""
from __future__ import annotations

import streamlit as st

from sim.engine import Settings
from sim.picks import build_picks
from sim.trade_value import CHART_LABELS
from sim.world import new_engine

from . import common


def render(world) -> None:
    common.hero("2027 NFL Draft · Mock Draft Simulator",
                "Take the GM chair. Run the board, work the phones, and grade your class.")

    teams = sorted(world.meta["team"])

    c1, c2 = st.columns([3, 2])
    with c1:
        user_teams = st.multiselect("Your team(s) — you're the GM", teams,
                                    default=st.session_state.get("cfg_teams", []),
                                    format_func=lambda t: common.team_label(world, t),
                                    placeholder="Choose one or more teams")
        rounds = st.slider("Rounds", 1, 7, st.session_state.get("cfg_rounds", 3))
        order_mode = st.selectbox("Draft order", list(common.ORDER_MODES), format_func=common.ORDER_MODES.get,
                                  help="Projected: each team's average draft slot across 4,000 simulations of the "
                                       "rest of the season and playoffs (Vegas-spread power ratings). Simulated: one "
                                       "random season outcome, so the order changes with the seed. Current: today's "
                                       "standings with NFL tiebreakers.")
    with c2:
        difficulty = st.select_slider("Trade difficulty", options=["Easy", "Realistic", "Hard", "Brutal"],
                                      value="Realistic",
                                      help="How much extra value CPU teams demand to accept a trade.")
        chart = st.radio("Trade market", list(CHART_LABELS), format_func=lambda c: CHART_LABELS[c].split(" (")[0],
                         horizontal=True,
                         help="Market: the Jimmy Johnson-style chart real draft-day trades are still priced on "
                              "(steep at the top, so moving up costs real capital). Analytics: a flatter "
                              "Fitzgerald–Spielberger-style chart that values depth and late picks more.")
        randomness = st.slider("CPU draft randomness", 0.0, 1.0, 0.35, 0.05,
                               help="0 = CPU always takes its top-scored player. Higher = more surprises.")
        speed = st.radio("Sim speed", ["Instant", "Fast", "Pick-by-pick"], horizontal=True, index=1)
        clock = st.select_slider("Pick clock (your picks)", options=[0, 30, 60, 120, 300, 600], value=0,
                                 format_func=lambda v: "Off" if v == 0 else (f"{v}s" if v < 60 else f"{v // 60}:00"),
                                 help="When it hits zero, the best available player for your needs is auto-picked. "
                                      "The real draft gives 10:00 in round 1.")
        cpu_trades = st.toggle("CPU teams trade with each other", value=True,
                               help="About 2-4 trade-ups in round 1 and fewer later, priced like real deals.")
        seed = st.number_input("Random seed", 1, 99999, 2027, help="Same seed + same settings = same draft.")

    order = common.draft_order_for(world, order_mode, int(seed))
    picks = build_picks(order, world.pick_trades, world.comp)
    r1 = sorted((p for p in picks if p.year == 2027 and p.round == 1), key=lambda p: p.overall)
    st.markdown("#### Round 1 order")
    common.logo_strip(world, [p.owner for p in r1], mine=set(user_teams),
                      labels=[f"#{p.overall}" + ("✱" if p.owner != p.original else "") for p in r1])
    st.caption("✱ = acquired via trade · gold border = your team(s)")

    for t in user_teams:
        mine = [p for p in picks if p.owner == t and p.year == 2027 and p.round <= rounds]
        st.caption(f"**{t}** picks in rounds 1–{rounds}: " + (", ".join(p.label() for p in mine) or "none"))

    diff_val = {"Easy": 0.0, "Realistic": 0.4, "Hard": 0.7, "Brutal": 1.0}[difficulty]
    if st.button("🏈 Start the draft", type="primary", disabled=not user_teams):
        st.session_state.cfg_teams = user_teams
        st.session_state.cfg_rounds = rounds
        st.session_state.speed = speed
        st.session_state.celebrated = False
        for k in [k for k in st.session_state if str(k).startswith("clock_")] + ["seen_trades", "counter", "shop", "wit"]:
            st.session_state.pop(k, None)
        st.session_state.engine = new_engine(
            world, user_teams, Settings(rounds=rounds, difficulty=diff_val, randomness=randomness, seed=int(seed),
                                        chart=chart, clock=int(clock), cpu_trades=cpu_trades),
            order=order)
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
- **Trades**: by default, priced on the market (Jimmy Johnson-style) chart that real draft-day trades still
  follow. Future picks are discounted 25% per year. CPU trade-up offers pay roughly 1.02–1.10× the value of
  your pick (more for a QB-needy team), in line with recent real trade-ups. CPU teams value players by their
  own needs, want a premium that depends on difficulty, and prefer one great asset to several lesser ones.
- **Big board**: every CSV in `data/boards/` is averaged into a consensus. Drop in more boards to improve it.
""")
