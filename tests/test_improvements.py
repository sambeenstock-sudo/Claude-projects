"""Tests for: prop blend toward the book, weekly fit versions, snapshot writes, teasers, tracker analytics,
playoff picture, scheduled refresh window and obsolete-cache cleanup."""
from datetime import datetime

import numpy as np
import pandas as pd

from nfl_elo import bets, blend, futures, snapshots, teasers
from nfl_elo.data import cache


# ------------------------------------------------------------------ blend
def test_blend_weight_fit_and_shrink(tmp_path, monkeypatch):
    monkeypatch.setattr(blend, "FIT_PATH", tmp_path / "b.json")
    monkeypatch.setattr(blend, "DATA_DIR", tmp_path)
    assert blend.weight("stat") == blend.DEFAULT["stat"]
    rng = np.random.default_rng(0)
    book = rng.uniform(0.3, 0.7, 4000)
    y = (rng.random(4000) < book).astype(float)  # outcomes follow the book exactly
    model = np.clip(book + rng.normal(0, 0.15, 4000), 0.02, 0.98)  # model = book + noise
    w, _ = blend.fit_weight(model, book, y)
    assert w <= 0.2  # data says: trust the book
    blend.update("stat", model, book, y)
    assert blend.weight("stat") < blend.DEFAULT["stat"]  # moved toward the fit, shrunk by PRIOR_N
    out = blend.blend(np.array([0.6, 0.6]), np.array([0.5, np.nan]), "stat")
    assert 0.5 < out[0] < 0.6 and out[1] == 0.6  # no book price -> model kept


# ------------------------------------------------------------------ versions and snapshots
def test_fit_version_changes_only_when_a_week_is_complete(monkeypatch):
    from nfl_elo import ui
    s = pd.DataFrame({"season": 2026, "week": [1, 1, 2, 2], "completed": [True, True, True, False],
                      "game_id": list("abcd")})
    assert ui.fit_version(s) == (2026, 1)
    s.loc[3, "completed"] = True
    assert ui.fit_version(s) == (2026, 2)


def test_snapshot_put_skips_unchanged_values_and_prunes_old_seasons(tmp_path):
    sec = {}
    assert snapshots._put(sec, "2026_04_A_B|x", {"p": 0.5}, "t1")
    assert not snapshots._put(sec, "2026_04_A_B|x", {"p": 0.5}, "t2") and sec["2026_04_A_B|x"]["saved_at"] == "t1"
    assert snapshots._put(sec, "2026_04_A_B|x", {"p": 0.6}, "t3")
    sec["2019_01_C_D|x"] = {"p": 1}
    path = tmp_path / "s.json"
    snapshots.save({"model": sec, "lines": {}}, path, now=datetime(2026, 10, 1))
    kept = snapshots.load(path)["model"]
    assert "2019_01_C_D|x" not in kept and "2026_04_A_B|x" in kept


def test_code_stamp_scoped_to_given_modules():
    a = cache._code_stamp(("halves.py",))
    b = cache._code_stamp(("td",))
    assert a != b and a == cache._code_stamp(("halves.py",))


