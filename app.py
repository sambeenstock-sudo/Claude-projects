"""NFL Elo predictions — Streamlit entrypoint.  Run:  streamlit run app.py"""
import streamlit as st

from nfl_elo import ui

st.set_page_config(page_title="NFL Elo Model", page_icon="🏈", layout="wide")
ui.inject_css()
ui.use_dash_for_blanks()
ui.init_sidebar()


@st.cache_resource
def _cleanup_once() -> int:
    from nfl_elo.data.cache import cleanup_obsolete
    return cleanup_obsolete()


_cleanup_once()

pages = {
    "": [
        st.Page("views/best_bets.py", title="Best bets", icon=":material/star:", default=True),
    ],
    "Games": [
        st.Page("views/this_week.py", title="This week", icon=":material/sports_football:"),
        st.Page("views/model_vs_vegas.py", title="Model vs Vegas", icon=":material/compare_arrows:"),
        st.Page("views/teasers.py", title="Teasers", icon=":material/unfold_more:"),
        st.Page("views/alt_lines.py", title="Alt lines & halves", icon=":material/tune:"),
        st.Page("views/futures.py", title="Season odds", icon=":material/emoji_events:"),
    ],
    "Betting": [
        st.Page("views/bet_tracker.py", title="Bet tracker", icon=":material/receipt_long:"),
        st.Page("views/odds_hub.py", title="Sportsbook odds", icon=":material/download:"),
    ],
    "Totals & props (experimental)": [
        st.Page("views/totals.py", title="Over / under", icon=":material/swap_vert:"),
        st.Page("views/td_scorers.py", title="TD scorers", icon=":material/target:"),
        st.Page("views/td_top_bets.py", title="Top TD bets", icon=":material/military_tech:"),
        st.Page("views/yardage.py", title="Stat props", icon=":material/straighten:"),
        st.Page("views/td_sgp.py", title="SGP builder", icon=":material/extension:"),
        st.Page("views/fantasy.py", title="Fantasy (PPR)", icon=":material/groups:"),
    ],
    "Model & research": [
        st.Page("views/scorecard.py", title="Model scorecard", icon=":material/fact_check:"),
        st.Page("views/power_ratings.py", title="Power ratings", icon=":material/leaderboard:"),
        st.Page("views/team.py", title="Teams", icon=":material/shield:"),
        st.Page("views/team_stats.py", title="Team stats", icon=":material/query_stats:"),
        st.Page("views/injuries.py", title="Injuries", icon=":material/personal_injury:"),
        st.Page("views/backtest.py", title="Backtest", icon=":material/science:"),
        st.Page("views/how_it_works.py", title="How the models work", icon=":material/menu_book:"),
    ],
}
st.navigation(pages, expanded=True).run()
