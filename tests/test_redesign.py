"""Tests for the redesign features: table styling, badges, line moves, arbitrage/middles, halves, season sim,
Best bets alerts, bankroll sizing, fantasy matchups and the new stat props."""
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from nfl_elo import arbs, bets, fantasy, futures, halves, ui
from nfl_elo.data import oddsapi, sgo
from nfl_elo.yards import model as ym

FIX = json.loads((Path(__file__).parent / "fixtures" / "sgo_phi_chi.json").read_text())


# ------------------------------------------------------------------ design helpers
def test_styled_formats_and_dashes():
    df = pd.DataFrame({"edge": [0.05, -0.02, np.nan], "odds": [150.0, -110.0, np.nan], "name": ["a", None, "c"]})
    html = ui.styled(df, {"edge": "spct", "odds": "odds"}, {"edge": 0.1}).to_html()
    assert "+5.0%" in html and "−" not in "+150" and "+150" in html and "-110" in html
    assert ui.NA in html  # missing values show as a dash
    assert "rgba(26,158,92" in html and "rgba(214,69,69" in html  # green for +, red for −


def test_chips_and_confidence():
    assert "good" in ui.edge_chip(0.05) and "bad" in ui.edge_chip(-0.01) and "no line" in ui.edge_chip(np.nan)
    assert "bad" in ui.status_chip("Out") and "warn" in ui.status_chip("Questionable") and ui.status_chip(None) == ""
    r = SimpleNamespace(home_prior_w=0.7, away_prior_w=0.7, adj_qb=0.0, qb_injury_note=None, adj_injuries=0.0,
                        vegas_p_home=0.5)
    assert ui.confidence(r)[0] == "Low"
    r.home_prior_w = r.away_prior_w = 0.2
    assert ui.confidence(r)[0] == "High"


def test_line_move_chip_direction():
    r = SimpleNamespace(home_team="CHI", model_margin=4.0)  # model: CHI −4
    toward = ui.line_move_chip(r, {"open_spread": -1.5, "now_spread": -3.0})
    away = ui.line_move_chip(r, {"open_spread": -3.0, "now_spread": -1.5})
    assert "good" in toward and "↗" in toward and "warn" in away
    assert ui.line_move_chip(r, {"open_spread": -3.0, "now_spread": -3.0}) is None


# ------------------------------------------------------------------ odds parsing: opening lines, per-book, periods
def test_parse_event_keeps_books_opening_and_best_price():
    ev = sgo.to_oddsapi_event(FIX["data"][0])
    line = oddsapi.parse_event(ev)
    assert line["open_home_spread"] == -1.5 and line["open_total"] == 46.5  # from openBookSpread / openBookOverUnder
    assert len(line["books"]) >= 3 and all("book" in b for b in line["books"])
    best = max(b["home_ml"] for b in line["books"] if b.get("home_ml") is not None)
    assert line["best_home_ml"] == best and line["best_home_ml_book"]


def test_placeholder_consensus_price_becomes_assumed_minus_110():
    ev = {"eventID": "e", "teams": {"home": {"names": {"long": "Cleveland Browns"}},
                                    "away": {"names": {"long": "Pittsburgh Steelers"}}},
          "players": {"P1": {"name": "Jaylen Warren"}},
          "odds": {"x": {"statID": "rushing_yards", "statEntityID": "P1", "periodID": "game", "betTypeID": "ou",
                         "sideID": "over", "bookOdds": "+100", "bookOverUnder": "54.5"}}}
    out = sgo.to_oddsapi_event(ev)
    o = out["bookmakers"][0]
    assert o["key"] == "consensus_est" and o["markets"][0]["outcomes"][0]["price"] == -110


def test_record_history_skips_unchanged(tmp_path, monkeypatch):
    monkeypatch.setattr(oddsapi, "HISTORY", tmp_path / "h.json")
    monkeypatch.setattr(oddsapi, "DATA_DIR", tmp_path)
    oddsapi.record_history({"g": {"home_spread": -3.0, "total": 44.5}}, "t1")
    oddsapi.record_history({"g": {"home_spread": -3.0, "total": 44.5}}, "t2")
    oddsapi.record_history({"g": {"home_spread": -3.5, "total": 44.5}}, "t3")
    assert [r["t"] for r in oddsapi.load_history()["g"]] == ["t1", "t3"]


# ------------------------------------------------------------------ arbitrage & middles
def test_moneyline_arbitrage_and_spread_middle():
    store = {"g": {"home_team": "CHI", "away_team": "PHI", "home_spread": -3.0, "total": 44.0, "books": [
        {"book": "A", "home_ml": 120.0, "away_ml": -140.0, "home_spread": -2.5, "home_spread_odds": -110.0,
         "away_spread": 2.5, "away_spread_odds": -110.0},
        {"book": "B", "home_ml": -150.0, "away_ml": 125.0, "home_spread": -3.5, "home_spread_odds": -110.0,
         "away_spread": 3.5, "away_spread_odds": -110.0}]}}
    o = arbs.game_opportunities(store, {"g": "PHI @ CHI"})
    ml = o[(o["Type"] == "Arbitrage") & (o["Market"] == "Moneyline")]
    assert len(ml) == 1 and ml["Return"].iloc[0] > 0  # +120 and +125 on opposite sides
    mid = o[(o["Type"] == "Middle") & (o["Market"] == "Spread")]
    assert len(mid) == 1 and "CHI -2.5" in mid["Bets"].iloc[0] and "PHI +3.5" in mid["Bets"].iloc[0]
    assert 0.05 < mid["Chance both win"].iloc[0] < 0.2  # landing exactly on 3 is common


