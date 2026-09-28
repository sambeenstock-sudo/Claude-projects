import pandas as pd
import streamlit as st

from nfl_elo import ui
from nfl_elo.data import oddsapi
from nfl_elo.td import odds as tdo
from nfl_elo.td import ui as td_ui
from nfl_elo.totals import service as tot
from nfl_elo.yards import service as ys

FREE_CREDITS = 500
TYPICAL_GAMES = 16

sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)
games = sched[(sched["season"] == season) & (sched["week"] == week)]
key = tdo.get_api_key()
n = td_ui.not_started(games)

st.title(f"📥 Sportsbook odds · {season} Week {week}")
st.caption("Every price in the app comes from here: game lines feed This Week, Model vs Vegas, Over / Under and the bet "
           "tracker; props feed the TD, SGP and yardage pages. Only games that haven't kicked off are fetched, and "
           "started games keep the prices they had at kickoff.")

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
}
DEFAULT = ["lines", "anytime", "rush", "rec"]

usage = tdo.last_usage()
c = st.columns(3)
c[0].metric("Games not started", n, help="Only these are fetched")
c[1].metric("Credits left", usage.get("remaining", "–"),
            help=f"As reported by The Odds API on the last fetch ({usage.get('at', 'never')}). "
                 f"The free plan gives {FREE_CREDITS} per month.")
c[2].metric("Credits used this month", usage.get("used", "–"))

with st.expander("🩺 Connection check (free, uses no credits)", expanded="oh_check" in st.session_state):
    if st.button("Test connection to The Odds API"):
        st.session_state["oh_check"] = tdo.check_connection(key)
    if "oh_check" in st.session_state:
        res = st.session_state["oh_check"]
        (st.success if res["ok"] else st.error)(res["message"])
    st.caption("If this fails, run `python -m nfl_elo.td.odds` in the project folder and send the output.")

st.subheader("Refresh")
picked = [m for m, (label, cost, _) in MARKETS.items()
          if st.checkbox(f"{label} · ~{cost(n)} credit{'s' if cost(n) != 1 else ''}", value=m in DEFAULT, key=f"oh_{m}")]
est = sum(MARKETS[m][1](n) for m in picked)
full = sum(MARKETS[m][2] for m in picked)
st.markdown(f"**This refresh: up to ~{est} credits.** With a full {TYPICAL_GAMES}-game slate this selection costs about "
            f"**{full} credits**, so the free plan covers about **{FREE_CREDITS // full if full else '∞'} refreshes a "
            f"month**." if picked else "Pick at least one market.")
st.caption("Props only cost credits for games where books have posted them, so early-week refreshes are cheaper than "
           "the estimate. The real cost of each refresh is shown after it runs.")

if "oh_report" in st.session_state:
    for label, (level, msg) in st.session_state["oh_report"]:
        getattr(st, level)(f"**{label}:** {msg}")

if st.button(f"🔄 Refresh selected odds (~{est} credits)", type="primary", disabled=not picked or n == 0):
    report = []
    jobs = []
    if "lines" in picked:
        jobs.append(("Game lines", lambda: oddsapi.fetch_game_lines(key, games), "game lines"))
    if "team_totals" in picked:
        jobs.append(("Team totals", lambda: tot.fetch_team_totals(key, games), "team totals"))
    td = tuple(m for m in ("anytime", "first", "2plus") if m in picked)
    if td:
        jobs.append(("TD props", lambda: tdo.fetch_week(key, games, markets=td), "TD props"))
    yd = tuple(m for m in ("rush", "rec", "pass") if m in picked)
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
                break  # a rejected key / no credits fails every other market the same way
            except Exception as e:
                report.append((label, ("error", f"Fetch failed. {tdo.explain_error(e)}")))
    report.append(("Total", ("info", f"This refresh used {total_used} credit(s).")))
    st.session_state["oh_report"] = report
    st.rerun()
if n == 0:
    st.info("Every game this week has kicked off. Pick next week in the sidebar to fetch odds for upcoming games.")

# --------------------------------------------------------------------------------- budget
st.subheader("Monthly budget (free plan: 500 credits)")
st.caption(f"Cost of one refresh with a full {TYPICAL_GAMES}-game slate, and how many of those fit in a month.")
plans = [("Game lines only", ["lines"]), ("Lines + anytime TD", ["lines", "anytime"]),
         ("Lines + anytime TD + rushing/receiving yards (default)", DEFAULT),
         ("Lines + all TD markets", ["lines", "anytime", "first", "2plus"]), ("Everything", list(MARKETS))]
st.dataframe(pd.DataFrame([{"What you refresh": name, "Credits per refresh": sum(MARKETS[m][2] for m in ms),
                            "Refreshes per month": FREE_CREDITS // sum(MARKETS[m][2] for m in ms),
                            "Per week (~4.3 weeks)": round(FREE_CREDITS / sum(MARKETS[m][2] for m in ms) / 4.3, 1)}
                           for name, ms in plans]), hide_index=True, width="stretch")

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
                  + [last_market(yds, "stat", m) for m in ("rush", "rec", "pass")],
}), hide_index=True, width="stretch")
