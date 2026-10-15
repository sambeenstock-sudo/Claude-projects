"""Cached data and model loaders, week tables, injuries/weather/line-movement helpers (Streamlit-cached)."""
from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

from .. import snapshots
from ..config import ModelConfig
from ..data import espn, nflverse, oddsapi
from ..model.injuries import apply_overrides, key_players, load_overrides
from ..model.predict import build_model, compare_to_vegas, current_week, predict_games, vegas_lines


@st.cache_data(ttl=3600, show_spinner="Loading nflverse schedules…")
def get_schedule() -> pd.DataFrame:
    return nflverse.load_schedules()


@st.cache_data(ttl=3600, show_spinner="Loading QB game logs…")
def get_qb_games(last_season: int) -> pd.DataFrame:
    return nflverse.load_qb_games(list(range(1999, last_season + 1)), ttl_hours=3.0)


def data_version(sched: pd.DataFrame) -> tuple:
    """Changes whenever a new result lands, so recent-form data is rebuilt."""
    done = sched[sched["completed"]]
    return (len(done), str(done["game_id"].iloc[-1]) if len(done) else "")


INPUT_FILES = ("game_odds.json", "td_odds.json", "yardage_odds.json", "team_totals_odds.json", "td_manual_odds.json",
               "yardage_manual.json", "team_totals_manual.json", "overrides.json", "blend_fit.json")
# paper_bets.json is written by pages, so it is deliberately not an input


def inputs_stamp(season: int, week: int) -> tuple:
    """Everything outside the code that can change a week's numbers: results (data_version), which games have
    kicked off, and when odds / manual prices / injury overrides / the prop blend were last saved. Page-level caches
    key on this, so clicks and sliders reuse results until one of these actually changes."""
    from ..data.cache import CACHE_DIR
    sched = get_schedule()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    started = tuple(bool(x) for x in (snapshots.kickoff_times(games) <= datetime.now(snapshots.ET)).fillna(True))
    root = CACHE_DIR.parent
    mt = tuple(int((root / f).stat().st_mtime) if (root / f).exists() else 0 for f in INPUT_FILES)
    return (data_version(sched), started, mt)


def fit_version(sched: pd.DataFrame) -> tuple:
    """Changes once per finished week (after its last game), so fitted model coefficients are refit weekly rather
    than after every game. Recent-form data still updates after every result (data_version)."""
    done = sched[sched["completed"]]
    if done.empty:
        return (0, 0)
    season = int(done["season"].max())
    g = sched[sched["season"] == season].groupby("week")["completed"].all()
    full = g[g].index
    return (season, int(full.max()) if len(full) else 0)


@st.cache_data(ttl=3 * 3600, show_spinner="Rating every offense and defense by play-by-play efficiency…")
def get_efficiency(version: tuple) -> pd.DataFrame:
    from ..model import efficiency
    try:
        return efficiency.team_ratings(get_schedule())
    except Exception:  # no play-by-play available -> Elo runs without it
        return pd.DataFrame(columns=["game_id", "team", "net_pass", "net_rush"])


@st.cache_data(ttl=3 * 3600, show_spinner="Rebuilding past injury reports (first run only, about 30 seconds)…")
def get_injury_history(version: tuple) -> pd.DataFrame:
    from ..model import injury_history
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
    from ..data.cache import CACHE_DIR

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


def injury_notes(cfg: ModelConfig, season: int, week: int) -> dict:
    """team -> 'Name (Out), Name (Questionable)' for the key players behind its injury penalty (top 4)."""
    from ..model.injuries import injury_penalties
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
    from ..totals import ui as tot_ui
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


def spread_ml_board(cfg: ModelConfig, season: int, week: int, use_injuries: bool = True):
    """(week_table, flagged spread/moneyline bets, line moves, info). Newly flagged bets go into the paper record,
    but only with the default model settings and injuries on (so trying out sliders never pollutes it)."""
    from .. import board, paper
    df, info = week_table(cfg, season, week, use_injuries)
    moves = line_moves(df)
    b = board.week_board(df, season, week, oddsapi.load_store(), moves) if len(df) else pd.DataFrame()
    try:
        if use_injuries and cfg.key() == ModelConfig().key():
            paper.record(b)
    except Exception:  # the record is a convenience; never break a page over it
        pass
    return df, b, moves, info


def best_prices(game_id: str) -> list[dict]:
    """Every book's full-game line for a game (from the last odds refresh)."""
    return (oddsapi.load_store().get(game_id) or {}).get("books") or []


def recent_values(px: pd.DataFrame, player_ids, col: str, n: int = 6) -> list:
    """Each player's last ``n`` completed games of ``col`` (oldest first), for sparkline columns."""
    d = px[px["completed"].astype(bool) & px["player_id"].isin(set(player_ids))][["player_id", "order", col]]
    d = d.sort_values("order").groupby("player_id").tail(n)
    m = d.groupby("player_id")[col].apply(lambda s: [float(x) if pd.notna(x) else 0.0 for x in s]).to_dict()
    return [m.get(p, []) for p in player_ids]
