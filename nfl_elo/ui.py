"""Shared Streamlit helpers: cached data/model loaders, sidebar controls, chart styling."""
from __future__ import annotations

import dataclasses
from datetime import date, datetime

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


def sidebar_config() -> ModelConfig:
    default = ModelConfig()
    if "cfg" not in st.session_state:
        st.session_state.cfg = default
    cfg: ModelConfig = st.session_state.cfg
    with st.sidebar.expander("Model settings", expanded=False):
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

    done = get_schedule().query("completed")
    if len(done):
        last = done.iloc[-1]
        st.sidebar.caption(f"Results through **{last['season']} week {last['week']}** "
                           f"({pd.Timestamp(last['gameday']):%a %b %d}: {last['away_team']} @ {last['home_team']})")
    if st.sidebar.button("🔄 Refresh data", help="Re-download scores, lines and injuries now "
                         "(otherwise they refresh automatically every 1–3 hours)."):
        refresh_data()
        st.rerun()
    slip_sidebar()
    return cfg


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
    with st.sidebar.container(border=True):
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
    season = st.sidebar.selectbox("Season", seasons, index=seasons.index(default_season))
    weeks = sorted(sched.loc[sched["season"] == season, "week"].unique())
    cw = current_week(sched, season)
    auto = betting_week(sched, season) if upcoming else cw
    pref = st.session_state.get("_week_pref")
    default = pref[1] if pref and pref[0] == season and pref[1] in weeks else auto
    week = st.sidebar.selectbox("Week", weeks, index=weeks.index(default) if default in weeks else len(weeks) - 1,
                                format_func=lambda w: f"Week {w}" + (" (current)" if w == cw else ""))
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