def test_no_arbitrage_on_normal_prices():
    assert arbs._arb(-110, -110) is None and arbs._arb(105, 105) is not None


# ------------------------------------------------------------------ halves
def test_halves_fit_recovers_slope_and_probabilities_sum_to_one():
    rng = np.random.default_rng(0)
    n = 3000
    mu, tot = rng.normal(0, 6, n), rng.normal(44, 4, n)
    h = pd.DataFrame({"season": 2020, "mu": mu, "total_line": tot})
    for p, (bm, bt) in {"h1": (0.54, 0.52), "q1": (0.21, 0.2)}.items():
        h[f"{p}_margin"] = np.round(bm * mu + rng.normal(0, 7, n))
        h[f"{p}_total"] = np.round(bt * tot + rng.normal(0, 7, n)).clip(0)
    f = halves.fit(h, [2020])
    assert abs(f.coef[("h1", "margin")][1] - 0.54) < 0.05
    c, push, a = halves.cover(f, "h1", 2.0, -0.5)
    assert abs(c + push + a - 1) < 1e-9 and push == 0  # half-point line: no push
    o, pu, u = halves.over(f, "q1", 9.0, 9.0)
    assert pu > 0 and abs(o + pu + u - 1) < 1e-9


# ------------------------------------------------------------------ season simulation
def test_playoff_bracket_one_champion_per_simulation():
    n = 500
    rng = np.random.default_rng(1)
    seeds = np.zeros((n, 32), int)
    for conf in ("AFC", "NFC"):
        cols = [i for i, t in enumerate(futures.TEAMS) if futures.CONF_OF[t] == conf]
        for s in range(n):
            pick = rng.permutation(cols)[:7]
            seeds[s, pick] = np.arange(1, 8)
    strength = rng.normal(1500, 60, (n, 32))
    conf, sb = futures._playoffs(seeds, strength, 48.0, rng)
    assert (conf.sum(1) == 2).all() and (sb.sum(1) == 1).all()
    assert (seeds[sb] > 0).all()  # the champion made the playoffs


# ------------------------------------------------------------------ best bets alerts, bankroll
def test_alerts_report_bets_new_since_previous_refresh(tmp_path, monkeypatch):
    from nfl_elo import best_bets as bb
    monkeypatch.setattr(bb, "SEEN", tmp_path / "seen.json")
    monkeypatch.setattr(bb, "DATA_DIR", tmp_path)
    stamps = iter(["2026-09-28T10:00", "2026-09-29T10:00"])
    monkeypatch.setattr(bb, "latest_fetch", lambda ids: next(stamps))
    df1 = pd.DataFrame({"game_id": ["g", "g"], "bet": ["A", "B"], "ev": [8.0, 1.0]})
    assert bb.alerts(df1)["new"] == []  # first refresh: nothing to compare with
    df2 = pd.DataFrame({"game_id": ["g", "g"], "bet": ["A", "C"], "ev": [8.0, 9.0]})
    assert bb.alerts(df2)["new"] == ["g|C"]


def test_kelly_stake_is_fractional_and_capped():
    assert bets.kelly_stake(0.55, -110, 1000, 0.25) == round(0.25 * (0.55 - 0.45 / (100 / 110)) * 1000, 2)
    assert bets.kelly_stake(0.9, 200, 1000, 1.0) == 50.0  # capped at 5%
    assert bets.kelly_stake(0.4, -110, 1000, 0.25) == 0.0 and bets.kelly_stake(None, -110, 1000, 0.25) is None


def test_new_prop_markets_registered_everywhere():
    from nfl_elo import parlay
    from nfl_elo.yards import service as ys
    for market, (stat, _) in bets.YARD_MARKETS.items():
        assert stat in ym.STATS and parlay.YARD_MARKETS[market] == stat and stat in ys.API_MARKETS
        assert stat in ym.MIN_LINE_EXP


def test_longest_play_grows_with_chances_and_big_play_ability():
    cdf = np.minimum(np.arange(100) / 40.0, 1.0)  # uniform gains on 0..40
    e = ym.longest_expected(np.array([1.0, 4.0, 4.0]), np.array([1.0, 1.0, 1.4]), cdf)
    assert e[0] < e[1] < e[2] <= 99


# ------------------------------------------------------------------ fantasy
def test_matchup_grades_and_start_sit():
    assert fantasy.grade(1.2) == "A" and fantasy.grade(1.0) == "C" and fantasy.grade(0.7) == "F"
    a = pd.Series({"proj": 15.0, "floor": 8.0, "ceiling": 23.0})
    b = pd.Series({"proj": 12.0, "floor": 6.0, "ceiling": 19.0})
    pa = fantasy.beat_prob(a, b)
    assert 0.5 < pa < 1 and abs(pa + fantasy.beat_prob(b, a) - 1) < 1e-9
