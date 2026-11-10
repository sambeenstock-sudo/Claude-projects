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
        if not st.session_state.get("celebrated"):
            st.session_state.celebrated = True
            st.balloons()
        _flash(world)
        st.markdown("## 🏁 That's a wrap on the 2027 NFL Draft")
        if st.button("See your draft grades →", type="primary"):
            common.goto("Summary")
        common.ticker(world, e)
        _draft_log(world, e)
        return

    pick = e.current_pick()
    user_turn = e.is_user_turn()
    via = f" (via {pick.original})" if pick.original != pick.owner else ""
    common.banner(world, pick.owner, f"{world.meta.set_index('team').at[pick.owner, 'name']}{via}",
                  f"ROUND {pick.round} · PICK {pick.in_round} · #{pick.overall} OVERALL",
                  badge="YOU'RE ON THE CLOCK" if user_turn else "ON THE CLOCK", live=user_turn)

    if user_turn and e.s.clock > 0:
        _clock(world)
    _flash(world)
    _trade_alerts(world, e)
    common.ticker(world, e)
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


@st.fragment(run_every=1)
def _clock(world) -> None:
    """Live countdown for the user's pick. On expiry, auto-pick and rerun the whole app."""
    e = common.engine()
    pick = e.current_pick() if e else None
    if pick is None or not e.is_user_turn() or e.s.clock <= 0:
        return
    key = f"clock_{pick.pid}"
    start = st.session_state.setdefault(key, time.time())
    left = e.s.clock - (time.time() - start)
    if left <= 0:
        sel = e.auto_pick_for_user()
        _celebrate(e, sel)
        st.session_state.flash = ("warning", f"⏰ Time expired! Auto-picked {sel.name} ({sel.pos}, {sel.school}).")
        st.rerun()
    m, sec = divmod(int(left + 0.999), 60)
    frac = max(0.0, left / e.s.clock)
    cls = "urgent" if left <= 10 else ("low" if left <= 30 else "")
    st.markdown(
        f'<div class="clock {cls}"><div class="t">⏱ {m}:{sec:02d}</div><div class="bar"><div style="width:'
        f'{frac * 100:.1f}%"></div></div><div class="l">on the clock · auto-pick at 0:00</div></div>',
        unsafe_allow_html=True)


def _trade_alerts(world, e) -> None:
    """Announce CPU-to-CPU trades made since the last screen."""
    seen = st.session_state.get("seen_trades", 0)
    new = [t for t in e.trades[seen:] if t.initiated_by == "cpu-cpu"]
    st.session_state.seen_trades = len(e.trades)
    for t in new[-3:]:
        p, _ = common.colors(world, t.team_b)
        up = t.a_gives[0] if t.a_gives else ""
        st.markdown(
            f'<div class="offer" style="--tc:{p}"><div class="hd">'
            f'<img src="{common.esc(common.team_logo(world, t.team_b))}">🚨 TRADE: the '
            f'{common.esc(world.meta.set_index("team").at[t.team_b, "name"])} move up to {common.esc(up)}</div>'
            f'<div style="margin-top:6px">{common.esc(t.team_a)} receives {common.esc(", ".join(t.b_gives))}</div></div>',
            unsafe_allow_html=True)


def _flash(world) -> None:
    """Show messages/effects queued before the last st.rerun()."""
    msg = st.session_state.pop("flash", None)
    if msg:
        kind, text = msg
        getattr(st, kind)(text)
    toast = st.session_state.pop("toast", None)
    if toast:
        st.toast(toast)
    if st.session_state.pop("balloons", False):
        st.balloons()
    big = st.session_state.pop("big_pick", None)
    if big is not None:
        sel, logo = big
        st.markdown(common.big_pick_html(world, sel, logo), unsafe_allow_html=True)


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
            st.session_state.big_pick = (sel, e.board.at[sel.pid, "logo"])
        st.rerun()
    if run_to_user:
        delay = SPEED_DELAY.get(speed, 0.0)
        last = None
        if delay == 0:
            made = e.sim_to_user()
            last = made[-1] if made else None
        else:
            stage = st.empty()
            while not e.is_complete() and not e.is_user_turn():
                last = e.step()
                stage.markdown(common.big_pick_html(world, last, e.board.at[last.pid, "logo"]),
                               unsafe_allow_html=True)
                time.sleep(delay)
        if last is not None:
            st.session_state.big_pick = (last, e.board.at[last.pid, "logo"])
        st.rerun()


