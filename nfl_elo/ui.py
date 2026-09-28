"""Shared Streamlit helpers: cached data/model loaders, sidebar controls, chart styling."""
from __future__ import annotations

import dataclasses
from datetime import date, datetime

import numpy as np
import pandas as pd
import streamlit as st

from . import snapshots
from .config import ModelConfig
from .data import espn, nflverse, oddsapi
from .model.injuries import apply_overrides, key_players, load_overrides
from .model.predict import build_model, compare_to_vegas, current_week, predict_games, vegas_lines

# Reference palette (dataviz skill): categorical slots 1-2 and a blue/red diverging pair.
MODEL_COLOR = "#2a78d6"
VEGAS_COLOR = "#eb6834"
POS_COLOR = "#2a78d6"
NEG_COLOR = "#e34948"
TEAM_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
# Meanings used everywhere: green = good for you (positive edge/EV, won), red = bad, amber = caution.
GOOD_COLOR = "#1a9e5c"
BAD_COLOR = "#d64545"
WARN_COLOR = "#d98a00"
MUTED_COLOR = "#8a94a6"


# --------------------------------------------------------------------------- data
@st.cache_data(ttl=3600, show_spinner="Loading nflverse schedules…")
def get_schedule() -> pd.DataFrame:
    return nflverse.load_schedules()


@st.cache_data(ttl=3600, show_spinner="Loading QB game logs…")
def get_qb_games(last_season: int) -> pd.DataFrame:
    return nflverse.load_qb_games(list(range(1999, last_season + 1)), ttl_hours=3.0)


def data_version(sched: pd.DataFrame) -> tuple:
    """Changes whenever a new result lands, so the cached model is rebuilt."""
    done = sched[sched["completed"]]
    return (len(done), str(done["game_id"].iloc[-1]) if len(done) else "")


@st.cache_data(ttl=3 * 3600, show_spinner="Rating every offense and defense by play-by-play efficiency…")
def get_efficiency(version: tuple) -> pd.DataFrame:
    from .model import efficiency
    try:
        return efficiency.team_ratings(get_schedule())
    except Exception:  # no play-by-play available -> Elo runs without it
        return pd.DataFrame(columns=["game_id", "team", "net_pass", "net_rush"])


@st.cache_data(ttl=3 * 3600, show_spinner="Rebuilding past injury reports (first run only, about 30 seconds)…")
def get_injury_history(version: tuple) -> pd.DataFrame:
    from .model import injury_history
    try:
        return injury_history.history(get_schedule())
    except Exception:
        return pd.DataFrame()


@st.cache_resource(show_spinner="Running the Elo model over every game since 1999 (the very first run downloads ~20 seasons of data and takes 1–3 minutes; after that it takes seconds)…", max_entries=4)
def _build_model(cfg_key: tuple, version: tuple, _cfg: ModelConfig):
    sched = get_schedule()
    return build_model(_cfg, sched, get_qb_games(int(sched["season"].max())), get_efficiency(version),
                       get_injury_history(version))


def get_model(cfg: ModelConfig):
    return _build_model(cfg.key(), data_version(get_schedule()), cfg)


def refresh_data() -> None:
    """Drop every cached download so the next run fetches fresh results, lines and injuries."""
    from .data.cache import CACHE_DIR

    if CACHE_DIR.exists():
        for f in CACHE_DIR.iterdir():
            f.unlink(missing_ok=True)
    st.cache_data.clear()
    st.cache_resource.clear()


@st.cache_data(ttl=1800, show_spinner="Fetching ESPN lines…")
def get_espn_lines(season: int, week: int, seasontype: int) -> tuple[pd.DataFrame | None, str | None]:
    try:
        return espn.fetch_week_lines(season, week, seasontype), None
    except Exception as e:  # network blocked, endpoint changed, ...
        return None, f"{type(e).__name__}: {e}"


@st.cache_data(ttl=1800, show_spinner="Fetching injury reports…")
def get_auto_injuries(season: int) -> tuple[pd.DataFrame, str]:
    """ESPN injuries, falling back to the latest official report on nflverse."""
    try:
        df = espn.fetch_injuries()
        if not df.empty:
            return df, "ESPN"
    except Exception:
        pass
    rep = nflverse.load_injury_reports(season)
    rep = rep[rep["week"] == rep["week"].max()]
    df = pd.DataFrame({
        "team": rep["team"], "player": rep["full_name"], "position": rep["position"],
        "status": rep["report_status"], "detail": rep["report_primary_injury"],
        "source": "NFL report",
    }).dropna(subset=["status"])
    return df.reset_index(drop=True), f"nflverse official report (week {int(rep['week'].max())})"


@st.cache_data(ttl=12 * 3600, show_spinner="Loading snap counts…")
def get_snaps(season: int) -> pd.DataFrame:
    return nflverse.load_snap_counts([season - 1, season])


def get_injuries(season: int) -> tuple[pd.DataFrame, str]:
    auto, src = get_auto_injuries(season)
    return apply_overrides(auto, load_overrides()), src


def get_keys(season: int, week: int) -> pd.DataFrame:
    try:
        return key_players(get_snaps(season), season, before_week=week)
    except Exception:
        return pd.DataFrame(columns=["team", "player", "position", "share", "games", "name_key"])


