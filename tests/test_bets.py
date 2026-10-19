import pandas as pd
import pytest

from nfl_elo import bets as bk

GAME = pd.Series({"game_id": "g", "home_team": "KC", "away_team": "BAL", "home_score": 27.0, "away_score": 20.0,
                  "home_moneyline": -150.0, "away_moneyline": 130.0, "spread_line": 3.0,
                  "home_spread_odds": -110.0, "away_spread_odds": -110.0, "total_line": 47.5,
                  "over_odds": -110.0, "under_odds": -110.0, "completed": True, "gameday": pd.Timestamp("2026-09-13")})


def test_grading_game_markets():
    assert bk.grade({"market": "Moneyline", "selection": "KC"}, GAME) == "win"
    assert bk.grade({"market": "Spread", "selection": "BAL", "line": 7.0}, GAME) == "push"
    assert bk.grade({"market": "Spread", "selection": "KC", "line": -7.5}, GAME) == "loss"
    assert bk.grade({"market": "Total", "selection": "Under", "line": 47.5}, GAME) == "win"
    assert bk.grade({"market": "Team total", "team": "KC", "side": "Over", "selection": "KC Over", "line": 26.5}, GAME) == "win"


def test_grading_td_props_and_void():
    assert bk.grade({"market": "Anytime TD"}, GAME, player_tds=1, played=True) == "win"
    assert bk.grade({"market": "Anytime TD"}, GAME, player_tds=0, played=False) == "void"
    assert bk.grade({"market": "2+ TDs"}, GAME, player_tds=1, played=True) == "loss"
    assert bk.grade({"market": "Anytime TD"}, None, None, None) == "pending"


def test_manual_result_wins():
    assert bk.grade({"market": "Moneyline", "selection": "BAL", "result_manual": True, "result": "void"}, GAME) == "void"


def test_moneyline_clv():
    c = bk.closing_for({"market": "Moneyline", "selection": "KC"}, GAME)
    p_close = c["p_close"]
    assert 0.55 < p_close < 0.6 and c["close_odds"] == -150
    # betting KC at -120 when it closed -150 is positive CLV
    assert p_close * bk.decimal(-120) - 1 > 0


def test_spread_line_move_value():
    same = bk.closing_for({"market": "Spread", "selection": "KC", "line": -3.0}, GAME)["p_close"]
    better = bk.closing_for({"market": "Spread", "selection": "KC", "line": -1.5}, GAME)["p_close"]
    assert same == pytest.approx(0.5) and better > 0.53


def test_total_line_move_value():
    over_low = bk.closing_for({"market": "Total", "selection": "Over", "line": 45.5}, GAME)["p_close"]
    under_low = bk.closing_for({"market": "Total", "selection": "Under", "line": 45.5}, GAME)["p_close"]
    assert over_low > 0.5 > under_low


def test_shift_prob_monotone():
    assert bk.shift_prob(0.5, 0, 13.5) == pytest.approx(0.5)
    assert bk.shift_prob(0.5, 3, 13.5) > bk.shift_prob(0.5, 1, 13.5) > 0.5


def test_enrich_and_summary(tmp_path):
    sched = pd.DataFrame([GAME.to_dict() | {"gametime": "13:00", "season": 2026, "week": 1}])
    bets = [{"id": "a", "game_id": "g", "market": "Moneyline", "selection": "KC", "odds": -120, "stake": 100,
             "placed_at": "2026-09-10T10:00"},
            {"id": "b", "game_id": "g", "market": "Total", "selection": "Over", "line": 47.5, "odds": -110, "stake": 50,
             "placed_at": "2026-09-10T10:00"}]
    df = bk.enrich(bets, sched)
    s = bk.summary(df)
    assert s["wins"] == 1 and s["losses"] == 1
    assert s["profit"] == pytest.approx(100 * 100 / 120 - 50)
    assert s["clv_bets"] == 2 and s["beat_close_rate"] == 0.5


def test_storage_roundtrip(tmp_path):
    path = tmp_path / "bets.json"
    b = bk.add_bet({"game_id": "g", "market": "Other", "selection": "x", "odds": 150, "stake": 10}, path)
    bk.update_bet(b["id"], {"result": "win", "result_manual": True}, path)
    assert bk.load_bets(path)[0]["result"] == "win"
    bk.delete_bet(b["id"], path)
    assert bk.load_bets(path) == []


# ------------------------------------------------------------------ fake-money tracker
SCHED = pd.DataFrame([GAME.to_dict() | {"gametime": "13:00", "season": 2026, "week": 1},
                      {**GAME.to_dict(), "game_id": "g2", "home_team": "BUF", "away_team": "MIA", "home_score": 20.0,
                       "away_score": 20.0, "gametime": "13:00", "season": 2026, "week": 1}])


