"""Shared cached yardage model for Streamlit pages."""
from __future__ import annotations

import streamlit as st

from .. import ui as gui
from . import backtest as yb
from . import model as ym


YARDS_CODE = ("yards", "td/data.py", "td/model.py")


@st.cache_resource(show_spinner="Fitting the stat-prop model (first run downloads player stats)…", max_entries=2)
def _fit(fit_ver):
    """Coefficients: refit once per finished week."""
    from ..data.cache import cached_pickle
    s = gui.get_schedule()
    last = int(s.loc[s["completed"], "season"].max())
    return cached_pickle("yards_fit", fit_ver, lambda: ym.fit_model(s, list(range(2017, last + 1)))[0], code=YARDS_CODE)


@st.cache_resource(show_spinner="Updating recent usage for every player…", max_entries=2)
def _frames(version):
    """Per-game usage and efficiency states: rebuilt whenever a result lands (a few seconds)."""
    from ..data.cache import cached_pickle
    return cached_pickle("yards_frames", version, lambda: ym.build_frames(gui.get_schedule()), code=YARDS_CODE)


def get_model():
    s = gui.get_schedule()
    return _fit(gui.fit_version(s)), _frames(gui.data_version(s))


@st.cache_resource(show_spinner="Backtesting the stat-prop model…", max_entries=2)
def _backtest(fit_ver):
    from ..data.cache import cached_pickle

    def build():
        s = gui.get_schedule()
        last = int(s.loc[s["completed"], "season"].max())
        test = list(range(last - 2, last + 1))
        fit, frames = ym.fit_model(s, list(range(2017, last - 2)))
        sc = ym.score(fit, frames)
        return {"test": test, "summary": yb.evaluate(fit, sc, test),
                "cal": {k: yb.pit_calibration(fit, sc, test, k) for k in ym.STATS}}
    return cached_pickle("yards_backtest", fit_ver, build, code=YARDS_CODE)


def get_backtest():
    return _backtest(gui.fit_version(gui.get_schedule()))


@st.cache_data(ttl=900, max_entries=12, show_spinner="Projecting every player's stats…")
def _week_cached(season, week, use_injuries, cfg_key, stamp, _elo_cfg):
    from ..td import data as tdd
    from ..td import ui as td_ui
    from ..totals import ui as tot_ui
    from . import service as ys
    fit, frames = get_model()
    sched = gui.get_schedule()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    rosters = None
    if season == tdd.current_season():
        try:
            rosters = tdd.load_current_rosters(season)
        except Exception:
            rosters = None
    lines = td_ui.game_lines_for_week(_elo_cfg, season, week)
    fc = tot_ui.get_forecasts(tuple(games["game_id"]), games)
    injuries = gui.get_injuries(season)[0] if use_injuries else None
    return ys.week_yards(fit, frames, sched, season, week, injuries, rosters, lines, fc), fc


def week_projections(elo_cfg, season: int, week: int, use_injuries: bool = True):
    """(week_yards rows, weather forecasts), cached per (week, settings, inputs_stamp)."""
    return _week_cached(season, week, use_injuries, elo_cfg.key(), gui.inputs_stamp(season, week), elo_cfg)
