import pandas as pd
import streamlit as st

from nfl_elo import best_bets as bb
from nfl_elo import bets as bk
from nfl_elo import ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)

HOW = """
Every bet the models can price this week, split into five tabs:

- **ML / Spread**: moneylines and spreads, by EV, skipping teams that are 7+ point underdogs.
- **Over / Under**: game and team totals, by EV, skipping unders on low lines (game total ≤ 40.5, team total ≤ 17.5).
- **Top TD bets**: anytime / first / 2+ TD, **most likely first**, starting-caliber players only.
- **Player yardage**: rushing, receiving, passing and rush + rec yards, by EV, starters only.
- **Other props**: receptions, attempts, completions, passing TDs, interceptions, longest plays, by EV, starters only.

**Starting caliber** comes from this week's projected touches (after injured players' touches go to teammates):
QB1, RB1 (and RB2 in a real committee, ≥ 60% of RB1's touches), WR1-3, TE1 (TE2 with 3+ expected catches), or anyone
with 8+ expected touches. A backup counts once the starter is ruled out. The role (RB1, WR2…) is on each card.

- **Model %**: the model's chance the bet wins. For props it is shrunk toward the book (half and half until the
  Scorecard has graded enough of your saved prices to fit the weight); the raw model % is shown next to it.
  **Book %**: the sportsbooks' price with the vig removed.
- **Edge** = model − book. **EV / $100**: average profit per $100 at the listed price. **Kelly**: full-Kelly stake.
- Only games that haven't kicked off, and only bets with a sportsbook price.

Books are sharp: most big edges are model blind spots (late injury news, role changes). Use this as a
shortlist to check, and track results in the Bet tracker.
"""
pop = ui.page_header(f"Best bets · Week {week}", "The biggest model edges across every market, in one place.",
                     how=HOW, settings=True)
with pop:
    min_ev = st.slider("Minimum EV per $100", 0.0, 30.0, 3.0, 0.5, key="bb_min_ev")
    min_edge = st.slider("Minimum edge (points)", 0.0, 15.0, 2.0, 0.5, key="bb_min_edge") / 100
    max_odds = st.slider("Longest price", 100, 2000, 1000, 50, key="bb_max_odds",
                         help="Hide longshots above this price (e.g. +1000)")
    top_n = st.slider("Show", 6, 60, 18, 6, key="bb_n")

with st.spinner("Pricing every market for this week…"):
    df, errors = bb.collect(cfg, season, week)
for e in errors:
    st.caption(f"Couldn't load {e}")
if df.empty:
    st.info("No priced bets yet for this week. Refresh sportsbook odds on the **Sportsbook odds** page (props usually "
            "post a few days before kickoff), or pick another week in the sidebar.")
    st.page_link("views/odds_hub.py", label="Go to Sportsbook odds", icon=":material/download:")
    st.stop()

al = bb.alerts(df, min_ev=5.0)
if al["new"]:
    names = [k.split("|", 1)[1] for k in al["new"]]
    st.success(f"**{len(names)} new bet{'s' if len(names) != 1 else ''} over +$5 EV since the previous odds refresh**"
               + (f" ({str(al['since'])[5:16].replace('T', ' ')})" if al.get("since") else "") + ": "
               + ", ".join(names[:8]) + ("…" if len(names) > 8 else ""), icon=":material/notifications_active:")

with pop:
    st.markdown("**Tab rules**")
    dog_limit = st.number_input("ML / Spread: skip teams that are underdogs by at least", value=7.0, step=0.5,
                                key="bb_dog")
    low_total = st.number_input("Over / Under: skip unders on game totals at or below", value=40.5, step=0.5,
                                key="bb_low_total")
    low_tt = st.number_input("…and on team totals at or below", value=17.5, step=0.5, key="bb_low_tt")
    td_ev_only = st.toggle("Top TD bets: only +EV", value=False, key="bb_td_ev",
                           help="Off: every starter's TD price, most likely first. On: only bets the model rates +EV.")

