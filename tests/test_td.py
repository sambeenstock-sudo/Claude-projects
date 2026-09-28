from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from nfl_elo.snapshots import ET, lock_table
from nfl_elo.td import model as tdm
from nfl_elo.td import odds as tdo
from nfl_elo.td import service


# ------------------------------------------------------------------ odds parsing / de-vig
def test_parse_event_props_handles_both_layouts():
    ev = {"bookmakers": [
        {"title": "DK", "markets": [{"key": "player_anytime_td", "outcomes": [
            {"name": "Yes", "description": "Derrick Henry", "price": -150},
            {"name": "No", "description": "Derrick Henry", "price": 120}]}]},
        {"title": "FD", "markets": [{"key": "player_anytime_td", "outcomes": [
            {"name": "Derrick Henry", "description": "Yes", "price": -140}]},
            {"key": "h2h", "outcomes": [{"name": "BAL", "price": -300}]}]},
    ]}
    rows = tdo.parse_event_props(ev)
    assert {(r["book"], r["side"], r["price"]) for r in rows} == {("DK", "Yes", -150), ("DK", "No", 120), ("FD", "Yes", -140)}
    assert all(r["player"] == "Derrick Henry" for r in rows)


def _rows(*items):
    return pd.DataFrame([dict(zip(["game_id", "book", "player", "side", "price"], i)) for i in items])


def test_devig_two_way_is_exact():
    d = tdo.devig_rows(_rows(("g", "B", "P", "Yes", 210), ("g", "B", "P", "No", -280)), 0.12)
    py, pn = 100 / 310, 280 / 380
    assert d["fair"].iloc[0] == pytest.approx(py / (py + pn))
    assert d["method"].iloc[0] == "two-way"


def test_devig_yes_only_uses_default_margin():
    d = tdo.devig_rows(_rows(("g", "B", "P", "Yes", 100)), 0.10)
    assert d["fair"].iloc[0] == pytest.approx(0.5 / 1.10)


def test_devig_yes_only_uses_books_measured_margin():
    items = []
    for i in range(6):  # book posts both sides for 6 players with a 5% overround
        items += [("g", "B", f"p{i}", "Yes", 100), ("g", "B", f"p{i}", "No", -122.2222)]
    items.append(("g", "B", "solo", "Yes", 100))
    d = tdo.devig_rows(_rows(*items), 0.30).set_index("player")
    assert d.loc["solo", "fair"] == pytest.approx(0.5 / 1.05, abs=1e-3)


def test_consensus_median_and_best_price():
    d = tdo.devig_rows(_rows(("g", "A", "P", "Yes", 120), ("g", "B", "P", "Yes", 150), ("g", "C", "P", "Yes", 130)), 0.1)
    c = tdo.consensus(d).iloc[0]
    assert c["best_odds"] == 150 and c["best_book"] == "B" and c["n_books"] == 3
    assert c["book_fair"] == pytest.approx((100 / 230) / 1.1)


def test_match_players_normalizes_names():
    cons = pd.DataFrame([{"game_id": "g", "player": "Amon-Ra St. Brown", "book_fair": 0.3, "best_odds": 150,
                          "best_book": "DK", "n_books": 1, "method": "x"}])
    players = pd.DataFrame([{"game_id": "g", "player": "Amon-Ra St Brown"}, {"game_id": "g", "player": "Other"}])
    m = tdo.match_players(cons, players)
    assert m.loc[0, "best_odds"] == 150 and pd.isna(m.loc[1, "best_odds"])


# ------------------------------------------------------------------ availability / redistribution
def _team_rows():
    return pd.DataFrame({
        "game_id": "g", "team": "DET", "player": ["RB One", "RB Two", "WR One"], "pos_group": ["RB", "RB", "WR"],
        "lam": [0.8, 0.2, 0.5], "lam_rush_part": [0.7, 0.2, 0.0], "lam_rec_part": [0.1, 0.0, 0.5],
        "lam_rush": 0.8, "lam_pass": 1.2,
    })


