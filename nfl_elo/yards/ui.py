"""Shared cached yardage model for Streamlit pages."""
from __future__ import annotations

import streamlit as st

from .. import ui as gui
from . import backtest as yb
from . import model as ym


@st.cache_resource(show_spinner="Fitting the yardage model (first run downloads player stats)…", max_entries=2)
def _fit(version):
    from ..data.cache import cached_pickle
    s = gui.get_schedule()
    last = int(s.loc[s["completed"], "season"].max())
    return cached_pickle("yards_fit", version, lambda: ym.fit_model(s, list(range(2017, last + 1))))


def get_model():
    return _fit(gui.data_version(gui.get_schedule()))


@st.cache_resource(show_spinner="Backtesting the yardage model…", max_entries=2)
def _backtest(version):
    s = gui.get_schedule()
    last = int(s.loc[s["completed"], "season"].max())
    test = list(range(last - 2, last + 1))
    fit, frames = ym.fit_model(s, list(range(2017, last - 2)))
    sc = ym.score(fit, frames)
    return {"test": test, "summary": yb.evaluate(fit, sc, test),
            "cal": {k: yb.pit_calibration(fit, sc, test, k) for k in ym.STATS}}


def get_backtest():
    return _backtest(gui.data_version(gui.get_schedule()))
