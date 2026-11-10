"""NFL Draft Simulator — Streamlit entry point.

Run with:  streamlit run app.py   (from the nfl_draft_sim/ directory)
"""
from __future__ import annotations

import streamlit as st

from ui import board_lab, common, draft_room, setup, standings_view, summary_view

st.set_page_config(page_title="NFL Draft Simulator 2027", page_icon="🏈", layout="wide")

PAGES = {
    "Setup": setup.render,
    "Standings & Order": standings_view.render,
    "Draft Room": draft_room.render,
    "Summary": summary_view.render,
    "Big Board Lab": board_lab.render,
}

if "page" not in st.session_state:
    st.session_state.page = "Setup"
if "nav_target" in st.session_state:
    st.session_state.page = st.session_state.pop("nav_target")

common.inject_css()

with st.sidebar:
    st.title("🏈 2027 Draft Sim")
    st.radio("Navigate", list(PAGES), key="page", label_visibility="collapsed")
    st.divider()
    common.sidebar_status()

world = common.get_world()
PAGES[st.session_state.page](world)
