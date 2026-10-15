"""Pre-game player features for the props model (one row per player-game, every value from earlier games only).

Minutes: last-3 / last-10 / season averages over games played, starting rate, whether he started last time, games
played, rest. Rates (points, rebounds, assists per minute): season, last 10, last 3, career, and a position prior
(league average for his position over earlier games); shrunk blends are built in props.py. Context from the team
features: expected pace and total, expected margin from his team's side (blowout risk), his team's and the
opponent's missing rotation players, and how much the opponent allows to his position per minute relative to the
league (rolling, earlier games only).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

STATS = ("pts", "reb", "ast")
POS = {"PG": "G", "SG": "G", "G": "G", "SF": "F", "PF": "F", "F": "F", "C": "C"}


def _roll(g, col: str, n: int):
    return g[col].transform(lambda s: s.shift(1).rolling(n, min_periods=1).sum())


def player_frame(pgs: pd.DataFrame) -> pd.DataFrame:
    """``pgs``: ESPN player rows (player_key, season, team, opp, home, game_key, tip, minutes, pts, reb, ast,
    starter, position). Returns played games and features; games a player sat out are dropped. Rows flagged
    ``upcoming`` (games not played yet, stats NaN) are kept and get features from the games before them."""
    d = pgs.copy()
    d["pos"] = d["position"].map(POS).fillna("F")
    up = d["upcoming"].fillna(False).astype(bool) if "upcoming" in d else pd.Series(False, index=d.index)
    d = d[(d["minutes"].fillna(0) > 0) | up].sort_values(["player_key", "tip"]).reset_index(drop=True)
    gp = d.groupby("player_key", sort=False)
    gs = d.groupby(["player_key", "season"], sort=False)
    out = d[["player_key", "season", "team", "opp", "home", "game_key", "tip", "pos", "minutes", "starter",
             *STATS]].copy()  # fmt: skip
    for n in (3, 10):
        out[f"min_l{n}"] = _roll(gp, "minutes", n) / gp["minutes"].transform(
            lambda s, n=n: s.shift(1).rolling(n, 1).count()
        )
    out["games_season"] = gs.cumcount()
    out["min_season"] = gs["minutes"].transform(lambda s: s.shift(1).expanding().mean())
    out["start_l10"] = gp["starter"].transform(lambda s: s.astype(float).shift(1).rolling(10, 1).mean())
    out["started_last"] = gp["starter"].transform(lambda s: s.astype(float).shift(1))
    out["career_games"] = gp.cumcount()
    prev_tip = gp["tip"].shift(1)
    out["rest"] = ((d["tip"] - prev_tip).dt.total_seconds() / 86400).clip(upper=10).fillna(10)
    for st in STATS:
        for n in (3, 10):
            out[f"{st}_l{n}"] = _roll(gp, st, n) / _roll(gp, "minutes", n)
        cs = gs[st].transform(lambda s: s.shift(1).cumsum())
        cm = gs["minutes"].transform(lambda s: s.shift(1).cumsum())
        out[f"{st}_season"] = cs / cm
        out[f"{st}_season_min"] = cm
        ccs = gp[st].transform(lambda s: s.shift(1).cumsum())
        ccm = gp["minutes"].transform(lambda s: s.shift(1).cumsum())
        out[f"{st}_career"] = ccs / ccm
        out[f"{st}_career_min"] = ccm
    out = _position_prior(out)
    return out


def _position_prior(f: pd.DataFrame) -> pd.DataFrame:
    """League per-minute rate for each position from games that tipped strictly before this one."""
    cols = ["minutes", *STATS]
    t = f[["pos", "tip", *cols]].fillna({c: 0.0 for c in cols}).groupby(["pos", "tip"]).sum().sort_index()
    before = t.groupby(level="pos").cumsum() - t  # totals up to, not including, each tip time
    for st in STATS:
        before[f"{st}_pos"] = before[st] / before["minutes"].replace(0, np.nan)
    f = f.merge(before[[f"{st}_pos" for st in STATS]].reset_index(), on=["pos", "tip"], how="left")
    return f.sort_values("tip", kind="stable").reset_index(drop=True)


def opponent_allowed(f: pd.DataFrame, halflife: float = 15.0) -> pd.DataFrame:
    """Per (game, defending team, position): how much the defense allowed per minute relative to the league's
    position average, as an exponentially weighted average of its *earlier* games. Returns game_key, opp, pos,
    opp_<stat>_factor."""
    agg = {"minutes": "sum", **{st: "sum" for st in STATS}, **{f"{st}_pos": "mean" for st in STATS}}
    rows = f.groupby(["game_key", "tip", "opp", "pos"], sort=False).agg(agg).reset_index()
    rows = rows.sort_values("tip")
    a = 1 - 0.5 ** (1 / halflife)
    for st in STATS:  # relative to the position's league rate *before* this game (no future data)
        rows[f"{st}_rate"] = rows[st] / rows["minutes"] / rows[f"{st}_pos"]
        rows[f"opp_{st}_factor"] = rows.groupby(["opp", "pos"])[f"{st}_rate"].transform(
            lambda s: s.shift(1).ewm(alpha=a, min_periods=3).mean()
        )
    keep = ["game_key", "opp", "pos"] + [f"opp_{st}_factor" for st in STATS]
    return rows[keep]
