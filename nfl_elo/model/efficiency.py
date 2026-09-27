"""Play-by-play efficiency ratings (EPA per play), used as an extra input to the Elo model.

Final scores are noisy; how well a team moves the ball on every snap is steadier and predicts
future results better. For each team we track four ratings in EPA per play, relative to league
average:

* offense passing, offense rushing, defense passing allowed, defense rushing allowed.

Details that matter:

* **Garbage time removed:** only plays with the offense's win probability between 10% and 90%.
* **Opponent-adjusted:** each game's numbers are adjusted for the opponent's pre-game rating
  before they update the team's rating, so a big day against a bad defense counts for less.
* **Recency + offseason reset:** exponentially weighted (``halflife`` games), and ratings are
  regressed toward average between seasons.

The game-level input to Elo is ``net pass`` and ``net rush`` = offense minus defense-allowed for
each side, and the fitted weights (Elo points per EPA/play) live in ``ModelConfig``.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..data.cache import cached_frame
from ..data.nflverse import FRANCHISE

FIRST = 2006


def _ttl(season: int) -> float:
    from ..td.data import current_season
    return 3.0 if season >= current_season() else 24 * 365


def game_efficiency(season: int) -> pd.DataFrame:
    """Per (game, offense) EPA/play split by pass/rush, garbage time excluded."""
    def _load():
        import nflreadpy as nfl
        p = nfl.load_pbp([season]).select(
            ["game_id", "posteam", "defteam", "play_type", "epa", "wp", "two_point_attempt"]).to_pandas()
        p = p[p["play_type"].isin(["pass", "run"]) & p["epa"].notna() & (p["two_point_attempt"].fillna(0) == 0)]
        p = p[p["wp"].between(0.1, 0.9)]
        g = p.groupby(["game_id", "posteam", "defteam", "play_type"])["epa"].agg(["sum", "count"]).reset_index()
        w = g.pivot_table(index=["game_id", "posteam", "defteam"], columns="play_type", values=["sum", "count"],
                          fill_value=0)
        w.columns = [f"{a}_{b}" for a, b in w.columns]
        return w.reset_index()

    df = cached_frame(f"eff_{season}", _ttl(season), _load).copy()
    for c in ("posteam", "defteam"):
        df[c] = df[c].replace(FRANCHISE)
    return df


@dataclass(frozen=True)
class EffConfig:
    halflife: float = 8.0      # games
    regress: float = 0.35      # offseason pull toward average
    min_plays: int = 10


def team_ratings(schedule: pd.DataFrame, cfg: EffConfig = EffConfig(), first: int = FIRST) -> pd.DataFrame:
    """Pre-game efficiency ratings for every scheduled team-game (past and upcoming).

    Returns game_id, team, off_pass, off_rush, def_pass, def_rush (EPA/play vs league average;
    for defense, higher = allows more = worse) and net_pass / net_rush = offense − defense.
    """
    from ..td.data import current_season

    frames = []
    for s in range(first, current_season() + 1):
        try:
            frames.append(game_efficiency(s))
        except Exception:
            continue
    eff = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    games = schedule.sort_values(["gameday", "gametime", "game_id"])
    by_game = {gid: d for gid, d in eff.groupby("game_id")} if not eff.empty else {}

    keys = ("off_pass", "off_rush", "def_pass", "def_rush")
    state: dict = {}
    league = {"pass": 0.0, "rush": -0.05}  # running league averages (EWMA over games)
    a_lg = 1 - 0.5 ** (1 / 500)
    a = 1 - 0.5 ** (1 / cfg.halflife)
    season = None
    rows = []

    def st(team):
        return state.setdefault(team, {k: 0.0 for k in keys})

    for g in games.itertuples(index=False):
        if g.season != season:
            for t in state.values():
                for k in keys:
                    t[k] *= 1 - cfg.regress
            season = g.season
        h, w = st(g.home_team), st(g.away_team)
        for team, s_, o_ in ((g.home_team, h, w), (g.away_team, w, h)):
            rows.append({"game_id": g.game_id, "team": team, **{k: s_[k] for k in keys},
                         "net_pass": s_["off_pass"] - o_["def_pass"], "net_rush": s_["off_rush"] - o_["def_rush"]})
        d = by_game.get(g.game_id)
        if d is None or not g.completed:
            continue
        # raw per-game numbers relative to league average, then opponent-adjusted
        upd = {}
        for r in d.itertuples(index=False):
            off, dfn = r.posteam, r.defteam
            if off not in (g.home_team, g.away_team):
                continue
            for kind in ("pass", "run"):
                n = getattr(r, f"count_{kind}", 0)
                if n < cfg.min_plays:
                    continue
                raw = getattr(r, f"sum_{kind}") / n
                k = "pass" if kind == "pass" else "rush"
                rel = raw - league[k]
                league[k] += a_lg * (raw - league[k])
                upd[(off, f"off_{k}")] = rel - st(dfn)[f"def_{k}"]
                upd[(dfn, f"def_{k}")] = rel - st(off)[f"off_{k}"]
        for (team, key), v in upd.items():
            s_ = st(team)
            s_[key] += a * (v - s_[key])
    return pd.DataFrame(rows)