def test_out_player_gives_expected_tds_to_same_position():
    p = _team_rows()
    inj = pd.DataFrame([{"team": "DET", "player": "RB One", "status": "Out"}])
    p = service._availability(p, inj, tdm.TDConfig())
    assert list(p["play_prob"]) == [0.0, 1.0, 1.0]
    p = service._redistribute(p)
    assert p.loc[1, "lam_boost"] == pytest.approx(0.8 * service.REDISTRIBUTE_FRESH)  # the other RB's fitted share
    assert p.loc[2, "lam_boost"] == 0
    ongoing = service._redistribute(p.copy(), fresh=pd.Series([False, True, True]))
    assert ongoing.loc[1, "lam_boost"] == pytest.approx(0.8 * service.REDISTRIBUTE_ONGOING)


def test_questionable_partial_redistribution():
    p = service._availability(_team_rows(), pd.DataFrame([{"team": "DET", "player": "RB One", "status": "Questionable"}]),
                              tdm.TDConfig(questionable_play_prob=0.8))
    p = service._redistribute(p)
    assert p.loc[0, "play_prob"] == 0.8
    assert p.loc[1, "lam_boost"] == pytest.approx(0.8 * 0.2 * service.REDISTRIBUTE_FRESH)


def test_cap_team_parts():
    p = _team_rows()
    p.loc[:, "lam_rush"] = 0.45  # players claim 0.9 rushing TDs but the team only expects 0.45
    out = service._cap_team_parts(p.copy())
    assert out["lam_rush_part"].sum() == pytest.approx(0.45 * service.CAP_RATIO["lam_rush_part"])
    p.loc[:, "lam_rush"] = 0.85  # within the normal range: untouched
    assert service._cap_team_parts(p.copy())["lam_rush_part"].sum() == pytest.approx(0.9)


def test_apply_game_lines_fills_missing_line():
    tw = pd.DataFrame({"game_id": ["g", "g"], "team": ["H", "A"], "has_line": [False, False],
                       "implied_pts": [22.0, 22.0], "implied_margin": [0.0, 0.0]})
    gl = pd.DataFrame([{"game_id": "g", "home_team": "H", "home_margin": 4.0, "total": 46.0, "source": "ESPN"}])
    out = service.apply_game_lines(tw, gl, {"implied_pts": 22.0})
    assert list(out["implied_pts"]) == [25.0, 21.0] and out["has_line"].all()
    gl2 = gl.assign(total=np.nan, source="Elo")
    out2 = service.apply_game_lines(tw, gl2, {"implied_pts": 22.0})
    assert list(out2["implied_margin"]) == [4.0, -4.0] and not out2["has_line"].any()


# ------------------------------------------------------------------ model fitting maths
def test_identity_poisson_recovers_weights():
    rng = np.random.default_rng(0)
    X = rng.uniform(0, 1, size=(20000, 3))
    w = np.array([0.6, 0.0, 0.3])
    y = rng.poisson(X @ w)
    est = tdm._identity_poisson_fit(X, y)
    assert est == pytest.approx(w, abs=0.05)


def test_log_poisson_recovers_coefficients():
    rng = np.random.default_rng(1)
    X = np.column_stack([np.ones(20000), rng.normal(size=20000)])
    b = np.array([np.log(2.4), 1.2 * 0.2])
    y = rng.poisson(np.exp(X @ b))
    assert tdm._poisson_log_fit(X, y) == pytest.approx(b, abs=0.03)


def test_calibration_identity():
    fit = tdm.TDFit(cfg=tdm.TDConfig(), calib=(0.0, 1.0))
    p = np.array([0.1, 0.4, 0.7])
    assert tdm.calibrate(p, fit) == pytest.approx(p)


# ------------------------------------------------------------------ kickoff lock
def test_lock_table_freezes_props(tmp_path):
    games = pd.DataFrame({"game_id": ["g"], "gameday": [pd.Timestamp("2026-10-04")], "gametime": ["13:00"]})
    path = tmp_path / "td.json"
    before = datetime(2026, 10, 4, 11, 0, tzinfo=ET)
    during = datetime(2026, 10, 4, 14, 0, tzinfo=ET)
    df = pd.DataFrame({"game_id": ["g"], "player_id": ["p"], "p_td": [0.40], "best_odds": [150.0]})
    out = lock_table(df, games, ["game_id", "player_id"], ["p_td", "best_odds"], path, before)
    assert not out["locked"].iloc[0]
    live = df.assign(p_td=0.9, best_odds=-500.0)
    out = lock_table(live, games, ["game_id", "player_id"], ["p_td", "best_odds"], path, during)
    assert out["locked"].iloc[0] and out["p_td"].iloc[0] == 0.40 and out["best_odds"].iloc[0] == 150.0


