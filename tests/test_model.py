import types

import pandas as pd
import pytest

from nfl_elo.config import ModelConfig
from nfl_elo.model import adjustments
from nfl_elo.model.elo import EloModel, mov_multiplier, preseason_prior
from nfl_elo.model.injuries import apply_overrides, injury_penalties, norm_name


def game(**kw):
    base = dict(game_id="g", season=2024, week=1, game_type="REG", gameday=pd.Timestamp("2024-09-08"),
                home_team="KC", away_team="BAL", home_score=27.0, away_score=20.0, neutral=False,
                home_rest=7, away_rest=7, home_qb_id=None, away_qb_id=None,
                home_qb_name=None, away_qb_name=None)
    base.update(kw)
    return types.SimpleNamespace(**base)


def test_elo_update_is_zero_sum():
    m = EloModel(ModelConfig())
    m.play(game())
    kc, bal = m.teams["KC"], m.teams["BAL"]
    assert kc.form > 1505 > bal.form
    assert kc.form - 1505 == pytest.approx(1505 - bal.form)


def test_mov_multiplier_damps_favourite_blowouts():
    assert mov_multiplier(21, 200) < mov_multiplier(21, -200)
    assert mov_multiplier(21, 0) > mov_multiplier(3, 0)
    assert mov_multiplier(0, 0) == 1.0


def test_preseason_regresses_toward_mean():
    cfg = ModelConfig(record_weight=0.0, regress_to_mean=1 / 3)
    assert preseason_prior(1705, 10, 17, cfg) == pytest.approx(1505 + 200 * 2 / 3)
    cfg2 = ModelConfig(record_weight=0.5)
    # a great record pulls the prior up relative to rating-only
    assert preseason_prior(1505, 15, 17, cfg2) > 1505


def test_prior_weight_decays_with_games():
    m = EloModel(ModelConfig(prior_games=4))
    t = m._team("KC")
    assert t.weight(m.cfg) == 1.0
    t.games = 4
    assert t.weight(m.cfg) == 0.5


def test_neutral_site_has_no_home_field():
    cfg = ModelConfig(travel_per_1000mi=8.0)
    adj = adjustments.game_adjustments("KC", "BAL", True, 7, 7, cfg)
    assert adj["hfa"] == 0 and adj["travel"] == 0
    adj = adjustments.game_adjustments("KC", "BAL", False, 7, 7, cfg)
    assert adj["hfa"] == cfg.hfa and adj["travel"] > 0


def test_rolling_home_field_follows_results():
    """Home teams that keep winning by more than the ratings say push the home-field value up; neutral games don't."""
    import pandas as pd
    from nfl_elo.model.elo import EloModel

    cfg = ModelConfig(hfa=40.0, hfa_halflife_games=20.0)
    m = EloModel(cfg)
    rows = []
    for i in range(40):
        rows.append({"game_id": f"g{i}", "season": 2020, "week": 1 + i // 16, "game_type": "REG",
                     "gameday": pd.Timestamp("2020-09-10") + pd.Timedelta(days=i), "home_team": "KC" if i % 2 else "BAL",
                     "away_team": "BAL" if i % 2 else "KC", "home_score": 30, "away_score": 17, "neutral": False,
                     "home_rest": 7, "away_rest": 7, "completed": True})
    m.run(pd.DataFrame(rows))
    assert m.hfa > 150  # home teams won by 13 every time
    before = m.hfa
    m.play(pd.DataFrame([{**rows[0], "game_id": "n", "neutral": True, "home_score": 0, "away_score": 40}]).itertuples().__next__())
    assert m.hfa == before


def test_bye_week_bonus_and_short_week():
    cfg = ModelConfig()
    r = adjustments.rest(14, 7, cfg)
    assert r["rest_bye"] == cfg.bye_bonus
    assert r["rest_days"] == 3 * cfg.rest_per_day  # capped at 3 days
    r = adjustments.rest(4, 4, cfg)  # Thursday game, both short: cancels
    assert r["rest_bye"] == 0 and r["rest_days"] == 0


