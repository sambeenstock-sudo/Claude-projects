import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from nfl_elo.data import oddsapi, sgo
from nfl_elo.snapshots import ET
from nfl_elo.td import odds as tdo
from nfl_elo.totals import service as tot
from nfl_elo.yards import service as ys

FIX = json.loads((Path(__file__).parent / "fixtures" / "sgo_phi_chi.json").read_text())  # trimmed real response


def test_conversion_feeds_existing_parsers():
    ev = sgo.to_oddsapi_event(FIX["data"][0])
    line = oddsapi.parse_event(ev)
    assert (line["home_team"], line["away_team"]) == ("CHI", "PHI")
    assert line["n_books"] >= 3 and line["home_spread"] > 0 and 35 < line["total"] < 50
    td = pd.DataFrame(tdo.parse_event_props(ev))
    assert {"anytime", "first", "2plus"} <= set(td["market"])
    barkley = td[(td["player"] == "Saquon Barkley") & (td["market"] == "anytime") & (td["side"] == "Yes")]
    assert {"DraftKings", "FanDuel", "BetMGM"} <= set(barkley["book"])
    yd = pd.DataFrame(ys.parse_yard_props(ev))
    assert {"rush", "rec"} <= set(yd["stat"]) and set(yd["side"]) == {"Over", "Under"}
    tt = pd.DataFrame(tot.parse_team_totals(ev))
    assert set(tt["team"]) == {"CHI", "PHI"}


def test_refresh_week_writes_every_store(monkeypatch, tmp_path):
    class R:
        status_code, headers, text = 200, {}, ""

        def __init__(self, body):
            self.body = body

        def json(self):
            return self.body

    usage = {"data": {"tier": "amateur", "rateLimits": {"per-month": {"max-entities": 2500, "current-entities": 20}}}}
    monkeypatch.setattr(sgo, "http_get", lambda url, **k: R(usage if url.endswith("/usage") else FIX))
    for mod, attr in ((oddsapi, "STORE"), (oddsapi, "HISTORY"), (tdo, "ODDS_STORE"), (ys, "ODDS_STORE"), (tot, "TEAM_TOTALS_STORE")):
        monkeypatch.setattr(mod, attr, tmp_path / f"{attr}.json")
    monkeypatch.setattr(sgo, "DATA_DIR", tmp_path)
    games = pd.DataFrame({"game_id": ["2026_03_PHI_CHI", "2026_03_LA_DEN"], "home_team": ["CHI", "DEN"],
                          "away_team": ["PHI", "LA"], "gameday": pd.to_datetime(["2026-09-28", "2026-09-27"]),
                          "gametime": ["20:15", "20:20"]})
    rep = sgo.refresh_week(games, "k", now=datetime(2026, 9, 28, 12, tzinfo=ET))
    assert rep["Game lines"]["with_props"] == 1 and rep["TD props"]["with_props"] == 1
    assert rep["Game lines"]["skipped_started"] == 1  # LA @ DEN had kicked off
    assert rep["_meta"]["remaining"] == "2480 of 2500"
    assert oddsapi.load_store()["2026_03_PHI_CHI"]["n_books"] >= 3
    assert any(r["player"] == "Saquon Barkley" for r in tdo.load_store()["2026_03_PHI_CHI"]["rows"])
    assert ys.load_store()["2026_03_PHI_CHI"]["rows"]


def test_consensus_price_used_when_book_prices_missing():
    ev = {"eventID": "e", "teams": {"home": {"names": {"long": "Cleveland Browns"}},
                                    "away": {"names": {"long": "Pittsburgh Steelers"}}},
          "players": {"JAYLEN_WARREN_1_NFL": {"name": "Jaylen Warren"}},
          "odds": {"touchdowns-JAYLEN_WARREN_1_NFL-game-yn-yes": {
              "statID": "touchdowns", "statEntityID": "JAYLEN_WARREN_1_NFL", "periodID": "game", "betTypeID": "yn",
              "sideID": "yes", "bookOdds": "+120", "byBookmaker": {}}}}
    rows = tdo.parse_event_props(sgo.to_oddsapi_event(ev))
    assert rows == [{"book": "Consensus", "player": "Jaylen Warren", "side": "Yes", "price": 120.0, "market": "anytime"}]
