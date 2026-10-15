"""Backtest building blocks: walk-forward calibration uses only earlier months, lagged availability, count-distribution
line moves, bet staking and CLV."""

import numpy as np
import pandas as pd

from nbabet import backtest as bt
from nbabet import pricing
from nbabet.models import availability


def rows(n_per_month=400, months=("2026-01", "2026-02", "2026-03"), seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for mo in months:
        p_mkt = rng.uniform(0.35, 0.65, n_per_month)
        sig = rng.normal(0, 0.3, n_per_month)
        true = 1 / (1 + np.exp(-(np.log(p_mkt / (1 - p_mkt)) + sig)))
        out.append(pd.DataFrame({
            "game_key": [f"{mo}-15_A_B"] * n_per_month, "month": mo, "stat": "ast", "line": 4.5,
            "p_model": 1 / (1 + np.exp(-(np.log(p_mkt / (1 - p_mkt)) + sig + rng.normal(0, 0.3, n_per_month)))),
            "p_market": p_mkt, "p_close": true, "p_push": 0.0,
            "y": (rng.uniform(size=n_per_month) < true).astype(float), "odds_a": -110.0, "odds_b": -110.0,
        }))  # fmt: skip
    return pd.concat(out, ignore_index=True)


def test_calibration_for_a_month_ignores_that_month_and_later():
    r = rows()
    a = bt.calibrate_walk_forward(r, min_n=300)
    changed = r.copy()
    changed.loc[changed["month"] >= "2026-02", "y"] = 1 - changed.loc[changed["month"] >= "2026-02", "y"]
    b = bt.calibrate_walk_forward(changed, min_n=300)
    feb = r["month"] == "2026-02"
    np.testing.assert_allclose(a.loc[feb, "p_cal"], b.loc[feb, "p_cal"])  # Feb fit on January only
    jan = r["month"] == "2026-01"
    assert not a.loc[jan, "calibrated"].any()  # nothing earlier: market, no bets
    np.testing.assert_allclose(a.loc[jan, "p_cal"], r.loc[jan, "p_market"])
    assert a.loc[r["month"] == "2026-03", "calibrated"].all()


def test_lagged_availability_uses_the_previous_game():
    m = pd.DataFrame({
        "game_key": ["2026-01-02_X_AAA", "2026-01-04_AAA_Y", "2026-01-06_Z_AAA"], "team": "AAA",
        "missing_min": [0.0, 30.0, 10.0], "missing_pts": [0.0, 20.0, 5.0], "missing_n": [0, 1, 1],
        "missing_starters": [0, 1, 0],
    })  # fmt: skip
    lag = availability.lag_missing(m).sort_values("game_key")
    assert list(lag["missing_min"]) == [0.0, 0.0, 30.0]
    assert list(lag["missing_starters"]) == [0.0, 0.0, 1.0]


def test_negative_binomial_line_moves():
    o, push, u = bt.nb_over(5.0, 20.0, 5.0)
    assert push > 0 and abs(o + push + u - 1) < 1e-12
    assert bt.nb_over(5.0, 20.0, 4.5)[1] == 0
    mu = bt.nb_implied_mean(4.5, 0.55, 20.0)
    o, _, u = bt.nb_over(mu, 20.0, 4.5)
    assert abs(o / (o + u) - 0.55) < 1e-6
    # the same market read at a higher line gives a lower over chance
    assert bt.nb_over(mu, 20.0, 5.5)[0] < o


def test_bets_stake_quarter_kelly_capped_and_measure_clv():
    r = pd.DataFrame({
        "game_key": ["g1", "g2"], "month": "2026-02", "stat": "ast", "line": 4.5, "p_model": 0.6, "p_cal": [0.6, 0.5],
        "p_market": [0.5, 0.5], "p_close": [0.55, 0.5], "p_push": 0.0, "y": [1.0, 0.0], "odds_a": 100.0,
        "odds_b": 100.0, "calibrated": True,
    })  # fmt: skip
    rules = bt.BetRules(min_ev=0.02)
    b = bt.bets(r, rules)
    assert len(b) == 1 and b["side"].iloc[0] == "over"  # g2 has no edge on either side
    x = b.iloc[0]
    want = rules.bankroll * min(pricing.kelly(0.6, 100.0, 0.0, 0.25, 0.03), 0.03)
    assert abs(x["stake"] - want) < 1e-9 and abs(x["profit"] - want) < 1e-9
    assert abs(x["clv"] - 0.05) < 1e-12 and abs(x["clv_ev"] - 0.10) < 1e-12
    s = bt.bet_summary(b)
    assert s.iloc[-1]["stat"] == "ALL" and s.iloc[-1]["roi"] == 1.0


def test_pushes_refund_the_stake():
    r = pd.DataFrame({
        "game_key": ["g1"], "month": "2026-02", "stat": "spread", "line": -3.0, "p_model": 0.6, "p_cal": 0.6,
        "p_market": 0.5, "p_close": 0.5, "p_push": 0.08, "y": [np.nan], "odds_a": 100.0, "odds_b": 100.0,
        "calibrated": True,
    })  # fmt: skip
    b = bt.bets(r, bt.BetRules())
    assert b["push"].iloc[0] and b["profit"].iloc[0] == 0 and b["side"].iloc[0] == "home"
