"""Advice report for a Sleeper league: waiver adds, drops and trade ideas.

Usage:
    python scripts/sleeper_report.py --league 1312669912786812928 --username sambeenstock
    python scripts/sleeper_report.py --username sambeenstock          # lists your leagues

Writes reports/league/<league_id>.html (gitignored: it holds your league's data).
"""
from __future__ import annotations

import argparse

import pandas as pd

from leaguewinner.config import REPORTS_DIR
from leaguewinner.sleeper.advice import diversify, drop_candidates, find_trades, waiver_targets
from leaguewinner.sleeper.client import SleeperClient
from leaguewinner.sleeper.league import load_league
from leaguewinner.sleeper.report import render


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--username", required=True, help="your Sleeper username")
    ap.add_argument("--league", help="league ID (from the league URL)")
    args = ap.parse_args()

    c = SleeperClient()
    user = c.user(args.username.lstrip("@"))
    if not user:
        raise SystemExit(f"Sleeper user {args.username!r} not found")
    if not args.league:
        st = c.state()
        for lg in c.leagues(user["user_id"], int(st["league_season"])):
            kind = {0: "redraft", 1: "keeper", 2: "dynasty"}.get(lg["settings"].get("type"), "?")
            print(f"{lg['league_id']}  {lg['name']}  ({kind}, {lg['total_rosters']} teams)")
        return

    lg = load_league(args.league, c)
    mine = lg.teams.index[lg.teams["owner_id"] == user["user_id"]]
    if len(mine) == 0:
        raise SystemExit(f"{args.username} has no team in league {args.league}")
    rid = int(mine[0])
    trades = diversify(find_trades(lg, rid))
    waivers = waiver_targets(lg, rid)
    drops = drop_candidates(lg, rid)

    out = REPORTS_DIR / "league" / f"{args.league}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(lg, rid, trades, waivers, drops))

    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 60)
    print(lg.teams[["team_name", "wins", "losses", "status", "dyn_rank"]].to_string())
    if len(trades):
        print("\nTop trade ideas:")
        print(trades[["partner", "give", "get", "give_raw", "get_raw"]].head(8).to_string(index=False))
    print("\nTop waiver adds:")
    print(waivers[["add", "pos", "team", "dyn_value", "proj_ppg", "drop"]].head(8).to_string(index=False))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
