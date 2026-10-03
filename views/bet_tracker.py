import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import bets as bk
from nfl_elo import ui
from nfl_elo.odds import prob_to_american

cfg = ui.sidebar_config()
sched = ui.get_schedule()


def _grading_schedule(bets_raw):
    """NFL schedule, plus college games when any bet is on one (their game ids start with 'cfb_')."""
    if any(str(b.get("game_id") or "").startswith("cfb_") or any(str(leg.get("game_id") or "").startswith("cfb_")
                                                                   for leg in b.get("legs") or [])
           for b in bets_raw):
        from nfl_elo.cfb import ui as cfb_ui
        return pd.concat([sched, cfb_ui.grading_schedule()], ignore_index=True)
    return sched

pop = ui.page_header("Bet tracker", "Fake money, unlimited balance. Every bet is paid two ways: at the Vegas price and "
                     "at the model's fair price. Results settle themselves from final scores and play-by-play.",
                     how="""
**Vegas ×** = what the book pays back per $1 if the bet wins. **Model ×** = 1 ÷ model probability (the fair price).
**Total won** = everything paid back on settled bets (stake + winnings on wins, the stake on pushes/voids);
**Net** = total won − amount bet on those settled bets.

**Bankroll** (Settings): a starting balance, unit size and Kelly fraction. The bet builder then suggests a stake:
fraction × full-Kelly × current bankroll, capped at 5%. The Performance tab charts the bankroll over time.

**CLV** (closing-line value): your price vs the market's last price before kickoff; consistently positive CLV is the
earliest sign of real skill.
""", settings=True)

raw = bk.load_bets()
grade_sched = _grading_schedule(raw)
games_idx = grade_sched.set_index("game_id")
df = bk.enrich(raw, grade_sched, bk.make_td_lookup(), bk.make_yard_lookup())
s = bk.paper_summary(df)
bank = bk.load_bankroll()
with pop:
    st.markdown("**Bankroll**")
    b_start = st.number_input("Starting bankroll ($)", min_value=0.0, value=float(bank["start"]), step=50.0, key="bt_b_start")
    b_unit = st.number_input("Unit size ($)", min_value=0.0, value=float(bank["unit"]), step=5.0, key="bt_b_unit")
    b_kelly = st.slider("Kelly fraction", 0.0, 1.0, float(bank["kelly"]), 0.05, key="bt_b_kelly",
                        help="Share of the full-Kelly stake to suggest; ¼ is common")
    if (b_start, b_unit, b_kelly) != (bank["start"], bank["unit"], bank["kelly"]):
        bank = {"start": b_start, "unit": b_unit, "kelly": b_kelly}
        bk.save_bankroll(bank)
balance = bank["start"] + (s["net_vegas"] or 0.0)


def money(x, sign=False):
    if x is None or pd.isna(x):
        return "–"
    return (f"{'+' if x > 0 else '−' if x < 0 else ''}${abs(x):,.2f}" if sign else f"${x:,.2f}")


def mmoney(x, sign=False):
    """money() for st.markdown text, where a bare $ would start a LaTeX formula."""
    return money(x, sign).replace("$", "\\$")


def cls(x):
    return "pos" if x > 0 else "neg" if x < 0 else ""


rec = f"{s['wins']}-{s['losses']}" + (f"-{s['pushes']}" if s["pushes"] else "")
ui.metric_cards([
    ("Bankroll", money(balance), f"started {money(bank['start'])} · {(balance / bank['start'] - 1):+.1%}" if bank["start"] else "",
     cls(balance - bank["start"])),
    ("Total bet", money(s["total_bet"]), f"{s['bets']} bets · {money(s['pending_bet'])} pending"),
    ("Net · Vegas odds", money(s["net_vegas"], True), f"won {money(s['won_vegas'])} on settled bets", cls(s["net_vegas"])),
    ("Net · model odds", money(s["net_model"], True), f"won {money(s['won_model'])}", cls(s["net_model"])),
    ("Record", rec, f"{s['pending']} pending"),
])

tab_place, tab_open, tab_hist, tab_perf = st.tabs(["Place a bet", "Open bets", "History", "Performance"])

