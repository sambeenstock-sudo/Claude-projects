import pandas as pd
import streamlit as st

from nfl_elo import bets as bk
from nfl_elo import teasers as tz
from nfl_elo import ui
from nfl_elo.totals import ui as tot_ui
from nfl_elo.totals.model import lean_probs

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)

HOW = """
A **teaser** moves every leg in your favor (6, 6.5 or 7 points) and pays a fixed price by number of teams. Every leg
has to win; legs must come from different games.

Each leg is priced at its teased number with the **key-number margin model** (spreads) or the totals distribution:

- **Model %**: centered on the model's margin / total. **Market %**: centered on the Vegas line with the vig removed.
- **Break-even per leg**: how often each leg must win for the teaser to break even at your book's price
  (−120 two-teamer: 72.4%).
- **Wong legs** (★): favorites of −7.5 to −8.5 and underdogs of +1.5 to +2.5 move through both 3 and 7. These have
  historically been the only standard teasers to beat typical prices.

Place the teaser in the Bet tracker; it's graded leg by leg at the teased numbers (a pushed leg drops the teaser to
the price for one fewer team).
"""
pop = ui.page_header(f"Teasers · Week {week}", "Every spread and total teased, priced with key numbers.", how=HOW,
                     settings=True)
with pop:
    points = st.segmented_control("Teaser points", [6.0, 6.5, 7.0], default=6.0, key="tz_pts",
                                  format_func=lambda x: f"{x:g} pts") or 6.0
    st.markdown("**Your book's prices**")
    prices = {}
    for n in range(2, 7):
        prices[n] = st.number_input(f"{n} teams", value=int(tz.DEFAULT_PRICES[points][n]), step=5,
                                    key=f"tz_price_{points}_{n}")
    totals_on = st.toggle("Include totals", value=True, key="tz_tot")

wk, _ = ui.week_table(cfg, season, week, use_injuries=True)
legs = tz.spread_legs(wk, points)
if totals_on:
    tcfg = tot_ui.TotalsConfig()
    tdf, _, _ = tot_ui.totals_week(cfg, season, week, tcfg)

    def center(r):
        po, pu, _ = lean_probs(r["total_line"], r["total"], tcfg.sd_lean_total, tcfg.sd_total)
        return tz._center(po / max(po + pu, 1e-12), float(r["total_line"]), tcfg.sd_total)

    legs = pd.concat([legs, tz.total_legs(tdf, points, tcfg.sd_total, center)], ignore_index=True)
if legs.empty:
    st.info("No lines for games that haven't kicked off. Refresh odds or pick another week.")
    st.stop()

be2 = tz.price(legs.head(2), prices[2])["leg_breakeven"]
legs["edge"] = legs["model_p"] - be2
wong = legs[legs["wong"]]
ui.metric_cards([
    ("Legs available", len(legs), f"{int((legs['kind'] == 'Spread').sum())} spreads · {int((legs['kind'] == 'Total').sum())} totals"),
    ("Break-even per leg (2 teams)", f"{be2:.1%}", f"at {prices[2]:+d}"),
    ("Legs above break-even", int((legs["model_p"] > be2).sum()), "model %, 2-team price"),
    ("Wong legs", len(wong), ", ".join(wong["label"]) or "none this week", "pos" if len(wong) else ""),
])

legs = legs.sort_values("model_p", ascending=False).reset_index(drop=True)
t = pd.DataFrame({"": ["★" if w else "" for w in legs["wong"]], "Leg": legs["label"], "Game": legs["game"],
                  "Line now": [f"{x:+g}" if k == "Spread" else f"{x:g}" for x, k in zip(legs["line"], legs["kind"])],
                  "Teased": [f"{x:+g}" if k == "Spread" else f"{x:g}" for x, k in zip(legs["teased"], legs["kind"])], "Model %": legs["model_p"],
                  "Market %": legs["market_p"], "Push %": legs["push_p"], "vs break-even": legs["edge"]})
st.caption("Pick legs in the table (click rows, one per game), then price the teaser below.")
ev = st.dataframe(ui.styled(t, {"Model %": "pct1", "Market %": "pct1",
                                "Push %": "pct1", "vs break-even": "spct"}, {"vs break-even": 0.08}),
                  hide_index=True, width="stretch", key=f"tz_tbl_{points}", on_select="rerun",
                  selection_mode="multi-row", height=min(640, 36 * len(t) + 40))
picked = legs.iloc[ev.selection.rows] if ev and ev.selection.rows else legs.iloc[0:0]

st.subheader("Your teaser")
if len(picked) < 2:
    st.info("Select at least two legs.")
    st.stop()
if picked["game_id"].duplicated().any():
    st.error("Teaser legs must come from different games.")
    st.stop()
n = len(picked)
if n > 6:
    st.error("Up to 6 teams.")
    st.stop()
odds = prices[n]
pr = tz.price(picked, odds)
ui.metric_cards([
    (f"{n}-team {points:g}-pt teaser", f"{odds:+d}", " + ".join(picked["label"])),
    ("Model chance", f"{pr['model_p']:.1%}", f"fair {pr['model_fair']:+.0f} · break-even {pr['breakeven']:.1%}",
     "pos" if pr["model_p"] > pr["breakeven"] else "neg"),
    ("EV per $100 (model)", f"{'+' if pr['ev_model'] >= 0 else '−'}${abs(pr['ev_model']):.2f}",
     f"market-implied {'+' if pr['ev_market'] >= 0 else '−'}${abs(pr['ev_market']):.2f}",
     "pos" if pr["ev_model"] > 0 else "neg"),
])
c1, c2 = st.columns([1, 3])
stake = c1.number_input("Bet amount ($)", min_value=0.0, value=10.0, step=5.0, key="tz_stake")
if c2.button(f"Place {n}-team teaser in the Bet tracker", type="primary", disabled=stake <= 0):
    leg_dicts = []
    for r in picked.itertuples():
        if r.kind == "Spread":
            leg_dicts.append({"season": season, "week": week, "game_id": r.game_id, "market": "Spread",
                              "selection": r.team, "team": r.team, "line": float(r.teased), "label": r.label,
                              "vegas_odds": None, "model_prob": float(r.model_p)})
        else:
            leg_dicts.append({"season": season, "week": week, "game_id": r.game_id, "market": "Total",
                              "selection": r.side, "side": r.side, "line": float(r.teased), "label": r.label,
                              "teams": [r.away_team, r.home_team], "vegas_odds": None, "model_prob": float(r.model_p)})
    bk.add_bet({"season": season, "week": week, "game_id": None, "market": "Parlay",
                "label": f"{n}-team {points:g}-pt teaser", "selection": " + ".join(picked["label"]),
                "legs": leg_dicts, "stake": float(stake), "vegas_odds": float(odds), "model_prob": pr["model_p"],
                "teaser_prices": {str(k): v for k, v in prices.items()}})
    st.success(f"Placed ${stake:,.2f} on the {n}-team teaser.")
st.caption(f"Legs from different games are independent, so the teaser chance is the product of the legs "
           f"({' × '.join(f'{p:.0%}' for p in picked['model_p'])}).")
