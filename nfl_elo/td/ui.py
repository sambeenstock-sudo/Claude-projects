"""Streamlit helpers for the TD-scorer pages."""
from __future__ import annotations

import copy
import dataclasses
import hashlib

import numpy as np
import pandas as pd
import streamlit as st

from .. import ui as gui
from ..odds import expected_value, kelly_fraction
from ..snapshots import lock_table
from . import backtest as tdb
from . import data as tdd
from . import model as tdm
from . import odds as tdo
from . import service

TD_SNAPSHOTS = tdo.DATA_DIR / "td_snapshots.json"


@st.cache_resource(show_spinner="Fitting the TD model on every game since 2017 (first run downloads play-by-play, ~1 min)…",
                   max_entries=2)
def _fit(version: tuple):
    return service.fit_production(gui.get_schedule())


def get_td_model():
    return _fit(gui.data_version(gui.get_schedule()))


@st.cache_resource(show_spinner="Running the out-of-sample TD backtest…", max_entries=2)
def _backtest(version: tuple):
    sched = gui.get_schedule()
    last = int(sched.loc[sched["completed"], "season"].max())
    train, test = list(range(2017, last - 2)), list(range(last - 2, last + 1))
    fit, m, t = tdb.run(sched, train, test)
    return {"fit": fit, "metrics": m, "test": t, "train": train, "test_seasons": test,
            "calibration": tdb.calibration(t), "by_position": tdb.by_position(t)}


def get_td_backtest():
    return _backtest(gui.data_version(gui.get_schedule()))


def td_settings() -> dict:
    with st.sidebar.expander("TD model settings", expanded=False):
        s = {
            "use_injuries": st.toggle("Apply injury report", value=True, key="td_inj"),
            "questionable": st.slider("Questionable → chance he plays", 0.0, 1.0, 0.85, 0.05, key="td_q"),
            "doubtful": st.slider("Doubtful → chance he plays", 0.0, 1.0, 0.25, 0.05, key="td_d"),
            "margin": st.slider("Assumed book margin on Yes-only prices", 0.0, 0.40, 0.12, 0.01, key="td_m",
                                help="Used to remove the vig when a book only posts 'Yes'. If the same book "
                                     "posts Yes and No for ≥5 players, its own measured margin is used instead."),
        }
    return s


def _settings_key(s: dict) -> str:
    return hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest()[:10]


def game_lines_for_week(elo_cfg, season, week) -> pd.DataFrame:
    """Spread/total per game: ESPN or nflverse lines, else the Elo model's margin."""
    wk, _ = gui.week_table(elo_cfg, season, week, use_injuries=False)
    has_spread = wk["home_spread"].notna()
    out = pd.DataFrame({
        "game_id": wk["game_id"], "home_team": wk["home_team"],
        "home_margin": np.where(has_spread, -wk["home_spread"], wk["model_margin"]),
        "total": wk["total"],
        "source": np.where(has_spread, wk["line_source"].fillna("Vegas"), "Elo model margin"),
    })
    # No Vegas total → use the points model's projection (tested: beats the team-form fallback).
    missing = out["total"].isna()
    if missing.any():
        from ..totals.ui import model_points_for_week

        pts = model_points_for_week(season, week).set_index("game_id")
        for i in out.index[missing]:
            gid = out.at[i, "game_id"]
            if gid in pts.index:
                hp, ap = pts.at[gid, "home_pts"], pts.at[gid, "away_pts"]
                out.at[i, "total"] = hp + ap
                if not has_spread[i]:
                    out.at[i, "home_margin"] = hp - ap
                out.at[i, "source"] = "Points model (no Vegas line yet)"
    return out


def _add_value(df: pd.DataFrame) -> pd.DataFrame:
    df["edge"] = df["p_td"] - df["book_fair"]
    df["ev_per_100"] = [expected_value(p, o) if pd.notna(o) else np.nan for p, o in zip(df["p_td"], df["best_odds"])]
    df["kelly"] = [kelly_fraction(p, o) if pd.notna(o) else np.nan for p, o in zip(df["p_td"], df["best_odds"])]
    return df


def td_week(season: int, week: int, elo_cfg, s: dict) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    fit, frames = get_td_model()
    sched = gui.get_schedule()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    fit2 = copy.copy(fit)
    fit2.cfg = dataclasses.replace(fit.cfg, questionable_play_prob=s["questionable"],
                                   doubtful_play_prob=s["doubtful"], one_way_margin=s["margin"])
    injuries, inj_src = (gui.get_injuries(season) if s["use_injuries"] else (None, "off"))
    rosters = None
    if season == tdd.current_season():
        try:
            rosters = tdd.load_current_rosters(season)
        except Exception:
            rosters = None
    lines = game_lines_for_week(elo_cfg, season, week)
    players, dst = service.week_predictions(fit2, frames, sched, season, week, injuries, rosters, lines)
    info = {"injury_source": inj_src, "lines": lines}
    if players.empty:
        return players, dst, info

    cons = tdo.odds_for_week(games, season, week, s["margin"])
    players = _add_value(tdo.match_players(cons, players))
    dst = dst.assign(player=dst["team"] + " D/ST", p_td=dst["p_dst"])
    dst = _add_value(tdo.match_players(cons, dst))

    skey = _settings_key(s)
    vals = ["p_td", "p_if_plays", "lam_final", "fair_odds", "book_fair", "best_odds", "best_book", "n_books",
            "play_prob", "status", "edge", "ev_per_100", "kelly"] + list(tdm.PARTS) + ["lam_boost"]
    players = lock_table(players.assign(_s=skey), games, ["game_id", "player_id", "_s"], vals, TD_SNAPSHOTS)
    dst = lock_table(dst.assign(_s=skey), games, ["game_id", "player", "_s"],
                     ["p_td", "lam_dst", "fair_odds", "book_fair", "best_odds", "best_book", "edge", "ev_per_100",
                      "kelly"], TD_SNAPSHOTS)
    info["odds_players"] = int(players["best_odds"].notna().sum())
    info["fetched"] = {gid: v.get("fetched_at") for gid, v in tdo.load_store().items() if gid in set(games["game_id"])}
    return players, dst, info