# ------------------------------------------------------------------ bet slip (single bets and parlay legs)
if "slip" not in st.session_state:
    st.session_state.slip = []


@st.cache_data(show_spinner=False, max_entries=16)
def _week_games(season, week):
    g = sched[(sched["season"] == season) & (sched["week"] == week)].copy()
    g["label"] = g["away_team"] + " @ " + g["home_team"]
    return g


def build_leg() -> dict | None:
    """Pick a game, market and selection; returns a bet/leg dict with Vegas price and model probability."""
    seasons = sorted(sched["season"].unique(), reverse=True)
    c1, c2, c3, c4 = st.columns([1, 1, 2, 2])
    season = int(c1.selectbox("Season", seasons, key="bt_season"))
    weeks = sorted(sched.loc[sched["season"] == season, "week"].unique())
    cw = ui.betting_week(sched, season)
    week = int(c2.selectbox("Week", weeks, index=weeks.index(cw) if cw in weeks else 0, key="bt_week"))
    games = _week_games(season, week)
    glabel = c3.selectbox("Game", games["label"].tolist(), key="bt_game")
    g = games[games["label"] == glabel].iloc[0]
    market = c4.selectbox("Bet type", bk.MARKETS[:-2] + ["Other"], key="bt_market")
    leg = {"season": season, "week": week, "game_id": g["game_id"], "market": market}
    vegas, model_p = np.nan, np.nan
    c1, c2, c3 = st.columns(3)

    if market in ("Moneyline", "Spread"):
        wk, _ = ui.week_table(cfg, season, week, use_injuries=True)
        w = wk[wk["game_id"] == g["game_id"]].iloc[0]
        team = c1.selectbox("Team", [g["away_team"], g["home_team"]], key="bt_team")
        home = team == g["home_team"]
        leg["ctx"] = {"home_team": g["home_team"], "away_team": g["away_team"], "mu_margin": float(w["model_margin"])}
        if market == "Moneyline":
            model_p = w["p_home"] if home else 1 - w["p_home"]
            vegas = w["home_ml"] if home else w["away_ml"]
            leg.update(selection=team, team=team, label=f"{team} ML")
        else:
            vegas_line = w["home_spread"] if home else -w["home_spread"]
            line = c2.number_input("Line", value=float(vegas_line) if pd.notna(vegas_line) else 0.0, step=0.5,
                                   key=f"bt_line_{team}")
            model_p = bk.spread_model_prob(w["model_margin"], line, home)
            so = w.get("home_spread_odds") if home else w.get("away_spread_odds")
            vegas = so if pd.notna(so) else -110.0
            leg.update(selection=team, team=team, line=float(line), label=f"{team} {line:+g}")
    elif market in ("Total", "Team total"):
        from nfl_elo.totals import ui as tot_ui
        from nfl_elo.totals.model import lean_probs

        tcfg = tot_ui.TotalsConfig()
        tdf, tteams, _ = tot_ui.totals_week(cfg, season, week, tcfg)
        side = c1.selectbox("Side", ["Over", "Under"], key="bt_side")
        if market == "Total":
            r = tdf[tdf["game_id"] == g["game_id"]].iloc[0]
            dl = float(r["total_line"]) if pd.notna(r["total_line"]) else round(r["total"] * 2) / 2
            line = c2.number_input("Total", value=dl, step=0.5, key=f"bt_tot_{g['game_id']}")
            po, pu, _ = lean_probs(line, r["total"], tcfg.sd_lean_total, tcfg.sd_total)
            vo = r["over_odds"] if side == "Over" else r["under_odds"]
            vegas = vo if pd.notna(vo) else -110.0
            leg.update(selection=side, side=side, line=float(line), teams=[g["away_team"], g["home_team"]],
                       label=f"{g['away_team']}/{g['home_team']} {side} {line:g}",
                       ctx={"home_team": g["home_team"], "away_team": g["away_team"], "mu_total": float(r["total"])})
        else:
            team = c3.selectbox("Team", [g["away_team"], g["home_team"]], key="bt_tteam")
            r = tteams[(tteams["game_id"] == g["game_id"]) & (tteams["team"] == team)].iloc[0]
            dl = float(r["tt_line"]) if pd.notna(r.get("tt_line")) else (
                float(round(r["implied"] * 2) / 2) if pd.notna(r["implied"]) else round(r["proj"] * 2) / 2)
            line = c2.number_input("Team total", value=dl, step=0.5, key=f"bt_tt_{team}")
            po, pu, _ = lean_probs(line, r["proj"], tcfg.sd_lean_team, tcfg.sd_team)
            vo = r.get("tt_over_odds") if side == "Over" else r.get("tt_under_odds")
            vegas = vo if vo is not None and pd.notna(vo) and pd.notna(r.get("tt_line")) and r["tt_line"] == line else np.nan
            leg.update(selection=f"{team} {side}", team=team, side=side, line=float(line),
                       label=f"{team} team total {side} {line:g}",
                       ctx={"home_team": g["home_team"], "away_team": g["away_team"]})
        model_p = (po if side == "Over" else pu) / max(po + pu, 1e-9)
    elif market in ("Anytime TD", "First TD", "2+ TDs"):
        from nfl_elo.td import ui as td_ui

        players, _, _ = td_ui.td_week(season, week, cfg, {"use_injuries": True, "questionable": 0.85,
                                                           "doubtful": 0.25, "margin": 0.12})
        gp = players[players["game_id"] == g["game_id"]].sort_values("p_td", ascending=False)
        if gp.empty:
            st.info("No modeled players for this game.")
            return None
        labels = (gp["player"] + " (" + gp["team"] + ", " + gp["position"] + ")").tolist()
        r = gp.iloc[labels.index(c1.selectbox("Player", labels, key="bt_player"))]
        pp = max(r["play_prob"], 1e-9)
        model_p = {"Anytime TD": r["p_if_plays"], "First TD": r["p_first_td"] / pp, "2+ TDs": r["p_2plus"] / pp}[market]
        vegas = r.get({"Anytime TD": "best_odds", "First TD": "best_odds_first", "2+ TDs": "best_odds_2plus"}[market])
        leg.update(selection=r["player"], player_id=r["player_id"], team=r["team"], label=f"{r['player']} {market}",
                   ctx={"lam": float(-np.log(1 - min(float(r["p_if_plays"]), 0.999))), "lam_off": float(r["lam_off"]),
                        "pos": r["pos_group"], "home_team": g["home_team"], "away_team": g["away_team"]})
    elif market in bk.YARD_MARKETS:
        from nfl_elo.yards import model as ym
        from nfl_elo.yards import service as ys
        from nfl_elo.yards import ui as yui

        stat, _ = bk.YARD_MARKETS[market]
        yfit, yframes = yui.get_model()
        yp = ys.week_yards(yfit, yframes, sched, season, week, ui.get_injuries(season)[0])
        yp = yp[(yp["game_id"] == g["game_id"]) & (yp[f"exp_{stat}"] >= ym.MIN_LINE_EXP[stat] * 0.6)]
        yp = ys.attach_lines(yp, ys.consensus_lines(games, season, week, stat), yfit, stat)
        yp = yp.sort_values(f"exp_{stat}", ascending=False)
        if yp.empty:
            st.info("No projected players for this game.")
            return None
        labels = (yp["player"] + " (" + yp["team"] + ")").tolist()
        r = yp.iloc[labels.index(c1.selectbox("Player", labels, key="bt_yplayer"))]
        side = c2.selectbox("Side", ["Over", "Under"], key="bt_yside")
        dl = float(r["line"]) if pd.notna(r["line"]) else float(np.floor(r[f"med_{stat}"]) + 0.5)
        line = c3.number_input("Line", value=dl, step=0.5, key=f"bt_yline_{r['player_id']}_{stat}")
        po = float(ym.prob_over([line], [r[f"exp_{stat}"]], yfit, stat)[0])
        model_p = po if side == "Over" else 1 - po
        vo = r["best_over"] if side == "Over" else r["best_under"]
        vegas = vo if pd.notna(vo) and pd.notna(r["line"]) and r["line"] == line else np.nan
        leg.update(selection=r["player"], player_id=r["player_id"], team=r["team"], side=side, line=float(line),
                   label=f"{r['player']} {side} {line:g} {market.lower()}",
                   ctx={"pos": r["pos_group"], "home_team": g["home_team"], "away_team": g["away_team"]})
    else:  # Other
        desc = c1.text_input("Describe the bet", key="bt_desc")
        team = c2.selectbox("Team (optional)", ["—", g["away_team"], g["home_team"]], key="bt_oteam")
        mp = c3.number_input("Model % (optional)", 0.0, 99.0, 0.0, 1.0, key="bt_omp")
        model_p = mp / 100 if mp > 0 else np.nan
        leg.update(selection=desc, label=desc or "Other bet", **({"team": team} if team != "—" else {}))

    if pd.isna(vegas):
        vegas = st.number_input("Vegas price isn't loaded for this bet. Type the book's odds (optional, e.g. +150)",
                                value=0.0, step=5.0, key=f"bt_vmanual_{market}_{leg.get('label')}")
        vegas = vegas if abs(vegas) >= 100 else np.nan
    leg["vegas_odds"] = float(vegas) if pd.notna(vegas) else None
    leg["model_prob"] = float(model_p) if pd.notna(model_p) and 0 < model_p < 1 else None
    return leg


