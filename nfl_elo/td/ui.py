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
from ..snapshots import kickoff_times, lock_table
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
    fit, m, t, extra = tdb.run(sched, train, test, extras=True)
    return {"fit": fit, "metrics": m, "test": t, "train": train, "test_seasons": test,
            "calibration": tdb.calibration(t), "by_position": tdb.by_position(t), "extra": extra}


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


# market -> (model probability column, model fair-odds column, column suffix)
MARKETS = {"anytime": ("p_td", "fair_odds", ""), "first": ("p_first_td", "fair_odds_first", "_first"),
           "2plus": ("p_2plus", "fair_odds_2plus", "_2plus")}
ODDS_COLS = ["book_fair", "best_odds", "best_book", "n_books", "method", "edge", "ev_per_100", "kelly"]


def _attach_market(df: pd.DataFrame, cons: pd.DataFrame, pcol: str, suffix: str) -> pd.DataFrame:
    m = tdo.match_players(cons, df[["game_id", "player"]])
    for c in ("book_fair", "best_odds", "best_book", "n_books", "method"):
        df[c + suffix] = m[c].values
    p, o = df[pcol], df["best_odds" + suffix]
    df["edge" + suffix] = p - df["book_fair" + suffix]
    df["ev_per_100" + suffix] = [expected_value(a, b) if pd.notna(b) else np.nan for a, b in zip(p, o)]
    df["kelly" + suffix] = [kelly_fraction(a, b) if pd.notna(b) else np.nan for a, b in zip(p, o)]
    return df


def market_view(df: pd.DataFrame, market: str) -> pd.DataFrame:
    """Copy of ``df`` where the generic columns (p_td, fair_odds, book_fair, ...) hold ``market``'s values."""
    pcol, fcol, suf = MARKETS[market]
    out = df.copy()
    if market == "anytime":
        return out
    if pcol in out:
        out["p_td"] = out[pcol]
    if fcol in out:
        out["fair_odds"] = out[fcol]
    for c in ODDS_COLS:
        if c + suf in out:
            out[c] = out[c + suf]
    return out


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
    info = {"injury_source": inj_src, "lines": lines, "games": games}
    if players.empty:
        return players, dst, info

    dst = dst.assign(player=dst["team"] + " D/ST", p_td=dst["p_dst"], p_first_td=dst["p_first_dst"],
                     p_2plus=np.nan, fair_odds_2plus=np.nan)
    for market, (pcol, _, suf) in MARKETS.items():
        cons = tdo.odds_for_week(games, season, week, s["margin"], market)
        players = _attach_market(players, cons, pcol, suf)
        dst = _attach_market(dst, cons, pcol, suf)

    skey = _settings_key(s)
    mvals = [c + suf for _, (_, _, suf) in MARKETS.items() for c in ODDS_COLS if c != "method"]
    vals = ["p_td", "p_if_plays", "p_first_td", "p_2plus", "lam_final", "fair_odds", "fair_odds_first",
            "fair_odds_2plus", "play_prob", "status"] + mvals + list(tdm.PARTS) + ["lam_boost"]
    players = lock_table(players.assign(_s=skey), games, ["game_id", "player_id", "_s"], vals, TD_SNAPSHOTS)
    dst = lock_table(dst.assign(_s=skey), games, ["game_id", "player", "_s"],
                     ["p_td", "p_first_td", "lam_dst", "fair_odds", "fair_odds_first"] + mvals, TD_SNAPSHOTS)
    # snapshot round-trips can leave numeric odds columns as object dtype (shown as "None" in tables)
    num = [c for c in mvals if not c.startswith("best_book")]
    players[num] = players[num].apply(pd.to_numeric, errors="coerce")
    dst[num] = dst[num].apply(pd.to_numeric, errors="coerce")
    info["odds_players"] = int(players["best_odds"].notna().sum())
    info["fetched"] = {gid: v.get("fetched_at") for gid, v in tdo.load_store().items() if gid in set(games["game_id"])}
    return players, dst, info


# ------------------------------------------------------------------------ formatting
def american(x) -> str:
    if x is None or pd.isna(x):
        return "–"
    return f"{x:+.0f}"


def not_started(games: pd.DataFrame) -> int:
    """Games in ``games`` that haven't kicked off (the only ones odds can be fetched for)."""
    return int((kickoff_times(games) > pd.Timestamp.now(tz=tdo.ET)).sum())


