"""NFL Elo predictions — Streamlit entrypoint.  Run:  streamlit run app.py"""
import streamlit as st

st.set_page_config(page_title="NFL Elo Model", page_icon="🏈", layout="wide")

pages = {
    "Games": [
        st.Page("views/this_week.py", title="This Week", icon="🏈", default=True),
        st.Page("views/model_vs_vegas.py", title="Model vs Vegas", icon="💰"),
        st.Page("views/totals.py", title="Over / Under", icon="🔢"),
        st.Page("views/power_ratings.py", title="Power Ratings", icon="📈"),
        st.Page("views/injuries.py", title="Injuries", icon="🩹"),
        st.Page("views/backtest.py", title="Backtest", icon="🧪"),
        st.Page("views/about.py", title="How the model works", icon="📖"),
        st.Page("views/totals_explainer.py", title="Over/under explained", icon="📐"),
    ],
    "My bets": [
        st.Page("views/bet_tracker.py", title="Bet tracker", icon="📒"),
        st.Page("views/odds_hub.py", title="Sportsbook odds", icon="📥"),
    ],
    "Player props": [
        st.Page("views/td_scorers.py", title="TD Scorers", icon="🎯"),
        st.Page("views/td_top_bets.py", title="Top TD Bets", icon="🏆"),
        st.Page("views/td_sgp.py", title="SGP builder", icon="🧩"),
        st.Page("views/yardage.py", title="Stat props (yds, catches, INTs)", icon="📏"),
        st.Page("views/fantasy.py", title="Fantasy points (PPR)", icon="📊"),
        st.Page("views/td_explainer.py", title="TD model explained", icon="📘"),
    ],
}
st.navigation(pages).run()