# ----------------------------------------------------------------------- controls
TUNABLES = [
    # (field, label, min, max, step, help)
    ("k", "K-factor (in-season)", 5.0, 60.0, 1.0, "How fast ratings react to each result."),
    ("prior_games", "Prior strength (games)", 0.0, 16.0, 0.5,
     "Weight on the preseason prior = this / (this + games played)."),
    ("regress_to_mean", "Offseason regression", 0.0, 1.0, 0.05,
     "Share of last season's rating pulled back to the league mean."),
    ("record_weight", "Weight of last season's record", 0.0, 1.0, 0.05,
     "How much of the preseason prior comes from last season's (regressed) win %."),
    ("hfa", "Home-field advantage (Elo)", 0.0, 100.0, 1.0, "25 Elo ≈ 1 point."),
    ("travel_per_1000mi", "Travel penalty per 1000 mi", 0.0, 20.0, 0.5, None),
    ("bye_bonus", "Off-bye bonus", 0.0, 60.0, 1.0, None),
    ("short_week_penalty", "Short-week penalty", 0.0, 40.0, 1.0, None),
    ("rest_per_day", "Rest advantage per day", 0.0, 10.0, 0.5, "Capped at 3 days."),
    ("eff_pass_w", "Passing efficiency weight", 0.0, 300.0, 5.0,
     "Elo points per EPA/play of net passing advantage (offense minus opponent's pass defense)."),
    ("qb_scale", "QB value scale", 0.0, 40.0, 1.0,
     "Elo per EPA/game difference between today's starter and the team's usual QB."),
    ("injury_scale", "Non-QB injury scale", 0.0, 6.0, 0.1,
     "Multiplier on position-based penalties (fit on past injury reports: 3.0)."),
    ("qb_injury_min_penalty", "Min. penalty: starting QB out", 0.0, 150.0, 5.0, None),
]


def _slot(name: str):
    """A sidebar area created in a fixed order by ``sidebar_config`` (week pickers, settings, parlay slip), so
    every page's sidebar reads the same top to bottom whatever order the page calls things in."""
    slots = st.session_state.get("_sb_slots") or {}
    return slots.get(name, st.sidebar)


def init_sidebar() -> None:
    """Called by app.py on every run, before the page: fixes the order of the sidebar areas."""
    st.session_state["_sb_slots"] = {"week": st.sidebar.container(), "settings": st.sidebar.container(),
                                     "slip": st.sidebar.container()}


def sidebar_config() -> ModelConfig:
    """Sets up the sidebar (week picker, model settings, parlay slip) and returns the Elo settings."""
    default = ModelConfig()
    if "cfg" not in st.session_state:
        st.session_state.cfg = default
    cfg: ModelConfig = st.session_state.cfg
    with _slot("settings").popover("Model settings", icon=":material/tune:", use_container_width=True):
        st.caption("Elo model assumptions. Changes apply to every page.")
        vals = {}
        for f, label, lo, hi, step, help_ in TUNABLES:
            vals[f] = st.slider(label, lo, hi, float(getattr(cfg, f)), step, help=help_, key=f"cfg_{f}")
        if st.button("Reset to defaults"):
            for f, *_ in TUNABLES:
                st.session_state.pop(f"cfg_{f}", None)
            st.session_state.cfg = default
            st.rerun()
    cfg = dataclasses.replace(cfg, **vals)
    st.session_state.cfg = cfg
    slip_sidebar()
    return cfg


def data_status(container=None) -> None:
    """'Results through ...' caption and the button that re-downloads everything (on the Sportsbook odds page)."""
    c = container or st
    done = get_schedule().query("completed")
    if len(done):
        last = done.iloc[-1]
        c.caption(f"Results through **{last['season']} week {last['week']}** "
                  f"({pd.Timestamp(last['gameday']):%a %b %d}: {last['away_team']} @ {last['home_team']}). "
                  "Scores, lines and injuries refresh by themselves every 1–3 hours.")
    if c.button("Refresh all data now", icon=":material/refresh:",
                help="Re-download scores, lines and injuries now instead of waiting for the automatic refresh."):
        refresh_data()
        st.rerun()


# ------------------------------------------------------------------ parlay slip (shared by every page)
def slip() -> list:
    if "slip" not in st.session_state:
        st.session_state.slip = []
    return st.session_state.slip


def add_to_slip(leg: dict) -> None:
    s = slip()
    if any(l.get("label") == leg.get("label") and l.get("game_id") == leg.get("game_id") for l in s):
        st.session_state["slip_msg"] = f"Already on your parlay slip: {leg['label']}"
        return
    s.append(leg)
    st.session_state["slip_msg"] = f"Added to parlay slip: {leg['label']}"


def slip_prices(legs: list) -> dict:
    """Vegas (legs multiplied, the way books price parlays) and model (with same-game correlation) prices."""
    from . import parlay
    from .odds import prob_to_american

    res = parlay.price(legs)
    book = parlay.book_parlay_odds(legs)
    j = res.get("joint")
    return {"book_odds": book, "model_prob": j, "model_odds": prob_to_american(j) if j and 0 < j < 1 else None,
            "independent": res.get("independent"), "games": res.get("games", []), "note": res.get("note")}