def mult_text(leg):
    vm, mm = bk.multipliers(leg)
    v = f"{bk.vegas_odds_of(leg):+.0f} → **{vm:.2f}×**" if pd.notna(vm) else "n/a"
    m = f"{prob_to_american(leg['model_prob']):+.0f} → **{mm:.2f}×**" if pd.notna(mm) else "n/a"
    return v, m


with tab_place:
    leg = build_leg()
    if leg:
        v, m = mult_text(leg)
        kf = bk.kelly_stake(leg.get("model_prob"), bk.vegas_odds_of(leg), balance, bank["kelly"])
        if kf is not None and kf <= 0:
            st.caption("Suggested stake: **none**. The model sees no edge at this price.")
        elif kf is not None:
            units = f", ≈ {kf / bank['unit']:.1f} units" if bank["unit"] else ""
            st.caption(f"Suggested stake: **{mmoney(kf)}** ({bank['kelly']:.0%} Kelly of your {mmoney(balance)} "
                       f"bankroll{units}, capped at 5%)")
        c1, c2, c3 = st.columns([1.2, 2, 2])
        stake = c1.number_input("Bet amount ($)", min_value=0.0, value=float(bank["unit"] or 10.0), step=5.0,
                                key="bt_stake")
        vm, mm = bk.multipliers(leg)
        c2.markdown(f"**Vegas:** {v}  \nBet {mmoney(stake)} → pays **{mmoney(stake * vm) if pd.notna(vm) else '–'}**")
        c3.markdown(f"**Model:** {m}" + (f" ({leg['model_prob']:.1%})" if leg.get("model_prob") else "")
                    + f"  \nBet {mmoney(stake)} → pays **{mmoney(stake * mm) if pd.notna(mm) else '–'}**")
        b1, b2, _ = st.columns([1, 1, 3])
        if b1.button("Place single bet", type="primary", disabled=stake <= 0 or not leg.get("selection")):
            bk.add_bet({**leg, "stake": float(stake), "odds": leg.get("vegas_odds")})
            st.success(f"Placed {mmoney(stake)} on {leg['label']}.")
            st.rerun()
        if b2.button("Add to parlay slip", disabled=not leg.get("selection")):
            ui.add_to_slip(leg)
            st.rerun()

    if st.session_state.slip:
        st.markdown("#### Parlay slip")
        st.caption("Add legs here or with **➕ Add to parlay** on This Week, Model vs Vegas, TD Scorers and Yardage props. "
                   "Legs from different games multiply; legs from the same game (an SGP) are priced with their "
                   "correlation: the score simulation for sides/totals, the TD game simulation, and yardage links "
                   "measured on 2017-2025 games.")
        slip = st.session_state.slip
        pr = ui.slip_prices(slip)
        st.dataframe(pd.DataFrame({
            "Leg": [l["label"] for l in slip],
            "Game": [l.get("game_id") or "" for l in slip],
            "Vegas": [f"{bk.vegas_odds_of(l):+.0f}" if pd.notna(bk.vegas_odds_of(l)) else "n/a" for l in slip],
            "Model %": [l.get("model_prob") for l in slip],
        }), hide_index=True, width="stretch", column_config={"Model %": st.column_config.NumberColumn(format="percent")})
        for gsum in pr["games"]:
            if gsum["impossible"]:
                st.error(f"{gsum['game_id']}: {gsum['impossible']}")
            elif gsum["legs"] > 1:
                st.caption(f"Same-game ({gsum['game_id']}, {gsum['legs']} legs): model "
                           f"{gsum['joint']:.1%} together vs {gsum['independent']:.1%} if independent "
                           f"(×{gsum['lift']:.2f} correlation).")
        if pr["note"]:
            st.caption(pr["note"])
        vm = bk.decimal(pr["book_odds"]) if pr["book_odds"] else np.nan
        mm = 1 / pr["model_prob"] if pr["model_prob"] else np.nan
        c1, c2, c3, c4 = st.columns([1.2, 1.4, 2, 2])
        pstake = c1.number_input("Parlay amount ($)", min_value=0.0, value=10.0, step=5.0, key="bt_pstake")
        book = c2.number_input("Book's parlay price (optional)", value=0, step=10, key="bt_pbook",
                               help="Books price same-game parlays their own way; type your book's SGP price to use it")
        if abs(book) >= 100:
            vm = bk.decimal(book)
        c3.markdown(f"**Vegas:** {vm:.2f}× → pays **{mmoney(pstake * vm)}**" if pd.notna(vm) else
                    "**Vegas:** n/a (a leg has no book price yet; type your book's parlay price)")
        c4.markdown((f"**Model:** {mm:.2f}× → pays **{mmoney(pstake * mm)}**" if pd.notna(mm) else "**Model:** n/a")
                    + (f"  \nfair price {pr['model_odds']:+.0f} ({pr['model_prob']:.1%})" if pr["model_odds"] else ""))
        b1, b2, _ = st.columns([1, 1, 3])
        impossible = any(gs["impossible"] for gs in pr["games"])
        if b1.button(f"Place {len(slip)}-leg parlay", type="primary", disabled=pstake <= 0 or len(slip) < 2 or impossible):
            first = slip[0]
            vegas_price = float(book) if abs(book) >= 100 else (float(pr["book_odds"]) if pr["book_odds"] else None)
            one_game = len({l["game_id"] for l in slip}) == 1
            bk.add_bet({"season": first["season"], "week": max(l["week"] for l in slip),
                        "game_id": first["game_id"] if one_game else None,
                        "market": "Parlay", "selection": " + ".join(l["label"] for l in slip),
                        "label": f"{len(slip)}-leg {'SGP' if one_game else 'parlay'}", "legs": list(slip),
                        "stake": float(pstake), "vegas_odds": vegas_price, "model_prob": pr["model_prob"]})
            st.session_state.slip = []
            st.success("Parlay placed.")
            st.rerun()
        if b2.button("Clear slip"):
            st.session_state.slip = []
            st.rerun()

