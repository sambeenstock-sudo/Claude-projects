"""Player ratings and lineup strength for the team model.

Each player's rating, before every game he plays, is a minutes-weighted average of his earlier games (recent games
count more, half-life 40 games; carried across seasons at 80% and across teams), shrunk toward a fringe-player level
with 400 pseudo-minutes, for two per-minute numbers: Hollinger game score and plus-minus. His expected minutes are
an average of his recent minutes (half-life 8 games).

A team's lineup strength for a game = the expected-minutes-weighted average rating of the players who play:
finished games use who actually played (known at tip); upcoming games use the expected lineup (the team's current
rotation and new arrivals, minus players listed out). Trades, signings and injuries move a team's rating
immediately instead of after games. Tested on 2024-26 (trained 2016-23): margin RMSE 14.18 -> 14.12, win log loss
0.5960 -> 0.5919 (see CLAUDE.md, team-model experiments).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..sgo.parse import norm_name

HALFLIFE, SEASON_CARRY, PSEUDO_MIN, MIN_HALFLIFE = 40.0, 0.8, 400.0, 8.0
# fringe-player level (minutes-weighted, first 300 career minutes, 2016-23): per minute
PRIOR = {"gs": 0.2726, "pm": -0.0549}
COLS = ["home_p_gs", "away_p_gs", "home_p_pm", "away_p_pm", "p_gs_diff", "p_pm_diff"]


def game_score(d: pd.DataFrame) -> pd.Series:
    return (
        d["pts"] + 0.4 * d["fgm"] - 0.7 * d["fga"] - 0.4 * (d["fta"] - d["ftm"]) + 0.7 * d["oreb"]
        + 0.3 * d["dreb"] + d["stl"] + 0.7 * d["ast"] + 0.7 * d["blk"] - 0.4 * d["pf"] - d["tov"]
    )  # fmt: skip


def rate(pgs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(played player-games with pre-game gs_r, pm_r, exp_min; each player's current rating after his last game:
    player_key, team, season, tip, gs_r, pm_r, exp_min)."""
    d = pgs[pgs["minutes"].fillna(0) > 0].copy()
    d = d.sort_values(["player_key", "tip"]).reset_index(drop=True)
    stat_cols = ["pts", "fgm", "fga", "fta", "ftm", "oreb", "dreb", "stl", "ast", "blk", "pf", "tov"]
    d[stat_cols] = d[stat_cols].fillna(0.0)
    x1 = (game_score(d) / d["minutes"]).to_numpy()
    x2 = (d["plus_minus"].fillna(0) / d["minutes"]).to_numpy()
    keys, seas, mins = d["player_key"].to_numpy(), d["season"].to_numpy(), d["minutes"].to_numpy()
    dec, mdec = 0.5 ** (1 / HALFLIFE), 0.5 ** (1 / MIN_HALFLIFE)
    n = len(d)
    gs_r, pm_r, exp_min = np.empty(n), np.empty(n), np.empty(n)
    now = []
    s1 = s2 = w = m = mw = 0.0
    for i in range(n):
        if i == 0 or keys[i] != keys[i - 1]:
            if i:
                now.append((i - 1, s1, s2, w, m, mw))
            s1 = s2 = w = m = mw = 0.0
        elif seas[i] != seas[i - 1]:
            s1, s2, w = s1 * SEASON_CARRY, s2 * SEASON_CARRY, w * SEASON_CARRY
        gs_r[i] = (s1 + PSEUDO_MIN * PRIOR["gs"]) / (w + PSEUDO_MIN)
        pm_r[i] = (s2 + PSEUDO_MIN * PRIOR["pm"]) / (w + PSEUDO_MIN)
        exp_min[i] = m / mw if mw > 0 else 12.0
        s1, s2, w = dec * s1 + mins[i] * x1[i], dec * s2 + mins[i] * x2[i], dec * w + mins[i]
        m, mw = mdec * m + mins[i], mdec * mw + 1.0
    if n:
        now.append((n - 1, s1, s2, w, m, mw))
    d["gs_r"], d["pm_r"], d["exp_min"] = gs_r, pm_r, exp_min
    last = pd.DataFrame(now, columns=["i", "s1", "s2", "w", "m", "mw"])
    cur = d.loc[last["i"], ["player_key", "player_name", "team", "season", "tip"]].reset_index(drop=True)
    cur["gs_r"] = (last["s1"] + PSEUDO_MIN * PRIOR["gs"]) / (last["w"] + PSEUDO_MIN)
    cur["pm_r"] = (last["s2"] + PSEUDO_MIN * PRIOR["pm"]) / (last["w"] + PSEUDO_MIN)
    cur["exp_min"] = (last["m"] / last["mw"]).where(last["mw"] > 0, 12.0)
    return d, cur


