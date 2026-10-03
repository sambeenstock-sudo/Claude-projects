"""NFL + college football Elo predictions — Streamlit entrypoint.  Run:  streamlit run app.py

A switch at the top of the sidebar picks the sport; each sport has its own menu. The Bet tracker and the parlay slip
are shared (college bets are graded from college scores).
"""
import streamlit as st

from nfl_elo import ui

st.set_page_config(page_title="Football Elo Model", page_icon="🏈", layout="wide")
ui.inject_css()
ui.use_dash_for_blanks()


@st.cache_resource
def _cleanup_once() -> int:
    from nfl_elo.data.cache import cleanup_obsolete
    return cleanup_obsolete()


_cleanup_once()

NFL = {
    "": [
        st.Page("views/best_bets.py", title="Best bets", icon=":material/star:", default=True),
    ],
    "Games": [
        st.Page("views/this_week.py", title="This week", icon=":material/sports_football:"),
        st.Page("views/model_vs_vegas.py", title="Model vs Vegas", icon=":material/compare_arrows:"),
        st.Page("views/totals.py", title="Over / under", icon=":material/swap_vert:"),
        st.Page("views/alt_lines.py", title="Alt lines & halves", icon=":material/tune:"),
        st.Page("views/futures.py", title="Season odds", icon=":material/emoji_events:"),
    ],
    "Players": [
        st.Page("views/td_scorers.py", title="TD scorers", icon=":material/target:"),
        st.Page("views/td_top_bets.py", title="Top TD bets", icon=":material/military_tech:"),
        st.Page("views/yardage.py", title="Stat props", icon=":material/straighten:"),
        st.Page("views/fantasy.py", title="Fantasy (PPR)", icon=":material/groups:"),
    ],
    "Betting": [
        st.Page("views/td_sgp.py", title="SGP builder", icon=":material/extension:"),
        st.Page("views/teasers.py", title="Teasers", icon=":material/unfold_more:"),
        TRACKER := st.Page("views/bet_tracker.py", title="Bet tracker", icon=":material/receipt_long:"),
        st.Page("views/odds_hub.py", title="Sportsbook odds", icon=":material/download:"),
    ],
    "Model & research": [
        st.Page("views/scorecard.py", title="Model scorecard", icon=":material/fact_check:"),
        st.Page("views/power_ratings.py", title="Power ratings", icon=":material/leaderboard:"),
        st.Page("views/team_stats.py", title="Team stats", icon=":material/query_stats:"),
        st.Page("views/injuries.py", title="Injuries", icon=":material/personal_injury:"),
        st.Page("views/backtest.py", title="Backtest", icon=":material/science:"),
        st.Page("views/how_it_works.py", title="How the models work", icon=":material/menu_book:"),
    ],
}
CFB = {
    "": [
        st.Page("views/cfb/picks.py", title="Best picks", icon=":material/star:", url_path="cfb"),
    ],
    "Games": [
        st.Page("views/cfb/week.py", title="This week", icon=":material/sports_football:", url_path="cfb_week"),
        st.Page("views/cfb/ratings.py", title="Power ratings", icon=":material/leaderboard:", url_path="cfb_ratings"),
    ],
    "Betting": [TRACKER],  # shared with the NFL side
    "Model & research": [
        st.Page("views/cfb/backtest.py", title="Backtest", icon=":material/science:", url_path="cfb_backtest"),
        st.Page("views/cfb/how.py", title="How the model works", icon=":material/menu_book:", url_path="cfb_how"),
    ],
}
SPORTS = {"NFL": NFL, "College": CFB}

# Every page is registered once (so links and URLs work); the menu shows only the chosen sport's pages. Shared pages
# (the Bet tracker) keep whichever sport you were on.
all_pages = list({p.url_path: p for menu in SPORTS.values() for sec in menu.values() for p in sec}.values())
current = st.navigation(all_pages, position="hidden")
cfb_paths = {p.url_path for sec in CFB.values() for p in sec}
nfl_paths = {p.url_path for sec in NFL.values() for p in sec}
shared = cfb_paths & nfl_paths
if current.url_path in shared:
    page_sport = st.session_state.get("_page_sport", "NFL")
else:
    page_sport = "College" if current.url_path in cfb_paths else "NFL"
if "sport" not in st.session_state or st.session_state.get("_page_sport") != page_sport:
    st.session_state["sport"] = page_sport  # opening a college URL directly switches the menu too
st.session_state["_page_sport"] = page_sport


def _switch():
    st.session_state["_switch_to"] = st.session_state["sport"]


sport = st.sidebar.segmented_control("Sport", list(SPORTS), key="sport", on_change=_switch,
                                     label_visibility="collapsed", width="stretch") or page_sport
if (target := st.session_state.pop("_switch_to", None)) and target != page_sport:
    st.session_state["_page_sport"] = target
    st.switch_page(SPORTS[target][""][0])

for section, pages in SPORTS[sport].items():
    if section:
        st.sidebar.caption(f"**{section}**")
    for p in pages:
        st.sidebar.page_link(p, label=p.title, icon=p.icon)
st.sidebar.divider()
ui.init_sidebar()
current.run()
