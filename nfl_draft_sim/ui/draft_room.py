"""The draft room: on-the-clock banner, big board with filters, trade center, draft log, needs."""
from __future__ import annotations

import time

import pandas as pd
import streamlit as st

from sim.players import STARTERS
from sim.trade_ai import TradeProposal

from . import common

SPEED_DELAY = {"Instant": 0.0, "Fast": 0.08, "Pick-by-pick": 0.6}


def render(world) -> None:
    e = common.engine()
    if e is None:
        st.info("Start a draft from the Setup page first.")
        if st.button("Go to setup"):
            common.goto("Setup")
        return

    if e.is_complete():
        st.success("The draft is complete!")
        if st.button("See your draft summary →", type="primary"):
            common.goto("Summary")
        _draft_log(world, e)
        return

    pick = e.current_pick()
    user_turn = e.is_user_turn()
    via = f" (via {pick.original})" if pick.original != pick.owner else ""
    common.banner(world, pick.owner, f"{world.meta.set_index('team').at[pick.owner, 'name']}{via}",
                  f"Round {pick.round}, pick {pick.in_round} · #{pick.overall} overall"
                  + (" · YOU ARE ON THE CLOCK" if user_turn else " · CPU on the clock"))

    _flash()
    if not user_turn:
        _sim_controls(world, e)

    # A persistent view switcher (st.tabs would reset to the first tab after every rerun).
    views = ["📋 Big Board", "🤝 Trade Center", "📜 Draft Log", "📊 Team Needs"]
    # When one of your teams comes on the clock, jump back to the board.
    if user_turn and st.session_state.get("room_view_idx") != e.idx:
        st.session_state.room_view = views[0]
    st.session_state.room_view_idx = e.idx
    view = st.radio("View", views, key="room_view", horizontal=True, label_visibility="collapsed")
    if view == views[0]:
        if user_turn:
            _offers(world, e)
        _board(world, e, user_turn)
    elif view == views[1]:
        _trade_center(world, e)
    elif view == views[2]:
        _draft_log(world, e)
    else:
        _needs(world, e)


def _flash() -> None:
    msg = st.session_state.pop("flash", None)
    if msg:
        kind, text = msg
        getattr(st, kind)(text)


# ---------------------------------------------------------------------------------------------- sim
def _sim_controls(world, e) -> None:
    c1, c2, c3 = st.columns([2, 2, 3])
    speed = st.session_state.get("speed", "Fast")
    run_to_user = c1.button("▶ Sim to my next pick", type="primary", width="stretch")
    run_one = c2.button("⏭ Sim one pick", width="stretch")
    c3.caption("Want to trade up before CPU teams pick? Use the Trade Center first. "
               "Trades are allowed any time.")
    if run_one:
        sel = e.step()
        if sel:
            st.session_state.flash = ("info", f"#{sel.overall} {sel.team}: {sel.name}, {sel.pos}, {sel.school}")
        st.rerun()
    if run_to_user:
        delay = SPEED_DELAY.get(speed, 0.0)
        if delay == 0:
            e.sim_to_user()
        else:
            ticker = st.empty()
            recent: list[str] = []
            while not e.is_complete() and not e.is_user_turn():
                sel = e.step()
                recent.insert(0, f"**#{sel.overall} {sel.team}** — {sel.name}, {sel.pos}, {sel.school} "
                                 f"(board #{sel.rank})")
                ticker.markdown("\n\n".join(recent[:8]))
                time.sleep(delay)
        st.rerun()


