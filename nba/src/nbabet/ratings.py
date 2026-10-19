"""Power ratings: every team's current Elo, opponent-adjusted offense / defense / net rating and pace (from the
team model's feature pass, after the last finished game), this season's record, and Elo history for charts."""

from __future__ import annotations

import pandas as pd

from .league import CONF_OF, DIV_OF, ELO_PER_POINT, TEAMS
from .models import team_pipeline as tp


def season_records(con, season: str) -> pd.DataFrame:
    """W-L, point differential per game and last-10 record from this season's regular-season box scores."""
    g = con.execute(
        "SELECT team, tip, pts, opp_pts FROM team_game_stats WHERE season = ? AND season_type = 'regular' ORDER BY tip",
        [season],
    ).df()
    rows = []
    for t in TEAMS:
        d = g[g["team"] == t]
        w = int((d["pts"] > d["opp_pts"]).sum())
        last = d.tail(10)
        lw = int((last["pts"] > last["opp_pts"]).sum())
        rows.append({
            "team": t, "wins": w, "losses": len(d) - w, "record": f"{w}-{len(d) - w}",
            "pt_diff": float((d["pts"] - d["opp_pts"]).mean()) if len(d) else float("nan"),
            "last10": f"{lw}-{len(last) - lw}" if len(last) else "—",
        })  # fmt: skip
    return pd.DataFrame(rows)


def power_table(con, season: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(ratings table sorted by net rating, Elo history). Net rating = offense − defense, points per 100
    possessions vs an average team (opponent-adjusted); "vs avg" = Elo edge over an average team on a neutral
    court, in points."""
    state: dict = {}
    f = tp.features(con, state=state)
    teams = state.get("teams", {})
    rows = []
    for t in TEAMS:
        s = teams.get(t)
        if s is None:
            continue
        rows.append({
            "team": t, "conf": CONF_OF[t], "division": DIV_OF[t], "elo": s.elo,
            "vs_avg_pts": (s.elo - 1505) / ELO_PER_POINT, "off": s.off, "def": s.deff, "net": s.off - s.deff,
            "pace": s.pace,
        })  # fmt: skip
    r = pd.DataFrame(rows).merge(season_records(con, season), on="team", how="left")
    r = r.sort_values("net", ascending=False).reset_index(drop=True)
    r.insert(0, "rank", range(1, len(r) + 1))
    done = f[f["margin"].notna()]
    hist = pd.concat(
        [
            done[["tip", "season", "home", "home_elo"]].rename(columns={"home": "team", "home_elo": "elo"}),
            done[["tip", "season", "away", "away_elo"]].rename(columns={"away": "team", "away_elo": "elo"}),
        ]
    ).sort_values("tip")
    return r, hist