def run_fetch(fetch, state_key: str, what: str) -> None:
    """Run a fetch, remember its report across the rerun, then rerun so the tables pick up the new prices."""
    try:
        st.session_state[state_key] = tdo.fetch_report(fetch(), what)
    except tdo.OddsAPIError as e:
        st.session_state[state_key] = ("error", f"The Odds API refused the request. {e}")
    except Exception as e:
        st.session_state[state_key] = ("error", f"Fetch failed: {e}")
    st.rerun()


def show_fetch_report(state_key: str) -> None:
    if state_key in st.session_state:
        level, msg = st.session_state[state_key]
        getattr(st, level)(msg)


def odds_notice(games: pd.DataFrame, n_with_odds: int, fetched: dict, panel: str) -> None:
    """Explain, at the top of a props page, why no book odds are showing and what to do about it."""
    if n_with_odds:
        return
    upcoming = not_started(games)
    if not tdo.get_api_key():
        st.info(f"**No sportsbook odds loaded.** Book prices come from The Odds API, which needs a free key: "
                f"get one at [the-odds-api.com](https://the-odds-api.com), open **{panel}** below, paste it, press "
                f"**Save key**, then **Fetch**. You can also type prices in by hand there.")
    elif upcoming == 0:
        st.info("**No sportsbook odds for this week.** Every game has kicked off, and prices are only fetched "
                "before kickoff. Pick next week in the sidebar to get odds for upcoming games.")
    elif not fetched:
        st.info(f"**No sportsbook odds fetched for this week yet.** Open **{panel}** below and press **Fetch** "
                f"({upcoming} game(s) haven't kicked off).")
    else:
        last = max(v for v in fetched.values() if v)
        st.info(f"**Odds were fetched ({last}) but no players matched.** Books may not have posted these props "
                f"yet (they usually appear a few days before kickoff), so try fetching again later.")


def api_key_input(widget_key: str) -> None:
    """Paste-and-save box for The Odds API key (shared by every props page)."""
    key = tdo.get_api_key()
    new = st.text_input("The Odds API key", value="", type="password",
                        placeholder="saved ✓ (paste a new one to replace it)" if key else "paste your key",
                        key=widget_key)
    if new and st.button("Save key", key=widget_key + "_save"):
        tdo.save_api_key(new)
        st.success("Key saved to data/odds_api_key.txt")
        st.rerun()


def odds_panel(season: int, week: int, players: pd.DataFrame, dst: pd.DataFrame) -> None:
    """API key, fetch button and manual odds editor."""
    sched = gui.get_schedule()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    with st.expander("📥 Sportsbook odds: fetch or enter", expanded="td_fetch_msg" in st.session_state):
        show_fetch_report("td_fetch_msg")
        c1, c2 = st.columns([2, 1])
        key = tdo.get_api_key()
        with c1:
            st.markdown("**The Odds API** (free key at [the-odds-api.com](https://the-odds-api.com), 500 credits/month). "
                        "Pulls anytime-TD prices from DraftKings, FanDuel, BetMGM, Caesars and other US books.")
            api_key_input("td_key")
        with c2:
            pending = not_started(games)
            st.metric("Games not started", pending, help="Each game costs 1 credit per fetch. Games that have "
                                                         "kicked off are skipped.")
            mk = st.multiselect("Markets", list(tdo.MARKET_LABELS), default=["anytime"],
                                format_func=tdo.MARKET_LABELS.get, key="td_fetch_mk")
            if st.button(f"Fetch odds (~{pending * max(1, len(mk))} credits)", disabled=not key or pending == 0 or not mk,
                         type="primary"):
                run_fetch(lambda: tdo.fetch_week(key, games, markets=tuple(mk)), "td_fetch_msg", "TD props")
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
        df = pd.DataFrame(mine, columns=["label", "market", "book", "yes_odds", "no_odds"])
        df["market"] = df["market"].fillna("anytime")
        ed = st.data_editor(df, num_rows="dynamic", width="stretch", key=f"td_manual_{season}_{week}",
                            column_config={
                                "label": st.column_config.SelectboxColumn("Player / D/ST", options=sorted(opts), required=True),
                                "market": st.column_config.SelectboxColumn("Market", options=list(tdo.MARKET_LABELS),
                                                                           default="anytime", required=True),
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
