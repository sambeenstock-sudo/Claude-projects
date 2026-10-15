"""Turn API responses into table rows and keep the player ID mapping current (used by the CLI commands)."""

from __future__ import annotations

from datetime import datetime

import duckdb
import pandas as pd

from . import db
from .config import Settings
from .players import load_overrides, map_players, nba_player_table
from .sgo import parse


def ingest_events(con: duckdb.DuckDBPyConnection, events: list[dict], snapshot_ts: datetime | None = None) -> dict:
    """Write events, teams, players and, depending on each event's state: pre-tip odds snapshots (needs
    ``snapshot_ts``), open/close lines, settled results and box scores (finished games)."""
    n = {"events": 0, "snapshots": 0, "closing_lines": 0, "results": 0, "player_stats": 0}
    ev_rows, teams, players, snaps, closes, results, pstats = [], [], [], [], [], [], []
    for ev in events:
        if ev.get("leagueID") not in (None, "NBA") or ev.get("type") not in (None, "match"):
            continue
        row = parse.event_row(ev)
        ev_rows.append({**row, "updated_at": snapshot_ts or datetime.now(parse.ET)})
        teams += parse.team_rows(ev)
        players += parse.player_rows(ev)
        if snapshot_ts is not None:
            snaps += parse.snapshot_rows(ev, snapshot_ts)
        if row["status"] == "final":
            closes += parse.closing_rows(ev)
            results += parse.result_rows(ev)
            pstats += parse.player_stat_rows(ev)
    n["events"] = db.upsert(con, "events", ev_rows)
    db.upsert(con, "teams", pd.DataFrame(teams).drop_duplicates("team_id") if teams else [])
    if players:
        p = pd.DataFrame(players).drop_duplicates("sgo_player_id")
        known = con.execute("SELECT sgo_player_id, nba_player_id, map_method FROM players").df()
        p = p.merge(known, on="sgo_player_id", how="left")
        db.upsert(con, "players", p)
    n["snapshots"] = db.upsert(con, "odds_snapshots", snaps, ignore=True)
    n["closing_lines"] = db.upsert(con, "closing_lines", closes)
    n["results"] = db.upsert(con, "results", results)
    n["player_stats"] = db.write_player_stats(con, pstats)
    return n


def refresh_player_map(con: duckdb.DuckDBPyConnection, settings: Settings) -> dict:
    """(Re)map every SGO player to an nba_api ID and copy the IDs onto SGO-sourced box scores."""
    if con.execute("SELECT count(*) FROM nba_players").fetchone()[0] == 0:
        db.upsert(con, "nba_players", nba_player_table())
    nba = con.execute("SELECT * FROM nba_players").df()
    sgo = con.execute("SELECT sgo_player_id, name, team_id FROM players").df()
    if sgo.empty:
        return {"players": 0}
    teams = con.execute(
        "SELECT nba_player_id, list(DISTINCT team) AS t FROM player_game_stats WHERE source = 'nba_api' GROUP BY 1"
    ).df()
    nba_teams = {int(r.nba_player_id): set(r.t) for r in teams.itertuples()}
    abbr = dict(con.execute("SELECT team_id, abbr FROM teams").fetchall())
    m = map_players(sgo, nba, load_overrides(settings.overrides_path), nba_teams, abbr)
    con.register("_m", m[["sgo_player_id", "nba_player_id", "map_method"]])
    con.execute(
        "UPDATE players SET nba_player_id = _m.nba_player_id, map_method = _m.map_method "
        "FROM _m WHERE players.sgo_player_id = _m.sgo_player_id"
    )
    con.execute(
        "UPDATE player_game_stats SET nba_player_id = p.nba_player_id FROM players p "
        "WHERE player_game_stats.source = 'sgo' AND player_game_stats.sgo_player_id = p.sgo_player_id"
    )
    con.unregister("_m")
    return m["map_method"].value_counts().to_dict()
