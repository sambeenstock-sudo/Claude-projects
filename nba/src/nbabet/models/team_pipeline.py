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


def features(
    con: duckdb.DuckDBPyConnection,
    expected_missing: pd.DataFrame | None = None,
    cfg: tf.TeamConfig | None = None,
    lag_availability: bool = False,
    state: dict | None = None,
) -> pd.DataFrame:
    """Features for every finished game and every upcoming SGO event. Finished games use who actually played;
    upcoming games use ``expected_missing`` (game_key, team, missing_min, missing_pts, missing_starters; default:
    nobody out). ``lag_availability``: finished games use who sat the team's previous game (pre-open knowledge)."""
    games = tf.games_frame(con.execute("SELECT * FROM team_game_stats").df())
    up = upcoming_games(con)
    allg = pd.concat([games, up], ignore_index=True) if len(up) else games
    f = tf.build(allg, cfg, state)
    missing = availability.team_missing(player_games(con))
    if lag_availability:
        missing = availability.lag_missing(missing)
    if expected_missing is not None and len(expected_missing):
        missing = pd.concat([missing, expected_missing], ignore_index=True)
    return tf.add_availability(f, missing)


def fit(f: pd.DataFrame, valid_season: str) -> TeamModel:
    """Train on finished games before ``valid_season``; early-stop and fit the error SDs on ``valid_season``."""
    done = f[f["margin"].notna() & (f["season"] >= TRAIN_FROM)]
    return TeamModel().fit(done[done["season"] < valid_season], done[done["season"] == valid_season])
