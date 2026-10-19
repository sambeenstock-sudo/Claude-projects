"""Model-vs-market rules, the spread/ML board and the paper record (no network)."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from nfl_elo import board, market, paper


def test_blend_weights_model_more_early_and_keeps_model_without_vegas():
    p = market.blend([0.7, 0.7, 0.7], [0.5, 0.5, np.nan], [3, 12, 3])
    assert 0.5 < p[1] < p[0] < 0.7
    assert p[2] == 0.7
    assert market.blend([0.5], [0.5], [1])[0] == pytest.approx(0.5)


def test_ats_signal_only_for_big_early_gaps():
    sig = market.ats_signal([3.5, -4.0, 2.5, 5.0], [4, 9, 4, 10])
    assert list(sig) == [True, True, False, False]
    p = market.ats_side_prob([3.5, 2.0], [4, 4])
    assert 0.53 < p[0] < market.MC.ats_hit_early and p[1] == 0.5
    # home cover prob mirrors for gaps that favor the away side
    assert market.home_cover_prob([-3.5], [4])[0] == pytest.approx(1 - p[0])


def test_ml_value_requires_ev_and_skips_big_underdogs():
    ev, ok = market.ml_value(0.45, 150, 3.0)
    assert ev == pytest.approx(0.45 * 1.5 - 0.55) and ok
    assert not market.ml_value(0.45, 150, 7.5)[1]       # 7.5-point underdog
    assert not market.ml_value(0.40, 140, 3.0)[1]       # EV below 2%
    assert market.ml_value(0.6, None, 0.0) == (pytest.approx(np.nan, nan_ok=True), False)


def test_study_tables_from_a_backtest_frame():
    rng = np.random.default_rng(0)
    n = 400
    d = pd.DataFrame({"season": rng.choice([2010, 2011, 2021, 2022], n), "week": rng.integers(1, 18, n),
                      "p_home": rng.uniform(.3, .7, n), "home_score": rng.integers(10, 35, n),
                      "away_score": rng.integers(10, 35, n), "home_moneyline": -130.0, "away_moneyline": 110.0,
                      "spread_line": 2.5, "home_team": rng.choice(["KC", "NYG", "CLE"], n),
                      "away_team": rng.choice(["BUF", "TEN", "ARI"], n)})
    d = d[d["home_score"] != d["away_score"]]
    d["home_win"] = (d["home_score"] > d["away_score"]).astype(int)
    d["vegas_p_home"] = 0.55
    d["model_margin"] = (d["p_home"] - 0.5) * 30
    out = market.study(d)
    assert set(out) == {"blend", "ats", "ml", "ats_by_line", "bad_last_year"}
    assert len(out["bad_last_year"]) and len(out["ats_by_line"])  # 2011 / 2022 picks have last season's record
    assert out["ats"]["Games"].sum() == (d["home_score"] - d["away_score"] - 2.5 != 0).sum()


def _row(**kw):
    base = dict(game_id="2026_04_BUF_KC", home_team="KC", away_team="BUF", p_home=0.62, vegas_p_home=0.58,
                model_margin=5.5, home_spread=-2.5, spread_diff=3.0, ats_signal=True, ats_home_p=0.55,
                ats_cover_p=0.55, ats_push_p=0.0, ats_odds=-110.0, value=True, value_side="KC", value_odds=-120.0,
                value_side_p=0.6, ev_per_100=10.0, value_team_line=-2.5, home_ml=-130.0, away_ml=110.0,
                locked=False, gameday="2026-10-04", gametime="13:00",
                # model margin 5.5 = (1560 − 1505 + 48 + 10 + 17 + 7.5) / 25
                home_elo=1560.0, away_elo=1505.0, adj_hfa=48.0, adj_travel=0.0, adj_rest_bye=10.0, adj_rest_days=0.0,
                adj_qb=17.0, adj_efficiency=7.5, adj_injuries=0.0, adj_situational=0.0, home_prior_w=0.3,
                away_prior_w=0.3, home_qb="Patrick Mahomes", away_qb="Josh Allen")
    base.update(kw)
    return base


def test_verdict_grid_and_plain_language():
    v = board.verdict(SimpleNamespace(**_row()))
    assert v["agree"] and v["ref"] == "KC" and v["spread_kind"] == "bet" and v["ml_kind"] == "value"
    assert v["rows"][0]["spread"] == pytest.approx(-5.5) and v["rows"][1]["spread"] == -2.5
    v2 = board.verdict(SimpleNamespace(**_row(spread_diff=1.0, ats_signal=False, value=False, p_home=0.45)))
    assert v2["agree"] is False and v2["spread_kind"] == "none" and v2["ml_kind"] == "none"


def test_week_board_and_paper_record(tmp_path, monkeypatch):
    df = pd.DataFrame([_row()])
    store = {"2026_04_BUF_KC": {"best_home_ml": -110.0, "best_home_ml_book": "FanDuel"}}
    b = board.week_board(df, 2026, 4, store, {})
    assert set(b["kind"]) == {"Moneyline", "Spread"}
    ml = b[b["kind"] == "Moneyline"].iloc[0]
    assert ml["price"] == -110 and ml["book"] == "FanDuel"     # better than the consensus -120
    assert (b["ev"] > 0).all() and b["leg"].map(lambda x: x["game_id"]).eq("2026_04_BUF_KC").all()
    monkeypatch.setattr(paper, "PATH", tmp_path / "paper.json")
    monkeypatch.setattr(paper, "DATA_DIR", tmp_path)
    assert paper.record(b) == len(b)
    assert paper.record(b) == 0                    # first price seen is kept
    assert len(paper.load()) == len(b)



def test_why_parts_add_up_to_the_model_line():
    r = SimpleNamespace(**_row())
    w = board.why(r, "KC")
    assert sum(p for _, p, _ in w["parts"]) == pytest.approx(5.5)
    assert w["parts"][0][0] == "team ratings" and w["parts"][0][1] == pytest.approx(2.2)
    away = board.why(r, "BUF")
    assert away["margin"] == pytest.approx(-5.5) and away["parts"][0][1] == pytest.approx(-2.2)
    txt = board.why_text(r, "KC", -2.5)
    assert txt.startswith("Model KC -5.5 vs Vegas -2.5 (3.0 pts more on KC)") and "last season's" in txt
