"""Streamlit helpers for the college football pages: cached data and models, the week picker, and bet legs."""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st

from .. import parlay
from .. import ui as gui
from ..snapshots import ET
from . import data as cd
from . import service as svc


@st.cache_data(ttl=3600, show_spinner="Loading college football games and lines…")
def get_data():
    return svc.load_all()


def version(sched: pd.DataFrame) -> tuple:
    done = sched[sched["completed"]]
    return (len(done), int(done["game_id"].iloc[-1]) if len(done) else 0)


def fit_version(sched: pd.DataFrame) -> tuple:
    """Changes once a week's games are all final (models are cheap to rerun, but this keeps reruns rare)."""
    done = sched[sched["completed"]]
    if done.empty:
        return (0, 0)
    s = int(done["season"].max())
    wk = sched[sched["season"] == s].groupby("week_key")["completed"].all()
    full = wk[wk].index
    return (s, int(full.max()) if len(full) else 0, len(done))


@st.cache_resource(show_spinner="Running the college Elo and points models over every FBS game since 2005…",
                   max_entries=2)
def _models(ver: tuple):
    from ..data.cache import cached_pickle
    sched, inputs, adv, lines = get_data()
    return cached_pickle("cfb_models", ver, lambda: svc.build(sched, inputs, adv, lines), code=("cfb",))


def get_models() -> svc.CFBModels:
    sched = get_data()[0]
    return _models(fit_version(sched))


def betting_week(sched: pd.DataFrame, season: int) -> int:
    """The first week of the season with a game that hasn't kicked off (the last week once the season is over)."""
    now = pd.Timestamp(datetime.now(ET))
    s = sched[sched["season"] == season]
    upcoming = s[s["kickoff"] > now]
    return int(upcoming["week_key"].min()) if len(upcoming) else int(s["week_key"].max())


def week_label(sched: pd.DataFrame, season: int, wk: int) -> str:
    s = sched[(sched["season"] == season) & (sched["week_key"] == wk)]
    if len(s) and (s["season_type"] == "postseason").all():
        return "Bowls & playoff" if wk == s["week_key"].max() or len(s) > 3 else f"Postseason {wk}"
    return f"Week {int(s['week'].iloc[0])}" if len(s) else f"Week {wk}"


def week_picker(sched: pd.DataFrame) -> tuple[int, int]:
    seasons = sorted(sched["season"].unique(), reverse=True)
    box = gui._slot("week")
    c1, c2 = box.columns([1, 1.25])
    cur = cd.current_season()
    season = int(c1.selectbox("Season", seasons, index=seasons.index(cur) if cur in seasons else 0, key="cfb_season"))
    weeks = sorted(sched.loc[sched["season"] == season, "week_key"].unique())
    auto = betting_week(sched, season)
    wk = c2.selectbox("Week", weeks, index=weeks.index(auto) if auto in weeks else len(weeks) - 1,
                      format_func=lambda w: week_label(sched, season, w) + (" ·now" if w == auto else ""),
                      key=f"cfb_week_{season}")
    return season, int(wk)


def week(season: int, wk: int, model_weight: float = svc.MODEL_WEIGHT) -> pd.DataFrame:
    """week_table for (season, week), cached until results, lines or kickoffs change."""
    sched = get_data()[0]
    g = sched[(sched["season"] == season) & (sched["week_key"] == wk)]
    started = tuple(bool(x) for x in (g["kickoff"] <= pd.Timestamp(datetime.now(ET))).fillna(True))
    lf = cd.CACHE_DIR / f"cfb_lines_{season}.parquet"
    stamp = (version(sched), started, int(lf.stat().st_mtime) if lf.exists() else 0)
    return _week_cached(season, wk, stamp, model_weight)


@st.cache_data(ttl=900, max_entries=12, show_spinner="Pricing this week's games…")
def _week_cached(season, wk, stamp, model_weight):
    sched, _, _, lines = get_data()
    return svc.week_table(get_models(), sched, lines, season, wk, model_weight=model_weight)


def usage_caption() -> str:
    u = cd.usage()
    return (f"CollegeFootballData: {u['remaining']:,} of 1,000 monthly API calls left (checked "
            f"{u['at'][5:16].replace('T', ' ')})." if u else "")


def refresh_button(key: str = "cfb_refresh") -> None:
    if st.button("Refresh scores & lines now (3 API calls)", icon=":material/refresh:", key=key,
                 help="Downloads the current season's scores, lines and efficiency stats from CollegeFootballData. "
                      f"They also refresh by themselves every {cd.CURRENT_TTL:g} hours."):
        res = cd.refresh_current()
        st.cache_data.clear()
        st.session_state["cfb_refresh_msg"] = ", ".join(f"{k}: {v}" for k, v in res.items())
        st.rerun()
    if msg := st.session_state.pop("cfb_refresh_msg", None):
        st.success(f"Refreshed ({msg}).")