if df.empty:
    for tab in (tab_open, tab_hist, tab_perf):
        tab.info("No bets yet. Use **Place a bet**, or add bets from Best bets and the other pages' parlay buttons.")
    st.stop()

# ------------------------------------------------------------------ open bets
with tab_open:
    op = df[df["result"] == "pending"].sort_values("placed_at", ascending=False)
    if op.empty:
        st.info("No open bets.")
    else:
        st.markdown(f"**{len(op)} open bet{'s' if len(op) != 1 else ''}** · {mmoney(op['stake'].sum())} at stake · "
                    f"pays {mmoney((op['stake'] * op['vegas_mult']).sum())} at Vegas odds if all win")
        ui.table(pd.DataFrame({
            "Placed": pd.to_datetime(op["placed_at"]).dt.strftime("%m/%d %H:%M"), "Wk": op["week"],
            "Game": op.get("matchup"), "Pick": [r.get("label") or r.get("selection") for r in op.to_dict("records")],
            "Bet $": op["stake"].astype(float), "Vegas odds": pd.to_numeric(op["vegas_odds"], errors="coerce"),
            "Model %": pd.to_numeric(op["model_prob"], errors="coerce"),
            "To win (Vegas)": op["stake"].astype(float) * (op["vegas_mult"] - 1),
        }), fmt={"Bet $": "money", "Vegas odds": "odds", "Model %": "pct1", "To win (Vegas)": "money", "Wk": "int"})

