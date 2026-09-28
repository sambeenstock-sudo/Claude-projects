"""All model explainers on one page; only the chosen one runs (the TD one fits a model on first use)."""
import runpy
from pathlib import Path

import streamlit as st

from nfl_elo import ui

cfg = ui.sidebar_config()
ui.page_header("How the models work", "What each model looks at, how it's fit, and how well it has held up "
               "out of sample.")

HERE = Path(__file__).resolve().parent / "explain"
TOPICS = {
    "Game model (Elo)": "elo.py",
    "Over / under": "totals.py",
    "TD scorers": "td.py",
    "Stat props, fantasy & more": "props.py",
}
pick = st.segmented_control("Model", list(TOPICS), default="Game model (Elo)",
                            key="hiw_pick", label_visibility="collapsed") or "Game model (Elo)"
st.divider()
runpy.run_path(str(HERE / TOPICS[pick]), init_globals={"cfg": cfg}, run_name="__explainer__")
