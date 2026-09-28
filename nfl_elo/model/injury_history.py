"""Rebuild the pre-game injury picture for every game since 2016, so injury adjustments can be
backtested and fitted instead of guessed.

For each team-game: take that week's official injury report (Out / Doubtful / Questionable),
identify key players from snap shares in the team's previous games (same logic the app uses
live), and compute the non-QB penalty per position unit with the *raw* position weights
(unit caps applied). QBs are excluded: the Elo model already handles QB changes from the actual
starter. The unit penalties are what the fitted multipliers act on.
"""
from __future__ import annotations

import pandas as pd

from ..config import UNIT_OF_POSITION, ModelConfig
from ..data.cache import cached_frame
from ..data.nflverse import load_injury_reports, load_snap_counts
from .injuries import key_players, norm_name

UNITS = ("OL", "SKILL", "FRONT", "SECONDARY", "ST")
FIRST = 2016


def _season_penalties(schedule: pd.DataFrame, season: int, cfg: ModelConfig) -> pd.DataFrame:
    inj = load_injury_reports(season)
    inj = inj[inj["report_status"].notna()]
    inj = pd.DataFrame({"week": inj["week"], "team": inj["team"], "name_key": inj["full_name"].map(norm_name),
                        "status": inj["report_status"]})
    inj["mult"] = inj["status"].map(cfg.status_mult)
    inj = inj[inj["mult"] > 0]
    snaps = load_snap_counts([season - 1, season])
    games = schedule[schedule["season"] == season]
    cols = ["game_id", "team", "n_injured"] + [f"pen_{u}" for u in UNITS]
    out = []
    for week, gw in games.groupby("week"):
        keys = key_players(snaps, season, before_week=week)
        if keys.empty:
            continue
        m = inj[inj["week"] == week].merge(keys[["team", "name_key", "share", "position"]], on=["team", "name_key"])
        m = m[(m["share"] >= cfg.key_snap_share) & (m["position"] != "QB")]
        m = m.assign(pen=m["position"].map(cfg.position_weights).astype(float).fillna(2.0)
                     * (m["share"].astype(float) / 0.85).clip(upper=1.0) * m["mult"].astype(float),
                     unit=m["position"].map(UNIT_OF_POSITION).fillna("OTHER"))
        by_unit = m.pivot_table(index="team", columns="unit", values="pen", aggfunc="sum")
        teams = pd.concat([gw[["game_id", "home_team"]].rename(columns={"home_team": "team"}),
                           gw[["game_id", "away_team"]].rename(columns={"away_team": "team"})], ignore_index=True)
        teams["n_injured"] = teams["team"].map(m.groupby("team").size()).fillna(0).astype(int)
        for u in UNITS:
            v = teams["team"].map(by_unit[u]) if u in by_unit else pd.Series(0.0, index=teams.index)
            teams[f"pen_{u}"] = v.fillna(0.0).astype(float).clip(upper=cfg.unit_caps.get(u, 10.0))
        out.append(teams[cols])
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=cols)


def history(schedule: pd.DataFrame, cfg: ModelConfig | None = None, first: int = FIRST, last: int | None = None) -> pd.DataFrame:
    """game_id, team, pen_OL … pen_ST (raw Elo penalties per unit), cached per season."""
    from ..td.data import _ttl, current_season

    cfg = cfg or ModelConfig()
    last = last or current_season()
    frames = []
    for s in range(first, last + 1):
        try:
            frames.append(cached_frame(f"injhist_{s}", _ttl(s), lambda s=s: _season_penalties(schedule, s, cfg)))
        except Exception:
            continue
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def team_penalty(hist: pd.DataFrame, cfg: ModelConfig) -> dict:
    """(game_id, team) -> total non-QB injury penalty in Elo, using the fitted unit multipliers."""
    if hist is None or hist.empty:
        return {}
    tot = sum(hist[f"pen_{u}"] * cfg.injury_unit_mult.get(u, 1.0) for u in UNITS) * cfg.injury_scale
    tot = tot.clip(upper=cfg.non_qb_injury_cap)
    return dict(zip(zip(hist["game_id"], hist["team"]), tot))
