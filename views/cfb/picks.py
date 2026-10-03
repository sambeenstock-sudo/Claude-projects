import pandas as pd
import streamlit as st

from nfl_elo import bets as bk
from nfl_elo import ui
from nfl_elo.cfb import service as svc
from nfl_elo.cfb import ui as cu

sched, season, wk = cu.sidebar()

HOW = f"""
College picks for every FBS-vs-FBS game that hasn't kicked off:

- **Straight up**: the model's winner, most confident first.
- **Spreads**: the side the model likes against the consensus spread, biggest disagreement first.
- **Over / under**: the points model's total vs the consensus total, biggest disagreement first.
- **Moneyline value**: where the model's win % is above the no-vig Vegas %, by EV.

**How much to trust it:** the college model picks about 70% of winners, but on 2014-2025 neither its spread nor its
total picks beat the closing line (about 50%), and blending its win % with Vegas's works best with *no* weight on
the model. So the spread and total % stay near 50%, and moneyline EV uses only {svc.MODEL_WEIGHT:.0%} model weight
by default (change it under Settings). Treat big gaps as games to look into, not automatic bets.
"""
pop = ui.page_header(f"College best picks · {cu.week_label(sched, season, wk)}",
                     "Straight-up winners, spread and total leans, and moneyline value for every FBS game.",
                     how=HOW, settings=True)
with pop:
    weight = st.slider("Model weight for moneyline edges", 0.0, 1.0, svc.MODEL_WEIGHT, 0.05, key="cfbp_w",
                       help="Win % used for edges and EV = weight × model + (1 − weight) × Vegas. The backtest "
                            "favors 0 (trust Vegas); 1 = model only.")
    min_gap = st.slider("Spread / total: minimum gap (points)", 0.0, 10.0, 0.0, 0.5, key="cfbp_gap")
    show_started = st.toggle("Include games that have kicked off", value=False, key="cfbp_started")
    cu.refresh_button()

df = cu.week(season, wk, weight)
if df.empty:
    st.info("No FBS games this week.")
    st.stop()
if not show_started:
    df = df[~df["locked"]]
if df.empty:
    st.info("Every game this week has kicked off. Pick the next week in the sidebar.")
    st.stop()
_, _, conf_of = cu.team_style()
df = df.assign(game=df["away_team"] + " @ " + df["home_team"], conf=df["home_team"].map(conf_of).fillna(""))

su = df.assign(pick=df["su_pick"], p=df[["p_home"]].assign(a=1 - df["p_home"]).max(axis=1)).sort_values("p", ascending=False)
sp = df[df["home_spread"].notna()].assign(gap=df["spread_diff"].abs()).sort_values("gap", ascending=False)
sp = sp[sp["gap"] >= min_gap]
ou = df[df["total"].notna()].assign(gap=df["total_diff"].abs()).sort_values("gap", ascending=False)
ou = ou[ou["gap"] >= min_gap]
ml = df[df["ml_odds"].notna() & (df["ml_ev"] > 0)].sort_values("ml_ev", ascending=False)

ui.metric_cards([
    ("Games", len(df), f"{df['home_spread'].notna().sum()} with spreads · {df['total'].notna().sum()} with totals"),
    ("Most confident winner", su.iloc[0]["pick"], f"{su.iloc[0]['p']:.0%} · {su.iloc[0]['game']}"),
    ("Biggest spread gap", f"{sp.iloc[0]['gap']:.1f} pts" if len(sp) else "—",
     f"{sp.iloc[0]['ats_side']} {sp.iloc[0]['ats_line']:+g}" if len(sp) else ""),
    ("Moneyline value", len(ml), f"best {ml.iloc[0]['ml_side']} {ml.iloc[0]['ml_odds']:+.0f}" if len(ml) else "none"),
])
unit = float(bk.load_bankroll()["unit"] or 10.0)


def actions(rows: pd.DataFrame, key: str, leg_name) -> None:
    """Row picker + 'parlay slip' / 'track' buttons for the selected game's pick."""
    if rows.empty:
        return
    labels = [f"{leg_name(r)} · {r['game']}" for _, r in rows.iterrows()]
    c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="bottom")
    i = c1.selectbox("Bet on", range(len(labels)), format_func=lambda j: labels[j], key=f"{key}_pick")
    r = rows.iloc[i]
    legs = cu.legs(r, season, wk)
    leg = legs.get(leg_name(r, short=True))
    if leg is None:
        return
    if c2.button("Parlay slip", icon=":material/add:", key=f"{key}_slip", width="stretch"):
        ui.add_to_slip(leg)
        st.rerun()
    if c3.button(f"Track ${unit:g}", icon=":material/receipt_long:", key=f"{key}_track", width="stretch",
                 disabled=leg.get("vegas_odds") is None):
        bk.add_bet({**leg, "stake": unit, "odds": leg["vegas_odds"]})
        st.toast(f"Tracked ${unit:g} on {leg['label']}", icon="🧾")


