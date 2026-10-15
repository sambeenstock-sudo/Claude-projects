"""Box scores from nba_api (stats.nba.com): one LeagueGameLog call per season and season type returns every
player-game (minutes and counting stats), which is far cheaper than per-game box-score calls. Usage rate and the
starter flag are then derived (db.add_usage / db.add_starters). Raw responses are cached under data/raw/nba_api.

stats.nba.com needs no key but is slow and occasionally rate-limits; calls are spaced and retried. SportsGameOdds
results carry the same box-score stats (source 'sgo'), so finished games pulled by `close` fill in when nba_api is
unreachable.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd

COLS = {
    "MIN": "minutes",
    "PTS": "pts",
    "REB": "reb",
    "OREB": "oreb",
    "DREB": "dreb",
    "AST": "ast",
    "FGM": "fgm",
    "FGA": "fga",
    "FG3M": "fg3m",
    "FG3A": "fg3a",
    "FTM": "ftm",
    "FTA": "fta",
    "TOV": "tov",
    "STL": "stl",
    "BLK": "blk",
    "PF": "pf",
    "PLUS_MINUS": "plus_minus",
}


def _fetch(season: str, season_type: str, raw_dir: Path, retries: int = 3) -> dict:
    cache = raw_dir / "nba_api" / f"leaguegamelog_{season}_{season_type.replace(' ', '_')}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    from nba_api.stats.endpoints import leaguegamelog

    err = None
    for i in range(retries):
        try:
            r = leaguegamelog.LeagueGameLog(
                season=season, season_type_all_star=season_type, player_or_team_abbreviation="P", timeout=60
            )
            d = r.get_dict()
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(d))
            return d
        except Exception as e:  # network / rate limit: back off
            err = e
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"nba_api LeagueGameLog {season} {season_type} failed: {err}")


def parse_gamelog(d: dict, season: str) -> pd.DataFrame:
    """LeagueGameLog JSON -> player_game_stats rows (source 'nba_api')."""
    rs = d["resultSets"][0]
    df = pd.DataFrame(rs["rowSet"], columns=rs["headers"])
    if df.empty:
        return df
    # MATCHUP: 'BKN vs. POR' (home) or 'BKN @ POR' (away), from the player's team's side
    home = df["MATCHUP"].str.contains(" vs. ")
    opp = df["MATCHUP"].str.split(r" vs\. | @ ", regex=True).str[-1]
    team = df["TEAM_ABBREVIATION"]
    date = pd.to_datetime(df["GAME_DATE"]).dt.date
    away_t, home_t = team.where(~home, opp), team.where(home, opp)
    out = pd.DataFrame(
        {
            "source": "nba_api",
            "game_key": [f"{d_:%Y-%m-%d}_{a}_{h}" for d_, a, h in zip(date, away_t, home_t)],
            "event_id": None,
            "nba_game_id": df["GAME_ID"].astype(str),
            "season": season,
            "game_date": date,
            "nba_player_id": df["PLAYER_ID"].astype("int64"),
            "sgo_player_id": None,
            "player_name": df["PLAYER_NAME"],
            "team": team,
            "opp": opp,
            "home": home,
        }
    )
    for src, col in COLS.items():
        out[col] = pd.to_numeric(df[src], errors="coerce")
    return out


def season_gamelogs(season: str, raw_dir: Path, playoffs: bool = True) -> pd.DataFrame:
    frames = [parse_gamelog(_fetch(season, "Regular Season", raw_dir), season)]
    if playoffs:
        try:
            frames.append(parse_gamelog(_fetch(season, "Playoffs", raw_dir), season))
        except RuntimeError:
            pass
    return pd.concat([f for f in frames if not f.empty], ignore_index=True) if frames else pd.DataFrame()
