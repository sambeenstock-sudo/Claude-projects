from datetime import timedelta

import pandas as pd
import pytest

from nbabet import db
from nbabet.ingest import ingest_events
from nbabet.sgo import parse


@pytest.fixture
def con():
    return db.connect(":memory:")


def test_ingest_finished_and_upcoming(con, upcoming, final_2026, final_2025):
    snap = parse.starts_at(upcoming) - timedelta(hours=5)
    n = ingest_events(con, [upcoming, final_2026, final_2025], snapshot_ts=snap)
    c = db.counts(con)
    assert c["events"] == 3 and c["teams"] == 6
    assert n["snapshots"] > 0 and c["odds_snapshots"] == n["snapshots"]
    # snapshots only for the game that hasn't tipped
    assert con.execute("SELECT DISTINCT event_id FROM odds_snapshots").fetchall() == [(upcoming["eventID"],)]
    # closing lines only for the 2026 game; results for both finished games
    assert con.execute("SELECT DISTINCT event_id FROM closing_lines").fetchall() == [(final_2026["eventID"],)]
    assert con.execute("SELECT count(DISTINCT event_id) FROM results").fetchone()[0] == 2
    ps = con.execute("SELECT * FROM player_game_stats WHERE sgo_player_id = 'AJ_GREEN_1_NBA'").df()
    assert len(ps) == 1 and ps["minutes"].iloc[0] == pytest.approx(32.18) and ps["source"].iloc[0] == "sgo"


def test_snapshots_are_append_only(con, upcoming):
    t0 = parse.starts_at(upcoming) - timedelta(hours=10)
    a = ingest_events(con, [upcoming], snapshot_ts=t0)["snapshots"]
    ingest_events(con, [upcoming], snapshot_ts=t0)  # same run again: no duplicates
    assert con.execute("SELECT count(*) FROM odds_snapshots").fetchone()[0] == a
    ingest_events(con, [upcoming], snapshot_ts=t0 + timedelta(hours=2))  # later run: kept alongside
    assert con.execute("SELECT count(*) FROM odds_snapshots").fetchone()[0] == 2 * a
    assert con.execute("SELECT count(DISTINCT snapshot_ts) FROM odds_snapshots").fetchone()[0] == 2


def test_usage_and_starters():
    rows = []
    for i, m in enumerate([36, 34, 32, 30, 28, 20, 15, 10]):
        rows.append({"source": "x", "game_key": "g", "team": "AAA", "minutes": m, "fga": 10 - i, "fta": 2, "tov": 1})
    d = db.add_starters(db.add_usage(pd.DataFrame(rows)))
    assert d["starter"].sum() == 5 and d.loc[d["minutes"] == 36, "starter"].iloc[0]
    # usage of all players, minute-weighted, averages to 20% (one of five on the floor)
    assert (d["usage"] * d["minutes"]).sum() / d["minutes"].sum() == pytest.approx(20.0)


def test_write_player_stats_upserts(con, final_2026):
    rows = parse.player_stat_rows(final_2026)
    db.write_player_stats(con, rows)
    db.write_player_stats(con, rows)
    assert con.execute("SELECT count(*) FROM player_game_stats").fetchone()[0] == len(rows)


def test_migrate_adds_new_columns(tmp_path):
    import duckdb

    p = tmp_path / "old.duckdb"
    old = duckdb.connect(str(p))
    old.execute(
        "CREATE TABLE player_game_stats (source VARCHAR, game_key VARCHAR, player_ref VARCHAR, "
        "PRIMARY KEY (source, game_key, player_ref))"
    )
    old.close()
    con = db.connect(p)
    cols = {
        r[0]
        for r in con.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'player_game_stats'"
        ).fetchall()
    }
    assert {"espn_player_id", "position", "dnp", "usage"} <= cols


def test_box_scores_fall_back_to_sgo_until_espn_has_the_game(con, final_2026):
    ingest_events(con, [final_2026])
    assert db.fill_box_from_sgo(con)["sgo_box_players"] > 0
    gk = con.execute("SELECT game_key, home_score, away_score, starts_at FROM events").fetchone()
    t = con.execute("SELECT home, pts, opp_pts, poss, tip FROM team_game_stats WHERE game_key = ?", [gk[0]]).df()
    assert len(t) >= 1 and (t["poss"] > 0).all() and (t["tip"] == gk[3]).all()  # fixture is trimmed to a few players
    for r in t.itertuples():  # points come from the final score, from the team's side
        assert (r.pts, r.opp_pts) == ((gk[1], gk[2]) if r.home else (gk[2], gk[1]))
    box = con.execute("SELECT * FROM player_game_stats WHERE source = 'sgo_box'").df()
    assert box["tip"].notna().all() and (box["game_key"] == gk[0]).all()
    # once ESPN has the game, the fill is dropped
    row = box.iloc[0].to_dict() | {"source": "espn", "player_ref": "espn:1"}
    db.write_player_stats(con, pd.DataFrame([row]))
    db.fill_box_from_sgo(con)
    assert con.execute("SELECT count(*) FROM player_game_stats WHERE source = 'sgo_box'").fetchone()[0] == 0
