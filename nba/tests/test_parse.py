"""Parser tests against trimmed real SportsGameOdds responses (tests/fixtures/sgo_*.json)."""

from datetime import UTC, datetime

import pytest

from nbabet.sgo import parse


def test_parse_odd_id_handles_players_and_combo_stats():
    assert parse.parse_odd_id("points-home-game-ml-home") == {
        "stat_id": "points",
        "entity": "home",
        "period": "game",
        "bet_type": "ml",
        "side": "home",
    }
    m = parse.parse_odd_id("points+rebounds+assists-AJ_GREEN_1_NBA-game-ou-over")
    assert m["stat_id"] == "points+rebounds+assists" and m["entity"] == "AJ_GREEN_1_NBA" and m["side"] == "over"
    with pytest.raises(ValueError):
        parse.parse_odd_id("points-home")


def test_team_abbr_and_keys():
    assert parse.team_abbr("Portland Trail Blazers") == "POR"
    assert parse.team_abbr("LA Clippers") == "LAC" and parse.team_abbr("Philadelphia 76ers") == "PHI"
    ts = datetime(2026, 2, 10, 0, 30, tzinfo=UTC)  # 7:30 pm Eastern on Feb 9
    assert parse.game_key(ts, "MIL", "ORL") == "2026-02-09_MIL_ORL"
    assert parse.season_of(ts) == "2025-26"
    assert parse.norm_name("Nikola Jokić") == "nikola jokic" and parse.norm_name("Jaren Jackson Jr.") == "jaren jackson"


def test_event_row_final(final_2026):
    r = parse.event_row(final_2026)
    assert r["home_abbr"] == "ORL" and r["away_abbr"] == "MIL" and r["status"] == "final"
    assert (r["home_score"], r["away_score"]) == (118, 99) and r["game_key"] == "2026-02-09_MIL_ORL"


def test_snapshot_rows_only_before_tipoff(upcoming):
    start = parse.starts_at(upcoming)
    rows = parse.snapshot_rows(upcoming, start.replace(hour=0))
    assert rows and all(r["snapshot_ts"] < start for r in rows)
    books = {r["bookmaker"] for r in rows}
    assert "consensus" in books and len(books) > 1
    sp = next(r for r in rows if r["odd_id"] == "points-home-game-sp-home" and r["bookmaker"] == "consensus")
    assert sp["line"] == -1.5 and sp["odds"] == -110 and sp["fair_odds"] == 110
    # at or after tip-off nothing is recorded
    assert parse.snapshot_rows(upcoming, start) == []


def test_finished_games_never_produce_snapshots(final_2026, final_2025):
    # their price fields are live in-game values (e.g. -100000 on the moneyline)
    assert final_2026["odds"]["points-home-game-ml-home"]["bookOdds"] == "-100000"
    early = datetime(2020, 1, 1, tzinfo=UTC)
    assert parse.snapshot_rows(final_2026, early) == [] and parse.snapshot_rows(final_2025, early) == []
    with pytest.raises(ValueError):
        parse.snapshot_rows(final_2026, datetime(2020, 1, 1))


def test_closing_lines_only_when_reliable(final_2026, final_2025):
    rows = parse.closing_rows(final_2026)
    sp = {r["bookmaker"]: r for r in rows if r["odd_id"] == "points-home-game-sp-home"}
    assert sp["consensus"]["close_line"] == -9.5 and sp["consensus"]["open_line"] == -8
    assert all(r["close_line"] == -9.5 for b, r in sp.items() if b not in ("consensus", "consensus_fair"))
    aj = next(r for r in rows if r["odd_id"] == "points-AJ_GREEN_1_NBA-game-ou-over" and r["bookmaker"] == "consensus")
    assert aj["close_line"] == 9.5
    # 2025: the "close" fields equal the final live line (+23.5 on a game that closed near pick'em) -> skipped
    assert final_2025["odds"]["points-home-game-sp-home"]["closeBookSpread"] == "+23.5"
    assert parse.closing_rows(final_2025) == []


def test_results_graded_at_close(final_2026, final_2025):
    res = {r["odd_id"]: r for r in parse.result_rows(final_2026)}
    assert res["points-home-game-sp-home"]["outcome_at_close"] == "win"  # ORL -9.5, won by 19
    assert res["points-away-game-sp-away"]["outcome_at_close"] == "loss"
    assert res["points-home-game-ml-home"]["outcome_at_close"] == "win"
    assert res["points-AJ_GREEN_1_NBA-game-ou-over"]["outcome_at_close"] == "win"  # 15 over 9.5
    assert res["points-AJ_GREEN_1_NBA-game-ou-under"]["outcome_at_close"] == "loss"
    old = {r["odd_id"]: r for r in parse.result_rows(final_2025)}
    assert old["points-home-game-sp-home"]["outcome_at_close"] is None  # no trustworthy line
    assert old["points-home-game-ml-home"]["outcome_at_close"] == "loss"  # ML needs no line


def test_grade():
    assert parse.grade("ou", "over", "x", 10, 9.5) == "win"
    assert parse.grade("ou", "under", "x", 10, 10) == "push"
    assert parse.grade("sp", "away", "away", 99, 9.5, 118, 99) == "loss"
    assert parse.grade("sp", "away", "away", 110, 9.5, 118, 110) == "win"
    assert parse.grade("yn", "yes", "x", 1, None) == "win" and parse.grade("yn", "no", "x", 0, None) == "win"


def test_player_stat_rows_have_minutes_and_box(final_2026, final_2025):
    rows = {r["sgo_player_id"]: r for r in parse.player_stat_rows(final_2026)}
    aj = rows["AJ_GREEN_1_NBA"]
    assert aj["minutes"] == pytest.approx(32.18) and aj["pts"] == 15 and aj["reb"] == 6 and aj["ast"] == 1
    assert aj["team"] == "MIL" and aj["opp"] == "ORL" and aj["home"] is False and aj["fga"] is not None
    dnp = {r["sgo_player_id"]: r for r in parse.player_stat_rows(final_2025)}["DENI_AVDIJA_1_NBA"]
    assert dnp["minutes"] == 0


def test_consensus_close_without_book_closes_is_not_trusted(final_2026):
    import copy

    ev = copy.deepcopy(final_2026)
    for o in ev["odds"].values():  # what early-January 2026 games look like: no per-book open/close
        for b in o.get("byBookmaker", {}).values():
            for k in [k for k in b if k.startswith(("open", "close"))]:
                del b[k]
    assert parse.close_reliable(final_2026) and not parse.close_reliable(ev)
    assert parse.closing_rows(ev) == []
    assert all(r["outcome_at_close"] is None for r in parse.result_rows(ev) if r["bet_type"] in ("sp", "ou"))


def test_props_on_players_who_did_not_play_are_void(final_2025):
    res = {r["odd_id"]: r for r in parse.result_rows(final_2025)}
    dnp = [r for k, r in res.items() if "DENI_AVDIJA" in k]  # 0 minutes in this game
    assert dnp and all(r["outcome_at_close"] == "void" for r in dnp)
    assert parse.played({"minutesPlayed": 32.2}) and not parse.played({"secondsPlayed": 0}) and not parse.played(None)