def slip_sidebar() -> None:
    if msg := st.session_state.pop("slip_msg", None):
        st.toast(msg, icon="🧾")
    legs = slip()
    if not legs:
        return
    with _slot("slip").container(border=True):
        st.markdown(f"**🧾 Parlay slip · {len(legs)} leg{'s' if len(legs) != 1 else ''}**")
        for i, l in enumerate(list(legs)):
            c1, c2 = st.columns([5, 1])
            odds = l.get("vegas_odds")
            c1.caption(f"{l['label']}" + (f" ({odds:+.0f})" if odds else ""))
            if c2.button("", icon=":material/close:", key=f"slip_rm_{i}_{l['label']}", help="Remove this leg"):
                legs.pop(i)
                st.rerun()
        if len(legs) >= 2:
            pr = slip_prices(legs)
            v = f"{pr['book_odds']:+.0f}" if pr["book_odds"] else "–"
            m = f"{pr['model_odds']:+.0f}" if pr["model_odds"] else "–"
            st.markdown(f"Vegas **{v}** · Model fair **{m}**")
            corr = [g for g in pr["games"] if g["legs"] > 1 and not g["impossible"]]
            if any(g["impossible"] for g in pr["games"]):
                st.caption("⚠️ " + next(g["impossible"] for g in pr["games"] if g["impossible"]))
            elif corr:
                st.caption("Same-game legs priced with correlation (×" +
                           ", ×".join(f"{g['lift']:.2f}" for g in corr) + ").")
        st.page_link("views/bet_tracker.py", label="Place it in the Bet tracker →", icon="📒")
        if st.button("Clear slip", key="slip_clear"):
            legs.clear()
            st.rerun()


def betting_week(sched: pd.DataFrame, season: int, share: float = 0.75) -> int:
    """The week to bet on: the current week until ``share`` of its games have kicked off, then the next one.

    ``current_week`` waits for nflverse to post every final score (often the Tuesday after Monday night),
    which is too late for props: books post next week's props while that week is still "current".
    """
    cw = current_week(sched, season)
    g = sched[(sched["season"] == season) & (sched["week"] == cw)]
    weeks = sorted(sched.loc[sched["season"] == season, "week"].unique())
    started = (snapshots.kickoff_times(g) <= datetime.now(snapshots.ET)).mean() if len(g) else 0
    later = [w for w in weeks if w > cw]
    return int(later[0]) if started >= share and later else int(cw)


def season_week_picker(sched: pd.DataFrame, upcoming: bool = False) -> tuple[int, int]:
    """Sidebar season/week pickers. A week you pick is remembered across pages for this session.

    ``upcoming=True`` (betting pages) defaults to ``betting_week`` instead of the current week.
    """
    seasons = sorted(sched["season"].unique(), reverse=True)
    today = pd.Timestamp(date.today())
    live = sched[sched["gameday"] >= today - pd.Timedelta(days=200)]
    default_season = int(live["season"].min()) if not live.empty else int(seasons[0])
    box = _slot("week")
    c1, c2 = box.columns([1, 1.25])
    season = c1.selectbox("Season", seasons, index=seasons.index(default_season))
    weeks = sorted(sched.loc[sched["season"] == season, "week"].unique())
    cw = current_week(sched, season)
    auto = betting_week(sched, season) if upcoming else cw
    pref = st.session_state.get("_week_pref")
    default = pref[1] if pref and pref[0] == season and pref[1] in weeks else auto
    week = c2.selectbox("Week", weeks, index=weeks.index(default) if default in weeks else len(weeks) - 1,
                                format_func=lambda w: f"Week {w}" + (" ·now" if w == cw else ""))
    if week != default:
        st.session_state["_week_pref"] = (int(season), int(week))
    return int(season), int(week)


# ------------------------------------------------------------------ predictions
def week_table(cfg: ModelConfig, season: int, week: int, use_injuries: bool = True) -> tuple[pd.DataFrame, dict]:
    """Predictions + Vegas comparison for a week, plus provenance info."""
    sched = get_schedule()
    model = get_model(cfg)
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    info = {}
    injuries = keys = None
    if use_injuries and (~games["completed"]).any():
        injuries, info["injury_source"] = get_injuries(season)
        keys = get_keys(season, week)
    preds = predict_games(model, games, injuries, keys)

    # Only ask ESPN when something hasn't kicked off; started games are locked (see snapshots.py).
    not_started = (snapshots.kickoff_times(games) > datetime.now(snapshots.ET)).fillna(False)
    espn_df, err = None, None
    if not_started.any():
        seasontype = 2 if (games["game_type"] == "REG").all() else 3
        espn_week = week if seasontype == 2 else {19: 1, 20: 2, 21: 3, 22: 5}.get(week, week - 18)
        espn_df, err = get_espn_lines(season, espn_week, seasontype)
    info["espn_error"] = err
    lines = vegas_lines(games, espn_df, oddsapi.stored_lines(games))
    closing = vegas_lines(games, None)
    preds, lines = snapshots.freeze(games, preds, lines, closing,
                                    snapshots.settings_key(cfg.key(), use_injuries))
    return compare_to_vegas(preds, lines, cfg), info


def pct(x) -> str:
    return "–" if pd.isna(x) else f"{x:.0%}"


def signed(x, digits: int = 1) -> str:
    return "–" if pd.isna(x) else f"{x:+.{digits}f}"