# ------------------------------------------------------------------ first TD / 2+ TDs
def test_two_plus_poisson():
    p1 = np.array([0.5])
    lam = -np.log(0.5)
    assert tdm.two_plus(p1, 1.0)[0] == pytest.approx(1 - np.exp(-lam) * (1 + lam))
    assert tdm.two_plus(np.array([0.3]), 5.0)[0] <= 0.3  # never above P(1+)


def test_first_td_list_normalization():
    rows = pd.DataFrame([{"game_id": "g", "book": "B", "player": f"p{i}", "side": "Yes", "price": 500.0} for i in range(12)]
                        + [{"game_id": "g", "book": "B", "player": "No Touchdown Scorer", "side": "Yes", "price": 3000.0}])
    d = tdo.devig_first_td(rows, 0.1)
    assert d["fair"].sum() == pytest.approx(1.0)
    short = tdo.devig_first_td(rows.head(3), 0.1)
    assert short["fair"].iloc[0] == pytest.approx((100 / 600) / 1.25)


def test_parse_multiple_markets():
    ev = {"bookmakers": [{"title": "DK", "markets": [
        {"key": "player_1st_td", "outcomes": [{"name": "Derrick Henry", "price": 450}]},
        {"key": "player_tds_over", "outcomes": [{"name": "Over", "description": "Derrick Henry", "price": 380, "point": 1.5},
                                                {"name": "Over", "description": "Derrick Henry", "price": 900, "point": 2.5}]},
    ]}]}
    rows = tdo.parse_event_props(ev)
    assert {(r["market"], r["price"]) for r in rows} == {("first", 450.0), ("2plus", 380.0)}


class _Resp:
    def __init__(self, status, payload, remaining="480"):
        self.status_code, self._payload, self.headers = status, payload, {"x-requests-remaining": remaining}
        self.text = str(payload)

    def json(self):
        return self._payload


def _fake_games():
    return pd.DataFrame({"game_id": ["g_done", "g_up", "g_missing"], "home_team": ["KC", "BUF", "DAL"],
                         "away_team": ["BAL", "MIA", "NYG"],
                         "gameday": pd.to_datetime(["2026-09-27", "2026-10-04", "2026-10-04"]),
                         "gametime": ["13:00", "13:00", "16:25"]})


def test_fetch_week_reports_started_unlisted_and_saves(monkeypatch, tmp_path):
    events = [{"id": "e1", "home_team": "Buffalo Bills", "away_team": "Miami Dolphins"},
              {"id": "e0", "home_team": "Kansas City Chiefs", "away_team": "Baltimore Ravens"}]
    props = {"bookmakers": [{"title": "DK", "markets": [{"key": "player_anytime_td", "outcomes": [
        {"name": "Yes", "description": "James Cook", "price": -120}]}]}]}
    calls = []

    def fake_get(url, params=None, timeout=None):
        calls.append(url)
        return _Resp(200, events if url.endswith("/events") else props)

    monkeypatch.setattr(tdo.requests, "get", fake_get)
    monkeypatch.setattr(tdo, "ODDS_STORE", tmp_path / "td_odds.json")
    res = tdo.fetch_week("k", _fake_games(), now=datetime(2026, 9, 30, 12, tzinfo=ET))
    assert (res["fetched"], res["with_props"], res["skipped_started"], res["not_listed"]) == (1, 1, 1, 1)
    assert sum("/odds" in c for c in calls) == 1  # the started game costs no credits
    assert tdo.load_store()["g_up"]["rows"][0]["player"] == "James Cook"
    level, msg = tdo.fetch_report(res, "TD props")
    assert level == "success" and "already kicked off" in msg and "not listed" in msg


def test_fetch_week_raises_on_rejected_key(monkeypatch, tmp_path):
    monkeypatch.setattr(tdo.requests, "get", lambda *a, **k: _Resp(401, {"message": "API key is not valid"}))
    monkeypatch.setattr(tdo, "ODDS_STORE", tmp_path / "td_odds.json")
    with pytest.raises(tdo.OddsAPIError, match="not valid"):
        tdo.fetch_week("bad", _fake_games(), now=datetime(2026, 9, 30, 12, tzinfo=ET))