# ---------------------------------------------------------------------------------------------- board
def _board(world, e, user_turn: bool) -> None:
    avail = e.available_board()
    team = e.current_pick().owner
    needs = e.needs.team_needs(team)

    f1, f2, f3, f4 = st.columns([3, 3, 2, 2])
    positions = sorted(avail["pos"].unique(), key=lambda p: list(STARTERS).index(p) if p in STARTERS else 99)
    pos_f = f1.multiselect("Position", positions, placeholder="All positions")
    school_f = f2.multiselect("School", sorted(avail["school"].unique()), placeholder="All schools")
    search = f3.text_input("Search name", placeholder="e.g. Smith")
    hide_inj = f4.toggle("Hide injured", help="Hide prospects with a reported injury")
    hide_fill = f4.toggle("Hide placeholders", help="Hide 'Depth Prospect' filler entries")
    view = avail
    if pos_f:
        view = view[view["pos"].isin(pos_f)]
    if school_f:
        view = view[view["school"].isin(school_f)]
    if search:
        view = view[view["name"].str.contains(search, case=False)]
    if hide_inj and "injury_note" in view:
        view = view[view["injury_note"].fillna("") == ""]
    if hide_fill and "filler" in view:
        view = view[~view["filler"].astype(bool)]

    table = pd.DataFrame({
        "Rank": view["rank"].astype(int),
        " ": view["logo"],
        "Player": view["name"],
        "Pos": view["pos"],
        "School": view["school"],
        "Ht": view.get("height", ""),
        "Wt": view.get("weight", ""),
        "Inj": view.get("injury_severity", pd.Series("", index=view.index)).fillna("").map(
            lambda v: common.INJURY_ICON.get(v, "")),
        f"{team} need": view["pos"].map(lambda p: needs.get(p, 0.05)),
        "Range": [f"{int(b)}–{int(w)}" if n > 1 else "" for b, w, n in
                  zip(view["best"], view["worst"], view["n_boards"])] if "best" in view else "",
    })
    left, right = st.columns([5, 2])
    with left:
        event = st.dataframe(
            table, hide_index=True, width="stretch", height=520,
            on_select="rerun", selection_mode="single-row",
            key=f"board_{e.idx}",
            column_config={f"{team} need": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f"),
                           "Rank": st.column_config.NumberColumn(width="small"),
                           " ": st.column_config.ImageColumn(width="small"),
                           "Inj": st.column_config.TextColumn(width="small", help="🚑 major · 🩹 moderate · ⚠️ minor"),
                           "Range": st.column_config.TextColumn(help="Best–worst rank across imported boards")})
    with right:
        st.markdown(f"#### {team} top needs")
        for g, v in sorted(needs.items(), key=lambda kv: -kv[1])[:6]:
            st.progress(v, text=f"{g} · {v:.2f}")
        mine = [s for s in e.selections if s.team == team]
        if mine:
            st.markdown(f"#### {team} class so far")
            st.markdown("".join(common.pick_card_html(world, s, e.board.at[s.pid, "logo"]) for s in mine)
                        .replace('class="pc', 'style="margin-bottom:8px" class="pc'), unsafe_allow_html=True)
    chosen = None
    rows = event.selection.rows if event and hasattr(event, "selection") else []
    if rows:
        chosen = view.iloc[rows[0]]
        st.markdown(common.prospect_card_html(chosen), unsafe_allow_html=True)
    if not user_turn:
        if chosen is None:
            st.caption("Click any row to scout a prospect.")
        return
    c1, c2 = st.columns([3, 2])
    if chosen is not None:
        if c1.button(f"✅ Draft {chosen['name']} ({chosen['pos']}, {chosen['school']})", type="primary",
                     width="stretch"):
            sel = e.make_pick(chosen["pid"], by_user=True)
            _celebrate(e, sel)
            st.rerun()
    else:
        c1.info("Click a row in the board to select a player.")
    if c2.button("🤖 Auto-pick for me", width="stretch"):
        sel = e.auto_pick_for_user()
        _celebrate(e, sel)
        st.rerun()


