import json

import pandas as pd
import streamlit as st

from nfl_elo import ui
from nfl_elo.data import oddsapi, sgo
from nfl_elo.td import odds as tdo
from nfl_elo.td import ui as td_ui
from nfl_elo.totals import service as tot
from nfl_elo.yards import service as ys

FREE_CREDITS = 500
TYPICAL_GAMES = 16

ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)
games = sched[(sched["season"] == season) & (sched["week"] == week)]
key = tdo.get_api_key()
n = td_ui.not_started(games)

ui.page_header(f"Sportsbook odds · Week {week}", "Refresh prices, check your API budget, and find arbitrage and "
               "middles between books.", how="""
Every price in the app comes from here: game lines feed This week, Model vs Vegas, Over / under, Alt lines and the bet
tracker; props feed the TD, SGP, stat-prop and Best bets pages. Only games that haven't kicked off are fetched, and
started games keep the prices they had at kickoff.

**Line history:** every refresh also saves the consensus line, so the app can show line movement (opening → now).
""")

# market -> (label, cost per refresh for this week's games, cost with a full 16-game slate)
MARKETS = {
    "lines": ("Game lines: moneyline, spread, total", lambda g: 3 if g else 0, 3),
    "team_totals": ("Team totals", lambda g: g, TYPICAL_GAMES),
    "anytime": ("Anytime TD", lambda g: g, TYPICAL_GAMES),
    "first": ("First TD scorer", lambda g: g, TYPICAL_GAMES),
    "2plus": ("2+ TDs", lambda g: g, TYPICAL_GAMES),
    "rush": ("Rushing yards", lambda g: g, TYPICAL_GAMES),
    "rec": ("Receiving yards", lambda g: g, TYPICAL_GAMES),
    "pass": ("Passing yards", lambda g: g, TYPICAL_GAMES),
    "recs": ("Receptions", lambda g: g, TYPICAL_GAMES),
    "ints": ("QB interceptions", lambda g: g, TYPICAL_GAMES),
}
DEFAULT = ["lines", "anytime", "rush", "rec"]


su = sgo.last_usage()
ui.metric_cards([
    ("Games not started", n, "only these are fetched"),
    ("Monthly games left", f"{su['remaining']:,}" if su else "—",
     f"of {sgo.FREE_MONTHLY_ENTITIES:,} · checked {su.get('at', 'never')[5:16].replace('T', ' ') if su else 'never'}"),
    ("One refresh costs", f"{n} game{'s' if n != 1 else ''}", "every market included"),
])
td_ui.show_fetch_report("oh_sgo")
td_ui.sgo_refresh_button(games, "oh_sgo", "🔄 Refresh all odds")
st.caption(f"Each refresh updates game lines (full game, 1st half, 1st quarter), team totals, anytime / first / 2+ TD and "
           f"every stat prop at once. A full 16-game week costs 16, so the free {sgo.FREE_MONTHLY_ENTITIES:,} allows about "
           f"{sgo.FREE_MONTHLY_ENTITIES // 16} full refreshes a month (roughly {sgo.FREE_MONTHLY_ENTITIES // 16 // 4} a "
           f"week).")

if "oh_sgo" in st.session_state and st.session_state["oh_sgo"][0] != "error":
    st.page_link("views/best_bets.py", label="See what's new on Best bets", icon=":material/star:")