# ----------------------------------------------------------------------------- bets
def game_id_str(gid) -> str:
    return f"cfb_{int(gid)}"


def legs(r, season: int, wk: int) -> dict:
    """Moneyline / spread / total parlay legs for one game row (week_table)."""
    gid = game_id_str(r["game_id"])
    ctx = {"home_team": r["home_team"], "away_team": r["away_team"], "mu_margin": float(r["model_margin"]),
           "mu_total": float(r["model_total"]) if pd.notna(r["model_total"]) else None}
    out = {}
    for team, home in ((r["away_team"], False), (r["home_team"], True)):
        p = r["p_home"] if home else 1 - r["p_home"]
        ml = r["home_ml"] if home else r["away_ml"]
        out[f"{team} ML"] = parlay._base(season, wk, gid, "Moneyline", f"{team} ML", ml, p, selection=team, team=team,
                                         ctx=ctx, sport="cfb")
        if pd.notna(r["home_spread"]):
            line = r["home_spread"] if home else -r["home_spread"]
            pc = r["home_cover_p"] if home else 1 - r["home_cover_p"]
            out[f"{team} {line:+g}"] = parlay._base(season, wk, gid, "Spread", f"{team} {line:+g}", -110.0, pc,
                                                    selection=team, team=team, line=float(line), ctx=ctx, sport="cfb")
    if pd.notna(r["total"]):
        for side, pk in (("Over", "p_over"), ("Under", "p_under")):
            p = r[pk] / max(r["p_over"] + r["p_under"], 1e-9)
            out[f"{side} {r['total']:g}"] = parlay._base(
                season, wk, gid, "Total", f"{r['away_team']}/{r['home_team']} {side} {r['total']:g}", -110.0, p,
                selection=side, side=side, line=float(r["total"]), teams=[r["away_team"], r["home_team"]], ctx=ctx,
                sport="cfb")
    return out


def grading_schedule() -> pd.DataFrame:
    """College games in the bet tracker's schedule format (game_id 'cfb_<id>'), so college bets grade and get CLV."""
    try:
        sched, _, _, lines = get_data()
    except Exception:
        return pd.DataFrame()
    s = sched.merge(lines, on="game_id", how="left")
    out = pd.DataFrame({
        "game_id": s["game_id"].map(game_id_str), "season": s["season"], "week": s["week_key"],
        "gameday": s["gameday"], "gametime": s["kickoff"].dt.strftime("%H:%M"),
        "home_team": s["home_team"], "away_team": s["away_team"], "home_score": s["home_score"],
        "away_score": s["away_score"], "completed": s["completed"],
        "spread_line": -s["home_spread"], "total_line": s["total"], "home_moneyline": s["home_ml"],
        "away_moneyline": s["away_ml"], "home_spread_odds": -110.0, "away_spread_odds": -110.0,
        "over_odds": -110.0, "under_odds": -110.0, "game_type": np.where(s["season_type"] == "postseason", "POST", "REG"),
    })
    return out


def sidebar() -> tuple[pd.DataFrame, int, int]:
    """Sidebar for college pages: season/week picker and the shared parlay slip. Returns (schedule, season, week)."""
    sched = get_data()[0]
    season, wk = week_picker(sched)
    gui.slip_sidebar()
    return sched, season, wk


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def team_style() -> tuple[dict, dict, dict]:
    """team -> color, team -> logo URL, team -> conference (FBS)."""
    try:
        t = cd.teams()
    except Exception:
        return {}, {}, {}
    return (dict(zip(t["team"], t["color"].fillna("#8a94a6"))), dict(zip(t["team"], t["logo"])),
            dict(zip(t["team"], t["conference"])))


def header_html(r, badges=None, pick=None) -> str:
    colors, logos, _ = team_style()
    return gui.game_header_html(_RowView(r), badges, pick, colors=colors, logos=logos)


class _RowView:
    """Attribute access for a week_table row with the fields game_header_html / odds_board_html expect."""

    def __init__(self, r):
        self._r = r

    def __getattr__(self, k):
        r = self._r
        if k == "gametime":
            return None if bool(r.get("tbd")) else r["kickoff"].strftime("%I:%M %p").lstrip("0")
        if k == "gameday":
            return r["gameday"]
        return r.get(k)
