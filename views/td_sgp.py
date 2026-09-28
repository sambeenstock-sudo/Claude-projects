import numpy as np
import pandas as pd
import streamlit as st

from nfl_elo import bets as bk
from nfl_elo import ui
from nfl_elo.odds import american_to_prob, prob_to_american
from nfl_elo.td import model as tdm
from nfl_elo.td import sgp
from nfl_elo.td import ui as tui
from nfl_elo.totals import ui as tot_ui
from nfl_elo.totals.model import lean_probs

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)
pop = ui.page_header(f"SGP builder · Week {week}", "Build a same-game parlay from TD scorers, the game total and the "
                     "winner, priced with the links between legs.", how="""
The model simulates the game 20,000 times, so correlations come out naturally: teammates compete for the same TDs,
shootouts lift everyone, the winner usually scores more. Compare the model's fair price with your book's SGP offer.

For parlays that mix game lines, stat props and TDs across games, use **Add to parlay** on any page; the slip in the
sidebar prices same-game legs with their correlation.
""", settings=True)
s = tui.td_settings(pop)

players, dst, info = tui.td_week(season, week, cfg, s)
if players.empty:
    st.warning("No players modeled this week.")
    st.stop()
games = players.drop_duplicates("game_id")[["game_id", "matchup_str", "home_team", "away_team"]]
gl = st.selectbox("Game", games["matchup_str"].tolist())
g = games[games["matchup_str"] == gl].iloc[0]
gp = players[players["game_id"] == g["game_id"]].sort_values("p_td", ascending=False).reset_index(drop=True)
gp["pp"] = gp["p_if_plays"].clip(1e-4, 0.999)
gp["label"] = gp["player"] + " (" + gp["team"] + " " + gp["position"] + ", " + (gp["pp"] * 100).round(0).astype(int).astype(str) + "%)"


@st.cache_data(show_spinner="Simulating the game 20,000 times…", max_entries=64)
def simulate(gid: str, key: tuple, _gp: pd.DataFrame, _lam_off: dict, _lam_dst: dict):
    d = _gp[["player_id", "team"]].copy()
    d["lam"] = tdm.lam_from_p(_gp["pp"].values)
    return sgp.simulate_game(d, _lam_off, _lam_dst, n_sims=20000)


lam_off = gp.groupby("team")["lam_off"].first().to_dict()
gd = dst[dst["game_id"] == g["game_id"]]
lam_dst = dict(zip(gd["team"], gd["lam_dst"])) if "lam_dst" in gd else {}
sim = simulate(g["game_id"], (tuple(np.round(gp["pp"], 4)), tuple(sorted(lam_off.items()))), gp, lam_off, lam_dst)

# ---------------------------------------------------------------- legs
c1, c2 = st.columns(2)
any_sel = c1.multiselect("Anytime TD", gp["label"].tolist())
two_sel = c2.multiselect("2+ TDs", gp["label"].tolist())
c1, c2, c3 = st.columns(3)
first_sel = c1.selectbox("First TD scorer", ["—"] + gp["label"].tolist())

tdf, _, _ = tot_ui.totals_week(cfg, season, week, tot_ui.TotalsConfig())
tr = tdf[tdf["game_id"] == g["game_id"]].iloc[0]
line = tr["total_line"] if pd.notna(tr["total_line"]) else round(tr["total"] * 2) / 2
tot_sel = c2.radio(f"Game total {line:g}", ["—", "Over", "Under"], horizontal=True)
win_sel = c3.radio("Winner", ["—", g["away_team"], g["home_team"]], horizontal=True)

wk, _ = ui.week_table(cfg, season, week, use_injuries=True)
wr = wk[wk["game_id"] == g["game_id"]].iloc[0]

legs, track = [], []
row_of = dict(zip(gp["label"], gp.to_dict("records")))
for lab in any_sel:
    r = row_of[lab]
    legs.append(sgp.Leg("anytime", r["pp"], r["player_id"], r["team"], r["pos_group"], f"{r['player']} anytime TD",
                        r.get("book_fair")))
    track.append({"market": "Anytime TD", "selection": r["player"], "player_id": r["player_id"], "team": r["team"],
                  "label": f"{r['player']} Anytime TD", "model_prob": float(r["pp"]), "vegas_odds": r.get("best_odds")})