cats = bb.categorize(df, dog_limit, low_total, low_tt)


def passes(d: pd.DataFrame, ev_filter: bool = True) -> pd.DataFrame:
    keep = d["odds"] <= max_odds
    if ev_filter:
        keep &= (d["ev"] >= min_ev) & (d["edge"].fillna(0) >= min_edge)
    return d[keep]


views = {t: passes(cats[t], ev_filter=(t != "Top TD bets" or td_ev_only)) for t in bb.TABS}
best = pd.concat([v for t, v in views.items() if t != "Top TD bets" and len(v)]) if any(
    len(v) for t, v in views.items() if t != "Top TD bets") else df.iloc[0:0]
best = best.sort_values("ev", ascending=False)
ui.metric_cards([
    ("Bets priced", f"{len(df):,}", f"{df['game_id'].nunique()} games"),
    ("Pass your filters", sum(len(v) for v in views.values()), " · ".join(f"{t} {len(v)}" for t, v in views.items())),
    ("Best EV", f"+${best['ev'].max():.2f}" if len(best) else "—", best.iloc[0]["bet"] if len(best) else "",
     "pos" if len(best) else ""),
    ("Most likely TD", views["Top TD bets"].iloc[0]["bet"] if len(views["Top TD bets"]) else "—",
     f"{views['Top TD bets'].iloc[0]['model_p']:.0%} · {views['Top TD bets'].iloc[0]['odds']:+.0f}"
     if len(views["Top TD bets"]) else ""),
])

unit = float(bk.load_bankroll()["unit"] or 10.0)


def cards(show: pd.DataFrame, key: str) -> None:
    show = show.reset_index(drop=True)
    for i in range(0, len(show), 3):
        cols = st.columns(3)
        for col, (j, r) in zip(cols, show.iloc[i:i + 3].iterrows()):
            with col:
                tc = ui.team_color(r["team"]) if isinstance(r["team"], str) else ui.MODEL_COLOR
                book = f" at {r['book']}" if isinstance(r["book"], str) and r["book"] else ""
                note = f" · {r['note']}" if isinstance(r["note"], str) and r["note"] else ""
                raw = (f' <span class="g">(raw {r["raw_p"]:.0%})</span>'
                       if pd.notna(r.get("raw_p")) and abs(r["raw_p"] - r["model_p"]) >= 0.005 else "")
                ev_kind = "good" if pd.notna(r["ev"]) and r["ev"] > 0 else "bad"
                chips = ((ui.chip(r["role"], "info") if isinstance(r.get("role"), str) else "")
                         + ui.chip(f"EV {'+' if r['ev'] >= 0 else '−'}${abs(r['ev']):.2f}", ev_kind)
                         + ui.edge_chip(r["edge"], "edge")
                         + (ui.chip(f"Kelly {r['kelly']:.1%}", "muted") if pd.notna(r["kelly"]) and r["kelly"] > 0 else ""))
                st.markdown(
                    f'<div class="bb" style="--tc:{tc}"><div class="g">{r["market"]} · {r["game"]}{note}</div>'
                    f'<div class="t">{r["bet"]}</div>'
                    f'<div class="n"><span><b class="v">{r["odds"]:+.0f}</b>{book}</span>'
                    f'<span>model <b class="m">{r["model_p"]:.0%}</b>{raw} vs book {r["book_p"]:.0%}</span></div>'
                    f'<div class="n">{chips}</div></div>',
                    unsafe_allow_html=True)
                b1, b2 = st.columns(2)
                if b1.button("Parlay slip", key=f"{key}_add_{j}_{r['bet']}", icon=":material/add:", width="stretch"):
                    ui.add_to_slip(r["leg"])
                    st.rerun()
                if b2.button(f"Track ${unit:g}", key=f"{key}_bet_{j}_{r['bet']}", icon=":material/receipt_long:",
                             width="stretch", help="Add as a single bet in the Bet tracker at this price (unit size "
                                                   "from the tracker's bankroll settings)"):
                    bk.add_bet({**r["leg"], "stake": float(unit), "odds": r["odds"], "vegas_odds": float(r["odds"])})
                    st.toast(f"Tracked ${unit:g} on {r['bet']}", icon="🧾")


