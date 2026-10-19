import pandas as pd
import pytest

from nfl_elo import fantasy as ff
from nfl_elo.data import espn_fantasy


def test_ppr_scoring():
    line = pd.DataFrame([{"pass_yds": 250, "pass_td": 2, "int": 1, "rush_yds": 20, "rec_yds": 0, "td": 0, "rec": 0,
                          "fl": 0, "two_pt": 0},
                         {"pass_yds": 0, "pass_td": 0, "int": 0, "rush_yds": 10, "rec_yds": 85, "td": 1, "rec": 7,
                          "fl": 1, "two_pt": 1}])
    assert list(ff.ppr_points(line)) == pytest.approx([10 + 8 - 2 + 2, 1 + 8.5 + 6 + 7 - 2 + 2])


def test_espn_parse_scores_projected_stat_line():
    payload = {"players": [
        {"player": {"id": 1, "fullName": "Jaxon Smith-Njigba", "proTeamId": 26, "defaultPositionId": 3, "stats": [
            {"statSourceId": 0, "statSplitTypeId": 1, "scoringPeriodId": 4, "seasonId": 2026, "stats": {"53": 9}},
            {"statSourceId": 1, "statSplitTypeId": 1, "scoringPeriodId": 4, "seasonId": 2026, "appliedTotal": 17.2,
             "stats": {"53": 6.5, "42": 82.0, "43": 0.5, "24": 1.0}}]}},
        {"player": {"id": 2, "fullName": "Some Kicker", "proTeamId": 26, "defaultPositionId": 5, "stats": []}},
    ]}
    df = espn_fantasy.parse(payload, 2026, 4)
    assert len(df) == 1
    r = df.iloc[0]
    assert (r["team"], r["position"]) == ("SEA", "WR")
    assert r["espn_ppr"] == pytest.approx(6.5 + 8.2 + 3.0 + 0.1)
    assert r["espn_applied"] == 17.2


def test_new_stat_props_are_priced():
    from nfl_elo.yards import model as ym
    fit = ym.YardsFit(cfg=ym.YardsConfig())
    fit.resid["ints"] = {"nb_r": 5.0}
    p1 = ym.prob_over([0.5], [0.7], fit, "ints")[0]
    p2 = ym.prob_over([1.5], [0.7], fit, "ints")[0]
    assert 0.4 < p1 < 0.55 and p2 < p1 / 2
    assert set(("recs", "ints")) <= set(ym.STATS)