for lab in two_sel:
    r = row_of[lab]
    p2 = r["p_2plus"] / max(r["play_prob"], 1e-9)
    legs.append(sgp.Leg("2plus", p2, r["player_id"], r["team"], r["pos_group"], f"{r['player']} 2+ TDs",
                        r.get("book_fair_2plus")))
    track.append({"market": "2+ TDs", "selection": r["player"], "player_id": r["player_id"], "team": r["team"],
                  "label": f"{r['player']} 2+ TDs", "model_prob": float(p2), "vegas_odds": r.get("best_odds_2plus")})
if first_sel != "—":
    r = row_of[first_sel]
    pf = r["p_first_td"] / max(r["play_prob"], 1e-9)
    legs.append(sgp.Leg("first", pf, r["player_id"], r["team"], r["pos_group"], f"{r['player']} first TD",
                        r.get("book_fair_first")))
    track.append({"market": "First TD", "selection": r["player"], "player_id": r["player_id"], "team": r["team"],
                  "label": f"{r['player']} First TD", "model_prob": float(pf), "vegas_odds": r.get("best_odds_first")})
if tot_sel != "—":
    po, pu, _ = lean_probs(line, tr["total"], tot_ui.TotalsConfig().sd_lean_total, tot_ui.TotalsConfig().sd_total)
    pp = (po if tot_sel == "Over" else pu) / max(po + pu, 1e-9)
    legs.append(sgp.Leg(tot_sel.lower(), pp, label=f"{tot_sel} {line:g}"))
    track.append({"market": "Total", "selection": tot_sel, "side": tot_sel, "line": float(line),
                  "teams": [g["away_team"], g["home_team"]], "label": f"{tot_sel} {line:g}", "model_prob": float(pp),
                  "vegas_odds": tr["over_odds"] if tot_sel == "Over" else tr["under_odds"]})
if win_sel != "—":
    ph = wr["p_home"]
    legs.append(sgp.Leg("win", ph if win_sel == g["home_team"] else 1 - ph, team=win_sel, label=f"{win_sel} to win"))
    track.append({"market": "Moneyline", "selection": win_sel, "team": win_sel, "label": f"{win_sel} ML",
                  "model_prob": float(ph if win_sel == g["home_team"] else 1 - ph),
                  "vegas_odds": wr["home_ml"] if win_sel == g["home_team"] else wr["away_ml"]})

if not legs:
    st.info("Pick some legs above.")
else:
    res = sgp.joint_probability(legs, sim)
    lt = pd.DataFrame({"Leg": [l.label for l in legs], "Model %": [l.prob for l in legs],
                       "Model odds": [prob_to_american(l.prob) if 0 < l.prob < 1 else np.nan for l in legs],
                       "Book fair %": [l.book_fair for l in legs]})
    st.dataframe(lt, hide_index=True, width="stretch", column_config={
        "Model %": st.column_config.NumberColumn(format="percent"),
        "Model odds": st.column_config.NumberColumn(format="%+d"),
        "Book fair %": st.column_config.NumberColumn(format="percent")})
    if res["impossible"]:
        st.error(res["impossible"])
    else:
        j, ind = res["joint"], res["independent"]
        m = st.columns(4)
        m[0].metric("If legs were independent", f"{ind:.2%}", help=f"Fair odds {prob_to_american(ind):+.0f}")
        m[1].metric("Model (correlated)", f"{j:.2%}", delta=f"{(j / ind - 1):+.0%} vs independent",
                    delta_color="off")
        m[2].metric("Fair odds", f"{prob_to_american(j):+.0f}" if 0 < j < 1 else "–")
        book = m[3].number_input("Your book's SGP price", value=0, step=10,
                                 help="American odds offered for this exact parlay")
        if abs(book) >= 100:
            ev = j * bk.decimal(book) - 1
            (st.success if ev > 0 else st.warning)(
                f"At {book:+d} the book implies {american_to_prob(book):.2%} (with vig). Model: {j:.2%}. "
                f"**EV {ev:+.1%}** per dollar.")
            sgp_stake = st.number_input("Bet amount ($)", min_value=1.0, value=10.0, step=5.0, key="sgp_stake")
            if st.button("📒 Place this SGP on the bet tracker"):
                clean = [{**t, "season": season, "week": week, "game_id": g["game_id"],
                          "vegas_odds": float(t["vegas_odds"]) if t.get("vegas_odds") is not None
                          and pd.notna(t.get("vegas_odds")) else None} for t in track]
                bk.add_bet({"season": season, "week": week, "game_id": g["game_id"], "market": "Parlay",
                            "selection": " + ".join(l.label for l in legs), "label": f"{len(legs)}-leg SGP",
                            "legs": clean, "vegas_odds": float(book), "stake": sgp_stake, "model_prob": j,
                            "notes": "SGP builder (model price includes correlation)"})
                st.success(f"Placed ${sgp_stake:,.2f} on the Bet tracker.")
        if res["pairs"] or res.get("sim_lift", 1) != 1:
            with st.expander("How the legs interact"):
                st.markdown(f"- Game simulation (shared pace, limited scoring chances, TDs split by share): "
                            f"**×{res['sim_lift']:.2f}** on the player legs")
                for pr in res["pairs"]:
                    st.markdown(f"- {pr['leg_a']} ↔ {pr['leg_b']} ({pr['type'].replace('_', ' ')}): ×{pr['correction']:.2f}")
        st.caption("Player legs are priced *if the player plays* (books void a leg whose player is inactive).")

