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


def _ev():
    def bk(key, hml, aml, sp, sp_price, tot, o_price):
        return {"key": key, "title": key, "markets": [
            {"key": "h2h", "outcomes": [{"name": "Buffalo Bills", "price": hml}, {"name": "Miami Dolphins", "price": aml}]},
            {"key": "spreads", "outcomes": [{"name": "Buffalo Bills", "price": sp_price, "point": sp},
                                            {"name": "Miami Dolphins", "price": -sp_price - 220, "point": -sp}]},
            {"key": "totals", "outcomes": [{"name": "Over", "price": o_price, "point": tot},
                                           {"name": "Under", "price": -o_price - 220, "point": tot}]}]}
    return {"home_team": "Buffalo Bills", "away_team": "Miami Dolphins",
            "bookmakers": [bk("dk", -200, 170, -4.5, -110, 47.5, -110), bk("fd", -210, 175, -4.5, -105, 47.5, -115),
                           bk("mgm", -190, 160, -4.0, -115, 48.0, -110)]}


def test_oddsapi_consensus_is_median_across_books():
    from nfl_elo.data.oddsapi import parse_event
    line = parse_event(_ev())
    assert (line["home_team"], line["away_team"]) == ("BUF", "MIA")
    assert line["home_ml"] == -200 and line["away_ml"] == 170
    assert line["home_spread"] == -4.5 and line["home_spread_odds"] == pytest.approx(-107.5, abs=1)
    assert line["total"] == 47.5 and line["over_odds"] == pytest.approx(-112.5, abs=1)
    assert line["n_books"] == 3


def test_vegas_lines_prefers_fresh_odds_api_over_espn():
    import pandas as pd
    from nfl_elo.model.predict import vegas_lines
    games = pd.DataFrame({"game_id": ["g"], "home_team": ["BUF"], "away_team": ["MIA"], "home_moneyline": [-180.0],
                          "away_moneyline": [150.0], "spread_line": [3.5], "total_line": [46.5]})
    espn = pd.DataFrame({"home_team": ["BUF"], "away_team": ["MIA"], "home_ml": [-190.0], "away_ml": [160.0],
                         "home_spread": [-4.0], "total": [47.0], "provider": ["ESPN BET"]})
    api = pd.DataFrame({"game_id": ["g"], "home_team": ["BUF"], "away_team": ["MIA"], "home_ml": [-200.0],
                        "away_ml": [170.0], "home_spread": [-4.5], "total": [47.5], "n_books": [8],
                        "fetched_at": ["2026-09-30T10:00"], "fresh": [True]})
    assert vegas_lines(games, espn, api).iloc[0]["home_ml"] == -200
    assert vegas_lines(games, espn, api.assign(fresh=False)).iloc[0]["home_ml"] == -190  # stale: ESPN wins
    assert vegas_lines(games, None, api.assign(fresh=False)).iloc[0]["line_source"].startswith("The Odds API")


def test_median_price_is_taken_in_probability_space():
    from nfl_elo.data.oddsapi import _median_price
    assert _median_price([-102, 100]) in (-101, 101, 100, -100)  # was -1 when averaging raw odds
    assert _median_price([-110, -110, -120]) == -110
    assert _median_price([150, 170, 160]) == 160
