"""Team model data flow: box scores + schedule -> features (with availability) -> fit / predict."""

from __future__ import annotations

import duckdb
import pandas as pd

from . import availability
from . import team_features as tf
from .team_model import TeamModel

TRAIN_FROM = "2016-17"  # 2015-16 only warms up the ratings


def player_games(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute(
        "SELECT player_ref AS player_key, season, team, game_key, tip, minutes, pts, starter "
        "FROM player_game_stats WHERE source IN ('espn', 'sgo_box')"
    ).df()


def upcoming_games(
    con: duckdb.DuckDBPyConnection, after: pd.Timestamp | None = None, schedule: bool = True
) -> pd.DataFrame:
    """Games not yet in the box scores, in the games_frame layout (no scores): scheduled SGO events, plus (with
    ``schedule``) every unplayed game of the season schedule, so games get model numbers before any odds exist.
    Where both have a game, the SGO event's tip time wins."""
    q = (
        "SELECT game_key, season, 'regular' AS season_type, starts_at AS tip, home_abbr AS home, away_abbr AS away "
        "FROM events WHERE status IN ('scheduled', 'live') AND game_key NOT IN (SELECT game_key FROM team_game_stats)"
    )
    if schedule:
        q = f"""SELECT * FROM ({q}) UNION ALL
            SELECT game_key, season, season_type, tip, home, away FROM schedule
            WHERE NOT completed AND game_key NOT IN (SELECT game_key FROM team_game_stats)
              AND game_key NOT IN (SELECT game_key FROM events WHERE status IN ('scheduled', 'live', 'final'))"""
    g = con.execute(q).df()
    if after is not None and len(g):
        g = g[g["tip"] >= after]
    return g.assign(home_pts=float("nan"), away_pts=float("nan"), poss=float("nan"))


def player_box(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Player box scores for the player ratings."""
    return con.execute(
        "SELECT player_ref AS player_key, player_name, season, team, game_key, tip, minutes, pts, fgm, fga, fg3m, "
        "fg3a, ftm, fta, oreb, dreb, ast, stl, blk, tov, pf, plus_minus FROM player_game_stats "
        "WHERE source IN ('espn', 'sgo_box')"
    ).df()


def sgo_rosters(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """player_key, team from SportsGameOdds' current rosters (they list new arrivals before they play)."""
    from .props_pipeline import sgo_player_keys  # props_pipeline imports this module

    k = sgo_player_keys(con).dropna(subset=["player_key", "team"])
    return k[["player_key", "team"]].drop_duplicates("player_key")


def features(
    con: duckdb.DuckDBPyConnection,
    expected_missing: pd.DataFrame | None = None,
    cfg: tf.TeamConfig | None = None,
    lag_availability: bool = False,
    state: dict | None = None,
    out: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Features for every finished game and every upcoming game. Finished games use who actually played; upcoming
    games use the expected lineups minus ``out`` (player, team: players expected to sit) and ``expected_missing``
    (game_key, team, missing_min, missing_pts, missing_starters; built from ``out`` when not given).
    ``lag_availability``: finished games use who played / sat the team's previous game (pre-open knowledge)."""
    from . import player_ratings as pr

    games = tf.games_frame(con.execute("SELECT * FROM team_game_stats").df())
    up = upcoming_games(con)
    allg = pd.concat([games, up], ignore_index=True) if len(up) else games
    f = tf.build(allg, cfg, state)
    # ratings on luck-adjusted scores (3-point shooting at the league rate)
    box = player_box(con)
    threes = box.groupby(["game_key", "team"], as_index=False)[["fg3m", "fg3a"]].sum()
    lk = tf.build(tf.luck_adjusted(allg, threes), cfg)
    f = f.merge(lk[["game_key"] + tf.LUCK_COLS].rename(columns=dict(zip(tf.LUCK_COLS, tf.LUCK))), on="game_key",
                how="left")  # fmt: skip
    # lineup strength from player ratings
    rated, current = pr.rate(box)
    lineups = pr.finished_lineups(rated)
    if lag_availability:
        lineups = pr.lag_lineups(lineups, games[["game_key", "tip"]])
    if len(up):
        lineups = pd.concat([lineups, pr.upcoming_lineups(rated, current, up, sgo_rosters(con), out)])
    f = pr.add_lineups(f, lineups)
    # who's missing
    missing = availability.team_missing(player_games(con))
    if lag_availability:
        missing = availability.lag_missing(missing)
    if expected_missing is None and out is not None and len(out) and len(up):
        from .props_pipeline import expected_missing as _expected_missing

        expected_missing = _expected_missing(player_games_named(con), up, out)
    if expected_missing is not None and len(expected_missing):
        missing = pd.concat([missing, expected_missing], ignore_index=True)
    return tf.add_availability(f, missing)


def player_games_named(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute(
        "SELECT player_ref AS player_key, player_name, season, team, game_key, tip, minutes, pts, starter "
        "FROM player_game_stats WHERE source IN ('espn', 'sgo_box')"
    ).df()


def fit(f: pd.DataFrame, valid_season: str) -> TeamModel:
    """Train on finished games before ``valid_season``; early-stop and fit the error SDs on ``valid_season``."""
    done = f[f["margin"].notna() & (f["season"] >= TRAIN_FROM)]
    return TeamModel().fit(done[done["season"] < valid_season], done[done["season"] == valid_season])
