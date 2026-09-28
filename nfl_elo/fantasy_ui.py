"""Streamlit helpers for the fantasy page: cached fit and backtest."""
from __future__ import annotations

import streamlit as st

from . import fantasy as ff
from . import ui as gui

FANTASY_CODE = ("fantasy.py", "yards", "td")


@st.cache_resource(show_spinner="Fitting the fantasy model (first run: about a minute)…", max_entries=2)
def _fit(version: tuple):
    from .data.cache import cached_pickle

    def build():
        s = gui.get_schedule()
        last = int(s.loc[s["completed"], "season"].max())
        train = list(range(2017, last + 1))
        ys = ff.history_frame(s, train)
        return ff.fit_fantasy(ys, train)
    return cached_pickle("fantasy_fit", version, build, code=FANTASY_CODE)


def get_fit() -> ff.FantasyFit:
    return _fit(gui.fit_version(gui.get_schedule()))


@st.cache_resource(show_spinner="Backtesting fantasy projections…", max_entries=2)
def _backtest(version: tuple):
    from .data.cache import cached_pickle

    def build():
        s = gui.get_schedule()
        last = int(s.loc[s["completed"], "season"].max())
        train, test = list(range(2017, last - 2)), list(range(last - 2, last + 1))
        ys = ff.history_frame(s, train)
        fit = ff.fit_fantasy(ys, train)
        return {"train": train, "test": test, "table": ff.evaluate(ys, fit, test)}
    return cached_pickle("fantasy_backtest", version, build, code=FANTASY_CODE)


def get_backtest() -> dict:
    return _backtest(gui.fit_version(gui.get_schedule()))