# ---------------------------------------------------------------- ideas
st.subheader("Correlation ideas in this game")
top = gp[gp["pp"] > 0.2].head(8)
ideas = []
for i in range(len(top)):
    for k in range(i + 1, len(top)):
        a, b = top.iloc[i], top.iloc[k]
        la = sgp.Leg("anytime", a["pp"], a["player_id"], a["team"], a["pos_group"], a["player"])
        lb = sgp.Leg("anytime", b["pp"], b["player_id"], b["team"], b["pos_group"], b["player"])
        r = sgp.joint_probability([la, lb], sim)
        ideas.append({"Parlay": f"{a['player']} + {b['player']}", "Independent": r["independent"], "Model": r["joint"],
                      "Link": r["joint"] / r["independent"] - 1, "Fair odds": prob_to_american(r["joint"])})
if ideas:
    idf = pd.DataFrame(ideas).sort_values("Link", ascending=False)
    st.dataframe(idf, hide_index=True, width="stretch", column_config={
        "Independent": st.column_config.NumberColumn(format="percent"),
        "Model": st.column_config.NumberColumn(format="percent"),
        "Link": st.column_config.NumberColumn(format="percent", help="How much more (or less) often they hit together "
                                                                      "than independence says"),
        "Fair odds": st.column_config.NumberColumn(format="%+d")})
    st.caption("Positive links (usually opposing players) are where a book that prices legs nearly independently "
               "gives you too long a price. Negative links (teammates, especially two RBs) are where books that don't "
               "account for competition overpay you less than it looks.")

with st.expander("📖 How SGP pricing works and how well it's held up"):
    st.markdown(f"""
**1. Simulate the game** 20,000 times: a shared *pace* factor lifts or lowers both offenses together (fit from how
often both teams score a lot in the same game). Each team gets a limited number of scoring chances, which matches the
fact that NFL team TD counts vary *less* than pure chance would. Each TD goes to a player with probability equal to
his share of the team's expected TDs, so teammates compete. This gives anytime, 2+ and first-TD joint outcomes.

**2. Correct each pair type** against real games from 2017–2023. The simulation alone was within ~4% for every type
except **two running backs on the same team**, who hit together far less often (×{sgp.PAIR_CORRECTION['same_RB']:.2f}),
because backs replace each other.

**3. Game legs:** a scorer's chance rises when the game goes **over** (×1.13 RB to ×1.37 QB), falls when it goes
**under** (×0.72–0.88), and rises when **his team wins** (×1.12–1.32). These were measured on 2017–2023.

**Holdout check** (2024–2026 games; nothing was fit on these):
""")
    h = sgp.HOLDOUT.copy()
    h["Independence error"] = h["Independent"] / h["Actual"] - 1
    h["Model error"] = h["Model"] / h["Actual"] - 1
    st.dataframe(h, hide_index=True, width="stretch", column_config={
        c: st.column_config.NumberColumn(format="percent") for c in ("Independent", "Model", "Actual")} | {
        "Independence error": st.column_config.NumberColumn(format="percent"),
        "Model error": st.column_config.NumberColumn(format="percent")})
    st.caption("Treating teammates as independent overprices same-team parlays by about a third. The model gets within "
               "~5–13%. All model errors lean slightly negative because 2024–26 scoring ran a little above the model.")
