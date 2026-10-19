import pandas as pd
import streamlit as st

from nfl_elo import best_bets as bb
from nfl_elo import bets as bk
from nfl_elo import board, market, paper, ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)
mc = market.MC

HOW = f"""
Spread and moneyline bets of the two kinds that have **beaten the closing line** in the past:

- **Spread**: the model's line is {mc.ats_gap:g}+ points off the Vegas spread in weeks 1-{mc.early_weeks}.
  Those games covered 57.1% on 2008-19 and 58.2% on 2020-25 (52.4% breaks even at −110). After week
  {mc.early_weeks} and on smaller gaps it has been a coin flip, so nothing is flagged then.
- **Moneyline**: the win chance used is a blend of model and Vegas ({mc.w_early:.0%} model in weeks
  1-{mc.early_weeks}, {mc.w_late:.0%} after: the mix that predicted best), and the bet needs EV ≥ {mc.min_ev:.0%} at the
  price. Never on a team that's a {mc.max_dog:g}+ point underdog: those lost money in both test periods. The flagged
  ones returned +9.0% (2008-19) and +15.8% (2020-25) at closing prices.

**Win chance** is what the bet is priced with; **needs** is the break-even at the price; **EV** is profit per $1.
Moneylines show the best price at any book from the last odds refresh when it beats the consensus.

Every flagged bet is saved automatically at the first price seen and graded in the **Paper record** (result and
closing-line value), so you can see whether the flags are working without betting. The full evidence is on
**Backtest** → *Where the model has beaten Vegas*.
"""
pop = ui.page_header(f"Best bets · Week {week}", "Spread and moneyline bets of the kinds that have beaten Vegas.",
                     how=HOW, settings=True)
with pop:
    kinds = st.pills("Show", board.KINDS, selection_mode="multi", default=list(board.KINDS), key="bb_kinds")
    min_ev = st.slider("Minimum EV (per $1)", 0.0, 0.10, 0.0, 0.005, key="bb_min_ev", format="%.3f")
    show_props = st.toggle("Totals and player props (experimental)", value=False, key="bb_props",
                           help="Over/unders, TD scorers and stat props. They lean on models that haven't been shown "
                                "to beat the book, so they are hidden by default.")

df, b, moves, info = ui.spread_ml_board(cfg, season, week)
unit = float(bk.load_bankroll()["unit"] or 10.0)

if len(b):
    al = bb.alerts(b.assign(ev=b["ev"] * 100), min_ev=0.0)
    if al["new"]:
        names = [k.split("|", 1)[1] for k in al["new"]]
        st.success(f"**{len(names)} new flagged bet{'s' if len(names) != 1 else ''} since the previous odds refresh**"
                   + (f" ({str(al['since'])[5:16].replace('T', ' ')})" if al.get("since") else "") + ": "
                   + ", ".join(names[:8]) + ("…" if len(names) > 8 else ""), icon=":material/notifications_active:")