def style_fig(fig, height: int = 380):
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=10, r=10, t=30, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hoverlabel=dict(font_size=13),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor="rgba(128,128,128,0.4)")
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.15)", zeroline=False)
    return fig


# ------------------------------------------------------------------ game odds board
ODDS_BOARD_CSS = f"""
<style>
.ob {{display:grid; grid-template-columns:auto minmax(0,1fr) minmax(0,1fr) auto; gap:6px 12px;
      align-items:center; font-size:.92rem; margin:2px 0 4px 0;}}
.ob .hd {{font-size:.7rem; letter-spacing:.05em; text-transform:uppercase; opacity:.6; white-space:nowrap;}}
.ob .hd.m {{color:{MODEL_COLOR}; opacity:.95;}} .ob .hd.v {{color:{VEGAS_COLOR}; opacity:.95;}}
.ob .tm {{font-weight:700; font-size:1rem; white-space:nowrap;}}
.ob .tm small {{font-weight:500; opacity:.55; font-size:.7rem; margin-left:4px;}}
.ob .cell {{display:flex; align-items:center; gap:8px;}}
.ob .bar {{position:relative; flex:1; min-width:44px; height:24px; border-radius:6px; background:rgba(128,128,128,.13); overflow:hidden;}}
.ob .fill {{position:absolute; inset:0 auto 0 0; border-radius:6px;}}
.ob .fill.m {{background:{MODEL_COLOR}33; border-right:3px solid {MODEL_COLOR};}}
.ob .fill.v {{background:{VEGAS_COLOR}33; border-right:3px solid {VEGAS_COLOR};}}
.ob .pct {{position:relative; padding-left:8px; line-height:24px; font-weight:600;}}
.ob .ml {{min-width:48px; text-align:right; font-variant-numeric:tabular-nums; font-weight:600;}}
.ob .fav {{font-weight:800;}}
.ob .sp {{font-variant-numeric:tabular-nums; white-space:nowrap;}}
.ob .sp .m {{color:{MODEL_COLOR}; font-weight:700;}} .ob .sp .v {{color:{VEGAS_COLOR}; font-weight:700;}}
.ob .na {{opacity:.45;}}
</style>
"""


def _ml(p) -> str:
    from .odds import prob_to_american
    if p is None or pd.isna(p) or not 0 < p < 1:
        return "–"
    return f"{prob_to_american(p):+.0f}"


def _odds(x) -> str:
    return "–" if x is None or pd.isna(x) else f"{x:+.0f}"


def _spread(x) -> str:
    if x is None or pd.isna(x):
        return "–"
    return "PK" if abs(x) < 0.05 else f"{x:+.1f}"


def odds_board_html(r) -> str:
    """Both teams' win % and moneylines, model (fair price) vs Vegas (no-vig % and the book's moneyline),
    plus each side's spread. ``r`` is a row of ``week_table``."""
    rows = [(r.away_team, "away", 1 - r.p_home,
             None if pd.isna(r.vegas_p_home) else 1 - r.vegas_p_home, r.away_ml,
             r.model_margin, None if pd.isna(r.home_spread) else -r.home_spread),
            (r.home_team, "home", r.p_home, r.vegas_p_home, r.home_ml,
             -r.model_margin, r.home_spread)]
    html = ['<div class="ob">', '<div class="hd">Team</div>', '<div class="hd m" title="Model win % and fair moneyline">'
            'Model % · ML</div>', '<div class="hd v" title="Vegas no-vig win % and the book\'s moneyline">Vegas % · ML</div>',
            '<div class="hd" title="Spread for this team: model / Vegas">Spread</div>']
    for team, side, mp, vp, vml, m_sp, v_sp in rows:
        m_fav = "fav" if mp >= 0.5 else ""
        v_fav = "fav" if vp is not None and vp >= 0.5 else ""
        html.append(f'<div class="tm">{team}<small>{side}</small></div>')
        html.append(f'<div class="cell"><div class="bar"><div class="fill m" style="width:{mp * 100:.1f}%"></div>'
                    f'<span class="pct {m_fav}">{mp:.0%}</span></div><span class="ml {m_fav}">{_ml(mp)}</span></div>')
        if vp is None:
            html.append('<div class="cell na">no line yet</div>')
        else:
            html.append(f'<div class="cell"><div class="bar"><div class="fill v" style="width:{vp * 100:.1f}%"></div>'
                        f'<span class="pct {v_fav}">{vp:.0%}</span></div><span class="ml {v_fav}">{_odds(vml)}</span></div>')
        html.append(f'<div class="sp"><span class="m">{_spread(m_sp)}</span> / <span class="v">{_spread(v_sp)}</span></div>')
    html.append("</div>")
    return "".join(html)


def week_game_legs(cfg: ModelConfig, season: int, week: int, df: pd.DataFrame) -> dict:
    """game_id -> {name: leg} for moneyline, spread and total bets on every game in ``df`` (a week_table)."""
    from . import bets, parlay
    from .totals import ui as tot_ui

    try:
        tdf, _, _ = tot_ui.totals_week(cfg, season, week, tot_ui.TotalsConfig())
        tmap = tdf.set_index("game_id")
    except Exception:
        tmap = None
    out = {}
    for _, w in df.iterrows():
        t = tmap.loc[w["game_id"]] if tmap is not None and w["game_id"] in tmap.index else None
        w = w.copy()
        w["season"], w["week"] = season, week
        out[w["game_id"]] = parlay.game_legs(w, t, bets.spread_model_prob)
    return out


