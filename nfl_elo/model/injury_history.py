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
    snaps = load_snap_counts([season - 1, season])
    games = schedule[schedule["season"] == season]
    rows = []
    for week, gw in games.groupby("week"):
        keys = key_players(snaps, season, before_week=week)
        if keys.empty:
            continue
        iw = inj[inj["week"] == week]
        iw = pd.DataFrame({"team": iw["team"], "name_key": iw["full_name"].map(norm_name),
                           "status": iw["report_status"]})
        iw["mult"] = iw["status"].map(cfg.status_mult)
        iw = iw[iw["mult"] > 0]
        m = iw.merge(keys[["team", "name_key", "share", "position"]], on=["team", "name_key"], how="inner")
        m = m[(m["share"] >= cfg.key_snap_share) & (m["position"] != "QB")]
        if m.empty:
            m = m.assign(pen=pd.Series(dtype=float))
        else:
            m["pen"] = (m["position"].map(cfg.position_weights).astype(float).fillna(2.0).values
                        * (m["share"].astype(float) / 0.85).clip(upper=1.0).values * m["mult"].astype(float).values)
        m["unit"] = m["position"].map(UNIT_OF_POSITION).fillna("OTHER")
        teams = pd.concat([gw[["game_id", "home_team"]].rename(columns={"home_team": "team"}),
                           gw[["game_id", "away_team"]].rename(columns={"away_team": "team"})])
        for g in teams.itertuples(index=False):
            t = m[m["team"] == g.team]
            row = {"game_id": g.game_id, "team": g.team, "n_injured": len(t)}
            for u in UNITS:
                row[f"pen_{u}"] = float(min(t.loc[t["unit"] == u, "pen"].sum(), cfg.unit_caps.get(u, 10.0)))
            rows.append(row)
    return pd.DataFrame(rows)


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
