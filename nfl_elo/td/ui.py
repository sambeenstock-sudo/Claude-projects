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
def _fit(fit_ver: tuple):
    """Coefficients: refit once per finished week."""
    from ..data.cache import cached_pickle
    return cached_pickle("td_fit", fit_ver, lambda: service.fit_production(gui.get_schedule())[0], code=("td",))


@st.cache_resource(show_spinner="Updating recent usage for every player…", max_entries=2)
def _frames(version: tuple):
    """Per-game usage states: rebuilt whenever a result lands (a second or two)."""
    from ..data.cache import cached_pickle
    return cached_pickle("td_frames", version, lambda: tdm.build_frames(gui.get_schedule(), tdm.TDConfig()),
                         code=("td",))


def get_td_model():
    s = gui.get_schedule()
    return _fit(gui.fit_version(s)), _frames(gui.data_version(s))


@st.cache_resource(show_spinner="Running the out-of-sample TD backtest…", max_entries=2)
def _backtest(fit_ver: tuple):
    from ..data.cache import cached_pickle

    def build():
        sched = gui.get_schedule()
        last = int(sched.loc[sched["completed"], "season"].max())
        train, test = list(range(2017, last - 2)), list(range(last - 2, last + 1))
        fit, m, t, extra = tdb.run(sched, train, test, extras=True)
        return {"fit": fit, "metrics": m, "test": t, "train": train, "test_seasons": test,
                "calibration": tdb.calibration(t), "by_position": tdb.by_position(t), "extra": extra}
    return cached_pickle("td_backtest", fit_ver, build, code=("td",))


def get_td_backtest():
    return _backtest(gui.fit_version(gui.get_schedule()))


def td_settings(container=None) -> dict:
    """TD model options, shown in the page's Settings popover (``container``)."""
    with (container or st.sidebar.expander("TD model settings", expanded=False)):
        st.markdown("**TD model**")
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
ODDS_COLS = ["book_fair", "best_odds", "best_book", "n_books", "method", "p_used", "edge", "ev_per_100", "kelly"]


def _attach_market(df: pd.DataFrame, cons: pd.DataFrame, pcol: str, suffix: str) -> pd.DataFrame:
    m = tdo.match_players(cons, df[["game_id", "player"]])
    for c in ("book_fair", "best_odds", "best_book", "n_books", "method"):
        df[c + suffix] = m[c].values
    from ..blend import blend
    # edges and EV use the model shrunk toward the book (see blend.py); the model's own % is shown as is
    p = pd.Series(blend(df[pcol].values, pd.to_numeric(df["book_fair" + suffix], errors="coerce").values, "td"),
                  index=df.index)
    o = df["best_odds" + suffix]
    df["p_used" + suffix] = p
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


@st.cache_data(ttl=900, max_entries=12, show_spinner="Pricing every TD scorer…")
def _td_week_cached(season, week, cfg_key, s_key, stamp, _elo_cfg, _s):
    return _td_week(season, week, _elo_cfg, _s)


def td_week(season: int, week: int, elo_cfg, s: dict) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Cached per (week, settings, inputs_stamp): row clicks and filters don't recompute the whole board."""
    return _td_week_cached(season, week, elo_cfg.key(), tuple(sorted(s.items())), gui.inputs_stamp(season, week),
                           elo_cfg, s)


def _td_week(season: int, week: int, elo_cfg, s: dict) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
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
    info["fetched"] = {gid: v.get("fetched_at") for gid, v in tdo.load_store().items()
                       if gid in set(games["game_id"]) and v.get("rows")}
    return players, dst, info


# ------------------------------------------------------------------------ formatting
def american(x) -> str:
    if x is None or pd.isna(x):
        return "–"
    return f"{x:+.0f}"


def not_started(games: pd.DataFrame) -> int:
    """Games in ``games`` that haven't kicked off (the only ones odds can be fetched for)."""
    return int((kickoff_times(games) > pd.Timestamp.now(tz=tdo.ET)).sum())


def run_sgo_refresh(games: pd.DataFrame, state_key: str) -> None:
    """Refresh every market for ``games`` from SportsGameOdds (one call), remember the report, rerun."""
    from ..data import sgo
    try:
        reports = sgo.refresh_week(games)
        meta = reports.pop("_meta")
        first = next(iter(reports.values()))
        parts = [f"**{label}:** {r['with_props']} of {r['fetched']} games" for label, r in reports.items()]
        text = " · ".join(parts)
        if first["skipped_started"]:
            text += f"  \n{first['skipped_started']} game(s) already kicked off keep their pre-game prices."
        if first["not_listed"]:
            text += f"  \n{first['not_listed']} game(s) not listed by SportsGameOdds yet."
        if any(r["fetched"] and r["with_props"] < r["fetched"] for k, r in reports.items() if k != "Game lines"):
            text += "  \nMissing props usually appear a few days before kickoff (often by Wednesday or Thursday)."
        text += f"  \nUsed {meta['entities_used']} of your monthly SportsGameOdds games"
        text += f" ({meta['remaining']} left)." if meta.get("remaining") else "."
        level = "success" if reports["Game lines"]["with_props"] else "warning"
        st.session_state[state_key] = (level, text)
    except Exception as e:
        st.session_state[state_key] = ("error", f"Refresh failed. {tdo.explain_error(e)}")
    st.rerun()


