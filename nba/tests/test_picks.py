"""Daily workflow: best book per selection, bet log, grading with CLV; backtest book opening prices."""

import pandas as pd
import pytest

from nbabet import backtest as bt
from nbabet import db, pricing
from nbabet import picks as pk

EV = "E1"
OVER = "assists-JOHN_DOE_1_NBA-game-ou-over"
UNDER = "assists-JOHN_DOE_1_NBA-game-ou-under"


def test_opposite_side_of_markets():
    assert pk.opposite(OVER) == UNDER
    assert pk.opposite("points-home-game-ml-home") == "points-away-game-ml-away"
    assert pk.opposite("points-away-game-sp-away") == "points-home-game-sp-home"
    assert pk.opposite("points-all-game-ou-under") == "points-all-game-ou-over"


def test_select_keeps_the_best_book_and_applies_rules():
    p = pd.DataFrame({
        "game_key": "g", "market": "ast", "player": "John Doe", "side": "over", "bookmaker": ["dk", "fd", "mgm"],
        "odds": [100.0, 110.0, -120.0], "ev": [0.03, 0.06, -0.01], "kelly": [0.01, 0.02, 0.0],
    })  # fmt: skip
    s = pk.select(p, bt.BetRules(min_ev=0.02, cap=0.015))
    assert list(s["bookmaker"]) == ["fd"] and s["stake"].iloc[0] == pytest.approx(1.5)
    assert pk.select(p, bt.BetRules(min_ev=0.07)).empty


@pytest.fixture
def con():
    c = db.connect(":memory:")
    tip = pd.Timestamp("2026-03-01 23:30", tz="UTC")
    db.upsert(c, "events", [{"event_id": EV, "game_key": "2026-03-01_AAA_BBB", "starts_at": tip, "status": "final",
                              "home_score": 110.0, "away_score": 100.0}])  # fmt: skip
    base = {"event_id": EV, "stat_id": "assists", "entity": "JOHN_DOE_1_NBA", "period": "game", "bet_type": "ou",
            "bookmaker": "consensus", "close_line": 5.5}  # fmt: skip
    db.upsert(c, "closing_lines", [{**base, "odd_id": OVER, "side": "over", "close_odds": -130.0},
                                   {**base, "odd_id": UNDER, "side": "under", "close_odds": 110.0}])  # fmt: skip
    res = {k: v for k, v in base.items() if k not in ("bookmaker",)}
    db.upsert(c, "results", [{**res, "odd_id": OVER, "side": "over", "score": 6.0, "outcome_at_close": "win"}])
    return c


def bet(**kw):
    b = {"event_id": EV, "game_key": "2026-03-01_AAA_BBB", "market": "ast", "player": "John Doe", "side": "over",
         "line": 5.5, "bookmaker": "dk", "odds": 100.0, "p": 0.55, "p_market": 0.5, "ev": 0.1, "stake": 2.0,
         "odd_id": OVER, "kelly": 0.02}  # fmt: skip
    return pd.DataFrame([{**b, **kw}])


def test_log_grade_and_clv(con, tmp_path):
    path = tmp_path / "bets.csv"
    assert pk.log_bets(path, bet()) == 1
    assert pk.log_bets(path, bet()) == 0  # same selection, book and line: not logged twice
    log = pk.grade_log(con, pk.read_log(path))
    r = log.iloc[0]
    assert r["status"] == "graded" and r["result"] == "win" and r["profit"] == pytest.approx(2.0)
    p_close = pricing.devig(-130.0, 110.0)[0]
    assert r["p_close"] == pytest.approx(p_close) and r["clv"] == pytest.approx(p_close - 0.5)
    s = pk.summary(log)
    assert s["record"] == "1-0-0" and s["roi"] == 1.0 and s["beat_close"] == 1.0


def test_grade_at_the_bets_own_line_and_moved_close(con, tmp_path):
    path = tmp_path / "bets.csv"
    pk.log_bets(path, bet(line=6.5, odds=150.0))  # bet over 6.5; score 6 -> loss; close line was 5.5
    r = pk.grade_log(con, pk.read_log(path)).iloc[0]
    assert r["result"] == "loss" and r["profit"] == -2.0
    p55 = pricing.devig(-130.0, 110.0)[0]
    assert 0 < r["p_close"] < p55  # the close moved to the higher line is less likely over


def test_unfinished_games_stay_open(con, tmp_path):
    con.execute("UPDATE events SET status = 'scheduled'")
    path = tmp_path / "bets.csv"
    pk.log_bets(path, bet())
    assert pk.grade_log(con, pk.read_log(path)).iloc[0]["status"] == "open"


def test_book_opens_pair_sides_at_the_same_line():
    c = db.connect(":memory:")
    rows = []
    for odd, ent, bt_, side, odds, line in (
        ("points-home-game-sp-home", "home", "sp", "home", -110.0, -3.5),
        ("points-away-game-sp-away", "away", "sp", "away", -110.0, 3.5),
        ("points-all-game-ou-over", "all", "ou", "over", -105.0, 230.5),
        ("points-all-game-ou-under", "all", "ou", "under", -115.0, 231.5),  # different line: no pair
        (OVER, "JOHN_DOE_1_NBA", "ou", "over", 120.0, 5.5),
        (UNDER, "JOHN_DOE_1_NBA", "ou", "under", -150.0, 5.5),
    ):
        rows.append({"event_id": EV, "odd_id": odd, "stat_id": "assists" if "JOHN" in odd else "points",
                     "entity": ent, "period": "game", "bet_type": bt_, "side": side, "bookmaker": "draftkings",
                     "open_odds": odds, "open_line": line})  # fmt: skip
    db.upsert(c, "closing_lines", rows)
    o = bt.book_opens(c, "draftkings").set_index(["entity", "bet_type"])
    assert o.loc[("home", "sp"), "open_line"] == -3.5
    assert ("all", "ou") not in o.index
    assert o.loc[("JOHN_DOE_1_NBA", "ou"), "open_a"] == 120.0 and o.loc[("JOHN_DOE_1_NBA", "ou"), "open_b"] == -150.0
