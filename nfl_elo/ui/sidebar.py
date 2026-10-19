"""Sidebar (ordered slots, week picker, model settings), data refresh, and the shared parlay slip."""
from __future__ import annotations

import dataclasses
from datetime import date

import pandas as pd
import streamlit as st

from ..config import ModelConfig
from ..model.predict import current_week
from .data import betting_week, get_schedule, refresh_data


TUNABLES = [
    # (field, label, min, max, step, help)
    ("k", "K-factor (in-season)", 5.0, 60.0, 1.0, "How fast ratings react to each result."),
    ("prior_games", "Prior strength (games)", 0.0, 16.0, 0.5,
     "Weight on the preseason prior = this / (this + games played)."),
    ("regress_to_mean", "Offseason regression", 0.0, 1.0, 0.05,
     "Share of last season's rating pulled back to the league mean."),
    ("record_weight", "Weight of last season's record", 0.0, 1.0, 0.05,
     "How much of the preseason prior comes from last season's (regressed) win %."),
    ("hfa", "Home-field advantage, starting value (Elo)", 0.0, 100.0, 1.0,
     "25 Elo ≈ 1 point. The model re-estimates home field from results as it goes; this is where it starts in 1999."),
    ("travel_per_1000mi", "Travel penalty per 1000 mi", 0.0, 20.0, 0.5, None),
    ("bye_bonus", "Off-bye bonus", 0.0, 60.0, 1.0, None),
    ("short_week_penalty", "Short-week penalty", 0.0, 40.0, 1.0, None),
    ("rest_per_day", "Rest advantage per day", 0.0, 10.0, 0.5, "Capped at 3 days."),
    ("eff_pass_w", "Passing efficiency weight", 0.0, 300.0, 5.0,
     "Elo points per EPA/play of net passing advantage (offense minus opponent's pass defense)."),
    ("letdown_upset", "Letdown after a big upset win", 0.0, 60.0, 5.0,
     "Elo off for a team coming off a win as a 7+ point underdog."),
    ("div_revenge", "Division revenge", 0.0, 60.0, 5.0,
     "Elo for a team in a division rematch after losing the first meeting this season."),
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
    from .. import parlay
    from ..odds import prob_to_american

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


def week_game_legs(cfg: ModelConfig, season: int, week: int, df: pd.DataFrame) -> dict:
    """game_id -> {name: leg} for moneyline, spread and total bets on every game in ``df`` (a week_table)."""
    from .. import bets, parlay
    from ..totals import ui as tot_ui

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
