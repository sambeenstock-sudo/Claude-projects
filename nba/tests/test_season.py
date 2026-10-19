"""Schedule parsing, the odds-fetch day window, scorecard grading and the season simulation."""

from datetime import UTC, date, datetime

import numpy as np
import pandas as pd
import pytest

from nbabet import db, ops
from nbabet import scorecard as sc
from nbabet import season_sim as ss
from nbabet.league import CONF_OF, TEAMS
from nbabet.stats.espn import parse_schedule


def espn_row(gid, date_utc, home, away, completed=False, hs=0, as_=0, note=""):
    return {
        "game_id": gid, "date": date_utc, "season_type": 2, "home_name": home, "away_name": away,
        "neutral_site": False, "status_type_completed": completed, "home_score": hs, "away_score": as_,
        "notes_headline": note,
    }  # fmt: skip


def test_schedule_maps_espn_names_and_skips_unknown_teams():
    raw = pd.DataFrame([
        espn_row(1, "2026-10-21T01:30Z", "Spurs", "Thunder"),  # 9:30 pm Eastern on Oct 20
        espn_row(2, "2026-10-20T23:00Z", "Knicks", "76ers", completed=True, hs=110, as_=101),
        espn_row(3, "2026-12-11T05:00Z", "TBD", "TBD", note="NBA Cup Championship"),
    ])  # fmt: skip
    s = parse_schedule(raw, "2026-27").set_index("game_key")
    assert list(s.index) == ["2026-10-20_PHI_NYK", "2026-10-20_OKC_SAS"]  # same key as SGO events: Eastern date
    assert s.loc["2026-10-20_PHI_NYK", "home_score"] == 110 and s.loc["2026-10-20_PHI_NYK", "completed"]
    assert pd.isna(s.loc["2026-10-20_OKC_SAS", "home_score"])  # unplayed games carry no score


def test_day_window_covers_late_west_coast_tips_and_starts_now():
    start, end = ops.day_window(date(2026, 10, 20), now=datetime(2026, 10, 19, 5, tzinfo=UTC))
    assert start == datetime(2026, 10, 20, 4, tzinfo=UTC)  # midnight Eastern (EDT)
    assert end == datetime(2026, 10, 21, 10, tzinfo=UTC)  # 6 am Eastern next day: 10:30 pm PT tips are in
    start, _ = ops.day_window(date(2026, 10, 20), now=datetime(2026, 10, 20, 22, tzinfo=UTC))
    assert start == datetime(2026, 10, 20, 22, tzinfo=UTC)  # games that already tipped aren't fetched


def test_pending_results_come_from_the_schedule_too():
    con = db.connect(":memory:")
    now = pd.Timestamp.now(tz="UTC")
    db.upsert(con, "schedule", [
        {"game_key": "a", "season": "2026-27", "tip": now - pd.Timedelta(hours=10), "home": "NYK", "away": "PHI",
         "completed": False},
        {"game_key": "b", "season": "2026-27", "tip": now - pd.Timedelta(hours=1), "home": "SAS", "away": "OKC",
         "completed": False},
        {"game_key": "c", "season": "2026-27", "tip": now - pd.Timedelta(days=9), "home": "DET", "away": "BOS",
         "completed": False},
    ])  # fmt: skip
    assert list(ops.pending_games(con)["game_key"]) == ["a"]  # b hasn't finished; c is too old to fetch


def graded(**kw):
    base = dict(home="NYK", away="PHI", tip=pd.Timestamp("2026-10-20 23:00", tz="UTC"), home_pts=110.0,
                away_pts=101.0, model_spread=-8.0, model_total=220.0, model_p_home=0.72, v_spread=-5.5,
                v_total=231.5, v_p_home=0.64, open_spread=-4.5)  # fmt: skip
    return sc.grade(pd.DataFrame([{**base, **kw}])).iloc[0]


def test_grading_straight_up_spread_total_and_line_move():
    r = graded()
    assert r["su_right"] == 1 and r["vegas_su_right"] == 1
    assert r["ats_side"] == "NYK" and r["ats_result"] == 1  # won by 9, covered 5.5
    assert r["ou_pick"] == "Under" and r["ou_result"] == 1  # 211 < 231.5
    assert r["moved_toward_model"] == 1  # opened -4.5, closed -5.5, model -8
    r = graded(model_spread=-2.0, home_pts=104.0)  # model likes PHI +5.5; NYK won by 3
    assert r["ats_side"] == "PHI" and r["ats_result"] == 1
    assert np.isnan(graded(v_spread=-9.0)["ats_result"])  # push on 9
    assert np.isnan(graded(open_spread=-5.5)["moved_toward_model"])  # line didn't move


def test_season_sim_produces_a_consistent_bracket():
    k = len(TEAMS)
    rng = np.random.default_rng(0)
    rating = rng.normal(0, 4, k)
    games = pd.DataFrame([(h, a) for h in range(k) for a in range(k) if h != a][::3], columns=["h", "a"])
    games["mu"] = rating[games["h"]] - rating[games["a"]] + 2.0
    sim = ss.simulate_core(np.zeros(k), games, rating, sigma=12.0, n=2000, strength_sd=2.0)
    t = ss.summarize(sim)
    assert t["playoffs"].sum() == pytest.approx(16) and t["seed1"].sum() == pytest.approx(2)
    assert t["finals"].sum() == pytest.approx(2) and t["title"].sum() == pytest.approx(1)
    assert t["top6"].sum() == pytest.approx(12) and t["playin"].sum() == pytest.approx(8)
    assert sim["wins"].sum(1) == pytest.approx(np.full(2000, len(games)))  # every game has one winner
    # each conference sends exactly one finalist
    conf = np.array([CONF_OF[x] for x in TEAMS])
    assert (conf[sim["finalists"][:, 0]] == "East").all() and (conf[sim["finalists"][:, 1]] == "West").all()
    # better teams do better
    best, worst = int(np.argmax(rating)), int(np.argmin(rating))
    assert t.loc[best, "title"] > t.loc[worst, "title"] and t.loc[best, "mean_wins"] > t.loc[worst, "mean_wins"]


def test_win_total_probabilities_count_pushes():
    wins = np.array([[40.0], [41.0], [41.0], [45.0]])
    assert ss.win_total_probs(wins, 0, 41) == (0.25, 0.5, 0.25)
    assert ss.win_total_probs(wins, 0, 41.5) == (0.25, 0.0, 0.75)
