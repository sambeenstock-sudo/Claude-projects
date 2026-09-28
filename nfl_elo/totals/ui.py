"""Streamlit helpers for the over/under pages."""
from __future__ import annotations

import dataclasses

import pandas as pd
import streamlit as st

from .. import ui as gui
from ..snapshots import lock_table
from ..td.odds import DATA_DIR
from . import backtest as tb
from . import service, weather
from .model import TotalsConfig, TotalsModel

SNAPSHOTS = DATA_DIR / "totals_snapshots.json"


@st.cache_resource(show_spinner="Rating every offense and defense since 1999…", max_entries=4)
def _model(cfg_key: tuple, version: tuple, _cfg: TotalsConfig) -> TotalsModel:
    sched = gui.get_schedule()
    return TotalsModel(_cfg, gui.get_qb_games(int(sched["season"].max()))).run(sched)


def get_totals_model(cfg: TotalsConfig | None = None) -> TotalsModel:
    cfg = cfg or TotalsConfig()
    return _model(cfg.key(), gui.data_version(gui.get_schedule()), cfg)


@st.cache_data(ttl=3600, show_spinner="Fetching kickoff weather forecasts…")
def get_forecasts(game_ids: tuple, _games: pd.DataFrame) -> dict:
    return weather.forecasts(_games)


@st.cache_data(show_spinner="Backtesting the totals model…", max_entries=4)
def get_backtest(cfg_key: tuple, version: tuple, _cfg: TotalsConfig) -> dict:
    sched = gui.get_schedule()
    last = int(sched.loc[sched["completed"], "season"].max())
    test = list(range(2020, last + 1))
    _, df = tb.run(sched, gui.get_qb_games(last), _cfg)
    df = df[df["season"].isin(test)]
    bets = pd.DataFrame([{"min_diff": t, **tb.bet_results(df, t)} for t in (0, 1, 2, 3, 4, 5, 6)])
    return {"test": test, "metrics": tb.metrics(df), "bets": bets, "calibration": tb.calibration(df), "df": df}


def totals_settings(container=None) -> TotalsConfig:
    with (container or st.sidebar.expander("Totals settings", expanded=False)):
        wx = st.toggle("Use weather forecasts", value=True, key="tot_wx",
                       help="Wind, rain and snow lower scoring in outdoor games (measured on past games).")
    return dataclasses.replace(TotalsConfig(), use_weather=wx)


@st.cache_data(ttl=900, max_entries=12, show_spinner="Projecting points for every game…")
def _totals_week_cached(season, week, elo_key, cfg_key, stamp, _elo_cfg, _cfg):
    return _totals_week(_elo_cfg, season, week, _cfg)


def totals_week(elo_cfg, season: int, week: int, cfg: TotalsConfig):
    """Cached per (week, settings, inputs_stamp)."""
    return _totals_week_cached(season, week, elo_cfg.key(), cfg.key(), gui.inputs_stamp(season, week), elo_cfg, cfg)


def _totals_week(elo_cfg, season: int, week: int, cfg: TotalsConfig):
    sched = gui.get_schedule()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    model = get_totals_model(cfg)
    wk, info = gui.week_table(elo_cfg, season, week, use_injuries=False)
    lines = wk[["game_id", "total", "over_odds", "under_odds", "home_spread", "line_source"]]
    fc = get_forecasts(tuple(games["game_id"]), games) if cfg.use_weather else {}
    df, teams = service.week_totals(model, sched, season, week, lines, fc)
    if df.empty:
        return df, teams, info
    teams = service.attach_team_total_odds(teams, season, week, cfg)
    skey = str(abs(hash(cfg.key())) % 10 ** 8)
    gvals = ["total", "home_pts", "away_pts", "p_over", "p_under", "p_push", "vegas_over", "pick", "pick_p", "edge",
             "ev_per_100", "diff", "total_line", "over_odds", "under_odds", "wind", "temp", "wx_wind", "wx_cold",
             "wx_indoor", "wx_rain", "wx_snow", "rain_p", "snow_p", "wx_source"]
    df = lock_table(df.assign(_s=skey), games, ["game_id", "_s"], gvals, SNAPSHOTS)
    tvals = ["proj", "implied", "p_over_implied", "diff", "tt_line", "tt_over_odds", "tt_under_odds", "tt_book",
             "tt_p_over", "tt_fair_over", "tt_pick", "tt_edge", "tt_ev"]
    teams = lock_table(teams.assign(_s=skey), games, ["game_id", "team", "_s"], tvals, SNAPSHOTS)
    info["forecasts"] = len(fc)
    return df, teams, info


def model_points_for_week(season: int, week: int) -> pd.DataFrame:
    """Projected points per game (used by the TD model when there's no Vegas total)."""
    sched = gui.get_schedule()
    model = get_totals_model()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    df, _ = service.week_totals(model, sched, season, week, None, None)
    if df.empty:
        return pd.DataFrame(columns=["game_id", "home_pts", "away_pts"])
    return df[["game_id", "home_pts", "away_pts"]].merge(games[["game_id"]], on="game_id")


def confidence_note(diff: float, bets: pd.DataFrame) -> str:
    """Historical record of the model's lean at this size of disagreement."""
    if diff is None or pd.isna(diff):
        return ""
    d = abs(diff)
    row = bets[bets["min_diff"] <= d].iloc[-1]
    if row["min_diff"] == 0 or pd.isna(row["win_rate"]):
        return "small lean"
    return f"≥{int(row['min_diff'])} pts: {row['win_rate']:.0%} over {int(row['bets'])} past bets"


def wx_text(r) -> str:
    roof = r["roof"].lower() if isinstance(r.get("roof"), str) else ""
    if roof in ("dome", "closed"):
        return "🏟️ indoors"
    parts = []
    if pd.notna(r.get("wind")):
        parts.append(f"💨 {r['wind']:.0f} mph")
    if pd.notna(r.get("temp")):
        parts.append(f"🌡️ {r['temp']:.0f}°F")
    if (r.get("snow_p") or 0) > 0.05:
        parts.append(f"❄️ {r['snow_p']:.0%}")
    elif (r.get("rain_p") or 0) > 0.05:
        parts.append(f"🌧️ {r['rain_p']:.0%}")
    return " · ".join(parts) if parts else ("outdoors, no forecast" if roof else "–")
