"""Scheduled odds refresh: run from Windows Task Scheduler (or cron) so opening and closing lines get saved even when
the app isn't open.

    python -m nfl_elo.scheduled                 # every game of the betting week that hasn't kicked off
    python -m nfl_elo.scheduled --pregame 100   # only games kicking off in the next 100 minutes (closing lines)
    python -m nfl_elo.scheduled --dry-run       # show what would be fetched and what it costs

Each run refreshes game lines and every prop from SportsGameOdds (1 of the monthly 2,500 per game fetched), which
also appends to the line history (line movement, "moved toward the model"), then saves the model's pre-kickoff
numbers for games, totals, TD and stat props, the same way opening those pages does, and records newly flagged
spread / moneyline bets in the paper record. A line is appended to data/scheduled_log.jsonl.

Suggested schedule (about 50 games a week, ~200 of the 2,500 a month):
    Tuesday 10:00         full refresh (opening lines)
    Friday 10:00          full refresh
    Thursday 18:45, Sunday 11:45 / 15:00 / 19:00, Monday 18:45   --pregame 100 (closing lines)
"""
from __future__ import annotations

import argparse
import json
import logging
import warnings
from datetime import datetime, timedelta

import pandas as pd

LOG = "scheduled_log.jsonl"


def _quiet():
    """Silence Streamlit's 'no runtime' warnings: the models run here without the app."""
    warnings.filterwarnings("ignore")
    try:
        from streamlit.logger import set_log_level
        set_log_level("error")
    except Exception:
        pass
    logging.getLogger("streamlit").setLevel(logging.ERROR)
    for name in list(logging.root.manager.loggerDict):
        if name.startswith("streamlit"):
            logging.getLogger(name).setLevel(logging.ERROR)


def pick_games(sched: pd.DataFrame, season: int, week: int, now: datetime, pregame: float | None) -> pd.DataFrame:
    from .snapshots import kickoff_times
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    ko = kickoff_times(games)
    upcoming = (ko > now).fillna(False)
    if pregame is not None:
        upcoming &= (ko <= now + timedelta(minutes=pregame)).fillna(False)
    return games[upcoming.values]


def lock_model_numbers(season: int, week: int) -> list[str]:
    """Run each weekly model once so its pre-kickoff numbers are saved (the kickoff lock). Returns what ran."""
    from . import ui
    from .config import ModelConfig
    done = []
    cfg = ModelConfig()
    for label, fn in (
        ("games + paper record", lambda: ui.spread_ml_board(cfg, season, week, use_injuries=True)),
        ("totals", lambda: __import__("nfl_elo.totals.ui", fromlist=["x"]).totals_week(
            cfg, season, week, __import__("nfl_elo.totals.ui", fromlist=["x"]).TotalsConfig())),
        ("TD props", lambda: __import__("nfl_elo.td.ui", fromlist=["x"]).td_week(
            season, week, cfg, {"use_injuries": True, "questionable": 0.85, "doubtful": 0.25, "margin": 0.12})),
    ):
        try:
            fn()
            done.append(label)
        except Exception as e:  # keep going: the odds are already saved
            done.append(f"{label} failed ({type(e).__name__})")
    try:
        from .snapshots import lock_table
        from .yards import model as ym
        from .yards import service as ys
        from .yards import ui as yui
        p, _ = yui.week_projections(cfg, season, week, True)
        sched = ui.get_schedule()
        games = sched[(sched["season"] == season) & (sched["week"] == week)]
        fit, _ = yui.get_model()
        for stat in ym.STATS:
            d = ys.attach_lines(p[p[f"exp_{stat}"] >= ym.MIN_LINE_EXP[stat] * 0.6], ys.consensus_lines(
                games, season, week, stat), fit, stat)
            lock_table(d.assign(_s=stat), games, ["game_id", "player_id", "_s"],
                       [f"exp_{stat}", f"med_{stat}", f"p10_{stat}", f"p90_{stat}", "line", "p_over", "book_p_over",
                        "lean", "lean_p", "edge", "ev_per_100", "lean_price", "best_over", "best_under"],
                       ys.DATA_DIR / "yardage_snapshots.json")
        done.append("stat props")
    except Exception as e:
        done.append(f"stat props failed ({type(e).__name__})")
    return done


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description="Refresh sportsbook odds and save pre-kickoff numbers.")
    ap.add_argument("--pregame", type=float, default=None,
                    help="only games kicking off within this many minutes (for closing lines)")
    ap.add_argument("--dry-run", action="store_true", help="show what would be fetched, spend nothing")
    ap.add_argument("--no-lock", action="store_true", help="refresh odds only; don't run the models")
    a = ap.parse_args(argv)

    from . import ui
    _quiet()
    from .data import sgo
    from .snapshots import ET
    from .td.odds import DATA_DIR

    now = datetime.now(ET)
    sched = ui.get_schedule()
    season = int(sched.loc[sched["gameday"] >= pd.Timestamp(now.date()) - pd.Timedelta(days=200), "season"].min())
    week = ui.betting_week(sched, season)
    games = pick_games(sched, season, week, now, a.pregame)
    out = {"at": now.isoformat(timespec="minutes"), "season": season, "week": week, "games": len(games),
           "mode": f"pregame {a.pregame:g} min" if a.pregame else "full"}
    if a.dry_run or games.empty:
        out["note"] = "dry run" if a.dry_run else "no games in the window"
        print(json.dumps(out))
        return out
    try:
        rep = sgo.refresh_week(games)
        meta = rep.pop("_meta")
        out["fetched"] = {k: r["with_props"] for k, r in rep.items()}
        out["remaining"] = meta.get("remaining")
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    if not a.no_lock:
        out["locked"] = lock_model_numbers(season, week)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(DATA_DIR / LOG, "a") as f:
        f.write(json.dumps(out) + "\n")
    print(json.dumps(out))
    return out


if __name__ == "__main__":
    main()
