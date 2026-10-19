from datetime import datetime

import pandas as pd

from nfl_elo import snapshots
from nfl_elo.snapshots import ET

GAMES = pd.DataFrame({"game_id": ["g1"], "gameday": [pd.Timestamp("2026-09-27")], "gametime": ["13:00"]})
BEFORE = datetime(2026, 9, 27, 12, 30, tzinfo=ET)
DURING = datetime(2026, 9, 27, 14, 0, tzinfo=ET)


def preds(p):
    return pd.DataFrame({"game_id": ["g1"], "p_home": [p], "elo_diff": [p * 100], "model_margin": [1.0],
                         "qb_injury_note": [None]})


def lines(ml, source):
    return pd.DataFrame({"game_id": ["g1"], "home_ml": [ml], "away_ml": [120.0], "home_spread": [-3.0],
                         "total": [44.5], "line_source": [source]})


CLOSING = lines(-150.0, "nflverse")


def test_kickoff_is_eastern_time():
    k = snapshots.kickoff_times(GAMES).iloc[0]
    assert k.hour == 13 and str(k.tz) == "America/New_York"


def test_numbers_lock_at_kickoff(tmp_path):
    path = tmp_path / "snap.json"
    # Viewed before kickoff: saved, not locked.
    p, l = snapshots.freeze(GAMES, preds(0.60), lines(-140.0, "ESPN"), CLOSING, "s", BEFORE, path)
    assert not p["locked"].iloc[0] and p["p_home"].iloc[0] == 0.60

    # During the game the live line and the model moved: saved pre-game values are shown instead.
    p, l = snapshots.freeze(GAMES, preds(0.75), lines(-400.0, "ESPN live"), CLOSING, "s", DURING, path)
    assert p["locked"].iloc[0]
    assert p["p_home"].iloc[0] == 0.60
    assert l["home_ml"].iloc[0] == -140.0 and l["line_source"].iloc[0] == "ESPN"


def test_last_pre_kickoff_view_wins(tmp_path):
    path = tmp_path / "snap.json"
    snapshots.freeze(GAMES, preds(0.55), lines(-130.0, "ESPN"), CLOSING, "s",
                     datetime(2026, 9, 26, 9, 0, tzinfo=ET), path)
    snapshots.freeze(GAMES, preds(0.58), lines(-145.0, "ESPN"), CLOSING, "s", BEFORE, path)
    p, l = snapshots.freeze(GAMES, preds(0.90), lines(-900.0, "ESPN"), CLOSING, "s", DURING, path)
    assert p["p_home"].iloc[0] == 0.58 and l["home_ml"].iloc[0] == -145.0


def test_no_snapshot_falls_back_to_closing_line(tmp_path):
    p, l = snapshots.freeze(GAMES, preds(0.62), lines(-400.0, "ESPN live"), CLOSING, "s", DURING,
                            tmp_path / "snap.json")
    assert p["locked"].iloc[0] and p["p_home"].iloc[0] == 0.62  # model's own pre-game number
    assert l["home_ml"].iloc[0] == -150.0 and l["line_source"].iloc[0] == "nflverse closing line"


def test_settings_have_separate_snapshots(tmp_path):
    path = tmp_path / "snap.json"
    snapshots.freeze(GAMES, preds(0.60), lines(-140.0, "ESPN"), CLOSING, "A", BEFORE, path)
    p, _ = snapshots.freeze(GAMES, preds(0.70), lines(-140.0, "ESPN"), CLOSING, "B", DURING, path)
    assert p["p_home"].iloc[0] == 0.70  # no snapshot for settings B -> pre-game recompute
