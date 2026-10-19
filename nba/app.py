"""NBA betting model web app: `streamlit run app.py` from the nba/ folder (or double-click run_app.bat)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))  # works without installing the package

import streamlit as st  # noqa: E402

APP_VERSION = (
    "2026-10-19b · scorecard, ratings, season odds"  # bump with visible changes, so a stale copy is easy to spot
)

st.set_page_config(page_title="NBA model", page_icon=":material/sports_basketball:", layout="wide")

nav = st.navigation(
    {
        "Bets": [
            st.Page("views/today.py", title="Today's picks", icon=":material/star:", default=True),
            st.Page("views/props.py", title="All props", icon=":material/person:"),
            st.Page("views/games.py", title="Model vs Vegas", icon=":material/sports_basketball:"),
            st.Page("views/bets.py", title="My bets", icon=":material/receipt_long:"),
        ],
        "Model": [
            st.Page("views/scorecard.py", title="Model scorecard", icon=":material/fact_check:"),
            st.Page("views/power_ratings.py", title="Power ratings", icon=":material/leaderboard:"),
            st.Page("views/season_odds.py", title="Season odds", icon=":material/emoji_events:"),
            st.Page("views/backtest.py", title="Backtest", icon=":material/insights:"),
            st.Page("views/setup.py", title="Setup & data", icon=":material/settings:"),
        ],
    }
)
st.sidebar.caption(f"Version {APP_VERSION}")
nav.run()
