import types

import pandas as pd
import pytest

from nfl_elo.data import espn
from nfl_elo.totals import backtest as tb
from nfl_elo.totals import service, weather
from nfl_elo.totals.model import TotalsConfig, TotalsModel, lean_probs, prob_over, weather_effect


def game(**kw):
    base = dict(game_id="g", season=2024, week=1, home_team="KC", away_team="BAL", home_score=30.0, away_score=27.0,
                neutral=False, roof="outdoors", wind=None, temp=None, home_qb_id=None, away_qb_id=None)
    base.update(kw)
    return types.SimpleNamespace(**base)


def test_prob_over_half_point_has_no_push():
    o, u, p = prob_over(44.5, 44.5, 13.0)
    assert o == pytest.approx(0.5) and p == 0


def test_prob_over_whole_number_push():
    o, u, p = prob_over(44.0, 44.0, 13.0)
    assert p > 0.02 and o == pytest.approx(u) and o + u + p == pytest.approx(1)


def test_lean_probs_are_shrunk_toward_half():
    naive = prob_over(44.5, 47.5, 13.4)[0]
    o, u, p = lean_probs(44.5, 47.5, 31.8, 13.4)
    assert 0.5 < o < naive
    assert o + u + p == pytest.approx(1)


def test_weather_effect():
    c = TotalsConfig()
    assert weather_effect("dome", 30, 10, c, 1.0, 1.0) == {"indoor": c.indoor, "wind": 0.0, "cold": 0.0,
                                                          "rain": 0.0, "snow": 0.0}
    w = weather_effect("outdoors", 20, 60, c)
    assert w["wind"] == pytest.approx(-c.wind_per_mph * (20 - c.wind_floor))
    assert weather_effect("outdoors", None, None, c)["wind"] == 0
    assert weather_effect(float("nan"), 20.0, None, c)["wind"] < 0  # unknown roof = treat as outdoors


def test_ratings_update_direction():
    m = TotalsModel(TotalsConfig())
    m.play(game(home_score=45.0, away_score=40.0))  # shootout
    kc, bal = m.teams["KC"], m.teams["BAL"]
    assert kc.off > 0 and bal.off > 0 and kc.dfn > 0 and bal.dfn > 0


def test_offseason_regression():
    c = TotalsConfig(regress=0.5)
    m = TotalsModel(c)
    m.play(game(home_score=50.0, away_score=10.0))
    off = m.teams["KC"].off
    m.play(game(season=2025, home_score=20.0, away_score=20.0))
    assert m.history[-1]["home_off"] == pytest.approx(off * 0.5)


def test_projection_components_add_up():
    m = TotalsModel(TotalsConfig())
    p = m.project(game(roof="outdoors", wind=25.0))
    assert p["total"] == pytest.approx(p["home_pts"] + p["away_pts"])
    assert p["wx_wind"] < 0


def test_bet_results_counts_pushes():
    df = pd.DataFrame({"total": [50, 40, 50], "total_line": [45, 45, 45], "actual": [48, 44, 45],
                       "over_odds": [-110, -110, -110], "under_odds": [-110, -110, -110]})
    r = tb.bet_results(df, 3)
    assert r["bets"] == 3 and r["win_rate"] == 1.0  # over won, under won, push ignored


def test_parse_forecast_picks_kickoff_hour():
    data = {"hourly": {"time": ["2026-10-04T12:00", "2026-10-04T13:00", "2026-10-04T14:00"],
                       "wind_speed_10m": [5, 18, 25], "temperature_2m": [50, 52, 54],
                       "wind_gusts_10m": [9, 30, 35], "precipitation_probability": [0, 40, 60]}}
    k = pd.Timestamp("2026-10-04 13:00", tz="America/New_York")
    f = weather.parse_forecast(data, k)
    assert f["wind"] == 18 and f["temp"] == 52 and f["precip_prob"] == 40


def test_parse_team_totals():
    ev = {"bookmakers": [{"title": "DK", "markets": [{"key": "team_totals", "outcomes": [
        {"name": "Over", "description": "Kansas City Chiefs", "price": -115, "point": 26.5},
        {"name": "Under", "description": "Kansas City Chiefs", "price": -105, "point": 26.5}]}]}]}
    rows = service.parse_team_totals(ev)
    assert {(r["team"], r["side"], r["point"]) for r in rows} == {("KC", "Over", 26.5), ("KC", "Under", 26.5)}


def test_espn_over_under_prices_both_formats():
    old = espn.parse_odds_item({"overUnder": 44.5, "overOdds": -105, "underOdds": -115})
    new = espn.parse_odds_item({"total": {"over": {"close": {"line": "o44.5", "odds": "-110"}},
                                          "under": {"close": {"line": "u44.5", "odds": "-110"}}}})
    assert (old["over_odds"], old["under_odds"]) == (-105, -115)
    assert (new["over_odds"], new["under_odds"], new["total"]) == (-110, -110, 44.5)


def test_ev_with_push():
    assert service.ev_with_push(0.5, 0.5, 100) == pytest.approx(0)
    assert service.ev_with_push(0.48, 0.48, 100) == pytest.approx(0)  # 4% push returns the stake


def test_rain_forecast_lowers_total_and_recorded_rain_protects_ratings():
    c = TotalsConfig()
    m = TotalsModel(c)
    dry = m.project(game())
    wet = m.project(game(), weather={"rain_p": 0.8})
    assert wet["total"] == pytest.approx(dry["total"] + 0.8 * c.rain_total)
    # a low-scoring rainy game should dent offense ratings less than the same score in the dry
    m1, m2 = TotalsModel(c), TotalsModel(c)
    m1.play(game(home_score=10.0, away_score=7.0))
    m2.play(game(home_score=10.0, away_score=7.0, rain=True))
    assert m2.teams["KC"].off > m1.teams["KC"].off


def test_forecast_rain_vs_snow():
    k = pd.Timestamp("2026-12-06 13:00", tz="America/New_York")
    base = {"time": ["2026-12-06T13:00"], "wind_speed_10m": [8], "wind_gusts_10m": [12]}
    rain = weather.parse_forecast({"hourly": {**base, "temperature_2m": [45], "precipitation_probability": [70],
                                              "precipitation": [1.2], "snowfall": [0], "weather_code": [63]}}, k)
    snow = weather.parse_forecast({"hourly": {**base, "temperature_2m": [29], "precipitation_probability": [60],
                                              "precipitation": [0.8], "snowfall": [1.5], "weather_code": [73]}}, k)
    assert rain["rain_p"] == pytest.approx(0.7) and rain["snow_p"] == 0
    assert snow["snow_p"] == pytest.approx(0.6) and snow["rain_p"] == 0