def parlay_popover(container, legs: dict, key: str, label: str = "➕ Add to parlay") -> None:
    """A popover listing bets (name -> leg); clicking one adds it to the shared parlay slip."""
    if not legs:
        return
    with container.popover(label, use_container_width=True):
        for name, leg in legs.items():
            p, o = leg.get("model_prob"), leg.get("vegas_odds")
            text = name + (f"  ·  {o:+.0f}" if o else "") + (f"  ·  model {p:.0%}" if p else "")
            if st.button(text, key=f"{key}_{name}", use_container_width=True):
                add_to_slip(leg)
                st.rerun()

# ------------------------------------------------------------------ design system
# Team primary colors (for thin accent strips) and ESPN logo slugs.
TEAM_PRIMARY = {
    "ARI": "#97233F", "ATL": "#A71930", "BAL": "#241773", "BUF": "#00338D", "CAR": "#0085CA", "CHI": "#C83803",
    "CIN": "#FB4F14", "CLE": "#FF3C00", "DAL": "#003594", "DEN": "#FB4F14", "DET": "#0076B6", "GB": "#203731",
    "HOU": "#A71930", "IND": "#002C5F", "JAX": "#006778", "KC": "#E31837", "LA": "#003594", "LAC": "#0080C6",
    "LV": "#A5ACAF", "MIA": "#008E97", "MIN": "#4F2683", "NE": "#C60C30", "NO": "#D3BC8D", "NYG": "#0B2265",
    "NYJ": "#125740", "PHI": "#004C54", "PIT": "#FFB612", "SEA": "#69BE28", "SF": "#AA0000", "TB": "#D50A0A",
    "TEN": "#4B92DB", "WAS": "#5A1414",
}
_ESPN_SLUG = {"LA": "lar", "WAS": "wsh"}


def team_color(team: str) -> str:
    return TEAM_PRIMARY.get(str(team), MUTED_COLOR)


def logo_url(team: str) -> str:
    t = str(team)
    return f"https://a.espncdn.com/i/teamlogos/nfl/500/{_ESPN_SLUG.get(t, t.lower())}.png"


GLOBAL_CSS = f"""
<style>
/* tighter page top and calmer headings */
.block-container {{padding-top: 2.2rem; padding-bottom: 3rem;}}
h1 {{font-size: 2.0rem !important; letter-spacing: -.01em;}}
h2, h3 {{letter-spacing: -.005em;}}
/* chips: small rounded labels whose color always means the same thing */
.chip {{display:inline-flex; align-items:center; gap:4px; padding:1px 9px; margin:0 4px 3px 0; border-radius:999px;
       font-size:.74rem; font-weight:600; line-height:1.55; white-space:nowrap; border:1px solid transparent;}}
.chip.good {{background:{GOOD_COLOR}1f; color:{GOOD_COLOR}; border-color:{GOOD_COLOR}55;}}
.chip.bad {{background:{BAD_COLOR}1c; color:{BAD_COLOR}; border-color:{BAD_COLOR}55;}}
.chip.warn {{background:{WARN_COLOR}1f; color:{WARN_COLOR}; border-color:{WARN_COLOR}55;}}
.chip.info {{background:{MODEL_COLOR}1a; color:{MODEL_COLOR}; border-color:{MODEL_COLOR}55;}}
.chip.vegas {{background:{VEGAS_COLOR}1a; color:{VEGAS_COLOR}; border-color:{VEGAS_COLOR}55;}}
.chip.muted {{background:rgba(128,128,128,.12); color:inherit; opacity:.8; border-color:rgba(128,128,128,.3);}}
/* game header: logos, team color strips, kickoff and badges */
.gh {{display:flex; align-items:center; flex-wrap:wrap; gap:6px 14px;}}
.gh .teams {{display:flex; align-items:center; gap:8px; font-weight:750; font-size:1.12rem;}}
.gh .tm {{display:inline-flex; align-items:center; gap:6px; padding-left:7px; border-left:4px solid var(--tc);}}
.gh .lg {{width:28px; height:28px; background-size:contain; background-repeat:no-repeat; background-position:center;}}
.gh .at {{opacity:.5; font-weight:500; font-size:.9rem;}}
.gh .meta {{font-size:.82rem; opacity:.72;}}
.gh .pick {{margin-left:auto;}}
.muted-note {{font-size:.82rem; opacity:.7;}}
/* metric cards */
.mc-grid {{display:grid; grid-template-columns:repeat(auto-fit, minmax(190px, 1fr)); gap:12px; margin:4px 0 16px;}}
.mc {{border:1px solid rgba(128,128,128,.28); border-radius:12px; padding:12px 16px; background:rgba(128,128,128,.04);}}
.mc .l {{font-size:.78rem; text-transform:uppercase; letter-spacing:.04em; opacity:.68;}}
.mc .v {{font-size:1.7rem; font-weight:750; line-height:1.2; margin-top:2px;}}
.mc .s {{font-size:.8rem; opacity:.72; margin-top:2px;}}
.pos {{color:{GOOD_COLOR};}} .neg {{color:{BAD_COLOR};}}
/* bet cards on Best bets */
.bb {{border:1px solid rgba(128,128,128,.28); border-left:4px solid var(--tc, {MODEL_COLOR}); border-radius:10px;
      padding:10px 14px; margin-bottom:6px;}}
.bb .t {{font-weight:700; font-size:1rem;}}
.bb .g {{font-size:.8rem; opacity:.7;}}
.bb .n {{display:flex; gap:14px; flex-wrap:wrap; margin-top:4px; font-size:.86rem; font-variant-numeric:tabular-nums;}}
.bb .n b.m {{color:{MODEL_COLOR};}} .bb .n b.v {{color:{VEGAS_COLOR};}}
</style>
"""


