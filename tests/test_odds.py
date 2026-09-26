import pytest

from nfl_elo import odds
from nfl_elo.data import espn


def test_american_to_prob():
    assert odds.american_to_prob(-110) == pytest.approx(110 / 210)
    assert odds.american_to_prob(150) == pytest.approx(0.4)
    assert odds.american_to_prob(None) is None


def test_devig_symmetric_line_is_fifty_fifty():
    h, a, over = odds.devig(-110, -110)
    assert h == pytest.approx(0.5) and a == pytest.approx(0.5)
    assert over == pytest.approx(2 * 110 / 210 - 1)


def test_devig_sums_to_one():
    h, a, _ = odds.devig(-200, 170)
    assert h + a == pytest.approx(1)
    assert h > 0.6


def test_prob_american_roundtrip():
    for p in (0.2, 0.5, 0.75):
        assert odds.american_to_prob(odds.prob_to_american(p)) == pytest.approx(p)


def test_margin_prob_roundtrip():
    assert odds.margin_to_prob(0) == pytest.approx(0.5)
    assert odds.prob_to_margin(odds.margin_to_prob(3.5)) == pytest.approx(3.5, abs=1e-6)


def test_expected_value():
    assert odds.expected_value(0.5, 100) == pytest.approx(0)
    assert odds.expected_value(0.6, -110) > 0
    assert odds.kelly_fraction(0.4, 100) == 0


def test_elo_prob():
    assert odds.elo_prob(0) == 0.5
    assert odds.elo_prob(100) == pytest.approx(0.64, abs=0.01)


# ---------------------------------------------------------------------- ESPN parsers
SCOREBOARD = {"events": [{
    "id": "401", "date": "2026-09-27T17:00Z",
    "competitions": [{
        "id": "401",
        "competitors": [
            {"homeAway": "home", "team": {"abbreviation": "WSH"}},
            {"homeAway": "away", "team": {"abbreviation": "SEA"}},
        ],
        "odds": [{"provider": {"name": "DraftKings"}, "details": "WSH -7.5", "overUnder": 44.5,
                  "spread": 7.5,
                  "moneyline": {"home": {"close": {"odds": "-340"}}, "away": {"close": {"odds": "+270"}}}}],
        "status": {"type": {"name": "STATUS_SCHEDULED"}},
    }],
}]}


def test_parse_scoreboard_new_format():
    g = espn.parse_scoreboard(SCOREBOARD)[0]
    assert (g["home_team"], g["away_team"]) == ("WAS", "SEA")
    assert g["home_spread"] == -7.5  # from details, despite the raw 'spread' sign
    assert g["home_ml"] == -340 and g["away_ml"] == 270
    assert g["total"] == 44.5


def test_parse_odds_old_format_uses_favorite_flag():
    item = {"provider": {"name": "ESPN BET"}, "spread": 3.0, "overUnder": 41,
            "homeTeamOdds": {"favorite": False, "moneyLine": 140},
            "awayTeamOdds": {"favorite": True, "moneyLine": -165}}
    o = espn.parse_odds_item(item)
    assert o["home_spread"] == 3.0 and o["home_ml"] == 140 and o["away_ml"] == -165


def test_spread_from_details():
    assert espn.spread_from_details("KC -3.5", "MIA", "KC") == 3.5
    assert espn.spread_from_details("EVEN", "MIA", "KC") == 0.0
    assert espn.spread_from_details(None, "MIA", "KC") is None


def test_consensus_median():
    c = espn.consensus([{"home_ml": -150, "away_ml": 130, "home_spread": -3, "total": 44},
                        {"home_ml": -160, "away_ml": 135, "home_spread": -3.5, "total": 45},
                        {"home_ml": -155, "away_ml": 128, "home_spread": -3, "total": 44.5}])
    assert c["home_ml"] == -155 and c["home_spread"] == -3 and c["n_books"] == 3


def test_parse_injuries():
    data = {"injuries": [{"displayName": "Chicago Bears", "injuries": [
        {"status": "Out", "shortComment": "knee",
         "athlete": {"displayName": "Caleb Williams", "position": {"abbreviation": "QB"}}}]}]}
    df = espn.parse_injuries(data)
    assert df.iloc[0].to_dict()["team"] == "CHI"
    assert df.iloc[0]["status"] == "Out" and df.iloc[0]["position"] == "QB"
