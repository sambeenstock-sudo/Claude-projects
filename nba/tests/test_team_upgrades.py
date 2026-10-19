"""Team-model upgrades: player ratings / lineups, luck-adjusted scores, season stakes, ESPN injury report."""

import numpy as np
import pandas as pd
import pytest

from nbabet.models import player_ratings as pr
from nbabet.models import team_features as tf
from nbabet.stats import injuries

T0 = pd.Timestamp("2025-10-22 23:30", tz="UTC")


def box(n_games=12, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for g in range(n_games):
        tip = T0 + pd.Timedelta(days=g)
        gk = f"{tip:%Y-%m-%d}_AAA_BBB"
        for team in ("AAA", "BBB"):
            for i in range(5):
                m = float(rng.uniform(20, 36))
                rows.append(
                    {
                        "player_key": f"{team}{i}",
                        "player_name": f"Player {team}{i}",
                        "season": "2025-26",
                        "team": team,
                        "game_key": gk,
                        "tip": tip,
                        "minutes": m,
                        "pts": float(rng.poisson(0.5 * m)),
                        "fgm": 8.0,
                        "fga": 16.0,
                        "fg3m": 2.0,
                        "fg3a": 6.0,
                        "ftm": 3.0,
                        "fta": 4.0,
                        "oreb": 1.0,
                        "dreb": 4.0,
                        "ast": 3.0,
                        "stl": 1.0,
                        "blk": 0.0,
                        "tov": 2.0,
                        "pf": 2.0,
                        "plus_minus": float(rng.normal(5 if team == "AAA" else -5, 6)),
                    }
                )
    return pd.DataFrame(rows)


def test_player_ratings_use_only_earlier_games():
    b = box()
    rated, _ = pr.rate(b)
    later = b["tip"] >= b["tip"].sort_values().unique()[6]
    changed = b.copy()
    changed.loc[later, ["pts", "plus_minus", "minutes"]] = [80.0, 60.0, 47.0]
    rated2, _ = pr.rate(changed)
    key = ["game_key", "player_key"]
    a = rated.set_index(key).sort_index()
    c = rated2.set_index(key).sort_index()
    upto = a.index.get_level_values(0) <= f"{pd.Timestamp(b['tip'].sort_values().unique()[6]):%Y-%m-%d}_AAA_BBB"
    np.testing.assert_allclose(a.loc[upto, ["gs_r", "pm_r", "exp_min"]], c.loc[upto, ["gs_r", "pm_r", "exp_min"]])
    first = rated[rated["tip"] == rated["tip"].min()]
    np.testing.assert_allclose(first["gs_r"], pr.PRIOR["gs"])  # no history: the fringe-player level
    np.testing.assert_allclose(first["exp_min"], 12.0)


def test_lineups_follow_who_plays_and_upcoming_drops_listed_players():
    b = box()
    rated, current = pr.rate(b)
    lu = pr.finished_lineups(rated)
    assert set(lu["team"]) == {"AAA", "BBB"} and len(lu) == 2 * 12
    # AAA's plus-minus is better, so its lineup rates higher after a few games
    last = lu[lu["game_key"] == lu["game_key"].max()].set_index("team")
    assert last.loc["AAA", "p_pm"] > last.loc["BBB", "p_pm"]
    up = pd.DataFrame({"game_key": ["next"], "home": ["AAA"], "away": ["BBB"]})
    full = pr.upcoming_lineups(rated, current, up).set_index("team")
    best = current[current["team"] == "AAA"].sort_values("pm_r").iloc[-1]
    out = pd.DataFrame({"player": [best["player_name"]], "team": ["AAA"]})
    without = pr.upcoming_lineups(rated, current, up, out=out).set_index("team")
    assert without.loc["AAA", "p_pm"] < full.loc["AAA", "p_pm"]  # losing the best player lowers the lineup
    assert without.loc["BBB", "p_pm"] == pytest.approx(full.loc["BBB", "p_pm"])
    # a player traded to BBB (listed on its roster before he plays for it) counts for BBB, not AAA
    roster = pd.DataFrame({"player_key": [best["player_key"]], "team": ["BBB"]})
    moved = pr.upcoming_lineups(rated, current, up, rosters=roster).set_index("team")
    assert moved.loc["BBB", "p_pm"] > full.loc["BBB", "p_pm"] and moved.loc["AAA", "p_pm"] < full.loc["AAA", "p_pm"]


def test_lagged_lineups_are_the_previous_game():
    lu = pd.DataFrame({"game_key": ["g1", "g2", "g3"], "team": "AAA", "p_gs": [0.3, 0.4, 0.5], "p_pm": [0.0, 0.1, 0.2]})
    tips = pd.DataFrame({"game_key": ["g1", "g2", "g3"], "tip": pd.date_range("2025-11-01", periods=3, tz="UTC")})
    lag = pr.lag_lineups(lu, tips)
    assert list(lag["game_key"]) == ["g2", "g3"] and list(lag["p_gs"]) == [0.3, 0.4]


def test_luck_adjusted_scores_use_the_league_rate_from_earlier_games():
    games = pd.DataFrame(
        {
            "game_key": ["g1", "g2"],
            "season": "2025-26",
            "season_type": "regular",
            "tip": pd.to_datetime(["2025-11-01", "2025-11-02"], utc=True),
            "home": "AAA",
            "away": "BBB",
            "home_pts": [110.0, 100.0],
            "away_pts": [100.0, 100.0],
            "poss": 100.0,
        }
    )
    threes = pd.DataFrame(
        {
            "game_key": ["g1", "g1", "g2", "g2"],
            "team": ["AAA", "BBB", "AAA", "BBB"],
            "fg3m": [20.0, 10.0, 15.0, 15.0],
            "fg3a": [40.0, 40.0, 40.0, 40.0],
        }
    )
    adj = tf.luck_adjusted(games, threes).set_index("game_key")
    # g1: no earlier games -> 36%: AAA expected 14.4 made (scored 20: -16.8 pts), BBB 14.4 (scored 10: +13.2)
    assert adj.loc["g1", "home_pts"] == pytest.approx(110 + 3 * (40 * 0.36 - 20))
    assert adj.loc["g1", "away_pts"] == pytest.approx(100 + 3 * (40 * 0.36 - 10))
    # g2 uses g1's league rate (30/80), not its own shooting
    assert adj.loc["g2", "home_pts"] == pytest.approx(100 + 3 * (40 * 30 / 80 - 15))


def test_season_win_pct_and_progress_are_pre_game():
    games = pd.DataFrame(
        {
            "game_key": [f"g{i}" for i in range(4)],
            "season": "2025-26",
            "season_type": "regular",
            "tip": pd.date_range("2025-11-01", periods=4, tz="UTC"),
            "home": "AAA",
            "away": "BBB",
            "home_pts": [110.0, 110.0, 90.0, np.nan],
            "away_pts": [100.0, 100.0, 100.0, np.nan],
            "poss": 100.0,
        }
    )
    f = tf.build(games).set_index("game_key")
    assert f.loc["g0", "home_wpct"] == pytest.approx(0.5)  # (0 + 2) / (0 + 4)
    assert f.loc["g2", "home_wpct"] == pytest.approx(4 / 6) and f.loc["g2", "away_wpct"] == pytest.approx(2 / 6)
    assert f.loc["g3", "home_wpct"] == pytest.approx(4 / 7)  # upcoming game: after 2-1
    assert f.loc["g3", "progress"] == pytest.approx(6 / 164)


def test_league_averages_skip_playoff_games():
    games = pd.DataFrame(
        {
            "game_key": ["r1", "p1", "r2"],
            "season": "2025-26",
            "season_type": ["regular", "playoffs", "regular"],
            "tip": pd.date_range("2025-11-01", periods=3, tz="UTC"),
            "home": "AAA",
            "away": "BBB",
            "home_pts": [120.0, 80.0, np.nan],
            "away_pts": [120.0, 80.0, np.nan],
            "poss": 100.0,
        }
    )
    f = tf.build(games).set_index("game_key")
    assert f.loc["r2", "lg_ortg"] == pytest.approx(f.loc["p1", "lg_ortg"])  # the playoff game didn't move it
    f2 = tf.build(games, tf.TeamConfig(league_regular_only=False)).set_index("game_key")
    assert f2.loc["r2", "lg_ortg"] < f.loc["r2", "lg_ortg"]


def test_espn_injury_report_parsing():
    data = {
        "injuries": [
            {
                "displayName": "Philadelphia 76ers",
                "injuries": [
                    {"status": "Out", "shortComment": "knee", "athlete": {"displayName": "Joel Embiid"}},
                    {"status": "Day-To-Day", "athlete": {"displayName": "Tyrese Maxey"}},
                ],
            },
            {
                "displayName": "Golden State Warriors",
                "injuries": [{"type": {"description": "Suspension"}, "athlete": {"fullName": "Draymond Green"}}],
            },
        ]
    }
    d = injuries.parse(data)
    assert list(d["team"]) == ["PHI", "PHI", "GSW"] and list(d["player"])[-1] == "Draymond Green"
    assert [injuries.is_out(x) for x in d["status"]] == [True, False, True]
    assert injuries.parse({}).empty


def test_expected_out_merges_manual_list_and_espn_outs(tmp_settings):
    from nbabet import picks

    assert picks.expected_out(tmp_settings).empty  # no files yet: nobody out, no crash
    tmp_settings.data_dir.mkdir(parents=True, exist_ok=True)
    (tmp_settings.data_dir / "expected_out.csv").write_text("player,team\nJalen Brunson,NYK\n")
    pd.DataFrame(
        {
            "team": ["PHI", "PHI"],
            "player": ["Joel Embiid", "Tyrese Maxey"],
            "status": ["Out", "Day-To-Day"],
            "detail": ["knee", ""],
            "source": "ESPN",
        }
    ).to_csv(tmp_settings.data_dir / "injuries.csv", index=False)
    o = picks.expected_out(tmp_settings).set_index("player")
    assert set(o.index) == {"Jalen Brunson", "Joel Embiid"}  # Day-To-Day stays in the lineup
    assert o.loc["Joel Embiid", "source"] == "ESPN" and o.loc["Jalen Brunson", "source"] == "manual"
