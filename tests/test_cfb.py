"""College football model: line cleaning, Vegas probabilities, Elo and totals math (no network)."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from nfl_elo.cfb import data as cd
from nfl_elo.cfb import elo as ce
from nfl_elo.cfb import service as svc
from nfl_elo.cfb import totals as ct
from nfl_elo.model import margins as mg


def _book_lines(rows):
    cols = ["game_id", "provider", "spread", "spread_open", "total", "total_open", "home_ml", "away_ml"]
    return pd.DataFrame(rows, columns=cols)


def test_consensus_lines_drop_broken_moneylines(monkeypatch):
    raw = _book_lines([
        (1, "A", -7.0, -6.5, 55.0, 54.0, -280, 230),
        (1, "B", -7.5, None, 55.5, None, -300, 240),
        (1, "C", -7.0, None, 55.0, None, 2400, -9000),  # favorite flipped and absurd: ignored
        (2, "A", 2.0, None, 60.0, None, 110, -130),
        (2, "B", 2.5, None, 60.0, None, -150, -150),     # both sides favored: ignored
    ])
    monkeypatch.setattr(cd, "lines", lambda s: raw)
    c = cd.consensus_lines([2024]).set_index("game_id")
    assert c.loc[1, "home_ml"] == pytest.approx(-290)
    assert c.loc[1, "away_ml"] == pytest.approx(235)
    assert c.loc[1, "home_spread"] == -7.0          # median -7.0, snapped to the half point
    assert c.loc[1, "n_books"] == 3
    assert c.loc[2, "home_ml"] == 110
    assert c.loc[2, "home_spread"] == 2.0          # median 2.25 -> 2.0 (banker's half-point rounding)


def test_consensus_skips_seasons_without_lines(monkeypatch):
    monkeypatch.setattr(cd, "lines", lambda s: (_ for _ in ()).throw(AssertionError("should not fetch")))
    assert cd.consensus_lines([cd.FIRST_LINES - 1]).empty


def test_vegas_prob_falls_back_to_spread_when_moneyline_disagrees():
    mm = mg.MarginModel(sigma=16.5)
    df = pd.DataFrame({"home_spread": [-3.0, 2.0, np.nan, -10.0],
                       "home_ml": [-150, -2000, -200, np.nan], "away_ml": [130, 1000, 170, np.nan]})
    p, ok = svc.vegas_prob(df, mm, with_ok=True)
    assert ok == [True, False, True, False]
    assert 0.55 < p[0] < 0.62                    # moneyline used
    assert p[1] < 0.5                            # +2 home underdog: spread wins over a broken -2000
    assert p[2] == pytest.approx((2 / 3) / (2 / 3 + 100 / 270))  # no spread: no-vig moneyline
    assert p[3] > 0.7


def test_blend_mu_pulls_toward_the_line():
    mu = svc.blend_mu(np.array([10.0, 10.0]), np.array([-4.0, np.nan]), 0.75)
    assert mu[0] == pytest.approx(0.25 * 10 + 0.75 * 4)
    assert mu[1] == 10.0


def _game(gid, season, home, away, hs, as_, neutral=False):
    return SimpleNamespace(game_id=gid, season=season, week_key=1, home_team=home, away_team=away,
                           home_score=hs, away_score=as_, neutral=neutral)


def test_elo_update_is_zero_sum_and_favors_winner():
    m = ce.CFBElo()
    m.start_season(2024, {})
    m.r.update({"A": 1500.0, "B": 1500.0})
    m.games.update({"A": 5, "B": 5})
    m.play(_game(1, 2024, "A", "B", 10, 31))
    assert m.r["B"] > 1500 > m.r["A"]
    assert m.r["A"] + m.r["B"] == pytest.approx(3000.0)


def test_neutral_site_has_no_home_field():
    m = ce.CFBElo()
    m.start_season(2024, {})
    m.r.update({"A": 1600.0, "B": 1600.0})
    assert m.matchup("A", "B", neutral=True)["p_home"] == pytest.approx(0.5)
    assert m.matchup("A", "B", neutral=False)["p_home"] > 0.5


def test_preseason_regresses_and_uses_talent_and_returning():
    c = ce.CFBConfig()
    m = ce.CFBElo(c)
    m.r = {"A": 1700.0, "B": 1700.0, "C": 1700.0}
    m.start_season(2025, {"talent_z": {"B": 1.0}, "returning": {"C": 0.8}})
    base = 1500 + (1 - c.regress) * 200
    assert m.r["A"] == pytest.approx(base)
    assert m.r["B"] == pytest.approx(base + c.talent_w)
    assert m.r["C"] == pytest.approx(base + c.returning_w * 0.3)


def test_predict_new_season_does_not_mutate_model():
    m = ce.CFBElo()
    m.start_season(2024, {})
    m.r.update({"A": 1700.0, "B": 1400.0})
    games = pd.DataFrame({"game_id": [9], "season": [2025], "home_team": ["A"], "away_team": ["B"], "neutral": [False]})
    out = m.predict(games)
    assert m.season == 2024 and m.r["A"] == 1700.0
    assert out.loc[0, "p_home"] > 0.5 and out.loc[0, "model_margin"] > 0


def test_over_probs_pushes_only_on_whole_numbers_and_lean_follows_projection():
    cfg = ct.CFBTotalsConfig()
    o, u, p = ct.over_probs(55.5, 60.0, cfg)
    assert p == 0.0 and o > 0.5 and o + u == pytest.approx(1.0)
    o, u, p = ct.over_probs(55.0, 55.0, cfg)
    assert p > 0 and o == pytest.approx(u) and o + u + p == pytest.approx(1.0)
    assert all(np.isnan(ct.over_probs(np.nan, 50.0, cfg)))