def inject_css() -> None:
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


def use_dash_for_blanks() -> None:
    """Make every st.dataframe / st.data_editor show '—' instead of 'None' for missing values (app-wide default;
    a page can still pass its own ``placeholder``)."""
    from streamlit.delta_generator import DeltaGenerator

    for name in ("dataframe", "data_editor"):
        orig = getattr(DeltaGenerator, name)
        if getattr(orig, "_dash", False):
            continue

        def wrapped(self, *a, _orig=orig, **k):
            k.setdefault("placeholder", NA)
            return _orig(self, *a, **k)

        wrapped._dash = True
        setattr(DeltaGenerator, name, wrapped)
        setattr(st, name, getattr(st._main, name))


def chip(text: str, kind: str = "muted", title: str | None = None) -> str:
    """Small colored label. kinds: good, bad, warn, info (model blue), vegas (orange), muted."""
    t = f' title="{title}"' if title else ""
    return f'<span class="chip {kind}"{t}>{text}</span>'


STATUS_KIND = {"out": "bad", "ir": "bad", "doubtful": "warn", "questionable": "warn", "suspended": "bad"}


def status_chip(status) -> str:
    if not isinstance(status, str) or not status.strip():
        return ""
    return chip(status, STATUS_KIND.get(status.strip().lower(), "muted"))


def edge_chip(edge, label: str | None = None) -> str:
    if edge is None or pd.isna(edge):
        return chip("no line", "muted")
    kind = "good" if edge >= 0.02 else "bad" if edge < 0 else "muted"
    return chip(f"{label + ' ' if label else ''}{edge:+.1%}", kind)


def page_header(title: str, sub: str | None = None, how: str | None = None, settings: bool = False):
    """Title row used by every page: title + one-line subtitle on the left; on the right an optional
    '⚙ Settings' popover (returned, for the page's own options) and an 'How it works' popover."""
    inject_css()
    n = int(settings) + int(bool(how))
    if n == 0:
        st.title(title)
        if sub:
            st.caption(sub)
        return None
    cols = st.columns([5] + [1.45] * n, vertical_alignment="center")
    cols[0].title(title)
    if sub:
        cols[0].caption(sub)
    pop = None
    i = 1
    if settings:
        pop = cols[i].popover("Settings", icon=":material/settings:", use_container_width=True)
        i += 1
    if how:
        with cols[i].popover("How it works", icon=":material/info:", use_container_width=True):
            st.markdown(how)
    return pop


def metric_cards(items: list[tuple]) -> None:
    """Row of metric cards. items: (label, value, sub[, css class for value])."""
    html = ['<div class="mc-grid">']
    for it in items:
        label, value, sub = it[0], it[1], it[2] if len(it) > 2 else ""
        klass = it[3] if len(it) > 3 else ""
        html.append(f'<div class="mc"><div class="l">{label}</div><div class="v {klass}">{value}</div>'
                    + (f'<div class="s">{sub}</div>' if sub else "") + "</div>")
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


# ------------------------------------------------------------------ tables
NA = "—"
_FMT = {
    "pct": lambda v: f"{v:.0%}", "pct1": lambda v: f"{v:.1%}", "spct": lambda v: f"{v:+.1%}",
    "money": lambda v: f"${v:,.2f}", "smoney": lambda v: f"{'+' if v > 0 else '−' if v < 0 else ''}${abs(v):,.2f}",
    "odds": lambda v: f"{v:+.0f}", "f0": lambda v: f"{v:.0f}", "f1": lambda v: f"{v:.1f}", "f2": lambda v: f"{v:.2f}",
    "f3": lambda v: f"{v:.3f}", "sf1": lambda v: f"{v:+.1f}", "sf2": lambda v: f"{v:+.2f}", "sf3": lambda v: f"{v:+.3f}",
    "int": lambda v: f"{v:.0f}", "x": lambda v: f"{v:.2f}×",
}


def _shade(v, scale: float):
    if v is None or not isinstance(v, (int, float, np.floating, np.integer)) or pd.isna(v) or v == 0:
        return ""
    a = min(abs(float(v)) / scale, 1.0)
    if v > 0:
        return f"background-color: rgba(26,158,92,{0.08 + 0.32 * a:.2f}); font-weight: 600"
    return f"background-color: rgba(214,69,69,{0.05 + 0.22 * a:.2f})"