def test_cleanup_obsolete(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    for n in ("pstats_2020.parquet", "pstats2_2020.parquet", "pstats3_2020.parquet"):
        (tmp_path / n).write_text("x")
    assert cache.cleanup_obsolete() == 2 and (tmp_path / "pstats3_2020.parquet").exists()


# ------------------------------------------------------------------ teasers
def _week(home_spread, margin):
    return pd.DataFrame({"game_id": ["g"], "home_team": ["KC"], "away_team": ["BUF"], "home_spread": [home_spread],
                         "home_spread_odds": [-110.0], "away_spread_odds": [-110.0], "model_margin": [margin],
                         "locked": [False]})


def test_teaser_legs_through_key_numbers():
    wong = teasers.spread_legs(_week(-8.0, 8.0), 6.0)
    fav = wong[wong["team"] == "KC"].iloc[0]
    assert fav["teased"] == -2.0 and fav["wong"] and 0.68 < fav["market_p"] < 0.8
    plain = teasers.spread_legs(_week(-4.5, 4.5), 6.0)
    fav2 = plain[plain["team"] == "KC"].iloc[0]  # -4.5 -> +1.5 crosses 3 but not 7
    assert fav2["market_p"] < fav["market_p"]
    pr = teasers.price(wong.iloc[[0, 0]], -120)
    assert abs(pr["breakeven"] - 120 / 220) < 1e-9 and abs(pr["leg_breakeven"] - (120 / 220) ** 0.5) < 1e-9


def test_teaser_push_drops_to_smaller_price():
    games = pd.DataFrame({"game_id": ["g1", "g2", "g3"], "home_team": ["A", "C", "E"], "away_team": ["B", "D", "F"],
                          "home_score": [20, 24, 30], "away_score": [17, 20, 10], "completed": True,
                          "gameday": pd.Timestamp("2026-09-01"), "gametime": "13:00", "spread_line": 0.0,
                          "total_line": 44.0, "home_moneyline": -110.0, "away_moneyline": -110.0,
                          "home_spread_odds": -110.0, "away_spread_odds": -110.0, "over_odds": -110.0,
                          "under_odds": -110.0}).set_index("game_id")
    legs = [{"game_id": "g1", "market": "Spread", "selection": "A", "team": "A", "line": -3.0},  # push
            {"game_id": "g2", "market": "Spread", "selection": "C", "team": "C", "line": 2.0},
            {"game_id": "g3", "market": "Spread", "selection": "E", "team": "E", "line": 4.0}]
    b = {"market": "Parlay", "legs": legs, "vegas_odds": 160.0, "teaser_prices": {"2": -120, "3": 160}, "stake": 10}
    r = bets._parlay(b, games, {g: True for g in games.index}, None, None)
    assert r["result"] == "win" and abs(r["vegas_mult"] - (1 + 100 / 120)) < 1e-9


# ------------------------------------------------------------------ analytics
def test_analytics_by_model_edge():
    df = pd.DataFrame({"result": ["win", "loss", "win", "pending"], "stake": [10, 10, 10, 10],
                       "net_vegas": [9.1, -10, 10, np.nan], "vegas_mult": [1.91, 1.91, 2.0, 2.0],
                       "model_prob": [0.6, 0.45, 0.58, np.nan], "clv_ev": [0.02, -0.01, np.nan, np.nan]})
    b = bets.edge_bucket(bets.model_ev_at_bet(df))
    assert list(b) == ["Model EV 10%+", "Model against (EV < 0)", "Model EV 10%+", "No model price"]
    t = bets.analytics(df, b).set_index("Group")
    assert t.loc["Model EV 10%+", "Record"] == "2-0-0" and abs(t.loc["Model EV 10%+", "ROI"] - 19.1 / 20) < 1e-9


# ------------------------------------------------------------------ playoff picture
def test_picture_conditions_on_next_game():
    rng = np.random.default_rng(3)
    n = 4000
    hw = rng.random(n) < 0.5
    seeds = np.zeros((n, 32), int)
    seeds[hw, 0] = 1  # team 0 makes the playoffs exactly when it wins its next game
    seeds[:, 5] = 3
    div = seeds > 0
    todo = pd.DataFrame({"game_id": ["g"], "week": [4]})
    pic = futures.picture({"g": (0, 1, hw, 0.5)}, seeds, div, None, 4, todo)
    t = pic["picture_teams"].set_index("team")
    first = futures.TEAMS[0]
    assert t.loc[first, "po_win"] == 1.0 and t.loc[first, "po_loss"] == 0.0 and t.loc[first, "leverage"] == 1.0
    assert abs(pic["picture_games"]["leverage"].iloc[0] - 1.0) < 1e-9  # only team 0 swings


# ------------------------------------------------------------------ scheduled refresh window
def test_pregame_window_picks_only_imminent_games():
    from nfl_elo.scheduled import pick_games
    from nfl_elo.snapshots import ET
    now = datetime(2026, 10, 4, 12, 0, tzinfo=ET)
    s = pd.DataFrame({"season": 2026, "week": 4, "game_id": ["early", "late", "done"],
                      "gameday": pd.to_datetime(["2026-10-04", "2026-10-04", "2026-10-04"]),
                      "gametime": ["13:00", "16:25", "09:30"], "home_team": "A", "away_team": "B"})
    assert list(pick_games(s, 2026, 4, now, 100)["game_id"]) == ["early"]
    assert list(pick_games(s, 2026, 4, now, None)["game_id"]) == ["early", "late"]


# ------------------------------------------------------------------ best bets tabs
def test_roles_keep_starters_and_drop_depth_players():
    from nfl_elo import best_bets as bb
    p = pd.DataFrame([
        # player_id, team, position, pos_group, exp_ratt, exp_recs, exp_patt
        ("qb1", "KC", "QB", "QB", 3, 0, 34), ("qb2", "KC", "QB", "QB", 1, 0, 3),
        ("rb1", "KC", "RB", "RB", 15, 3, 0), ("rb2", "KC", "RB", "RB", 9, 2, 0), ("rb3", "KC", "RB", "RB", 2, 0.5, 0),
        ("wr1", "KC", "WR", "WR", 0, 6, 0), ("wr2", "KC", "WR", "WR", 0, 4, 0), ("wr3", "KC", "WR", "WR", 0, 2.5, 0),
        ("wr4", "KC", "WR", "WR", 0, 1.5, 0), ("te1", "KC", "TE", "TE", 0, 4, 0), ("te2", "KC", "TE", "TE", 0, 1, 0),
        ("fb", "KC", "FB", "RB", 0.5, 0.5, 0),
        ("rb1b", "GB", "RB", "RB", 18, 3, 0), ("rb2b", "GB", "RB", "RB", 5, 1, 0),  # RB2 well below 60% of RB1
    ], columns=["player_id", "team", "position", "pos_group", "exp_ratt", "exp_recs", "exp_patt"])
    r = bb.roles(p).set_index("player_id")
    starters = set(r.index[r["starter"]])
    assert starters == {"qb1", "rb1", "rb2", "wr1", "wr2", "wr3", "te1", "rb1b"}
    assert r.loc["rb3", "role"] == "RB3" and r.loc["wr2", "role"] == "WR2"


def test_categorize_tab_rules():
    from nfl_elo import best_bets as bb
    rows = [
        dict(market="Moneyline", bet="NE ML", team_line=7.0, side=None, line=np.nan, starter=False, model_p=0.3, ev=9.0),
        dict(market="Spread", bet="BUF -7", team_line=-7.0, side=None, line=-7.0, starter=False, model_p=0.5, ev=3.0),
        dict(market="Spread", bet="NYJ +6.5", team_line=6.5, side=None, line=6.5, starter=False, model_p=0.5, ev=2.0),
        dict(market="Total", bet="Under 38.5", team_line=np.nan, side="Under", line=38.5, starter=False, model_p=0.5, ev=8),
        dict(market="Total", bet="Over 38.5", team_line=np.nan, side="Over", line=38.5, starter=False, model_p=0.5, ev=1),
        dict(market="Total", bet="Under 47", team_line=np.nan, side="Under", line=47.0, starter=False, model_p=0.5, ev=4),
        dict(market="Team total", bet="TT Under 16.5", team_line=np.nan, side="Under", line=16.5, starter=False,
             model_p=0.5, ev=5),
        dict(market="Anytime TD", bet="RB3 TD", team_line=np.nan, side=None, line=np.nan, starter=False, model_p=0.2, ev=9),
        dict(market="Anytime TD", bet="RB1 TD", team_line=np.nan, side=None, line=np.nan, starter=True, model_p=0.5, ev=-5),
        dict(market="Anytime TD", bet="WR1 TD", team_line=np.nan, side=None, line=np.nan, starter=True, model_p=0.4, ev=2),
        dict(market="Rushing yards", bet="RB1 o", team_line=np.nan, side="Over", line=60, starter=True, model_p=0.5, ev=3),
        dict(market="Receptions", bet="WR4 o", team_line=np.nan, side="Over", line=2.5, starter=False, model_p=0.5, ev=6),
        dict(market="Longest rush", bet="RB1 lr", team_line=np.nan, side="Over", line=12.5, starter=True, model_p=0.5,
             ev=2),
    ]
    c = bb.categorize(pd.DataFrame(rows))
    assert list(c["ML / Spread"]["bet"]) == ["BUF -7", "NYJ +6.5"]
    assert set(c["Over / Under"]["bet"]) == {"Over 38.5", "Under 47"}
    assert list(c["Top TD bets"]["bet"]) == ["RB1 TD", "WR1 TD"]  # most likely first, starters only
    assert list(c["Player yardage"]["bet"]) == ["RB1 o"] and list(c["Other props"]["bet"]) == ["RB1 lr"]