view = b[b["kind"].isin(kinds or board.KINDS) & (b["ev"] >= min_ev)] if len(b) else b
pg = paper.graded(sched)
ps = paper.summary(pg[pg["season"] == season]) if len(pg) and "season" in pg else pd.DataFrame()
tot = ps.agg({"Graded": "sum", "Units": "sum"}) if len(ps) else None
ui.metric_cards([
    ("Spread signals", int((b["kind"] == board.KINDS[1]).sum()) if len(b) else 0,
     f"{mc.ats_gap:g}+ pt gaps, weeks 1-{mc.early_weeks}" if week <= mc.early_weeks else
     f"off after week {mc.early_weeks} (coin flips late)"),
    ("Moneyline value", int((b["kind"] == board.KINDS[0]).sum()) if len(b) else 0,
     f"blended EV ≥ {mc.min_ev:.0%}, no {mc.max_dog:g}+ pt dogs"),
    ("Paper record this season", f"{tot['Units']:+.1f} u" if tot is not None and tot["Graded"] else "—",
     f"{int(tot['Graded'])} graded flags, $1 each" if tot is not None and tot["Graded"] else "builds as games finish",
     "pos" if tot is not None and tot["Units"] > 0 else ("neg" if tot is not None and tot["Units"] < 0 else "")),
])
def bet_cards(v: pd.DataFrame, key: str) -> None:
    v = v.reset_index(drop=True)
    for i in range(0, len(v), 3):
        cols = st.columns(3)
        for col, (j, r) in zip(cols, v.iloc[i:i + 3].iterrows()):
            with col:
                tc = ui.team_color(r["team"]) if isinstance(r["team"], str) else ui.MODEL_COLOR
                need = 1 / bk.decimal(r["price"])
                mv = {"toward": ui.chip("line moving toward the model", "good"),
                      "away": ui.chip("line moving away from the model", "warn")}.get(r["move_kind"], "")
                book = "" if r["book"] == "consensus" else f" at <b>{r['book']}</b>"
                ev_chip = ui.chip(f"EV {r['ev']:+.1%}", "good" if r["ev"] > 0 else "bad")
                st.markdown(
                    f'<div class="bb" style="--tc:{tc}"><div class="g">{r["kind"]} · {r["game"]} · {r["kickoff"]}</div>'
                    f'<div class="t">{r["bet"]}</div>'
                    f'<div class="n"><span><b class="v">{r["price"]:+.0f}</b>{book}</span>'
                    f'<span>win chance <b class="m">{r["p"]:.1%}</b> · needs {need:.1%}</span></div>'
                    f'<div class="n">{ev_chip}{mv}</div>'
                    f'<div class="g" style="margin-top:6px">{r["why"]}</div></div>',
                    unsafe_allow_html=True)
                b1, b2 = st.columns(2)
                if b1.button("Parlay slip", key=f"{key}_add_{j}", icon=":material/add:", width="stretch"):
                    ui.add_to_slip(r["leg"])
                    st.rerun()
                if b2.button(f"Track ${unit:g}", key=f"{key}_bet_{j}", icon=":material/receipt_long:", width="stretch",
                             help="Add to the Bet tracker at this price (unit size from the tracker's bankroll)"):
                    bk.add_bet({**r["leg"], "stake": unit, "odds": float(r["price"]), "vegas_odds": float(r["price"]),
                                "book": r["book"]})
                    st.toast(f"Tracked ${unit:g} on {r['bet']}", icon="🧾")


st.subheader("Spreads & moneylines")
if view.empty:
    msg = ("Nothing flagged yet. "
           + (f"Spread signals only run in weeks 1-{mc.early_weeks}. " if week > mc.early_weeks else "")
           + "Moneyline value needs a blended EV of 2%+ and a team that isn't a 7+ point underdog.")
    st.info(msg)
elif st.toggle("Table view", key="bb_board_tbl"):
    t = view.drop(columns=["leg", "game_id", "team", "move_kind"]).rename(columns={
        "kind": "Signal", "game": "Game", "kickoff": "Kickoff", "market": "Market", "bet": "Bet", "line": "Line",
        "price": "Price", "book": "Book", "p": "Win chance", "ev": "EV / $1", "why": "Why"})
    ui.table(t, fmt={"Line": "sf1", "Price": "odds", "Win chance": "pct1", "EV / $1": "spct"}, shade={"EV / $1": 0.08},
             core=["Signal", "Bet", "Game", "Price", "Book", "Win chance", "EV / $1", "Why"], key="bb_board",
             height=min(700, 36 * len(t) + 40))
else:
    bet_cards(view, "bb_board")

with st.expander("Paper record: every flagged bet, graded", expanded=False):
    if pg.empty:
        st.caption("Nothing recorded yet. Flagged bets are saved automatically (default model settings only) and "
                   "graded once their games finish.")
    else:
        ui.table(paper.summary(pg), fmt={"Flagged": "int", "Graded": "int", "Units": "sf2", "ROI": "spct",
                                         "Avg CLV": "spct", "Beat close": "pct"}, shade={"Units": 5, "Avg CLV": 0.05})
        st.caption("$1 per bet at the first price the board showed. **CLV** compares that price with the closing "
                   "line: positive average CLV is the earliest sign the flags are real, long before the win-loss "
                   "record settles down.")
        cols = ["seen_at", "kind", "label", "odds", "book", "model_prob", "result", "profit", "clv_ev"]
        show = pg[[c for c in cols if c in pg]].sort_values("seen_at", ascending=False).rename(columns={
            "seen_at": "Flagged", "kind": "Signal", "label": "Bet", "odds": "Price", "book": "Book",
            "model_prob": "Win chance", "result": "Result", "profit": "Units", "clv_ev": "CLV"})
        ui.table(show, fmt={"Price": "odds", "Win chance": "pct1", "Units": "sf2", "CLV": "spct"},
                 shade={"Units": 1, "CLV": 0.05}, height=min(500, 36 * len(show) + 40))