def styled(df: pd.DataFrame, fmt: dict, shade: dict | None = None):
    """A Styler: number formats per column (see _FMT), '—' for missing values, and green/red shading on
    ``shade`` columns ({column: value that gets full color}). Positive = green, negative = red."""
    fmts = {c: (lambda f: (lambda v: NA if v is None or (isinstance(v, float) and np.isnan(v)) else f(v)))(_FMT[k])
            for c, k in fmt.items() if c in df.columns}
    sty = df.style.format(na_rep=NA).format(fmts, na_rep=NA)
    for c, scale in (shade or {}).items():
        if c in df.columns:
            sty = sty.map(lambda v, s=scale: _shade(v, s), subset=[c])
    return sty


def table(df: pd.DataFrame, fmt: dict | None = None, shade: dict | None = None, core: list | None = None,
          key: str | None = None, select: bool = False, height: int | None = None, column_config: dict | None = None,
          toggle_label: str = "All columns"):
    """Standard table: formatted, '—' for blanks, edge/EV shading, and (when ``core`` is given) only the core
    columns until the 'All columns' switch is on. ``select=True`` makes rows clickable; returns the selected
    row position (or None)."""
    order = None
    if core and key:
        extra = [c for c in df.columns if c not in core]
        if extra:
            show_all = st.toggle(toggle_label, key=f"{key}_all", help="Show: " + ", ".join(map(str, extra)))
            order = None if show_all else [c for c in core if c in df.columns]
    kw = dict(hide_index=True, width="stretch", column_order=order, column_config=column_config or {}, placeholder=NA)
    if height:
        kw["height"] = height
    data = styled(df.reset_index(drop=True), fmt or {}, shade)
    if select and key:
        ev = st.dataframe(data, key=key, on_select="rerun", selection_mode="single-row", **kw)
        rows = ev.selection.rows if ev and hasattr(ev, "selection") else []
        return rows[0] if rows else None
    st.dataframe(data, key=key, **kw) if key else st.dataframe(data, **kw)
    return None


# ------------------------------------------------------------------ game header + badges
def game_badges(r, sched_row=None, wx: dict | None = None, inj_note: str | None = None) -> list[str]:
    """Chips for rest, travel, weather, QB/injury news and model confidence on a week_table row."""
    out = []
    if sched_row is not None:
        for team, rest in ((r.away_team, sched_row.get("away_rest")), (r.home_team, sched_row.get("home_rest"))):
            if pd.notna(rest) and rest >= 13:
                out.append(chip(f"{team} off bye", "good", f"{int(rest)} days rest"))
            elif pd.notna(rest) and rest <= 5:
                out.append(chip(f"{team} short week", "warn", f"{int(rest)} days rest"))
    trav = getattr(r, "adj_travel", 0) or 0
    if abs(trav) >= 12:
        out.append(chip("long trip", "muted", f"travel/time zones worth {trav:+.0f} Elo to the home team"))
    if wx:
        if wx.get("indoor"):
            out.append(chip("dome", "muted"))
        else:
            w, t = wx.get("wind"), wx.get("temp")
            if w is not None and w >= 15:
                out.append(chip(f"wind {w:.0f} mph", "warn", "Wind above ~15 mph lowers passing and scoring"))
            if t is not None and t <= 32:
                out.append(chip(f"{t:.0f}°F", "info"))
            if (wx.get("snow_p") or 0) >= 0.3:
                out.append(chip(f"snow {wx['snow_p']:.0%}", "warn"))
            elif (wx.get("rain_p") or 0) >= 0.4:
                out.append(chip(f"rain {wx['rain_p']:.0%}", "warn"))
    if isinstance(getattr(r, "qb_injury_note", None), str) and r.qb_injury_note:
        out.append(chip("QB news", "bad", r.qb_injury_note))
    inj = getattr(r, "adj_injuries", 0) or 0
    if abs(inj) >= 15:
        hurt = r.home_team if inj < 0 else r.away_team
        out.append(chip(f"{hurt} injuries {abs(inj) / 25:.1f} pts", "warn", inj_note or "Key players out or limited"))
    conf, why = confidence(r)
    out.append(chip(f"{conf} confidence", {"High": "good", "Medium": "muted", "Low": "warn"}[conf], "; ".join(why)))
    return out


def confidence(r) -> tuple[str, list[str]]:
    """How much weight a model/Vegas disagreement deserves: lower early in the season (the preseason prior
    still carries a lot of weight), with a QB change or big injury list, or without a market line to anchor."""
    why, score = [], 0
    pw = max(getattr(r, "home_prior_w", 0) or 0, getattr(r, "away_prior_w", 0) or 0)
    if pw >= 0.6:
        score += 2
        why.append(f"early season: {pw:.0%} of the rating is still the preseason prior")
    elif pw >= 0.4:
        score += 1
        why.append(f"{pw:.0%} of the rating is still the preseason prior")
    if abs(getattr(r, "adj_qb", 0) or 0) >= 40 or (isinstance(getattr(r, "qb_injury_note", None), str) and r.qb_injury_note):
        score += 1
        why.append("QB change: starter differs from the usual one")
    if abs(getattr(r, "adj_injuries", 0) or 0) >= 30:
        score += 1
        why.append("several key players on the injury report")
    if pd.isna(getattr(r, "vegas_p_home", np.nan)):
        score += 1
        why.append("no market line to compare with")
    if not why:
        why.append("full-season ratings, usual QBs, market line available")
    return ("High" if score == 0 else "Medium" if score <= 1 else "Low"), why