def _celebrate(e, sel) -> None:
    st.session_state.big_pick = (sel, e.board.at[sel.pid, "logo"])
    st.session_state.toast = f"🏈 {sel.team} select {sel.name} ({sel.pos}, {sel.school}) at #{sel.overall}"
    st.session_state.balloons = sel.round == 1


# ---------------------------------------------------------------------------------------------- offers
def _offers(world, e) -> None:
    offers = e.current_offers()
    if not offers:
        return
    st.markdown("#### 📞 The phone is ringing")
    for i, o in enumerate(offers):
        name = world.meta.set_index("team").at[o.cpu_team, "name"]
        got = sum(e.asset_value(a) for a in o.cpu_gives)
        gave = sum(e.asset_value(a) for a in o.user_gives)
        p, _ = common.colors(world, o.cpu_team)
        st.markdown(
            f'<div class="offer" style="--tc:{p}"><div class="hd">'
            f'<img src="{common.esc(common.team_logo(world, o.cpu_team))}">'
            f'The {common.esc(name)} want to move up<span class="ring">📞</span></div>'
            f'<div style="margin-top:8px">✅ <b>You get:</b> {common.esc(", ".join(e.asset_label(a) for a in o.cpu_gives))}'
            f'<br>➡️ <b>You give:</b> {common.esc(", ".join(e.asset_label(a) for a in o.user_gives))}</div>'
            f'<div style="margin-top:6px;color:#9aa6c4;font-size:.85rem">Trade-chart value: you receive '
            f'{got:,.0f} vs. give {gave:,.0f} ({(got / gave - 1) * 100:+.0f}%)</div></div>',
            unsafe_allow_html=True)
        with st.container():
            a, b = st.columns(2)
            if a.button("Accept", key=f"acc_{e.idx}_{i}", type="primary"):
                e.accept_offer(o)
                st.session_state.flash = ("success", f"Trade accepted with the {name}. "
                                                     "The CPU now picks at your old slot.")
                st.session_state.toast = f"🤝 Deal done with the {name}!"
                st.rerun()
            if b.button("Decline", key=f"dec_{e.idx}_{i}"):
                e.decline_offer(o)
                st.rerun()


# ---------------------------------------------------------------------------------------------- trades
def _trade_center(world, e) -> None:
    mode = st.radio("Trade tool", ["🛠️ Build a trade", "🛒 Shop a pick", "🎯 What would it take?"],
                    horizontal=True, key="trade_mode", label_visibility="collapsed")
    if mode.endswith("Build a trade"):
        _trade_builder(world, e)
    elif mode.endswith("Shop a pick"):
        _shop(world, e)
    else:
        _what_it_takes(world, e)
    if e.trades:
        st.divider()
        st.markdown("#### Trade log")
        for t in reversed(e.trades):
            when = f"before #{t.at_overall}" if t.at_overall else "after the draft"
            tag = {"cpu-cpu": "🔁 CPU deal", "cpu": "📞 CPU offer", "user": "🤝 Your offer"}.get(t.initiated_by, "")
            st.write(f"- {tag} · {when}: **{t.team_a}** sent {', '.join(t.a_gives)} → **{t.team_b}** sent "
                     f"{', '.join(t.b_gives)}")


def _my_team(e) -> str:
    cur = e.current_pick()
    return cur.owner if cur is not None and cur.owner in e.user_teams else e.user_teams[0]