# ------------------------------------------------------------------ experimental: totals and props
if not show_props:
    st.caption("Over/unders and player props are hidden (Settings → *Totals and player props*): their models haven't "
               "beaten the book.")
    st.stop()

st.divider()
st.subheader("Totals and player props (experimental)")
st.caption("These models lean low against the books and haven't been shown to beat them. Treat the edges as a "
           "shortlist to check, not bets.")
with pop:
    st.markdown("**Experimental tabs**")
    low_total = st.number_input("Over / Under: skip unders on game totals at or below", value=40.5, step=0.5,
                                key="bb_low_total")
    low_tt = st.number_input("…and on team totals at or below", value=17.5, step=0.5, key="bb_low_tt")
    prop_ev = st.slider("Minimum EV per $100 (props)", 0.0, 30.0, 3.0, 0.5, key="bb_prop_ev")
    td_ev_only = st.toggle("Top TD bets: only +EV", value=False, key="bb_td_ev")

with st.spinner("Pricing totals and props…"):
    pdf, errors = bb.collect(cfg, season, week)
for e in errors:
    st.caption(f"Couldn't load {e}")
if pdf.empty:
    st.info("No priced totals or props yet for this week.")
    st.stop()
cats = bb.categorize(pdf, 99.0, low_total, low_tt)
PTABS = [t for t in bb.TABS if t != "ML / Spread"]


def passes(d: pd.DataFrame, ev_filter: bool = True) -> pd.DataFrame:
    return d[(d["ev"] >= prop_ev) & (d["edge"].fillna(0) > 0)] if ev_filter else d


views = {t: passes(cats[t], ev_filter=(t != "Top TD bets" or td_ev_only)) for t in PTABS}


def prop_table(v: pd.DataFrame, key: str) -> None:
    t = v.drop(columns=["leg", "group", "game_id", "player_id", "starter", "side", "team_line"], errors="ignore").rename(
        columns={"raw_p": "Model raw %", "role": "Role", "market": "Market", "bet": "Bet", "game": "Game",
                 "team": "Team", "model_p": "Model %", "book_p": "Book %", "odds": "Price", "book": "Book",
                 "line": "Line", "edge": "Edge", "ev": "EV / $100", "kelly": "Kelly", "note": "Note"})
    ui.table(t, fmt={"Model raw %": "pct1", "Model %": "pct1", "Book %": "pct1", "Price": "odds", "Line": "f1",
                     "Edge": "spct", "EV / $100": "smoney", "Kelly": "pct1"},
             shade={"Edge": 0.10, "EV / $100": 25},
             core=["Market", "Bet", "Role", "Game", "Price", "Book", "Model %", "Book %", "Edge", "EV / $100"], key=key,
             height=min(760, 36 * len(t) + 40))


tabs = st.tabs([f"{t} ({len(views[t])})" for t in PTABS])
for tab, name in zip(tabs, PTABS):
    with tab:
        v = views[name]
        if name == "Top TD bets" and len(v):
            mk = st.pills("TD market", ["Anytime TD", "First TD", "2+ TDs"], selection_mode="multi",
                          default=["Anytime TD", "First TD", "2+ TDs"], key="bb_td_mk",
                          label_visibility="collapsed") or ["Anytime TD"]
            v = v[v["market"].isin(mk)]
        if v.empty:
            st.info("Nothing passes the filters." if name != "Top TD bets" else
                    "No priced TD bets for starting-caliber players yet.")
            continue
        prop_table(v, "bb_" + name.split()[0].lower().replace("/", ""))