with tab_hist:
    # ------------------------------------------------------------------ filters & sorting
    view = df.copy()
    view["Type"] = np.where(view["market"].isin(["Anytime TD", "First TD", "2+ TDs"]), "TD prop",
                            np.where(view["market"].isin(list(bk.YARD_MARKETS)), "Yardage prop", view["market"]))
    result_names = {"win": "Won", "loss": "Lost", "push": "Push", "void": "Void", "pending": "Pending"}
    view["Result"] = view["result"].map(result_names).fillna(view["result"])
    all_teams = sorted({t for ts in view["teams_list"] for t in ts})

    f1, f2, f3, f4 = st.columns([1.3, 1.6, 1.6, 1.3])
    res_f = f1.multiselect("Result", list(result_names.values()), placeholder="All results")
    type_f = f2.multiselect("Bet type", sorted(view["Type"].unique()), placeholder="All types")
    team_f = f3.multiselect("Team bet on", all_teams, placeholder="All teams")
    sort_by = f4.selectbox("Sort by", ["Newest first", "Oldest first", "Bet amount", "Won (Vegas)", "Won (model)",
                                       "Net (Vegas)", "Net (model)"])
    g1, g2, g3 = st.columns([1.3, 1.3, 3])
    seasons_f = g1.multiselect("Season", sorted(view["season"].dropna().astype(int).unique(), reverse=True),
                               placeholder="All seasons")
    weeks_f = g2.multiselect("Week", sorted(view["week"].dropna().astype(int).unique()), placeholder="All weeks")
    search = g3.text_input("Search (player, team, pick)", placeholder="e.g. Henry, KC, Over")

    if res_f:
        view = view[view["Result"].isin(res_f)]
    if type_f:
        view = view[view["Type"].isin(type_f)]
    if team_f:
        view = view[view["teams_list"].map(lambda ts: any(t in ts for t in team_f))]
    if seasons_f:
        view = view[view["season"].isin(seasons_f)]
    if weeks_f:
        view = view[view["week"].isin(weeks_f)]
    if search:
        q = search.lower()
        view = view[view.apply(lambda r: q in f"{r.get('selection', '')} {r.get('label', '')} {' '.join(r['teams_list'])} "
                                             f"{r.get('matchup', '')}".lower(), axis=1)]
    key, asc = {"Newest first": ("placed_at", False), "Oldest first": ("placed_at", True), "Bet amount": ("stake", False),
                "Won (Vegas)": ("won_vegas", False), "Won (model)": ("won_model", False),
                "Net (Vegas)": ("net_vegas", False), "Net (model)": ("net_model", False)}[sort_by]
    view = view.sort_values(key, ascending=asc, na_position="last")

    fs = bk.paper_summary(view)
    if len(view) != len(df):
        st.markdown(f"**Filtered:** {len(view)} bets · bet {mmoney(fs['total_bet'])} · won {mmoney(fs['won_vegas'])} at Vegas "
                    f"odds ({mmoney(fs['net_vegas'], True)}) · won {mmoney(fs['won_model'])} at model odds "
                    f"({mmoney(fs['net_model'], True)})")

    table = pd.DataFrame({
        "id": view["id"],
        "Placed": pd.to_datetime(view["placed_at"]).dt.strftime("%m/%d %H:%M"),
        "Wk": view["week"],
        "Game": view.get("matchup"),
        "Type": view["Type"],
        "Pick": [r.get("label") or r.get("selection") for r in view.to_dict("records")],
        "Team": [", ".join(t) for t in view["teams_list"]],
        "Bet $": view["stake"].astype(float),
        # parlays without a book price show the price implied by multiplying the legs
        "Vegas odds": pd.to_numeric(view["vegas_odds"], errors="coerce").fillna(pd.to_numeric(view["vegas_mult"], errors="coerce").rdiv(1).map(bk.prob_to_american_safe)),
        "Vegas ×": view["vegas_mult"],
        "Model odds": view["model_odds"], "Model ×": view["model_mult"],
        "Result": view["Result"],
        "Won (Vegas)": view["won_vegas"], "Won (model)": view["won_model"],
        "Net (Vegas)": view["net_vegas"], "Net (model)": view["net_model"],
        "Override": ["auto" if not b.get("result_manual") else b.get("result") for b in view.to_dict("records")],
        "Delete": False,
    })
    edited = st.data_editor(
        table, hide_index=True, width="stretch", height=min(720, 36 * len(table) + 40), key="bt_table",
        disabled=[c for c in table.columns if c not in ("Override", "Delete")],
        column_config={
            "id": None,
            "Bet $": st.column_config.NumberColumn(format="dollar"),
            "Vegas odds": st.column_config.NumberColumn(format="%+d"),
            "Model odds": st.column_config.NumberColumn(format="%+d", help="Model's fair price = 1 ÷ model probability"),
            "Vegas ×": st.column_config.NumberColumn(format="%.2f×", help="Total paid back per $1 if it wins"),
            "Model ×": st.column_config.NumberColumn(format="%.2f×"),
            "Won (Vegas)": st.column_config.NumberColumn(format="dollar"),
            "Won (model)": st.column_config.NumberColumn(format="dollar"),
            "Net (Vegas)": st.column_config.NumberColumn(format="dollar"),
            "Net (model)": st.column_config.NumberColumn(format="dollar"),
            "Override": st.column_config.SelectboxColumn("Settle manually", options=["auto", "win", "loss", "push", "void"],
                                                         help="Leave on auto to settle from box scores"),
        })
    c1, c2, _ = st.columns([1, 1, 4])
    if c1.button("Save changes"):
        for r in edited.to_dict("records"):
            if r["Delete"]:
                bk.delete_bet(r["id"])
            elif r["Override"] == "auto":
                bk.update_bet(r["id"], {"result_manual": False})
            else:
                bk.update_bet(r["id"], {"result_manual": True, "result": r["Override"]})
        st.success("Saved.")
        st.rerun()
    c2.download_button("Export CSV", view.drop(columns=["teams_list"]).to_csv(index=False), "nfl_bets.csv", "text/csv",
                       icon=":material/download:")

    parlays = view[view["market"] == "Parlay"]
    if len(parlays):
        with st.expander(f"Parlay legs ({len(parlays)} parlays)"):
            for r in parlays.to_dict("records"):
                st.markdown(f"**{r.get('label') or 'Parlay'}**: {mmoney(r['stake'])} · {r['Result']}")
                legs = r.get("legs") or []
                res = bk._parlay(r, games_idx, {}, bk.make_td_lookup(), bk.make_yard_lookup())["leg_results"] if legs else []
                for l, lr in zip(legs, res):
                    st.markdown(f"- {l['label']} · Vegas {bk.vegas_odds_of(l):+.0f} · "
                                f"model {l['model_prob']:.0%} · **{result_names.get(lr, lr)}**"
                                if pd.notna(bk.vegas_odds_of(l)) and l.get("model_prob") else f"- {l['label']} · **{result_names.get(lr, lr)}**")