# ---------------------------------------------------------------------------------------------- board
def _board(world, e, user_turn: bool) -> None:
    avail = e.available_board()
    team = e.current_pick().owner
    needs = e.needs.team_needs(team)

    f1, f2, f3 = st.columns([3, 3, 2])
    positions = sorted(avail["pos"].unique(), key=lambda p: list(STARTERS).index(p) if p in STARTERS else 99)
    pos_f = f1.multiselect("Position", positions, placeholder="All positions")
    school_f = f2.multiselect("School", sorted(avail["school"].unique()), placeholder="All schools")
    search = f3.text_input("Search name", placeholder="e.g. Smith")
    view = avail
    if pos_f:
        view = view[view["pos"].isin(pos_f)]
    if school_f:
        view = view[view["school"].isin(school_f)]
    if search:
        view = view[view["name"].str.contains(search, case=False)]

    table = pd.DataFrame({
        "Rank": view["rank"].astype(int),
        "Player": view["name"],
        "Pos": view["pos"],
        "School": view["school"],
        f"{team} need": view["pos"].map(lambda p: needs.get(p, 0.05)),
        "Boards": view["n_boards"],
    })
    left, right = st.columns([5, 2])
    with left:
        event = st.dataframe(
            table, hide_index=True, width="stretch", height=520,
            on_select="rerun" if user_turn else "ignore", selection_mode="single-row",
            key=f"board_{e.idx}",
            column_config={f"{team} need": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f"),
                           "Rank": st.column_config.NumberColumn(width="small")})
    with right:
        st.markdown(f"**{team} top needs**")
        for g, v in sorted(needs.items(), key=lambda kv: -kv[1])[:6]:
            st.progress(v, text=f"{g} · {v:.2f}")
    if not user_turn:
        return

    chosen = None
    rows = event.selection.rows if event and hasattr(event, "selection") else []
    if rows:
        chosen = view.iloc[rows[0]]
    c1, c2 = st.columns([3, 2])
    if chosen is not None:
        if c1.button(f"✅ Draft {chosen['name']} ({chosen['pos']}, {chosen['school']})", type="primary",
                     width="stretch"):
            sel = e.make_pick(chosen["pid"], by_user=True)
            st.session_state.flash = ("success", f"{sel.team} select {sel.name}, {sel.pos}, {sel.school} "
                                                 f"at #{sel.overall} (board #{sel.rank}).")
            st.rerun()
    else:
        c1.info("Click a row in the board to select a player.")
    if c2.button("🤖 Auto-pick for me", width="stretch"):
        sel = e.auto_pick_for_user()
        st.session_state.flash = ("success", f"Auto-pick: {sel.name}, {sel.pos} at #{sel.overall}.")
        st.rerun()


# ---------------------------------------------------------------------------------------------- offers
def _offers(world, e) -> None:
    offers = e.current_offers()
    if not offers:
        return
    st.markdown("#### 📞 Incoming trade offers")
    for i, o in enumerate(offers):
        name = world.meta.set_index("team").at[o.cpu_team, "name"]
        got = sum(e.asset_value(a) for a in o.cpu_gives)
        gave = sum(e.asset_value(a) for a in o.user_gives)
        with st.container(border=True):
            st.markdown(f"**{name}** want to move up.  \nYou get: " +
                        ", ".join(e.asset_label(a) for a in o.cpu_gives) +
                        "  \nYou give: " + ", ".join(e.asset_label(a) for a in o.user_gives))
            st.caption(f"Chart value: you receive {got:,.0f} vs. give {gave:,.0f} "
                       f"({(got / gave - 1) * 100:+.0f}%)")
            a, b = st.columns(2)
            if a.button("Accept", key=f"acc_{e.idx}_{i}", type="primary"):
                e.accept_offer(o)
                st.session_state.flash = ("success", f"Trade accepted with the {name}. "
                                                     "The CPU now picks at your old slot.")
                st.rerun()
            if b.button("Decline", key=f"dec_{e.idx}_{i}"):
                e.decline_offer(o)
                st.rerun()


