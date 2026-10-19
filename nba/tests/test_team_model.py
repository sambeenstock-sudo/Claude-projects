"""Team features (leakage), availability, pricing math and the team model on synthetic games."""

import numpy as np
import pandas as pd
import pytest

from nbabet import pricing
from nbabet.models import availability
from nbabet.models import team_features as tf
from nbabet.models.team_model import TeamModel
from nbabet.models.team_pricing import implied_mu, market_means, price_game

TEAMS = ["BOS", "DET", "NYK", "PHI", "OKC", "SAS"]


def synthetic_games(n_days=160, seed=0):
    rng = np.random.default_rng(seed)
    strength = dict(zip(TEAMS, rng.normal(0, 5, len(TEAMS)), strict=True))
    rows, t0 = [], pd.Timestamp("2024-10-22 23:30", tz="UTC")
    for d in range(n_days):
        h, a = rng.choice(TEAMS, 2, replace=False)
        tip = t0 + pd.Timedelta(days=d)
        mov = strength[h] - strength[a] + 2.5 + rng.normal(0, 12)
        tot = 225 + rng.normal(0, 18)
        hp = round((tot + mov) / 2)
        ap = round((tot - mov) / 2)
        season = "2024-25" if d < 120 else "2025-26"
        rows.append(
            {
                "game_key": f"{tip:%Y-%m-%d}_{a}_{h}",
                "season": season,
                "season_type": "regular",
                "tip": tip,
                "home": h,
                "away": a,
                "home_pts": hp,
                "away_pts": ap if ap != hp else ap - 1,
                "poss": 100.0,
            }
        )
    return pd.DataFrame(rows)


def test_features_use_only_earlier_games():
    g = synthetic_games()
    f = tf.build(g).set_index("game_key")
    cut = g["tip"].iloc[100]
    g2 = g.copy()
    later = g2["tip"] > cut
    g2.loc[later, ["home_pts", "away_pts"]] = [[200, 50]] * later.sum()  # wildly different future results
    f2 = tf.build(g2).set_index("game_key")
    early = g.loc[g["tip"] <= cut, "game_key"]
    cols = [c for c in tf.FEATURES if c in f.columns and not c.startswith(("home_missing", "away_missing", "missing"))]
    pd.testing.assert_frame_equal(f.loc[early, cols], f2.loc[early, cols])
    # and a game's own result never feeds its own features
    g3 = g.copy()
    g3.loc[100, ["home_pts", "away_pts"]] = [150, 60]
    f3 = tf.build(g3).set_index("game_key")
    k = g.loc[100, "game_key"]
    pd.testing.assert_series_equal(f.loc[k, cols], f3.loc[k, cols])


def test_upcoming_games_get_features_without_updating():
    g = synthetic_games(40)
    up = g.iloc[-1:].assign(home_pts=np.nan, away_pts=np.nan)
    f = tf.build(pd.concat([g.iloc[:-1], up]))
    assert np.isnan(f["margin"].iloc[-1]) and np.isfinite(f["elo_diff"].iloc[-1])


def test_rest_b2b_and_games_frame():
    rows = []
    for team_rows in (("2025-01-01", "A", "B"), ("2025-01-02", "A", "C"), ("2025-01-05", "D", "A")):
        day, h, a = team_rows
        tip = pd.Timestamp(f"{day} 00:30", tz="UTC")
        rows += [
            {
                "game_key": f"{day}_{a}_{h}",
                "season": "2024-25",
                "season_type": "regular",
                "tip": tip,
                "team": h,
                "opp": a,
                "home": True,
                "pts": 110,
                "opp_pts": 100,
                "poss": 100,
            },
            {
                "game_key": f"{day}_{a}_{h}",
                "season": "2024-25",
                "season_type": "regular",
                "tip": tip,
                "team": a,
                "opp": h,
                "home": False,
                "pts": 100,
                "opp_pts": 110,
                "poss": 100,
            },
        ]
    g = tf.games_frame(pd.DataFrame(rows))
    assert list(g.columns).count("home") == 1 and list(g["home"]) == ["A", "A", "D"]
    f = tf.build(g)
    assert bool(f.loc[1, "home_b2b"]) and not bool(f.loc[2, "away_b2b"]) and f.loc[2, "away_rest"] == pytest.approx(3)