def _counter(world, e) -> None:
    c = st.session_state.get("counter")
    if not c:
        return
    try:
        e._validate(c)
    except ValueError:
        st.session_state.counter = None
        return
    name = world.meta.set_index("team").at[c.cpu_team, "name"]
    p, _ = common.colors(world, c.cpu_team)
    st.markdown(
        f'<div class="offer" style="--tc:{p}"><div class="hd"><img src="{common.esc(common.team_logo(world, c.cpu_team))}">'
        f'Counter-offer from the {common.esc(name)}</div><div style="margin-top:8px">'
        f'➡️ <b>You give:</b> {common.esc(", ".join(e.asset_label(a) for a in c.user_gives))}<br>'
        f'✅ <b>You get:</b> {common.esc(", ".join(e.asset_label(a) for a in c.cpu_gives))}</div></div>',
        unsafe_allow_html=True)
    a, b = st.columns(2)
    if a.button("Accept counter", type="primary", key="acc_counter"):
        e.execute(c, initiated_by="user")
        st.session_state.counter = None
        st.session_state.trade_nonce = st.session_state.get("trade_nonce", 0) + 1
        st.session_state.flash = ("success", f"Deal done with the {name}.")
        st.session_state.toast = f"🤝 Counter accepted with {c.cpu_team}!"
        st.rerun()
    if b.button("No thanks", key="dec_counter"):
        st.session_state.counter = None
        st.rerun()


def _offer_card(world, e, team, gives, gets, extra="") -> None:
    p, _ = common.colors(world, team)
    st.markdown(
        f'<div class="offer" style="--tc:{p}"><div class="hd"><img src="{common.esc(common.team_logo(world, team))}">'
        f'{common.esc(world.meta.set_index("team").at[team, "name"])}{extra}</div><div style="margin-top:8px">'
        f'✅ <b>You get:</b> {common.esc(", ".join(e.asset_label(a) for a in gets))}<br>'
        f'➡️ <b>You give:</b> {common.esc(", ".join(e.asset_label(a) for a in gives))}</div></div>',
        unsafe_allow_html=True)


def _shop(world, e) -> None:
    me = st.selectbox("Your team", e.user_teams, index=e.user_teams.index(_my_team(e)),
                      format_func=lambda t: common.team_label(world, t), key="shop_team")
    picks = {p.pid: p.label() for p in e.team_picks(me)}
    if not picks:
        st.info("No picks left to shop.")
        return
    pid = st.selectbox("Pick to shop", list(picks), format_func=picks.get, key="shop_pick")
    st.caption("Calls all 31 teams. Teams that want a player likely to be there pay a premium (🔥). Everyone else "
               "offers a bit under chart value, which is what they'd accept themselves.")
    if st.button("📞 Call all 31 teams", type="primary"):
        st.session_state.shop = (pid, e.shop_pick(me, pid))
    res = st.session_state.get("shop")
    if not res or res[0] != pid:
        return
    offers = res[1]
    mine = e.pick_by_id[pid].value(e.s.chart)
    if not offers:
        st.warning("Nobody bit.")
        return
    for i, o in enumerate(offers[:8]):
        try:
            e._validate(o.proposal)
        except ValueError:
            continue
        pct = (o.value / mine - 1) * 100
        _offer_card(world, e, o.proposal.cpu_team, o.proposal.user_gives, o.proposal.cpu_gives,
                    (" 🔥" if o.motivated else "") + f" · {pct:+.0f}% vs chart")
        if st.button("Accept this offer", key=f"shop_acc_{i}"):
            e.execute(o.proposal, initiated_by="user")
            st.session_state.shop = None
            st.session_state.trade_nonce = st.session_state.get("trade_nonce", 0) + 1
            st.session_state.toast = f"🤝 Traded {e.pick_by_id[pid].label()} to {o.proposal.cpu_team}!"
            st.rerun()