def game_header_html(r, badges: list[str] | None = None, pick: str | None = None) -> str:
    at = "vs" if getattr(r, "neutral", False) else "@"
    kick = f"{pd.Timestamp(r.gameday):%a %b %d}" + (f" · {r.gametime} ET" if isinstance(r.gametime, str) else "")
    if getattr(r, "completed", False) and pd.notna(getattr(r, "home_score", np.nan)):
        kick = f"Final {int(r.away_score)}–{int(r.home_score)}"
    elif getattr(r, "locked", False):
        kick = "In progress"

    def tm(t):
        # a background image (not <img>) so a blocked logo host leaves no broken-image icon
        return (f'<span class="tm" style="--tc:{team_color(t)}"><span class="lg" '
                f'style="background-image:url({logo_url(t)})"></span>{t}</span>')

    return (f'<div class="gh"><span class="teams">{tm(r.away_team)}<span class="at">{at}</span>{tm(r.home_team)}</span>'
            f'<span class="meta">{kick}</span>{"".join(badges or [])}'
            + (f'<span class="pick">{pick}</span>' if pick else "") + "</div>")


def injury_notes(cfg: ModelConfig, season: int, week: int) -> dict:
    """team -> 'Name (Out), Name (Questionable)' for the key players behind its injury penalty (top 4)."""
    from .model.injuries import injury_penalties
    try:
        injuries, _ = get_injuries(season)
        _, detail = injury_penalties(injuries, get_keys(season, week), cfg, exclude_qb=False)
    except Exception:
        return {}
    if detail is None or detail.empty:
        return {}
    out = {}
    for team, d in detail.sort_values("elo_penalty", ascending=False).groupby("team", sort=False):
        out[team] = ", ".join(f"{p} {pos} ({s})" for p, pos, s in zip(d["player"].head(4), d["pos"].head(4),
                                                                      d["status"].head(4)))
    return out


def week_weather(season: int, week: int) -> dict:
    """game_id -> kickoff forecast (outdoor games) or {'indoor': True} (domes / closed roofs)."""
    from .totals import ui as tot_ui
    sched = get_schedule()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    try:
        fc = dict(tot_ui.get_forecasts(tuple(games["game_id"]), games))
    except Exception:
        fc = {}
    for g in games.itertuples():
        if isinstance(g.roof, str) and g.roof.lower() in ("dome", "closed"):
            fc[g.game_id] = {"indoor": True}
    return fc


# ------------------------------------------------------------------ line movement & best prices
def line_moves(df: pd.DataFrame) -> dict:
    """game_id -> {open_spread, now_spread, open_total, now_total, open_home_ml, now_home_ml, history[]}.

    Opening = SportsGameOdds' opening consensus when it has one, else the first line this app saw."""
    store, hist = oddsapi.load_store(), oddsapi.load_history()
    out = {}
    for r in df.itertuples():
        st_ = store.get(r.game_id) or {}
        h = hist.get(r.game_id) or []
        first = h[0] if h else {}
        o_sp = st_.get("open_home_spread", first.get("home_spread"))
        o_tot = st_.get("open_total", first.get("total"))
        o_ml = st_.get("open_home_ml", first.get("home_ml"))
        now_sp = r.home_spread if pd.notna(r.home_spread) else None
        if o_sp is None and o_tot is None:
            continue
        out[r.game_id] = {"open_spread": o_sp, "now_spread": now_sp, "open_total": o_tot,
                          "now_total": r.total if pd.notna(r.total) else None, "open_home_ml": o_ml,
                          "now_home_ml": r.home_ml if pd.notna(r.home_ml) else None, "history": h,
                          "since": st_.get("open_home_spread") is not None and "open" or (first.get("t") or "")[5:16]}
    return out


def line_move_chip(r, mv: dict | None) -> str | None:
    """'CLE +1.5 → +2.5' chip: green when the line moved toward the model's number (the market agreeing with the
    model, the same idea as closing-line value), amber when it moved away."""
    if not mv or mv.get("open_spread") is None or mv.get("now_spread") is None:
        return None
    o, n = float(mv["open_spread"]), float(mv["now_spread"])
    if abs(o - n) < 0.25:
        return None
    model = -float(r.model_margin)
    toward = abs(n - model) < abs(o - model)
    tip = (f"Opened {r.home_team} {o:+.1f}, now {n:+.1f}. The model's line is {model:+.1f}: the market moved "
           + ("toward" if toward else "away from") + " the model.")
    return chip(f"line {r.home_team} {_spread(o)} → {_spread(n)} {'↗ model' if toward else '↘'}",
                "good" if toward else "warn", tip)


def best_prices(game_id: str) -> list[dict]:
    """Every book's full-game line for a game (from the last odds refresh)."""
    return (oddsapi.load_store().get(game_id) or {}).get("books") or []


def recent_values(px: pd.DataFrame, player_ids, col: str, n: int = 6) -> list:
    """Each player's last ``n`` completed games of ``col`` (oldest first), for sparkline columns."""
    d = px[px["completed"].astype(bool) & px["player_id"].isin(set(player_ids))][["player_id", "order", col]]
    d = d.sort_values("order").groupby("player_id").tail(n)
    m = d.groupby("player_id")[col].apply(lambda s: [float(x) if pd.notna(x) else 0.0 for x in s]).to_dict()
    return [m.get(p, []) for p in player_ids]
