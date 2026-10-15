import json

from typer.testing import CliRunner

from nbabet.stats.nba import parse_gamelog

# The shape nba_api's LeagueGameLog returns (headers/rowSet). stats.nba.com is blocked in the environment these
# tests were written in, so this is hand-built from the documented columns rather than a saved response.
GAMELOG = {
    "resultSets": [
        {
            "headers": [
                "SEASON_ID",
                "PLAYER_ID",
                "PLAYER_NAME",
                "TEAM_ID",
                "TEAM_ABBREVIATION",
                "TEAM_NAME",
                "GAME_ID",
                "GAME_DATE",
                "MATCHUP",
                "WL",
                "MIN",
                "FGM",
                "FGA",
                "FG_PCT",
                "FG3M",
                "FG3A",
                "FG3_PCT",
                "FTM",
                "FTA",
                "FT_PCT",
                "OREB",
                "DREB",
                "REB",
                "AST",
                "STL",
                "BLK",
                "TOV",
                "PF",
                "PTS",
                "PLUS_MINUS",
                "FANTASY_PTS",
                "VIDEO_AVAILABLE",
            ],
            "rowSet": [
                [
                    "22025",
                    1630533,
                    "AJ Green",
                    1610612749,
                    "MIL",
                    "Milwaukee Bucks",
                    "0022500777",
                    "2026-02-09",
                    "MIL @ ORL",
                    "L",
                    32,
                    5,
                    9,
                    0.556,
                    5,
                    8,
                    0.625,
                    0,
                    0,
                    0,
                    0,
                    6,
                    6,
                    1,
                    0,
                    0,
                    0,
                    1,
                    15,
                    -17,
                    21.2,
                    1,
                ],
                [
                    "22025",
                    1628371,
                    "Jonathan Isaac",
                    1610612753,
                    "ORL",
                    "Orlando Magic",
                    "0022500777",
                    "2026-02-09",
                    "ORL vs. MIL",
                    "W",
                    20,
                    3,
                    5,
                    0.6,
                    0,
                    1,
                    0,
                    2,
                    2,
                    1,
                    2,
                    4,
                    6,
                    1,
                    1,
                    2,
                    0,
                    2,
                    8,
                    12,
                    20.1,
                    1,
                ],
            ],
        }
    ]
}


def test_parse_gamelog_builds_the_shared_game_key():
    d = parse_gamelog(GAMELOG, "2025-26")
    assert list(d["game_key"]) == ["2026-02-09_MIL_ORL"] * 2  # same key the SGO parser builds
    aj = d.iloc[0]
    assert aj["team"] == "MIL" and aj["opp"] == "ORL" and not aj["home"] and aj["minutes"] == 32 and aj["pts"] == 15
    assert d.iloc[1]["home"] and d.iloc[1]["opp"] == "MIL"


def test_cli_dry_runs_spend_nothing(tmp_settings):
    from nbabet.cli import app

    r = CliRunner()
    for args in (
        ["collect", "--dry-run"],
        ["close", "--dry-run"],
        ["backfill", "--start", "2026-01-05", "--end", "2026-01-11", "--dry-run"],
    ):
        out = r.invoke(app, args)
        assert out.exit_code == 0, out.output
        assert "would GET" in out.output or "about" in out.output
    log = [json.loads(x) for x in tmp_settings.usage_log.read_text().splitlines()]
    assert len(log) == 3 and all(x["dry_run"] and x["objects"] == 0 for x in log)
    assert log[2]["estimated_objects"] == 52  # 7 days * 7.5
