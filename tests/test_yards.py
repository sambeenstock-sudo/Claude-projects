import numpy as np
import pandas as pd
import pytest

from nfl_elo import bets as bk
from nfl_elo.yards import model as ym
from nfl_elo.yards import service as ys


def _fit():
    fit = ym.YardsFit(cfg=ym.YardsConfig())
    rng = np.random.default_rng(0)
    r = np.sort(rng.gamma(4, 0.25, 5000))  # ratio distribution with mean 1
    fit.resid["rec"] = {"edges": [-np.inf, 30, 60, np.inf], "ratios": [r, r, r]}
    return fit


def test_prob_over_monotone_and_quantile_consistent():
    fit = _fit()
    p = ym.prob_over([20, 40, 60, 80], [50, 50, 50, 50], fit, "rec")
    assert all(np.diff(p) < 0)
    med = ym.quantile(0.5, [50], fit, "rec")[0]
    assert ym.prob_over([med], [50], fit, "rec")[0] == pytest.approx(0.5, abs=0.01)
    assert med < 50  # right-skewed: median below mean


def test_redistribute_share_to_teammates():
    p = pd.DataFrame({"game_id": "g", "team": "A", "pos_group": ["WR", "WR", "TE"], "targets_sh": [0.3, 0.2, 0.1],
                      "out": [True, False, False]})
    out = ys._redistribute_share(p, "targets_sh", same_pos_only=False)
    assert out["targets_sh_adj"].tolist() == pytest.approx([0.0, 0.2 + 0.3 * 2 / 3, 0.1 + 0.3 / 3])


def test_parse_yard_props():
    ev = {"bookmakers": [{"title": "DK", "markets": [{"key": "player_reception_yds", "outcomes": [
        {"name": "Over", "description": "Puka Nacua", "price": -115, "point": 74.5},
        {"name": "Under", "description": "Puka Nacua", "price": -105, "point": 74.5}]}]}]}
    rows = ys.parse_yard_props(ev)
    assert {(r["stat"], r["side"], r["point"]) for r in rows} == {("rec", "Over", 74.5), ("rec", "Under", 74.5)}


def test_attach_lines_edge_and_ev():
    fit = _fit()
    p = pd.DataFrame({"game_id": ["g"], "player": ["Puka Nacua"], "exp_rec": [90.0]})
    lines = pd.DataFrame([{"game_id": "g", "player": "Puka Nacua", "line": 74.5, "best_over": -110.0, "best_under": -110.0,
                           "over_book": "DK", "under_book": "DK", "book_p_over": 0.5, "n_books": 1}])
    out = ys.attach_lines(p, lines, fit, "rec").iloc[0]
    assert out["lean"] == "Over" and out["lean_p"] > 0.5 and out["edge"] > 0 and out["ev_per_100"] > 0


def test_grade_yardage_bets():
    b = {"market": "Receiving yards", "side": "Over", "line": 74.5}
    assert bk.grade(b, None, player_yards=80, played=True) == "win"
    assert bk.grade({**b, "side": "Under"}, None, player_yards=80, played=True) == "loss"
    assert bk.grade(b, None, player_yards=0, played=False) == "void"
    assert bk.grade(b, None, player_yards=None, played=None) == "pending"


def test_shares_capped_after_redistribution():
    p = pd.DataFrame({"game_id": "g", "team": "WAS", "pos_group": ["QB", "QB"], "attempts_sh": [0.9, 0.6],
                      "out": [True, False]})
    out = ys._redistribute_share(p, "attempts_sh", same_pos_only=True)
    assert out["attempts_sh_adj"].tolist() == pytest.approx([0.0, 1.0])


def test_fetch_week_saves_yardage_lines(monkeypatch, tmp_path):
    from datetime import datetime

    from nfl_elo.snapshots import ET
    from nfl_elo.td import odds as tdo
    from nfl_elo.yards import service as ys

    events = [{"id": "e1", "home_team": "Buffalo Bills", "away_team": "Miami Dolphins"}]
    props = {"bookmakers": [{"title": "FD", "markets": [{"key": "player_rush_yds", "outcomes": [
        {"name": "Over", "description": "James Cook", "point": 72.5, "price": -115},
        {"name": "Under", "description": "James Cook", "point": 72.5, "price": -105}]}]}]}

    class R:
        def __init__(self, payload):
            self.status_code, self.headers, self._p = 200, {}, payload

        def json(self):
            return self._p

    monkeypatch.setattr(tdo.requests, "get", lambda url, **k: R(events if url.endswith("/events") else props))
    monkeypatch.setattr(ys, "ODDS_STORE", tmp_path / "y.json")
    games = pd.DataFrame({"game_id": ["g"], "home_team": ["BUF"], "away_team": ["MIA"],
                          "gameday": pd.to_datetime(["2026-10-04"]), "gametime": ["13:00"]})
    res = ys.fetch_week("k", games, ("rush",), now=datetime(2026, 9, 30, tzinfo=ET))
    assert res["with_props"] == 1 and len(ys.load_store()["g"]["rows"]) == 2


def test_team_share_cap_never_shrinks_own_shares():
    # No injuries: a starter at 98.5% plus a backup QB's old garbage-time share must not be rescaled.
    p = pd.DataFrame({"game_id": "g", "team": "KC", "pos_group": "QB", "attempts_sh": [0.985, 0.6], "out": [False, False]})
    out = ys._redistribute_share(p, "attempts_sh", same_pos_only=True)
    assert list(out["attempts_sh_adj"]) == pytest.approx([0.985, 0.6])
