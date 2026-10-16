"""NBA betting model web app: `streamlit run app.py` from the nba/ folder (or double-click run_app.bat)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))  # works without installing the package

import streamlit as st  # noqa: E402

st.set_page_config(page_title="NBA model", page_icon=":material/sports_basketball:", layout="wide")

nav = st.navigation(
    {
        "Bets": [
            st.Page("views/today.py", title="Today's picks", icon=":material/star:", default=True),
            st.Page("views/props.py", title="All props", icon=":material/person:"),
            st.Page("views/games.py", title="Games", icon=":material/sports_basketball:"),
            st.Page("views/bets.py", title="My bets", icon=":material/receipt_long:"),
        ],
        "Model": [
            st.Page("views/backtest.py", title="Backtest", icon=":material/insights:"),
            st.Page("views/setup.py", title="Setup & data", icon=":material/settings:"),
        ],
    }
)
nav.run()