# ------------------------------------------------------------------------ formatting
def american(x) -> str:
    if x is None or pd.isna(x):
        return "–"
    return f"{x:+.0f}"


def odds_panel(season: int, week: int, players: pd.DataFrame, dst: pd.DataFrame) -> None:
    """API key, fetch button and manual odds editor."""
    sched = gui.get_schedule()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    with st.expander("📥 Sportsbook odds: fetch or enter", expanded=False):
        c1, c2 = st.columns([2, 1])
        key = tdo.get_api_key()
        with c1:
            st.markdown("**The Odds API** (free key at [the-odds-api.com](https://the-odds-api.com), 500 credits/month). "
                        "Pulls anytime-TD prices from DraftKings, FanDuel, BetMGM, Caesars and other US books.")
            new = st.text_input("API key", value="", type="password",
                                placeholder="saved ✓" if key else "paste your key", key="td_key")
            if new and st.button("Save key"):
                tdo.save_api_key(new)
                st.success("Key saved to data/odds_api_key.txt")
                st.rerun()
        with c2:
            pending = int((~games["completed"]).sum())
            st.metric("Games not started", pending, help="Each game costs 1 credit per fetch.")
            if st.button(f"Fetch odds (~{pending} credits)", disabled=not key or pending == 0, type="primary"):
                try:
                    res = tdo.fetch_week(key, games)
                    st.success(f"Fetched {res['fetched']} games. Credits left: {res['credits_remaining']}")
                except Exception as e:
                    st.error(f"Fetch failed: {e}")
        st.divider()
        st.markdown("**Manual odds**: type the prices from your sportsbook (American odds). "
                    "'No' odds are optional; when present the vig is removed exactly.")
        opts = (players["player"] + " (" + players["team"] + ")").tolist() + (dst["team"] + " D/ST").tolist()
        gid_of = dict(zip(players["player"] + " (" + players["team"] + ")", players["game_id"]))
        gid_of.update(dict(zip(dst["team"] + " D/ST", dst["game_id"])))
        name_of = dict(zip(players["player"] + " (" + players["team"] + ")", players["player"]))
        name_of.update({f"{t} D/ST": f"{t} D/ST" for t in dst["team"]})
        allm = tdo.load_manual()
        mine = [m for m in allm if int(m.get("season", 0)) == season and int(m.get("week", 0)) == week]
        rest = [m for m in allm if m not in mine]
        df = pd.DataFrame(mine, columns=["label", "book", "yes_odds", "no_odds"])
        ed = st.data_editor(df, num_rows="dynamic", width="stretch", key=f"td_manual_{season}_{week}",
                            column_config={
                                "label": st.column_config.SelectboxColumn("Player / D/ST", options=sorted(opts), required=True),
                                "book": st.column_config.TextColumn("Book", default="Manual"),
                                "yes_odds": st.column_config.NumberColumn("Yes odds", format="%+d", required=True),
                                "no_odds": st.column_config.NumberColumn("No odds (optional)", format="%+d"),
                            })
        if st.button("Save manual odds"):
            rows = []
            for r in ed.dropna(subset=["label", "yes_odds"]).to_dict("records"):
                rows.append({**r, "season": season, "week": week, "game_id": gid_of.get(r["label"]),
                             "player": name_of.get(r["label"], r["label"])})
            tdo.save_manual(rest + rows)
            st.success(f"Saved {len(rows)} price(s).")
            st.rerun()


def pct_cols():
    return {
        "p_td": st.column_config.ProgressColumn("Model %", format="percent", min_value=0, max_value=0.8),
        "book_fair": st.column_config.NumberColumn("Book fair %", format="percent",
                                                   help="Sportsbook probability with the vig removed (median across books)"),
        "edge": st.column_config.NumberColumn("Edge", format="percent", help="Model % − book fair %"),
        "ev_per_100": st.column_config.NumberColumn("EV / $100", format="$%.2f", help="At the best available price"),
        "kelly": st.column_config.NumberColumn("Kelly", format="percent", help="Full-Kelly stake; most bettors use ¼"),
        "season_tds": st.column_config.NumberColumn("TDs this yr", format="%d"),
    }