def test_multipliers_and_payouts():
    b = {"vegas_odds": 150, "model_prob": 0.5}
    vm, mm = bk.multipliers(b)
    assert vm == pytest.approx(2.5) and mm == pytest.approx(2.0)
    assert bk.payout("win", 20, vm) == pytest.approx(50)
    assert bk.payout("loss", 20, vm) == 0
    assert bk.payout("push", 20, vm) == 20 and bk.payout("void", 20, vm) == 20
    assert pd.isna(bk.payout("pending", 20, vm))
    assert bk.multipliers({"odds": -200})[0] == pytest.approx(1.5)  # older bets stored "odds"


def test_parlay_win_loss_and_push_leg_drops_out():
    win_leg = {"market": "Moneyline", "selection": "KC", "team": "KC", "game_id": "g", "vegas_odds": -150, "model_prob": 0.6}
    lose_leg = {"market": "Moneyline", "selection": "BAL", "team": "BAL", "game_id": "g", "vegas_odds": 130, "model_prob": 0.4}
    push_leg = {"market": "Moneyline", "selection": "BUF", "team": "BUF", "game_id": "g2", "vegas_odds": 100, "model_prob": 0.5}
    over_leg = {"market": "Total", "selection": "Under", "side": "Under", "line": 47.5, "game_id": "g",
                "vegas_odds": -110, "model_prob": 0.5}
    bets = [{"id": "p1", "market": "Parlay", "legs": [win_leg, over_leg], "stake": 10, "placed_at": "x"},
            {"id": "p2", "market": "Parlay", "legs": [win_leg, lose_leg], "stake": 10, "placed_at": "x"},
            {"id": "p3", "market": "Parlay", "legs": [win_leg, push_leg], "stake": 10, "placed_at": "x"}]
    df = bk.enrich(bets, SCHED).set_index("id")
    assert df.loc["p1", "result"] == "win"
    assert df.loc["p1", "vegas_mult"] == pytest.approx(bk.decimal(-150) * bk.decimal(-110))
    assert df.loc["p1", "model_mult"] == pytest.approx(1 / (0.6 * 0.5))
    assert df.loc["p1", "won_vegas"] == pytest.approx(10 * df.loc["p1", "vegas_mult"])
    assert df.loc["p2", "result"] == "loss" and df.loc["p2", "won_vegas"] == 0
    assert df.loc["p3", "result"] == "win"  # tie leg pushes and drops out
    assert df.loc["p3", "vegas_mult"] == pytest.approx(bk.decimal(-150))


def test_sgp_parlay_uses_joint_model_prob_and_book_price():
    leg = {"market": "Moneyline", "selection": "KC", "team": "KC", "game_id": "g", "vegas_odds": -150, "model_prob": 0.6}
    leg2 = {"market": "Total", "selection": "Under", "side": "Under", "line": 47.5, "game_id": "g", "vegas_odds": -110,
            "model_prob": 0.5}
    df = bk.enrich([{"id": "s", "market": "Parlay", "legs": [leg, leg2], "vegas_odds": 250, "model_prob": 0.25,
                     "stake": 10, "placed_at": "x"}], SCHED).iloc[0]
    assert df["vegas_mult"] == pytest.approx(3.5) and df["model_mult"] == pytest.approx(4.0)


def test_bet_teams_and_summary():
    games = SCHED.set_index("game_id")
    assert bk.bet_teams({"market": "Total", "game_id": "g"}, games) == ["BAL", "KC"]
    assert bk.bet_teams({"market": "Anytime TD", "team": "KC"}) == ["KC"]
    assert bk.bet_teams({"market": "Parlay", "legs": [{"team": "KC"}, {"teams": ["BAL", "KC"]}]}) == ["KC", "BAL"]
    bets = [{"id": "a", "game_id": "g", "market": "Moneyline", "selection": "KC", "team": "KC", "vegas_odds": 100,
             "model_prob": 0.4, "stake": 10, "placed_at": "x"},
            {"id": "b", "game_id": "g", "market": "Moneyline", "selection": "BAL", "team": "BAL", "vegas_odds": 100,
             "model_prob": 0.6, "stake": 30, "placed_at": "x"},
            {"id": "c", "game_id": "nope", "market": "Other", "selection": "x", "vegas_odds": 100, "stake": 5,
             "placed_at": "x"}]
    s = bk.paper_summary(bk.enrich(bets, SCHED))
    assert s["total_bet"] == 45 and s["pending_bet"] == 5
    assert s["won_vegas"] == pytest.approx(20) and s["net_vegas"] == pytest.approx(20 - 40)
    assert s["won_model"] == pytest.approx(25) and s["net_model"] == pytest.approx(25 - 40)


def test_spread_model_prob_symmetry():
    p_home = bk.spread_model_prob(3.0, -3.0, True)
    p_away = bk.spread_model_prob(3.0, 3.0, False)
    assert p_home + p_away == pytest.approx(1.0)