with tab_perf:
    # ------------------------------------------------------------------ breakdowns
    st.subheader("Breakdown")
    group = st.segmented_control("Group by", ["Bet type", "Model edge when placed", "Book", "Week", "Team"],
                                 default="Bet type", key="bt_group", label_visibility="collapsed") or "Bet type"
    if group == "Team":
        ex = view.explode("teams_list")
        ex = ex[ex["teams_list"].notna()]
        tbl = bk.analytics(ex, ex["teams_list"])
        note = "A bet counts for every team involved (both teams for a game total; every leg's team for parlays)."
    else:
        key = {"Bet type": view["Type"], "Week": view["season"].astype("Int64").astype(str) + " wk "
               + view["week"].astype("Int64").astype(str),
               "Book": view.get("book", pd.Series(index=view.index, dtype=object)).fillna("not recorded"),
               "Model edge when placed": bk.edge_bucket(bk.model_ev_at_bet(view))}[group]
        tbl = bk.analytics(view, key)
        note = {"Model edge when placed": "Model EV = model % × the Vegas payout you took − 1. If the model has real "
                "skill, ROI and CLV should rise from the 'against' row to the 10%+ row; the rows where you went "
                "against the model show how your own picks do.",
                "Book": "Book is recorded for bets added from Best bets (the best price's book)."}.get(group, "")
    ui.table(tbl.sort_values("Bets", ascending=False) if group != "Model edge when placed" else tbl,
             fmt={"Bet $": "money", "Net $": "smoney", "ROI": "spct", "Avg CLV": "spct", "Beat close": "pct",
                  "Model EV at bet": "spct"}, shade={"ROI": 0.2, "Avg CLV": 0.05})
    if note:
        st.caption(note)

    settled = view[view["result"].isin(["win", "loss", "push", "void"])].copy()
    if len(settled) >= 2:
        settled["when"] = pd.to_datetime(settled["gameday"].fillna(settled["placed_at"]))
        settled = settled.sort_values("when")
        x = list(range(1, len(settled) + 1))
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x, y=settled["net_vegas"].fillna(0).cumsum(), name="Net at Vegas odds",
                                 line=dict(color=ui.VEGAS_COLOR, width=2), hovertemplate="Bet %{x}<br>$%{y:,.2f}<extra></extra>"))
        fig.add_trace(go.Scatter(x=x, y=settled["net_model"].fillna(0).cumsum(), name="Net at model odds",
                                 line=dict(color=ui.MODEL_COLOR, width=2), hovertemplate="Bet %{x}<br>$%{y:,.2f}<extra></extra>"))
        fig.add_hline(y=0, line=dict(color="rgba(128,128,128,.5)", width=1))
        fig.update_xaxes(title="Bets settled", tickformat="d")
        fig.update_yaxes(title="Cumulative net", tickprefix="$")
        fig.update_layout(hovermode="x unified")
        st.plotly_chart(ui.style_fig(fig, 320), width="stretch")
        st.caption("If you'd been paid at the model's fair prices instead of Vegas's, you'd be on the blue line. When the "
                   "orange line is above the blue one, Vegas paid you more than the model thought the bets were worth.")
        st.markdown("**Bankroll**")
        daily = settled.groupby(settled["when"].dt.date)["net_vegas"].sum().cumsum() + bank["start"]
        fig = go.Figure(go.Scatter(x=list(daily.index), y=daily.values, mode="lines+markers", name="Bankroll",
                                   line=dict(color=ui.GOOD_COLOR if daily.iloc[-1] >= bank["start"] else ui.BAD_COLOR,
                                             width=2), hovertemplate="%{x}<br>$%{y:,.2f}<extra></extra>"))
        fig.add_hline(y=bank["start"], line=dict(color="rgba(128,128,128,.5)", width=1, dash="dot"),
                      annotation_text="start")
        fig.update_yaxes(tickprefix="$")
        st.plotly_chart(ui.style_fig(fig, 260), width="stretch")

    # ------------------------------------------------------------------ CLV (collapsed)
    with st.expander("Closing-line value (are you beating the market?)", expanded=True):
        cs = bk.summary(view)
        if cs and cs.get("clv_bets"):
            c = st.columns(3)
            c[0].metric("Avg CLV", f"{cs['avg_clv']:+.1%}",
                        help="Expected return of your bets if the closing line is the truth. Positive = beating the market.")
            c[1].metric("Beat the close", f"{cs['beat_close_rate']:.0%}", help=f"Share of {cs['clv_bets']} bets with a closing price")
            c[2].metric("Luck", money(cs["luck"], True),
                        help="Actual profit minus the profit your prices deserved at the close (bets with a known close).")
        else:
            st.caption("No bets with a known closing price yet.")
        st.markdown("""
    - **Closing line** = the market's last number before kickoff (nflverse closing lines for game bets; the last sportsbook
      price the app fetched before kickoff for props).
    - **CLV** = no-vig closing probability of your bet × your Vegas multiplier − 1. Consistently positive CLV means your
      prices beat the market, which shows up long before win/loss records become meaningful.
    - Spread line moves are valued with the key-number margin model, so getting +3.5 instead of +3 counts for more
      than +4.5 instead of +4.
    """)