def test_qb_change_penalizes_team():
    league = pd.DataFrame({"season": 2023, "week": 1, "player_id": [f"q{i}" for i in range(20)],
                           "attempts": 30, "epa": [float(i - 5) for i in range(20)]})
    star = pd.DataFrame({"season": [2024] * 3, "week": [1, 2, 3], "player_id": ["star", "star", "star"],
                         "attempts": [35] * 3, "epa": [15.0, 14.0, 16.0]})
    qb = pd.concat([league, star], ignore_index=True)
    m = EloModel(ModelConfig(), qb)
    for w in (1, 2, 3):
        m.play(game(week=w, home_qb_id="star"))
    g = game(week=4, home_qb_id="backup", completed=False)
    assert m.matchup(g)["adj_qb"] < -20


def test_norm_name():
    assert norm_name("Odell Beckham Jr.") == norm_name("odell beckham")
    assert norm_name("D'Andre Swift") == "dandre swift"


def _keys():
    return pd.DataFrame({"team": ["KC", "KC", "KC"], "player": ["A", "B", "C"],
                         "position": ["T", "CB", "WR"], "share": [0.95, 0.9, 0.3],
                         "name_key": ["a", "b", "c"]})


def test_injury_penalties_key_players_and_status():
    cfg = ModelConfig(injury_scale=1.0)
    inj = pd.DataFrame({"team": ["KC"] * 3, "player": ["A", "B", "C"], "position": ["T", "CB", "WR"],
                        "status": ["Out", "Questionable", "Out"], "detail": None, "source": "ESPN"})
    totals, detail = injury_penalties(inj, _keys(), cfg)
    # C is not a key player (30% snaps); A is Out at full weight; B is questionable at 25%.
    expected = cfg.position_weights["T"] + 0.25 * cfg.position_weights["CB"]
    assert totals["KC"] == pytest.approx(expected)
    assert set(detail["player"]) == {"A", "B"}


def test_manual_overrides_add_and_remove():
    auto = pd.DataFrame({"team": ["KC"], "player": ["A"], "position": ["T"], "status": ["Out"],
                         "detail": None, "source": "ESPN"})
    merged = apply_overrides(auto, [{"team": "KC", "player": "A", "status": "Active"},
                                    {"team": "KC", "player": "Z", "position": "CB", "status": "Out"}])
    assert list(merged["player"]) == ["Z"]
    totals, _ = injury_penalties(merged, _keys(), ModelConfig())
    assert totals["KC"] > 0  # manual player counts even without snap data


def test_injury_scale_applied_after_unit_caps():
    inj = pd.DataFrame({"team": ["KC"], "player": ["A"], "position": ["T"], "status": ["Out"], "detail": None,
                        "source": "ESPN"})
    one, _ = injury_penalties(inj, _keys(), ModelConfig(injury_scale=1.0))
    three, _ = injury_penalties(inj, _keys(), ModelConfig(injury_scale=3.0))
    assert three["KC"] == pytest.approx(3 * one["KC"])


def test_injury_unit_cap():
    cfg = ModelConfig(injury_scale=1.0)
    n = 6
    inj = pd.DataFrame({"team": ["KC"] * n, "player": list("abcdef"), "position": ["CB"] * n,
                        "status": ["Out"] * n, "detail": None, "source": "ESPN"})
    keys = pd.DataFrame({"team": ["KC"] * n, "player": list("abcdef"), "position": ["CB"] * n,
                         "share": [0.9] * n, "name_key": list("abcdef")})
    totals, _ = injury_penalties(inj, keys, cfg)
    assert totals["KC"] == pytest.approx(cfg.unit_caps["SECONDARY"])


def test_letdown_after_big_upset_and_division_revenge():
    cfg = ModelConfig()
    m = EloModel(cfg)
    # BAL wins at KC as an 8-point underdog (nflverse spread_line + = home favored), a division game
    m.play(game(game_id="g1", spread_line=8.0, div_game=1, home_score=17.0, away_score=24.0))
    nxt = m.matchup(game(game_id="g2", week=2, home_team="BAL", away_team="CIN", spread_line=0.0, div_game=0))
    assert nxt["adj_situational"] == pytest.approx(-cfg.letdown_upset)
    # KC lost the first meeting: revenge in the rematch
    re = m.matchup(game(game_id="g3", week=10, home_team="BAL", away_team="KC", spread_line=0.0, div_game=1))
    assert re["adj_situational"] == pytest.approx(-cfg.letdown_upset - cfg.div_revenge)
    # a new season clears the letdown
    nxt_season = m.matchup(game(game_id="g4", season=2025, home_team="BAL", away_team="CIN", spread_line=0.0,
                                div_game=0))
    assert nxt_season["adj_situational"] == 0.0
