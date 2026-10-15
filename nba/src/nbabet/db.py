"""DuckDB schema and upserts.

events             one row per SGO event (game), status and final score
teams, players     SGO teams/players; players.nba_player_id is the mapping to nba_api (see players.py)
nba_players        nba_api's player list (bundled with nba_api, no network needed)
odds_snapshots     append-only: every pre-tip price seen (consensus + each book) at each collect run
closing_lines      open/close per book and consensus, from SGO (only games since 2026-01-01 are reliable)
player_game_stats  box scores (source 'nba_api' or 'sgo'), minutes, counting stats, usage rate
results            settled score of every market and its outcome at the consensus close
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    event_id VARCHAR PRIMARY KEY, season VARCHAR, starts_at TIMESTAMPTZ, game_key VARCHAR,
    home_team_id VARCHAR, away_team_id VARCHAR, home_abbr VARCHAR, away_abbr VARCHAR,
    status VARCHAR, finalized BOOLEAN, home_score DOUBLE, away_score DOUBLE, updated_at TIMESTAMPTZ);
CREATE TABLE IF NOT EXISTS teams (
    team_id VARCHAR PRIMARY KEY, abbr VARCHAR, name VARCHAR, short_name VARCHAR);
CREATE TABLE IF NOT EXISTS players (
    sgo_player_id VARCHAR PRIMARY KEY, name VARCHAR, first_name VARCHAR, last_name VARCHAR, team_id VARCHAR,
    norm_name VARCHAR, nba_player_id BIGINT, map_method VARCHAR);
CREATE TABLE IF NOT EXISTS nba_players (
    nba_player_id BIGINT PRIMARY KEY, full_name VARCHAR, norm_name VARCHAR, is_active BOOLEAN);
CREATE TABLE IF NOT EXISTS odds_snapshots (
    event_id VARCHAR, odd_id VARCHAR, stat_id VARCHAR, entity VARCHAR, period VARCHAR, bet_type VARCHAR,
    side VARCHAR, bookmaker VARCHAR, odds DOUBLE, line DOUBLE, fair_odds DOUBLE, fair_line DOUBLE,
    snapshot_ts TIMESTAMPTZ, PRIMARY KEY (event_id, odd_id, bookmaker, snapshot_ts));
CREATE TABLE IF NOT EXISTS closing_lines (
    event_id VARCHAR, odd_id VARCHAR, stat_id VARCHAR, entity VARCHAR, period VARCHAR, bet_type VARCHAR,
    side VARCHAR, bookmaker VARCHAR, open_odds DOUBLE, open_line DOUBLE, close_odds DOUBLE, close_line DOUBLE,
    PRIMARY KEY (event_id, odd_id, bookmaker));
CREATE TABLE IF NOT EXISTS player_game_stats (
    source VARCHAR, game_key VARCHAR, event_id VARCHAR, nba_game_id VARCHAR, season VARCHAR, game_date DATE,
    player_ref VARCHAR, nba_player_id BIGINT, sgo_player_id VARCHAR, espn_player_id BIGINT, player_name VARCHAR,
    position VARCHAR, team VARCHAR, dnp BOOLEAN, tip TIMESTAMPTZ, season_type VARCHAR,
    opp VARCHAR, home BOOLEAN, starter BOOLEAN, minutes DOUBLE, pts DOUBLE, reb DOUBLE, oreb DOUBLE, dreb DOUBLE,
    ast DOUBLE, fgm DOUBLE, fga DOUBLE, fg3m DOUBLE, fg3a DOUBLE, ftm DOUBLE, fta DOUBLE, tov DOUBLE, stl DOUBLE,
    blk DOUBLE, pf DOUBLE, plus_minus DOUBLE, usage DOUBLE,
    PRIMARY KEY (source, game_key, player_ref));
CREATE TABLE IF NOT EXISTS team_game_stats (
    game_key VARCHAR, espn_game_id BIGINT, season VARCHAR, season_type VARCHAR, tip TIMESTAMPTZ, team VARCHAR,
    opp VARCHAR, home BOOLEAN, pts DOUBLE, opp_pts DOUBLE, fga DOUBLE, fgm DOUBLE, fg3a DOUBLE, fta DOUBLE,
    oreb DOUBLE, dreb DOUBLE, ast DOUBLE, tov DOUBLE, poss DOUBLE, PRIMARY KEY (game_key, team));
CREATE TABLE IF NOT EXISTS results (
    event_id VARCHAR, odd_id VARCHAR, stat_id VARCHAR, entity VARCHAR, period VARCHAR, bet_type VARCHAR,
    side VARCHAR, score DOUBLE, close_line DOUBLE, outcome_at_close VARCHAR, PRIMARY KEY (event_id, odd_id));
"""

