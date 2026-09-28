import pytest

from nfl_elo import parlay

CTX = {"home_team": "CHI", "away_team": "PHI", "mu_margin": -3.0, "mu_total": 44.0}


def g(market, team=None, p=0.5, **kw):
    return {"game_id": "g1", "market": market, "team": team, "model_prob": p, "label": f"{team} {market}", "ctx": CTX, **kw}


def test_cross_game_legs_multiply():
    a = {"game_id": "a", "market": "Moneyline", "team": "X", "model_prob": 0.6}
    b = {"game_id": "b", "market": "Moneyline", "team": "Y", "model_prob": 0.5}
    assert parlay.price([a, b])["joint"] == pytest.approx(0.3)


def test_win_and_cover_are_positively_correlated():
    ml = g("Moneyline", "PHI", 0.59)
    sp = g("Spread", "PHI", 0.5, line=-3.0)
    r = parlay.price([ml, sp])
    assert r["joint"] > r["independent"] * 1.4           # covering -3 nearly implies winning
    assert r["joint"] <= min(0.59, 0.5) + 1e-9


def test_both_teams_to_win_is_impossible():
    r = parlay.price([g("Moneyline", "PHI", 0.6), g("Moneyline", "CHI", 0.4)])
    assert r["joint"] == 0 and r["games"][0]["impossible"]


def test_favorite_ml_with_underdog_spread_is_allowed():
    r = parlay.price([g("Moneyline", "PHI", 0.6), g("Spread", "CHI", 0.55, line=7.5)])
    assert r["joint"] > 0


def test_yardage_lifts_follow_measured_correlations():
    qb = {"game_id": "g1", "market": "Passing yards", "team": "PHI", "player_id": "qb", "side": "Over", "model_prob": 0.5,
          "ctx": {"pos": "QB", **CTX}, "label": "QB over"}
    wr = {**qb, "market": "Receiving yards", "player_id": "wr", "ctx": {"pos": "WR", **CTX}, "label": "WR over"}
    over = g("Total", None, 0.5, side="Over", line=44.5)
    r = parlay.price([qb, wr, over])
    assert r["games"][0]["lift"] > 1.4                   # QB/WR same team (1.17) × both with the game over
    wr_under = {**wr, "side": "Under"}
    assert parlay.price([qb, wr_under])["joint"] < 0.25  # QB over with his WR under is less likely than independent
