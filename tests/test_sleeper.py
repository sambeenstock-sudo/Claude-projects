import numpy as np
import pandas as pd

from leaguewinner.data.stats import ppr_points
from leaguewinner.sleeper.advice import FAIRNESS, _lineup_total, diversify, package_value
from leaguewinner.sleeper.client import _fname
from leaguewinner.sleeper.league import best_lineup, roster_dynasty_value
from leaguewinner.sleeper.scoring import STANDARD_PPR, score
from leaguewinner.sleeper.values import pick_value

SLOTS_2QB = ["QB", "QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "FLEX", "K", "DEF", "BN", "BN"]


def _weekly():
    return pd.DataFrame({
        "position": ["QB", "RB", "WR", "TE"],
        "passing_yards": [300, 0, 0, 0], "passing_tds": [2, 0, 0, 0], "passing_interceptions": [1, 0, 0, 0],
        "passing_2pt_conversions": [0, 0, 0, 0],
        "rushing_yards": [20, 100, 5, 0], "rushing_tds": [0, 1, 0, 0], "rushing_2pt_conversions": [0, 0, 0, 0],
        "receptions": [0, 3, 7, 5], "receiving_yards": [0, 25, 90, 60], "receiving_tds": [0, 0, 1, 0],
        "receiving_2pt_conversions": [0, 0, 0, 1],
        "rushing_fumbles_lost": [0, 1, 0, 0], "receiving_fumbles_lost": [0, 0, 0, 0], "sack_fumbles_lost": [0, 0, 0, 0],
        "special_teams_tds": [0, 0, 0, 0],
        "rushing_fumbles": [0, 1, 0, 0], "receiving_fumbles": [0, 0, 0, 0], "sack_fumbles": [0, 0, 0, 0],
    })


def test_standard_ppr_matches_project_scorer():
    w = _weekly()
    pts, unmodelled = score(w, STANDARD_PPR)
    assert unmodelled == []
    np.testing.assert_allclose(pts, ppr_points(w))


def test_league_specific_scoring():
    w = _weekly()
    pts, unmodelled = score(w, {**STANDARD_PPR, "pass_int": -1, "bonus_rec_te": 0.5, "pass_sack": -0.5,
                                "fg_0_19": 3, "weird_custom_stat": 1})
    base = ppr_points(w)
    assert pts[0] == base[0] + 1          # INT -1 instead of -2
    assert pts[3] == base[3] + 2.5        # TE premium: 5 receptions x 0.5
    assert "weird_custom_stat" in unmodelled and "fg_0_19" not in unmodelled


def test_lineup_two_qb_with_flex():
    players = pd.DataFrame({
        "sleeper_id": list("abcdefghij"),
        "pos": ["QB", "QB", "QB", "RB", "RB", "RB", "WR", "WR", "WR", "TE"],
        "pts": [25, 20, 18, 15, 12, 11, 14, 13, 10, 8],
    })
    total, starters = best_lineup(players, SLOTS_2QB, "pts")
    # QB 25+20, RB 15+12, WR 14+13, TE 8, FLEX 11 + 10 (third QB can't play FLEX)
    assert total == 25 + 20 + 15 + 12 + 14 + 13 + 8 + 11 + 10
    assert "c" not in starters
    items = list(zip(players["sleeper_id"], players["pos"], players["pts"]))
    assert _lineup_total(items, SLOTS_2QB) == total


def test_superflex_slot_takes_qb():
    players = pd.DataFrame({"sleeper_id": ["a", "b", "c"], "pos": ["QB", "QB", "WR"], "pts": [20, 18, 5]})
    total, _ = best_lineup(players, ["QB", "WR", "SUPER_FLEX"], "pts")
    assert total == 43


def test_consolidation_premium():
    star = roster_dynasty_value(np.array([5000.0] + [100.0] * 20))
    split = roster_dynasty_value(np.array([2500.0, 2500.0] + [100.0] * 19))
    assert star > split
    assert package_value([5000]) > package_value([2500, 2500])


def test_pick_values():
    vals = pd.DataFrame({
        "player": ["2027 Early 1st", "2027 Mid 1st", "2027 Late 1st", "2027 1st", "2028 1st", "2027 3rd"],
        "pos": "PICK", "value_1qb": [4000, 2000, 900, 2000, 1600, 50], "value_2qb": [5000, 2300, 1100, 2400, 1900, 60],
    })
    assert pick_value(vals, 2027, 1, 1, 10, True, 2027) == ("2027 early 1st", 5000.0)
    assert pick_value(vals, 2027, 1, 9, 10, True, 2027) == ("2027 late 1st", 1100.0)
    assert pick_value(vals, 2028, 1, None, 10, False, 2027) == ("2028 1st", 1600.0)
    label, v = pick_value(vals, 2029, 1, None, 10, False, 2027)  # beyond listed years: discounted
    assert label == "2029 1st" and abs(v - 1600 * 0.9) < 1e-9
    assert pick_value(vals, 2027, 3, 4, 10, True, 2027) == ("2027 3rd", 60.0)


def test_diversify_limits_partners_and_assets():
    rows = [{"partner_roster": p, "give_ids": [g], "my_gain": gain}
            for p, g, gain in [(2, "x", .9), (2, "x", .8), (3, "x", .7), (4, "x", .6), (5, "y", .5)]]
    out = diversify(pd.DataFrame(rows), n=4, max_per_asset=2)
    assert out["partner_roster"].tolist().count(2) <= 2
    assert sum("x" in g for g in out["give_ids"]) <= 2
    assert 5 in out["partner_roster"].tolist()


def test_fairness_constant_sane():
    assert 0 < FAIRNESS < 0.3


def test_cache_filenames_are_safe():
    assert _fname("/players/nfl/trending/add?lookback_hours=48&limit=50") == \
        "players__nfl__trending__add_lookback_hours-48_limit-50.json"