PSTAT_COLS = [
    "source",
    "game_key",
    "event_id",
    "nba_game_id",
    "season",
    "game_date",
    "player_ref",
    "nba_player_id",
    "sgo_player_id",
    "espn_player_id",
    "player_name",
    "position",
    "team",
    "dnp",
    "tip",
    "season_type",
    "opp",
    "home",
    "starter",
    "minutes",
    "pts",
    "reb",
    "oreb",
    "dreb",
    "ast",
    "fgm",
    "fga",
    "fg3m",
    "fg3a",
    "ftm",
    "fta",
    "tov",
    "stl",
    "blk",
    "pf",
    "plus_minus",
    "usage",
]


def connect(path: Path | str) -> duckdb.DuckDBPyConnection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute(SCHEMA)
    migrate(con)
    return con


def migrate(con: duckdb.DuckDBPyConnection) -> list[str]:
    """Add columns that exist in SCHEMA but not in an older database file (CREATE IF NOT EXISTS won't)."""
    ref = duckdb.connect(":memory:")
    ref.execute(SCHEMA)
    q = "SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = 'main'"
    want = ref.execute(q).fetchall()
    have = {(t, c) for t, c, _ in con.execute(q).fetchall()}
    added = []
    for t, c, typ in want:
        if (t, c) not in have:
            con.execute(f'ALTER TABLE {t} ADD COLUMN "{c}" {typ}')
            added.append(f"{t}.{c}")
    return added


def _df(rows) -> pd.DataFrame:
    return rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)


def upsert(con: duckdb.DuckDBPyConnection, table: str, rows, ignore: bool = False) -> int:
    """Insert rows (list of dicts or DataFrame), replacing rows with the same primary key (or keeping the old row
    when ``ignore``: odds_snapshots is append-only). Returns the number of rows sent."""
    df = _df(rows)
    if df.empty:
        return 0
    con.register("_up", df)
    try:
        con.execute(f"INSERT OR {'IGNORE' if ignore else 'REPLACE'} INTO {table} BY NAME SELECT * FROM _up")
    finally:
        con.unregister("_up")
    return len(df)


def add_usage(df: pd.DataFrame) -> pd.DataFrame:
    """Usage rate (share of team possessions used while on the floor), from the box score:
    100 * (FGA + 0.44 FTA + TOV) * (team minutes / 5) / (minutes * (team FGA + 0.44 team FTA + team TOV))."""
    d = df.copy()
    used = d["fga"].fillna(0) + 0.44 * d["fta"].fillna(0) + d["tov"].fillna(0)
    g = d.assign(_used=used).groupby(["source", "game_key", "team"])
    team_used, team_min = g["_used"].transform("sum"), g["minutes"].transform("sum")
    with np.errstate(divide="ignore", invalid="ignore"):
        usage = 100 * used * (team_min / 5) / (d["minutes"] * team_used)
    d["usage"] = usage.where((d["minutes"] > 0) & (team_used > 0))
    return d


def add_starters(df: pd.DataFrame) -> pd.DataFrame:
    """ESPN rows carry the real starter flag. nba_api's game log and SGO results don't, so there the team's five
    highest-minute players in a game are treated as starters (right for most games; wrong when a starter is hurt
    early or in blowouts)."""
    d = df.copy()
    if "starter" in d and d["starter"].notna().all():
        return d
    rank = d.groupby(["source", "game_key", "team"])["minutes"].rank(method="first", ascending=False)
    d["starter"] = rank <= 5
    return d


def write_player_stats(con: duckdb.DuckDBPyConnection, rows) -> int:
    df = _df(rows)
    if df.empty:
        return 0
    df = add_starters(add_usage(df))
    ref = df.get("sgo_player_id", pd.Series(None, index=df.index, dtype=object))
    if "espn_player_id" in df:
        ref = ref.where(ref.notna(), "espn:" + df["espn_player_id"].astype("Int64").astype(str))
    df["player_ref"] = np.where(df["nba_player_id"].notna(), df["nba_player_id"].astype("Int64").astype(str), ref)
    for c in PSTAT_COLS:
        if c not in df:
            df[c] = None
    return upsert(con, "player_game_stats", df[PSTAT_COLS])


def counts(con: duckdb.DuckDBPyConnection) -> dict:
    return {
        t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in (
            "events",
            "teams",
            "players",
            "nba_players",
            "odds_snapshots",
            "closing_lines",
            "player_game_stats",
            "team_game_stats",
            "results",
        )
    }