def _weighted(df: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    a = (
        df.assign(gw=df["exp_min"] * df["gs_r"], pw=df["exp_min"] * df["pm_r"])
        .groupby(keys)[["exp_min", "gw", "pw"]]
        .sum()
    )
    return pd.DataFrame({"p_gs": a["gw"] / a["exp_min"], "p_pm": a["pw"] / a["exp_min"]}).reset_index()


def finished_lineups(rated: pd.DataFrame) -> pd.DataFrame:
    """game_key, team, p_gs, p_pm for finished games from the players who played."""
    return _weighted(rated, ["game_key", "team"])


def lag_lineups(lineups: pd.DataFrame, tips: pd.DataFrame) -> pd.DataFrame:
    """Each team's previous game's lineup strength (what was knowable before the opening line without an injury
    report), for the backtest. ``tips``: game_key, tip."""
    x = lineups.merge(tips, on="game_key").sort_values("tip")
    x[["p_gs", "p_pm"]] = x.groupby("team")[["p_gs", "p_pm"]].shift(1)
    return x.dropna(subset=["p_gs"])[["game_key", "team", "p_gs", "p_pm"]]


def upcoming_lineups(
    rated: pd.DataFrame,
    current: pd.DataFrame,
    games: pd.DataFrame,
    rosters: pd.DataFrame | None = None,
    out: pd.DataFrame | None = None,
    lookback: int = 15,
) -> pd.DataFrame:
    """game_key, team, p_gs, p_pm for upcoming games. Lineup = the team's rotation (played in one of its last
    ``lookback`` games, latest game for this team) plus ``rosters`` (player_key, team: e.g. SportsGameOdds' current
    rosters, which list new arrivals), minus ``out`` (player names, optional team)."""
    if games.empty:
        return pd.DataFrame(columns=["game_key", "team", "p_gs", "p_pm"])
    team_games = rated[["team", "game_key", "tip"]].drop_duplicates().sort_values("tip")
    recent = team_games.groupby("team").tail(lookback)
    rot = rated.merge(recent[["team", "game_key"]], on=["team", "game_key"])[["team", "player_key"]].drop_duplicates()
    cur = current.set_index("player_key")
    rot = rot[rot["player_key"].map(cur["team"]) == rot["team"]]  # still with that team as far as we know
    if rosters is not None and len(rosters):
        extra = rosters[rosters["player_key"].isin(cur.index)][["team", "player_key"]]
        rot = pd.concat([rot[~rot["player_key"].isin(extra["player_key"])], extra]).drop_duplicates()
    if out is not None and len(out):
        names = set(out["player"].dropna().map(norm_name))
        rot = rot[~rot["player_key"].map(cur["player_name"]).map(norm_name).isin(names)]
    lineup = rot.join(cur[["gs_r", "pm_r", "exp_min"]], on="player_key")
    strength = _weighted(lineup, ["team"])
    rows = []
    for g in games.itertuples():
        for team in (g.home, g.away):
            r = strength[strength["team"] == team]
            if len(r):
                rows.append(
                    {"game_key": g.game_key, "team": team, "p_gs": r["p_gs"].iloc[0], "p_pm": r["p_pm"].iloc[0]}
                )
    return pd.DataFrame(rows, columns=["game_key", "team", "p_gs", "p_pm"])


def add_lineups(f: pd.DataFrame, lineups: pd.DataFrame) -> pd.DataFrame:
    """Join lineup strength onto the game features as home_/away_ columns (league-typical values when missing)."""
    out = f.copy()
    for side in ("home", "away"):
        x = lineups.rename(columns={"team": side, "p_gs": f"{side}_p_gs", "p_pm": f"{side}_p_pm"})
        out = out.merge(x[["game_key", side, f"{side}_p_gs", f"{side}_p_pm"]], on=["game_key", side], how="left")
    fill = {"gs": lineups["p_gs"].mean() if len(lineups) else PRIOR["gs"],
            "pm": lineups["p_pm"].mean() if len(lineups) else 0.0}  # fmt: skip
    for side in ("home", "away"):
        out[f"{side}_p_gs"] = out[f"{side}_p_gs"].fillna(fill["gs"])
        out[f"{side}_p_pm"] = out[f"{side}_p_pm"].fillna(fill["pm"])
    out["p_gs_diff"] = out["home_p_gs"] - out["away_p_gs"]
    out["p_pm_diff"] = out["home_p_pm"] - out["away_p_pm"]
    return out