def table(v: pd.DataFrame, key: str) -> None:
    t = v.drop(columns=["leg", "group", "game_id", "player_id", "starter", "side", "team_line"], errors="ignore").rename(
        columns={"raw_p": "Model raw %", "role": "Role", "market": "Market", "bet": "Bet", "game": "Game",
                 "team": "Team", "model_p": "Model %", "book_p": "Book %", "odds": "Price", "book": "Book",
                 "line": "Line", "edge": "Edge", "ev": "EV / $100", "kelly": "Kelly", "note": "Note"})
    ui.table(t, fmt={"Model raw %": "pct1", "Model %": "pct1", "Book %": "pct1", "Price": "odds", "Line": "f1",
                     "Edge": "spct", "EV / $100": "smoney", "Kelly": "pct1"},
             shade={"Edge": 0.10, "EV / $100": 25},
             core=["Market", "Bet", "Role", "Game", "Price", "Book", "Model %", "Book %", "Edge", "EV / $100"], key=key,
             height=min(760, 36 * len(t) + 40))


EMPTY = {"ML / Spread": "No moneyline or spread bets pass your filters (teams that are {dog:g}+ point underdogs are "
                        "skipped).",
         "Over / Under": "No totals pass your filters (unders on totals ≤ {low:g} are skipped).",
         "Top TD bets": "No priced TD bets for starting-caliber players yet. TD props usually post a few days "
                        "before kickoff.",
         "Player yardage": "No yardage bets for starting-caliber players pass your filters.",
         "Other props": "No other props for starting-caliber players pass your filters."}
SUB = {"ML / Spread": "Best EV first · teams {dog:g}+ point underdogs skipped",
       "Over / Under": "Best EV first · unders on totals ≤ {low:g} (team totals ≤ {lowtt:g}) skipped",
       "Top TD bets": "Most likely to score first · starting-caliber players only"
                      + (" · +EV only" if td_ev_only else " · EV shown, not filtered"),
       "Player yardage": "Best EV first · starting-caliber players only",
       "Other props": "Best EV first · receptions, attempts, completions, passing TDs, INTs, longest plays · starters only"}

tabs = st.tabs([f"{t} ({len(views[t])})" for t in bb.TABS])
for tab, name in zip(tabs, bb.TABS):
    with tab:
        v = views[name]
        st.caption(SUB[name].format(dog=dog_limit, low=low_total, lowtt=low_tt))
        if name == "Top TD bets" and len(v):
            mk = st.pills("TD market", ["Anytime TD", "First TD", "2+ TDs"], selection_mode="multi",
                          default=["Anytime TD", "First TD", "2+ TDs"], key="bb_td_mk",
                          label_visibility="collapsed") or ["Anytime TD"]
            v = v[v["market"].isin(mk)]
        if v.empty:
            st.info(EMPTY[name].format(dog=dog_limit, low=low_total))
            continue
        key = "bb_" + name.split()[0].lower().replace("/", "")
        if st.toggle("Table view", key=f"{key}_tbl_on"):
            table(v, f"{key}_tbl")
        else:
            cards(v.head(top_n), key)
            if len(v) > top_n:
                st.caption(f"Showing the top {top_n} of {len(v)}. Raise **Show** in Settings or switch to the table.")

st.download_button("Download all as CSV", pd.concat(views.values()).drop(columns=["leg"], errors="ignore").to_csv(
    index=False), f"best_bets_{season}_wk{week}.csv", "text/csv", icon=":material/download:")

st.caption("Same-game bets on the slip are priced with their correlation in the sidebar. Place them in the "
           "**Bet tracker** to track results and closing-line value.")