def test_availability_flags_missing_rotation_players_and_ignores_trades():
    rows = []
    tips = pd.date_range("2025-01-01", periods=8, freq="2D", tz="UTC")
    for i, tip in enumerate(tips):
        gk = f"g{i}"
        for p, mins in (("star", 34), ("bench", 8), ("traded", 25)):
            if p == "star" and i == 6:
                continue  # star sits game 6 (no row at all, like ESPN)
            if p == "traded" and i >= 5:
                continue  # traded away after game 4 ...
            rows.append(
                {
                    "player_key": p,
                    "season": "s",
                    "team": "AAA",
                    "game_key": gk,
                    "tip": tip,
                    "minutes": mins,
                    "pts": mins * 0.8,
                    "starter": p == "star",
                }
            )
        if i >= 5:  # ... and now plays for BBB
            rows.append(
                {
                    "player_key": "traded",
                    "season": "s",
                    "team": "BBB",
                    "game_key": f"x{i}",
                    "tip": tip - pd.Timedelta(hours=3),
                    "minutes": 25,
                    "pts": 20,
                    "starter": True,
                }
            )
    m = availability.team_missing(pd.DataFrame(rows)).set_index(["game_key", "team"])
    assert m.loc[("g6", "AAA"), "missing_min"] == pytest.approx(34) and m.loc[("g6", "AAA"), "missing_starters"] == 1
    assert m.loc[("g5", "AAA"), "missing_n"] == 0  # the traded player isn't "missing"


def test_pricing_math():
    assert pricing.devig(-110, -110) == pytest.approx((0.5, 0.5))
    a, p, b = pricing.over_line(0.0, 12.0, 0.0)
    assert a == pytest.approx(b) and p > 0 and a + p + b == pytest.approx(1)
    a, p, b = pricing.over_line(5.0, 12.0, 4.5)
    assert p == 0 and a > 0.5
    hc, push, ac = pricing.margin_probs(3.0, 12.0, -3.0)  # home -3, model home by 3
    assert push > 0 and hc == pytest.approx(ac)
    assert pricing.ev(0.55, -110) == pytest.approx(0.55 * 100 / 110 - 0.45)
    assert pricing.kelly(0.55, -110) > 0 and pricing.kelly(0.40, -110) == 0
    assert pricing.kelly(0.9, 200, cap=0.03) == 0.03
    assert implied_mu(-5.5, 0.5, 12.0) == pytest.approx(-5.5, abs=0.01)  # 50% to clear -5.5 -> mean -5.5
    assert implied_mu(220.5, 0.6, 18.0) > 220.5


def test_price_game_compares_at_the_same_line():
    quotes = pd.DataFrame(
        [
            ("points-home-game-sp-home", "home", "sp", "home", "consensus", -110, -4.5, -105, -4.5),
            ("points-away-game-sp-away", "away", "sp", "away", "consensus", -110, 4.5, -115, 4.5),
            ("points-home-game-sp-home", "home", "sp", "home", "bookA", -110, -3.5, None, None),
            ("points-home-game-ml-home", "home", "ml", "home", "consensus", -190, None, -180, None),
            ("points-away-game-ml-away", "away", "ml", "away", "consensus", 160, None, 180, None),
            ("points-all-game-ou-over", "all", "ou", "over", "consensus", -110, 220.5, 100, 220.5),
            ("points-all-game-ou-under", "all", "ou", "under", "consensus", -110, 220.5, 100, 220.5),
        ],
        columns=["odd_id", "entity", "bet_type", "side", "bookmaker", "odds", "line", "fair_odds", "fair_line"],
    )
    quotes["period"] = "game"
    mk = market_means(quotes, 12.0, 18.0)
    assert 4 < mk["mkt_margin"] < 6 and mk["mkt_total"] == pytest.approx(220.5, abs=0.05)
    pred = pd.Series({"mu_margin": 4.6, "mu_total": 225.0, "p_home": 0.65})
    out = price_game(pred, quotes, 12.0, 18.0).set_index(["odd_id", "bookmaker"])
    # model and market agree on the margin: little edge at the consensus line, more at the softer -3.5
    assert abs(out.loc[("points-home-game-sp-home", "consensus"), "edge"]) < 0.03
    assert (
        out.loc[("points-home-game-sp-home", "bookA"), "p_market"]
        > out.loc[("points-home-game-sp-home", "consensus"), "p_market"]
    )
    assert out.loc[("points-all-game-ou-over", "consensus"), "edge"] > 0.05


def test_team_model_fits_synthetic_data():
    f = tf.build(synthetic_games(600))
    f = f.assign(**{c: 0.0 for c in tf.FEATURES if c not in f.columns})
    tr, va = f.iloc[:450], f.iloc[450:]
    m = TeamModel().fit(tr, va, rounds=200)
    p = m.predict(va)
    assert 8 < m.sigma_margin < 20 and p["p_home"].between(0, 1).all()
