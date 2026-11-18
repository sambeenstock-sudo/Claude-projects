import numpy as np
import pandas as pd

from leaguewinner.data.adp import parse_ffc_json
from leaguewinner.data.stats import norm_team
from leaguewinner.model import SlotCurve
from leaguewinner.simulate import POS_IDX, _allowed, lineup_points


def test_norm_team():
    s = pd.Series(["OAK", "SD", "STL", "ARZ", "KC", "LV"])
    assert list(norm_team(s)) == ["LV", "LAC", "LA", "ARI", "KC", "LV"]


def test_slot_curve_is_monotone_decreasing():
    rng = np.random.default_rng(0)
    rank = np.tile(np.arange(1, 61), 5)
    df = pd.DataFrame({"pos": "WR", "pos_adp_rank": rank,
                       "ppr_t": 300 - 3 * rank + rng.normal(0, 40, len(rank))})
    curve = SlotCurve()
    curve.curves = {}
    from sklearn.isotonic import IsotonicRegression
    curve.curves["WR"] = IsotonicRegression(increasing=False, out_of_bounds="clip").fit(
        df["pos_adp_rank"], df["ppr_t"])
    pred = curve.predict(pd.DataFrame({"pos": "WR", "pos_adp_rank": np.arange(1, 61)}))
    assert np.all(np.diff(pred) <= 1e-9)
    assert pred[0] > pred[-1] + 100


def test_lineup_points_uses_best_starters_and_flex():
    # 2 QBs, 3 RBs, 4 WRs, 1 TE; one week
    pts = np.array([[20], [25], [10], [15], [5], [8], [12], [14], [3], [9]], dtype=float)
    pos = np.array([POS_IDX[p] for p in ["QB", "QB", "RB", "RB", "RB", "WR", "WR", "WR", "WR", "TE"]])
    # QB 25 + RB 15+10 + WR 14+12+8 + TE 9 + FLEX max(RB 5, WR 3) = 98
    assert lineup_points(pts, pos)[0] == 98


def test_allowed_forces_starters_late():
    pos_arr = np.array([POS_IDX[p] for p in ["QB", "RB", "WR", "TE"]])
    counts = np.array([1, 2, 3, 0])  # QB, RB, WR, TE: missing TE and FLEX
    ok = _allowed(counts, picks_left=1, pos_arr=pos_arr)
    assert list(ok) == [False, False, False, True]
    ok = _allowed(counts, picks_left=8, pos_arr=pos_arr)
    assert list(ok) == [True, True, True, True]


def test_parse_ffc_json():
    payload = {"players": [
        {"name": "A", "position": "RB", "adp": 1.2, "stdev": 0.5},
        {"name": "B", "position": "WR", "adp": 2.0, "stdev": 0.8},
        {"name": "C", "position": "RB", "adp": 3.1, "stdev": 1.0},
        {"name": "D", "position": "PK", "adp": 150.0, "stdev": 9.0},
    ]}
    df = parse_ffc_json(payload, 2014)
    assert list(df["pos_adp_rank"]) == [1, 1, 2, 1]
    assert list(df["pos"]) == ["RB", "WR", "RB", "K"]