with st.expander("Automatic refreshes (Windows Task Scheduler)", icon=":material/schedule:"):
    st.markdown("""
Save opening and closing lines even when the app is closed: run
`powershell -ExecutionPolicy Bypass -File scripts\\install_windows_tasks.ps1` once in the project folder. It schedules
full refreshes Tuesday and Friday at 10:00 and closing-line refreshes (`--pregame 100`, only games about to kick off)
before Thursday, Sunday and Monday games: about 50 of your monthly 2,500 games a week. Each run also saves the
model's pre-kickoff numbers, so the Scorecard and CLV have them.
""")
    try:
        log = [json.loads(x) for x in (tdo.DATA_DIR / "scheduled_log.jsonl").read_text().splitlines() if x.strip()]
    except FileNotFoundError:
        log = []
    if log:
        st.dataframe(pd.DataFrame([{"When": r["at"][5:16].replace("T", " "), "Mode": r["mode"], "Week": r["week"],
                                    "Games": r["games"], "Left this month": r.get("remaining"),
                                    "Result": r.get("error") or ", ".join(r.get("locked", []))} for r in log[-12:]][::-1]),
                     hide_index=True, width="stretch")
    else:
        st.caption("No scheduled refreshes have run on this computer yet.")

with st.expander("Connection check (free)", icon=":material/stethoscope:", expanded="oh_check" in st.session_state):
    if st.button("Test connections"):
        try:
            u = sgo.usage()
            sg = (True, f"SportsGameOdds: connected ({u['tier']} plan), {u['remaining']:,} of {u['cap']:,} monthly "
                        f"games left.")
        except Exception as e:
            sg = (False, f"SportsGameOdds: {tdo.explain_error(e)}")
        oa = tdo.check_connection(key)
        st.session_state["oh_check"] = [sg, (oa["ok"], "The Odds API: " + oa["message"])]
    for ok, msg in st.session_state.get("oh_check", []):
        (st.success if ok else st.warning)(msg)
    st.caption("If a check fails, run `python -m nfl_elo.td.odds` in the project folder and send the output.")

usage = tdo.last_usage()
with st.expander("Backup source: The Odds API (500 credits/month; blocked on some networks)"):
    c = st.columns(2)
    c[0].metric("Credits left", usage.get("remaining", "–"),
                help=f"As reported by The Odds API on the last fetch ({usage.get('at', 'never')}).")
    c[1].metric("Credits used this month", usage.get("used", "–"))
    picked = [m for m, (label, cost, _) in MARKETS.items()
              if st.checkbox(f"{label} · ~{cost(n)} credit{'s' if cost(n) != 1 else ''}", value=m in DEFAULT,
                             key=f"oh_{m}")]
    est = sum(MARKETS[m][1](n) for m in picked)
    full = sum(MARKETS[m][2] for m in picked)
    st.markdown(f"**This refresh: up to ~{est} credits.** With a full {TYPICAL_GAMES}-game slate this selection costs "
                f"about **{full} credits** ({FREE_CREDITS // full if full else '∞'} refreshes a month)."
                if picked else "Pick at least one market.")
    if "oh_report" in st.session_state:
        for label, (level, msg) in st.session_state["oh_report"]:
            getattr(st, level)(f"**{label}:** {msg}")
    if st.button(f"Refresh from The Odds API (~{est} credits)", disabled=not picked or n == 0):
        report = []
        jobs = []
        if "lines" in picked:
            jobs.append(("Game lines", lambda: oddsapi.fetch_game_lines(key, games), "game lines"))
        if "team_totals" in picked:
            jobs.append(("Team totals", lambda: tot.fetch_team_totals(key, games), "team totals"))
        td = tuple(m for m in ("anytime", "first", "2plus") if m in picked)
        if td:
            jobs.append(("TD props", lambda: tdo.fetch_week(key, games, markets=td), "TD props"))
        yd = tuple(m for m in ("rush", "rec", "pass", "recs", "ints") if m in picked)
        if yd:
            jobs.append(("Yardage props", lambda: ys.fetch_week(key, games, yd), "yardage props"))
        total_used = 0
        with st.spinner("Fetching from The Odds API…"):
            for label, job, what in jobs:
                try:
                    res = job()
                    total_used += res.get("credits_used") or 0
                    report.append((label, tdo.fetch_report(res, what)))
                except tdo.OddsAPIError as e:
                    report.append((label, ("error", f"The Odds API refused the request. {e}")))
                    break
                except Exception as e:
                    report.append((label, ("error", f"Fetch failed. {tdo.explain_error(e)}")))
        report.append(("Total", ("info", f"This refresh used {total_used} credit(s).")))
        st.session_state["oh_report"] = report
        st.rerun()