def _what_it_takes(world, e) -> None:
    me = st.selectbox("Your team", e.user_teams, index=e.user_teams.index(_my_team(e)),
                      format_func=lambda t: common.team_label(world, t), key="wit_team")
    targets = {p.pid: f"{p.label()} — {p.owner}" for p in sorted(
        (p for p in e.picks if not p.used and p.owner not in e.user_teams and p.year == e.order[0].year),
        key=lambda p: p.overall or 999)[:64]}
    if not targets:
        st.info("No CPU-owned picks left this year.")
        return
    tid = st.selectbox("Pick you want", list(targets), format_func=targets.get, key="wit_pick")
    if st.button("🎯 Find the cheapest deal", type="primary"):
        st.session_state.wit = (tid, e.what_it_takes(me, tid))
    res = st.session_state.get("wit")
    if not res or res[0] != tid:
        return
    prop = res[1]
    if prop is None:
        st.warning("Even your best package of picks won't get it done.")
        return
    try:
        e._validate(prop)
    except ValueError:
        st.session_state.wit = None
        return
    _offer_card(world, e, prop.cpu_team, prop.user_gives, prop.cpu_gives, " would accept")
    if st.button("Make this trade", key="wit_go"):
        e.execute(prop, initiated_by="user")
        st.session_state.wit = None
        st.session_state.trade_nonce = st.session_state.get("trade_nonce", 0) + 1
        st.session_state.toast = f"🤝 Moved up to {e.pick_by_id[tid].label()}!"
        st.rerun()


def _trade_builder(world, e) -> None:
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
    m3.metric("Net for you", f"{rv - sv:+,.0f}", delta=f"{(rv / sv - 1) * 100:+.0f}%" if sv else None)
    chart = "market (Jimmy Johnson-style)" if e.s.chart == "market" else "analytics (Fitzgerald–Spielberger-style)"
    st.caption(f"Values use the {chart} trade chart. The CPU team values players by its own needs and wants a "
               "premium depending on difficulty, so an even trade on paper usually gets turned down.")
    if st.button("📨 Propose trade", type="primary", disabled=not (send or recv)):
        try:
            verdict = e.propose(TradeProposal(me, them, send, recv))
        except ValueError as exc:
            st.session_state.flash = ("error", str(exc))
        else:
            st.session_state.flash = ("success" if verdict.accepted else "warning", verdict.message)
            st.session_state.counter = verdict.counter
            if verdict.accepted:
                st.session_state.trade_nonce = n + 1
                st.session_state.toast = f"🤝 Trade completed with {them}!"
        st.rerun()
    _counter(world, e)



# ---------------------------------------------------------------------------------------------- log / needs
def _draft_log(world, e) -> None:
    if not e.selections:
        st.caption("No picks yet.")
        return
    rows = [{"#": s.overall, "Rd": s.round, "  ": common.team_logo(world, s.team),
             "Team": s.team + (f" (via {s.original})" if s.original != s.team else ""),
             " ": e.board.at[s.pid, "logo"], "Player": s.name, "Pos": s.pos, "School": s.school, "Board": s.rank,
             "Diff": s.overall - s.rank, "You": "⭐" if s.by_user else ""} for s in reversed(e.selections)]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=520,
                 column_config={"Diff": st.column_config.NumberColumn(help="Pick # minus board rank (+ = value)"),
                                " ": st.column_config.ImageColumn(width="small"),
                                "  ": st.column_config.ImageColumn(width="small")})


def _needs(world, e) -> None:
    team = st.selectbox("Team", sorted(world.meta["team"]),
                        index=sorted(world.meta["team"]).index(e.user_teams[0]),
                        format_func=lambda t: common.team_label(world, t), key="needs_team")
    needs = e.needs.team_needs(team)
    start = e.starting_needs[team]
    status, note = e.needs.qb_status.get(team, ("open", ""))
    icon = {"franchise": "🔒", "young": "🌱", "bridge": "🌉", "open": "🔎"}.get(status, "")
    st.info(f"{icon} **QB situation: {status}** · {note}. "
            "Override in `data/qb_situations.csv` (team,status,note).")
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