def sgo_refresh_button(games: pd.DataFrame, state_key: str, label: str = "🔄 Refresh all odds") -> None:
    """One button that refreshes game lines, team totals, TD and yardage props for this week's games."""
    pending = not_started(games)
    if st.button(f"{label} ({pending} game{'s' if pending != 1 else ''}, from your 2,500/month)",
                 type="primary", disabled=pending == 0, key=f"{state_key}_btn"):
        run_sgo_refresh(games, state_key)
    st.caption("Source: SportsGameOdds (FanDuel, DraftKings, BetMGM, Caesars, ESPN BET, Bovada). One refresh updates "
               "every market for every game that hasn't kicked off and costs 1 of your monthly games per game."
               if pending else "Every game this week has kicked off; pick next week in the sidebar to refresh.")


def show_fetch_report(state_key: str) -> None:
    if state_key in st.session_state:
        level, msg = st.session_state[state_key]
        getattr(st, level)(msg)


def odds_notice(games: pd.DataFrame, n_with_odds: int, fetched: dict, panel: str) -> None:
    """Explain, at the top of a props page, why no book odds are showing and what to do about it."""
    upcoming = not_started(games)
    if n_with_odds:
        got = [v for v in fetched.values() if v]
        st.caption(f"Book prices posted for {len(got)} of {len(games)} games this week (latest fetch "
                   f"{max(got)[5:16].replace('T', ' ') if got else '–'}), {n_with_odds} players matched. Games "
                   f"without odds show blank book columns; {upcoming} game(s) can still be refreshed.")
        return
    if upcoming == 0:
        st.info("**No sportsbook odds for this week.** Every game has kicked off, and prices are only fetched "
                "before kickoff. Pick next week in the sidebar to get odds for upcoming games.")
    elif not fetched:
        st.info(f"**No sportsbook odds fetched for this week yet.** Press **Fetch** in **{panel}** below, or "
                f"refresh everything at once on the **📥 Sportsbook odds** page ({upcoming} game(s) haven't kicked off).")
    else:
        last = max(v for v in fetched.values() if v)
        st.info(f"**Odds were fetched ({last}) but no players matched.** Books may not have posted these props "
                f"yet (they usually appear a few days before kickoff), so try fetching again later.")


def odds_panel(season: int, week: int, players: pd.DataFrame, dst: pd.DataFrame) -> None:
    """Fetch button and manual odds editor."""
    sched = gui.get_schedule()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    with st.expander("Sportsbook odds: fetch or enter", icon=":material/download:",
                     expanded="td_fetch_msg" in st.session_state):
        show_fetch_report("td_fetch_msg")
        sgo_refresh_button(games, "td_fetch_msg")
        st.divider()
        opts = (players["player"] + " (" + players["team"] + ")").tolist() + (dst["team"] + " D/ST").tolist()
        gid_of = dict(zip(players["player"] + " (" + players["team"] + ")", players["game_id"]))
        gid_of.update(dict(zip(dst["team"] + " D/ST", dst["game_id"])))
        name_of = dict(zip(players["player"] + " (" + players["team"] + ")", players["player"]))
        name_of.update({f"{t} D/ST": f"{t} D/ST" for t in dst["team"]})
        mine, rest = gui.split_week(tdo.load_manual(), season, week)
        df = pd.DataFrame(mine, columns=["label", "market", "book", "yes_odds", "no_odds"])
        df["market"] = df["market"].fillna("anytime")
        ed = gui.odds_editor(df, key=f"td_manual_{season}_{week}", save_label="Save manual odds",
                             intro="**Manual odds**: type the prices from your sportsbook (American odds). "
                                   "'No' odds are optional; when present the vig is removed exactly.",
                             column_config={
            "label": st.column_config.SelectboxColumn("Player / D/ST", options=sorted(opts), required=True),
            "market": st.column_config.SelectboxColumn("Market", options=list(tdo.MARKET_LABELS), default="anytime",
                                                       required=True),
            "book": st.column_config.TextColumn("Book", default="Manual"),
            "yes_odds": st.column_config.NumberColumn("Yes odds", format="%+d", required=True),
            "no_odds": st.column_config.NumberColumn("No odds (optional)", format="%+d"),
        })
        if ed is not None:
            rows = [{**r, "season": season, "week": week, "game_id": gid_of.get(r["label"]),
                     "player": name_of.get(r["label"], r["label"])}
                    for r in ed.dropna(subset=["label", "yes_odds"]).to_dict("records")]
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


def recent_touches(player_ids, n: int = 6) -> list:
    """Carries + targets in each of the player's last ``n`` games (for the sparkline column)."""
    try:
        from ..yards import ui as yui
        px = yui.get_model()[1]["px"]
    except Exception:
        return [[] for _ in player_ids]
    px = px.assign(touches=px["act_carries"].fillna(0) + px["act_targets"].fillna(0))
    return gui.recent_values(px, list(player_ids), "touches", n)