if n == 0:
    st.info("Every game this week has kicked off. Pick next week in the sidebar to fetch odds for upcoming games.")

# --------------------------------------------------------------------------------- budget
with st.expander("The Odds API monthly budget (500 credits)"):
    plans = [("Game lines only", ["lines"]), ("Lines + anytime TD", ["lines", "anytime"]),
             ("Lines + anytime TD + rushing/receiving yards", DEFAULT),
             ("Lines + all TD markets", ["lines", "anytime", "first", "2plus"]), ("Everything", list(MARKETS))]
    st.dataframe(pd.DataFrame([{"What you refresh": name, "Credits per refresh": sum(MARKETS[m][2] for m in ms),
                                "Refreshes per month": FREE_CREDITS // sum(MARKETS[m][2] for m in ms)}
                               for name, ms in plans]), hide_index=True, width="stretch")

# --------------------------------------------------------------------------------- arbs & middles
st.subheader("Arbitrage & middles")
from nfl_elo import arbs  # noqa: E402

upcoming = games[(ui.snapshots.kickoff_times(games) > pd.Timestamp.now(tz=ui.snapshots.ET)).values]
labels = {g: f"{a} @ {h}" for g, a, h in zip(upcoming["game_id"], upcoming["away_team"], upcoming["home_team"])}
opp = pd.concat([arbs.game_opportunities(oddsapi.load_store(), labels),
                 arbs.prop_opportunities(ys.load_store(), labels)], ignore_index=True)
if opp.empty:
    st.info("No arbitrage or middles among the prices on file. They need at least two books quoting the same market "
            "(per-book prices are saved from the next refresh on); SportsGameOdds' free plan returns only a consensus "
            "price for some markets.")
else:
    opp = opp.sort_values(["Type", "Return", "EV / $100 each"], ascending=[True, False, False])
    ui.table(opp, fmt={"Chance both win": "pct1", "Return": "pct1", "EV / $100 each": "smoney"},
             shade={"Return": 0.03, "EV / $100 each": 10}, key="oh_arbs", height=min(600, 36 * len(opp) + 40))
    st.caption("Arbitrage: stake each side so both payouts match (stake ∝ 1 ÷ decimal odds). Middles: both bets win if "
               "the result lands in the window; otherwise one wins and one loses. Prices move fast; confirm at the book.")

# --------------------------------------------------------------------------------- status
st.subheader("Prices on file this week")
gids = set(games["game_id"])


def last(store: dict) -> str:
    """Latest fetch among this week's games that came back with prices."""
    ts = [v.get("fetched_at") for g, v in store.items() if g in gids and v.get("fetched_at")
          and (v.get("rows") or v.get("n_books"))]
    return f"{max(ts)[5:16].replace('T', ' ')} ({len(ts)} games)" if ts else "none yet"


def last_market(store: dict, field: str, value: str) -> str:
    ts = [v.get("fetched_at") for g, v in store.items() if g in gids and v.get("fetched_at")
          and any((r.get(field) or "anytime") == value for r in v.get("rows", []))]
    return f"{max(ts)[5:16].replace('T', ' ')} ({len(ts)} games)" if ts else "none yet"


tds, yds = tdo.load_store(), ys.load_store()
st.dataframe(pd.DataFrame({
    "Market": [MARKETS[m][0] for m in MARKETS],
    "Latest prices (games with prices)": [last(oddsapi.load_store()), last(tot.load_team_store())]
                  + [last_market(tds, "market", m) for m in ("anytime", "first", "2plus")]
                  + [last_market(yds, "stat", m) for m in ("rush", "rec", "pass", "recs", "ints")],
}), hide_index=True, width="stretch")

st.subheader("Data")
ui.data_status()