# ---------------------------------------------------------------------------------------------- trades
def _trade_center(world, e) -> None:
    cur = e.current_pick()
    default_user = cur.owner if cur.owner in e.user_teams else e.user_teams[0]
    c1, c2 = st.columns(2)
    me = c1.selectbox("Trading as", e.user_teams, index=e.user_teams.index(default_user),
                      format_func=lambda t: common.team_label(world, t))
    others = [t for t in sorted(world.meta["team"]) if t not in e.user_teams]
    default_partner = cur.owner if cur.owner in others else others[0]
    them = c2.selectbox("Trade partner", others, index=others.index(default_partner),
                        format_func=lambda t: common.team_label(world, t))

    n = st.session_state.get("trade_nonce", 0)  # bumped after each completed trade -> fresh widgets

    def pick_options(team):
        return {p.pid: p.label() for p in e.team_picks(team)}

    def player_options(team):
        pl = e.team_players(team)
        return {pid: f"{r['name']} · {r['group']} · {r['rating']:.0f} OVR · age {r['age']:.0f}"
                for pid, r in pl.iterrows()}

    l, r = st.columns(2)
    with l:
        st.markdown(f"**{me} sends**")
        my_picks = pick_options(me)
        give_p = st.multiselect("Picks", list(my_picks), format_func=my_picks.get, key=f"gp_{me}_{them}_{n}")
        my_players = player_options(me)
        give_pl = st.multiselect("Players (under contract for 2027)", list(my_players),
                                 format_func=my_players.get, key=f"gpl_{me}_{them}_{n}")
    with r:
        st.markdown(f"**{them} sends**")
        their_picks = pick_options(them)
        get_p = st.multiselect("Picks", list(their_picks), format_func=their_picks.get, key=f"tp_{me}_{them}_{n}")
        their_players = player_options(them)
        get_pl = st.multiselect("Players (under contract for 2027)", list(their_players),
                                format_func=their_players.get, key=f"tpl_{me}_{them}_{n}")

    send = give_p + give_pl
    recv = get_p + get_pl
    sv = sum(e.asset_value(a) for a in send)
    rv = sum(e.asset_value(a) for a in recv)
    m1, m2, m3 = st.columns(3)
    m1.metric("You send (chart pts)", f"{sv:,.0f}")
    m2.metric("You receive (chart pts)", f"{rv:,.0f}")
    m3.metric("Net for you", f"{rv - sv:+,.0f}")
    st.caption("Chart points are a neutral estimate. The CPU team values players by its own needs and wants a "
               "premium depending on difficulty, so an even trade on paper usually gets turned down.")
    if st.button("📨 Propose trade", type="primary", disabled=not (send or recv)):
        try:
            verdict = e.propose(TradeProposal(me, them, send, recv))
        except ValueError as exc:
            st.session_state.flash = ("error", str(exc))
        else:
            st.session_state.flash = ("success" if verdict.accepted else "warning", verdict.message)
            if verdict.accepted:
                st.session_state.trade_nonce = n + 1
        st.rerun()

    if e.trades:
        st.divider()
        st.markdown("**Completed trades**")
        for t in e.trades:
            when = f"before #{t.at_overall}" if t.at_overall else "after the draft"
            st.write(f"- {when}: **{t.team_a}** sent {', '.join(t.a_gives)} → **{t.team_b}** sent "
                     f"{', '.join(t.b_gives)}")


# ---------------------------------------------------------------------------------------------- log / needs
def _draft_log(world, e) -> None:
    if not e.selections:
        st.caption("No picks yet.")
        return
    rows = [{"#": s.overall, "Rd": s.round, "Team": s.team + (f" (via {s.original})" if s.original != s.team else ""),
             "Player": s.name, "Pos": s.pos, "School": s.school, "Board": s.rank, "Diff": s.overall - s.rank,
             "You": "⭐" if s.by_user else ""} for s in reversed(e.selections)]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=520,
                 column_config={"Diff": st.column_config.NumberColumn(help="Pick # minus board rank (+ = value)")})


def _needs(world, e) -> None:
    team = st.selectbox("Team", sorted(world.meta["team"]),
                        index=sorted(world.meta["team"]).index(e.user_teams[0]),
                        format_func=lambda t: common.team_label(world, t), key="needs_team")
    needs = e.needs.team_needs(team)
    start = e.starting_needs[team]
    df = pd.DataFrame({"Position": list(needs), "Need now": list(needs.values()),
                       "Need at start": [start[g] for g in needs]}).sort_values("Need now", ascending=False)
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={c: st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f")
                                for c in ("Need now", "Need at start")})
    st.markdown("**Projected 2027 roster (top players by group)**")
    roster = e.team_players(team, tradable_only=False)
    roster = roster[roster["group"].isin(list(STARTERS))]
    show = roster.sort_values(["group", "rating"], ascending=[True, False]).groupby("group").head(4)
    st.dataframe(show[["name", "group", "rating", "age", "expiring", "drafted_2027"]].rename(columns={
        "name": "Player", "group": "Pos", "rating": "OVR", "age": "Age", "expiring": "Expiring",
        "drafted_2027": "Rookie"}), hide_index=True, width="stretch",
        column_config={"OVR": st.column_config.NumberColumn(format="%.0f")})