t1, t2, t3, t4 = st.tabs([f"Straight up ({len(su)})", f"Spreads ({len(sp)})", f"Over / under ({len(ou)})",
                          f"Moneyline value ({len(ml)})"])
with t1:
    ui.table(pd.DataFrame({"Pick": su["pick"], "Win %": su["p"], "Fair ML": [ui._ml(p) for p in su["p"]],
                           "Vegas %": [v if pk == h else 1 - v for v, pk, h in zip(su["vegas_p_home"], su["pick"],
                                                                                  su["home_team"])],
                           "Game": su["game"], "Kickoff": su["kickoff_str"], "Conf": su["conf"]}),
             fmt={"Win %": "pct1", "Vegas %": "pct1"}, height=min(700, 36 * len(su) + 40),
             column_config={"Win %": st.column_config.ProgressColumn("Win %", format="percent", min_value=0.5,
                                                                     max_value=1.0)})
    actions(su, "cfbp_su", lambda r, short=False: f"{r['pick']} ML")
with t2:
    st.caption("Model margin vs the consensus spread. Cover % blends in the market (the closing line has been as good "
               "or better than the model), so it stays near 50%: the gap is the signal to look at.")
    ui.table(pd.DataFrame({"Pick": sp["ats_side"] + " " + sp["ats_line"].map(lambda x: f"{x:+g}"),
                           "Model line (home)": -sp["model_margin"], "Vegas line (home)": sp["home_spread"],
                           "Gap (pts)": sp["gap"], "Cover %": sp["ats_p"], "Push %": sp["push_p"], "Game": sp["game"],
                           "Kickoff": sp["kickoff_str"], "Conf": sp["conf"]}),
             fmt={"Model line (home)": "sf1", "Vegas line (home)": "sf1", "Gap (pts)": "f1", "Cover %": "pct1",
                  "Push %": "pct1"}, shade={"Gap (pts)": 10}, height=min(700, 36 * len(sp) + 40))
    actions(sp, "cfbp_sp", lambda r, short=False: f"{r['ats_side']} {r['ats_line']:+g}")
with t3:
    st.caption("Points model (offense, defense and pace ratings) vs the consensus total. % stays near 50% for the "
               "same reason.")
    ui.table(pd.DataFrame({"Pick": ou["ou_pick"] + " " + ou["total"].map(lambda x: f"{x:g}"),
                           "Model total": ou["model_total"], "Vegas total": ou["total"], "Gap (pts)": ou["gap"],
                           "Model %": ou["ou_p"], "Game": ou["game"], "Kickoff": ou["kickoff_str"], "Conf": ou["conf"]}),
             fmt={"Model total": "f1", "Vegas total": "f1", "Gap (pts)": "f1", "Model %": "pct1"},
             shade={"Gap (pts)": 10}, height=min(700, 36 * len(ou) + 40))
    actions(ou, "cfbp_ou", lambda r, short=False: f"{r['ou_pick']} {r['total']:g}")
with t4:
    if ml.empty:
        st.info("No moneyline with positive EV at this model weight.")
    else:
        ui.table(pd.DataFrame({"Bet": ml["ml_side"] + " ML", "Price": ml["ml_odds"], "Win % used": ml["ml_p"],
                               "Model %": [p if s == h else 1 - p for p, s, h in zip(ml["p_home"], ml["ml_side"],
                                                                                     ml["home_team"])],
                               "Vegas %": [v if s == h else 1 - v for v, s, h in zip(ml["vegas_p_home"], ml["ml_side"],
                                                                                    ml["home_team"])],
                               "Edge": ml["ml_edge"], "EV / $100": ml["ml_ev"], "Game": ml["game"],
                               "Kickoff": ml["kickoff_str"]}),
                 fmt={"Price": "odds", "Win % used": "pct1", "Model %": "pct1", "Vegas %": "pct1", "Edge": "spct",
                      "EV / $100": "smoney"}, shade={"Edge": 0.08, "EV / $100": 20}, height=min(700, 36 * len(ml) + 40))
        actions(ml, "cfbp_ml", lambda r, short=False: f"{r['ml_side']} ML")
st.caption(cu.usage_caption())