def test_fetch_report_warns_when_no_props_posted():
    level, msg = tdo.fetch_report({"fetched": 2, "with_props": 0, "skipped_started": 0, "not_listed": 0,
                                   "errors": [], "credits_remaining": "400"}, "TD props")
    assert level == "warning" and "few days before kickoff" in msg


def test_match_players_handles_nicknames_by_unique_surname():
    cons = pd.DataFrame({"game_id": ["g", "g", "g"], "player": ["Tank Dell", "Hollywood Brown", "Cam Ward"],
                         "book_fair": [0.3, 0.2, 0.1], "best_odds": [200.0, 300.0, 800.0], "best_book": "DK",
                         "n_books": 1, "method": None})
    players = pd.DataFrame({"game_id": ["g"] * 5, "player": ["Nathaniel Dell", "Marquise Brown", "A.J. Brown",
                                                              "Cameron Ward", "Nick Chubb"]})
    m = tdo.match_players(cons, players).set_index("player")
    assert m.at["Nathaniel Dell", "best_odds"] == 200
    assert m.at["Cameron Ward", "best_odds"] == 800
    # two Browns in the game: ambiguous surname, so no guess
    assert pd.isna(m.at["Marquise Brown", "best_odds"]) and pd.isna(m.at["A.J. Brown", "best_odds"])
    assert pd.isna(m.at["Nick Chubb", "best_odds"])


def test_explain_error_gives_a_cause():
    import requests
    assert "couldn't reach" in tdo.explain_error(requests.exceptions.ConnectionError("boom"))
    assert "intercepting" in tdo.explain_error(requests.exceptions.SSLError("cert"))
    assert tdo.explain_error(ValueError("x")).startswith("ValueError: x")


def test_check_connection_reports_key_and_credits(monkeypatch, tmp_path):
    monkeypatch.setattr(tdo, "USAGE", tmp_path / "u.json")
    monkeypatch.setattr(tdo.requests, "get", lambda *a, **k: _Resp(200, [{"key": "americanfootball_nfl"}], "321"))
    res = tdo.check_connection("k")
    assert res["ok"] and "321" in res["message"]
    monkeypatch.setattr(tdo.requests, "get", lambda *a, **k: _Resp(401, {"message": "API key is not valid"}))
    res = tdo.check_connection("bad")
    assert not res["ok"] and "not valid" in res["message"]


def test_book_defense_names_map_to_team_dst():
    ev = {"bookmakers": [{"title": "DK", "markets": [{"key": "player_anytime_td", "outcomes": [
        {"name": "Yes", "description": "Chicago Bears D/ST", "price": 800},
        {"name": "Yes", "description": "Philadelphia Eagles Defense", "price": 700},
        {"name": "Yes", "description": "Saquon Barkley", "price": -110}]}]}]}
    assert [r["player"] for r in tdo.parse_event_props(ev)] == ["CHI D/ST", "PHI D/ST", "Saquon Barkley"]


def test_http_get_falls_back_to_curl_on_ssl_handshake_failure(monkeypatch):
    import subprocess
    import types

    import requests

    def broken(*a, **k):
        raise requests.exceptions.SSLError("SSLV3_ALERT_HANDSHAKE_FAILURE")

    raw = (b"HTTP/1.1 200 Connection Established\r\n\r\n"
           b"HTTP/2 200\r\nx-requests-remaining: 490\r\ncontent-type: application/json\r\n\r\n[{\"id\": \"e1\"}]")
    monkeypatch.setattr(tdo.requests, "get", broken)
    monkeypatch.setattr(tdo, "_USE_CURL", False)
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/curl")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0, stdout=raw, stderr=b""))
    r = tdo.http_get("https://api.the-odds-api.com/v4/sports/americanfootball_nfl/events", {"apiKey": "k"})
    assert r.status_code == 200 and r.headers["x-requests-remaining"] == "490" and r.json() == [{"id": "e1"}]
    assert tdo._USE_CURL  # later calls go straight to curl


def test_explain_error_flags_interception():
    import requests
    e = requests.exceptions.SSLError("handshake failure (curl fallback also failed: curl: (60) schannel: SEC_E_UNTRUSTED_ROOT)")
    assert "intercepting" in tdo.explain_error(e)
