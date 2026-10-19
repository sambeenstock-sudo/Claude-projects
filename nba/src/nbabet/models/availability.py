"""Who is missing: per team and game, the usual minutes and points of rotation players who don't play.

A rotation player for a team-game = played for that team in at least ``min_games`` of its previous ``lookback``
games this season, averaging ``min_avg_minutes`` or more, and his most recent appearance before this game was for this
team (so traded players don't count as missing). Missing = rotation player with no minutes in this game; ESPN box
scores drop long-term absentees entirely, so absence is judged against the team's history, not the box score rows.

Averages use previous games only. Who took the floor is known at tip-off (inactive lists, starting lineups), not days
earlier, so live picks use the expected status (see Phase 5) and early bets carry that uncertainty.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd


def team_missing(
    pgs: pd.DataFrame, lookback: int = 15, min_games: int = 3, min_avg_minutes: float = 12.0, window: int = 10
) -> pd.DataFrame:
    """game_key, team -> missing_min, missing_pts, missing_n, missing_starters.

    ``pgs``: player_key, season, team, game_key, tip, minutes, pts, starter (one row per player appearance;
    DNP rows may have 0 minutes or be absent)."""
    d = pgs[pgs["team"].notna()].copy()
    d["played"] = d["minutes"].fillna(0) > 0
    games = d[["season", "team", "game_key", "tip"]].drop_duplicates(["team", "game_key"]).sort_values("tip")
    games["gi"] = games.groupby(["season", "team"]).cumcount()
    p = d[d["played"]].merge(games[["team", "game_key", "gi"]], on=["team", "game_key"])
    # each player's last team before every game, to drop traded/released players
    lt = d[d["played"]][["player_key", "tip", "team"]].sort_values("tip")
    lt["t"] = pd.to_datetime(lt["tip"], utc=True).astype("int64")
    last_team = {k: (g["t"].to_numpy(), g["team"].to_numpy()) for k, g in lt.groupby("player_key")}
    out = []
    for (season, team), tg in games.groupby(["season", "team"], sort=False):
        tp = p[(p["season"] == season) & (p["team"] == team)]
        if tp.empty:
            continue
        n = int(tg["gi"].max()) + 1
        players = tp["player_key"].unique()
        idx = {k: i for i, k in enumerate(players)}
        played = np.zeros((n, len(players)), bool)
        mins = np.full((n, len(players)), np.nan)
        pts = np.full((n, len(players)), np.nan)
        starter = np.zeros((n, len(players)), bool)
        r, c = tp["gi"].to_numpy(), tp["player_key"].map(idx).to_numpy()
        played[r, c], mins[r, c], pts[r, c] = True, tp["minutes"].to_numpy(), tp["pts"].to_numpy()
        starter[r, c] = tp["starter"].fillna(False).to_numpy(bool)
        for g in tg.itertuples():
            lo = max(0, g.gi - lookback)
            if g.gi == 0:
                continue
            prev_played = played[lo : g.gi]
            cnt = prev_played.sum(axis=0)
            lo_w = max(0, g.gi - window)
            with np.errstate(invalid="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                avg_min = np.nanmean(mins[lo_w : g.gi], axis=0) if g.gi - lo_w else np.full(len(players), np.nan)
                avg_pts = np.nanmean(pts[lo_w : g.gi], axis=0) if g.gi - lo_w else np.full(len(players), np.nan)
            start_share = starter[lo_w : g.gi].sum(axis=0) / np.maximum(played[lo_w : g.gi].sum(axis=0), 1)
            rot = (cnt >= min_games) & (np.nan_to_num(avg_min) >= min_avg_minutes)
            miss = rot & ~played[g.gi]
            if not miss.any():
                out.append((g.game_key, team, 0.0, 0.0, 0, 0))
                continue
            keys = [players[i] for i in np.flatnonzero(miss)]
            keep = [k for k in keys if _last_team(last_team, k, g.tip) == team]
            sel = [idx[k] for k in keep]
            out.append(
                (g.game_key, team, float(np.nansum(avg_min[sel])), float(np.nansum(avg_pts[sel])), len(sel),
                 int((start_share[sel] >= 0.5).sum()))
            )  # fmt: skip
    return pd.DataFrame(
        out, columns=["game_key", "team", "missing_min", "missing_pts", "missing_n", "missing_starters"]
    )


def _last_team(last_team: dict, player_key, tip) -> str | None:
    tips, teams = last_team.get(player_key, (None, None))
    if tips is None:
        return None
    i = np.searchsorted(tips, pd.Timestamp(tip).value, side="left")
    return teams[i - 1] if i > 0 else None


def lag_missing(missing: pd.DataFrame) -> pd.DataFrame:
    """Availability as known before the opening line: each team's missing players from its *previous* game (who sat
    last time is assumed to sit again). Used by the backtest, which bets at opening prices."""
    m = missing.assign(_d=missing["game_key"].str[:10]).sort_values(["team", "_d"])
    cols = [c for c in ("missing_min", "missing_pts", "missing_n", "missing_starters") if c in m]
    m[cols] = m.groupby("team")[cols].shift(1).fillna(0.0)
    return m.drop(columns="_d")
