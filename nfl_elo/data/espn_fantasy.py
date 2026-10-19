"""ESPN fantasy football weekly projections (unofficial public API, no key).

PPR points are computed here from ESPN's projected stat line (so they don't depend on a league's scoring settings)
with the same PPR formula as the app's projections. ESPN's own points total is kept as ``espn_applied`` for
reference.
"""
from __future__ import annotations

import json

import pandas as pd
import requests

from ..model.injuries import norm_name
from .cache import cached_frame

URL = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{season}/segments/0/leaguedefaults/3"
TEAMS = {1: "ATL", 2: "BUF", 3: "CHI", 4: "CIN", 5: "CLE", 6: "DAL", 7: "DEN", 8: "DET", 9: "GB", 10: "TEN",
         11: "IND", 12: "KC", 13: "LV", 14: "LA", 15: "MIA", 16: "MIN", 17: "NE", 18: "NO", 19: "NYG", 20: "NYJ",
         21: "PHI", 22: "ARI", 23: "PIT", 24: "LAC", 25: "SF", 26: "SEA", 27: "TB", 28: "WAS", 29: "CAR", 30: "JAX",
         33: "BAL", 34: "HOU"}
POSITIONS = {1: "QB", 2: "RB", 3: "WR", 4: "TE"}
# ESPN stat ids in a projected stat line
STAT_IDS = {"pass_yds": "3", "pass_td": "4", "int": "20", "rush_yds": "24", "rush_td": "25", "rec_yds": "42",
            "rec_td": "43", "rec": "53", "fl": "72", "pass_2pt": "19", "rush_2pt": "26", "rec_2pt": "44"}


def _filter(week: int, limit: int = 1000) -> dict:
    return {"players": {
        "filterSlotIds": {"value": [0, 2, 4, 6]},  # QB, RB, WR, TE
        "filterStatsForSourceIds": {"value": [1]},  # 1 = projections
        "filterStatsForSplitTypeIds": {"value": [1]},  # 1 = single scoring period (week)
        "filterStatsForTopScoringPeriodIds": {"value": 2, "additionalValue": [f"11{week}"]},
        "sortPercOwned": {"sortPriority": 1, "sortAsc": False},
        "limit": limit,
    }}


def parse(payload: dict, season: int, week: int) -> pd.DataFrame:
    """ESPN kona_player_info payload -> one row per player with his projected week stats and PPR points."""
    from ..fantasy import ppr_points

    rows = []
    for entry in payload.get("players", []):
        pl = entry.get("player") or entry
        pos = POSITIONS.get(pl.get("defaultPositionId"))
        if not pos:
            continue
        proj = next((s for s in pl.get("stats", []) if s.get("statSourceId") == 1 and s.get("statSplitTypeId") == 1
                     and s.get("scoringPeriodId") == week and s.get("seasonId", season) == season), None)
        if not proj:
            continue
        st = proj.get("stats", {}) or {}
        g = lambda k: float(st.get(STAT_IDS[k], 0) or 0)
        rows.append({"espn_id": pl.get("id"), "player": pl.get("fullName"), "team": TEAMS.get(pl.get("proTeamId")),
                     "position": pos, "pass_yds": g("pass_yds"), "pass_td": g("pass_td"), "int": g("int"),
                     "rush_yds": g("rush_yds"), "rec_yds": g("rec_yds"), "rec": g("rec"),
                     "td": g("rush_td") + g("rec_td"), "fl": g("fl"),
                     "two_pt": g("pass_2pt") + g("rush_2pt") + g("rec_2pt"),
                     "espn_applied": proj.get("appliedTotal")})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["espn_ppr"] = ppr_points(df)
    df["name_key"] = df["player"].map(norm_name)
    return df


def week_projections(season: int, week: int, ttl_hours: float = 6.0) -> pd.DataFrame:
    def _load():
        r = requests.get(URL.format(season=season), params={"view": "kona_player_info", "scoringPeriodId": week},
                         headers={"X-Fantasy-Filter": json.dumps(_filter(week)), "Accept": "application/json"},
                         timeout=30)
        r.raise_for_status()
        df = parse(r.json(), season, week)
        if df.empty:
            raise RuntimeError("ESPN returned no weekly projections for this week")
        return df

    return cached_frame(f"espn_ff_{season}_{week}", ttl_hours, _load)
