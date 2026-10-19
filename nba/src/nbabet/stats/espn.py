"""ESPN box scores from the sportsdataverse data releases on GitHub (free, no key, every season since 2002).

Used when nba_api (stats.nba.com) is unreachable, and preferred for history because it carries what LeagueGameLog
lacks: the real starter flag, did-not-play rows, positions and the tip-off time. One Parquet file per season (named
by the year the season ends: 2025 = 2024-25) for players and one for teams; downloads are cached under
data/raw/espn. ESPN team abbreviations differ from the NBA's (GS, NY, SA, UTAH, WSH...), so teams are mapped by
nickname.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests

from ..sgo.parse import ET, NICKNAMES

BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
PLAYER_URL = BASE + "/espn_nba_player_boxscores/player_box_{y}.parquet"
TEAM_URL = BASE + "/espn_nba_team_boxscores/team_box_{y}.parquet"
SCHEDULE_URL = BASE + "/espn_nba_schedules/nba_schedule_{y}.parquet"
SEASON_TYPES = {2: "regular", 3: "playoffs", 5: "play-in"}


def season_end_year(season: str) -> int:
    """'2024-25' -> 2025."""
    return int(season[:4]) + 1


def _download(url: str, dest: Path, refresh: bool = False) -> Path:
    if dest.exists() and not refresh:
        return dest
    r = requests.get(url, timeout=120)
    if r.status_code != 200:
        raise RuntimeError(f"{url}: HTTP {r.status_code}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    return dest


def _abbr(nickname: pd.Series) -> pd.Series:
    return nickname.map(NICKNAMES)


def _keys(df: pd.DataFrame, team: pd.Series, opp: pd.Series, home: pd.Series) -> pd.Series:
    tip = pd.to_datetime(df["game_date_time"])
    date = tip.dt.tz_convert(ET).dt.strftime("%Y-%m-%d") if tip.dt.tz is not None else tip.dt.strftime("%Y-%m-%d")
    away, hm = team.where(~home, opp), team.where(home, opp)
    return date + "_" + away + "_" + hm


def parse_player_box(df: pd.DataFrame, season: str) -> pd.DataFrame:
    """ESPN player box -> player_game_stats rows (source 'espn'). DNP rows are kept with 0 minutes, because
    'teammate out' features need to know who was available and didn't play."""
    df = df[df["season_type"].isin(SEASON_TYPES) & df["athlete_id"].notna()].copy()
    team, opp = _abbr(df["team_name"]), _abbr(df["opponent_team_name"])
    home = df["home_away"] == "home"
    out = pd.DataFrame(
        {
            "source": "espn",
            "game_key": _keys(df, team, opp, home),
            "event_id": None,
            "nba_game_id": "espn:" + df["game_id"].astype(str),
            "season": season,
            "game_date": pd.to_datetime(df["game_date_time"]).dt.tz_convert(ET).dt.date,
            "espn_player_id": df["athlete_id"].astype("int64"),
            "nba_player_id": None,
            "sgo_player_id": None,
            "player_name": df["athlete_display_name"],
            "position": df["athlete_position_abbreviation"],
            "team": team,
            "opp": opp,
            "home": home,
            "starter": df["starter"].astype(bool),
            "dnp": df["did_not_play"].astype(bool),
            "tip": pd.to_datetime(df["game_date_time"]).dt.tz_convert("UTC"),
            "season_type": df["season_type"].map(SEASON_TYPES),
        }
    )
    cols = {
        "minutes": "minutes", "points": "pts", "rebounds": "reb", "offensive_rebounds": "oreb",
        "defensive_rebounds": "dreb", "assists": "ast", "field_goals_made": "fgm", "field_goals_attempted": "fga",
        "three_point_field_goals_made": "fg3m", "three_point_field_goals_attempted": "fg3a",
        "free_throws_made": "ftm", "free_throws_attempted": "fta", "turnovers": "tov", "steals": "stl",
        "blocks": "blk", "fouls": "pf", "plus_minus": "plus_minus",
    }  # fmt: skip
    for src, col in cols.items():
        out[col] = pd.to_numeric(df[src], errors="coerce")
    out.loc[out["dnp"], "minutes"] = 0.0
    return out[out["team"].notna() & out["opp"].notna()].reset_index(drop=True)


def parse_team_box(df: pd.DataFrame, season: str) -> pd.DataFrame:
    """ESPN team box -> team_game_stats rows: one per team per game, with possessions estimated from the box."""
    df = df[df["season_type"].isin(SEASON_TYPES)].copy()
    team, opp = _abbr(df["team_name"]), _abbr(df["opponent_team_name"])
    home = df["team_home_away"] == "home"
    tip = pd.to_datetime(df["game_date_time"]).dt.tz_convert("UTC")
    out = pd.DataFrame(
        {
            "game_key": _keys(df, team, opp, home),
            "espn_game_id": df["game_id"].astype("int64"),
            "season": season,
            "season_type": df["season_type"].map(SEASON_TYPES),
            "tip": tip,
            "team": team,
            "opp": opp,
            "home": home,
            "pts": pd.to_numeric(df["team_score"], errors="coerce"),
            "opp_pts": pd.to_numeric(df["opponent_team_score"], errors="coerce"),
            "fga": pd.to_numeric(df["field_goals_attempted"], errors="coerce"),
            "fgm": pd.to_numeric(df["field_goals_made"], errors="coerce"),
            "fg3a": pd.to_numeric(df["three_point_field_goals_attempted"], errors="coerce"),
            "fta": pd.to_numeric(df["free_throws_attempted"], errors="coerce"),
            "oreb": pd.to_numeric(df["offensive_rebounds"], errors="coerce"),
            "dreb": pd.to_numeric(df["defensive_rebounds"], errors="coerce"),
            "ast": pd.to_numeric(df["assists"], errors="coerce"),
            # total_turnovers is missing for whole seasons (2017-18): fall back to players' + team turnovers
            "tov": pd.to_numeric(df["total_turnovers"], errors="coerce").fillna(
                pd.to_numeric(df["turnovers"], errors="coerce")
                + pd.to_numeric(df["team_turnovers"], errors="coerce").fillna(0)
            ),
        }
    )
    out["poss"] = out["fga"] - out["oreb"] + out["tov"] + 0.44 * out["fta"]
    return out[out["team"].notna() & out["opp"].notna()].reset_index(drop=True)


def season_box(season: str, raw_dir: Path, refresh: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(player rows, team rows) for a season like '2024-25'. ``refresh`` re-downloads (the current season's files
    are updated daily during the season)."""
    y = season_end_year(season)
    p = _download(PLAYER_URL.format(y=y), raw_dir / "espn" / f"player_box_{y}.parquet", refresh)
    t = _download(TEAM_URL.format(y=y), raw_dir / "espn" / f"team_box_{y}.parquet", refresh)
    return parse_player_box(pd.read_parquet(p), season), parse_team_box(pd.read_parquet(t), season)


def parse_schedule(df: pd.DataFrame, season: str) -> pd.DataFrame:
    """ESPN schedule -> schedule rows (one per game, NBA abbreviations, game_key as everywhere else). Games whose
    teams aren't known yet (NBA Cup knockout rounds: "TBD") are left out."""
    df = df[df["season_type"].isin(SEASON_TYPES)].copy()
    home, away = _abbr(df["home_name"]), _abbr(df["away_name"])
    df = df[home.notna() & away.notna()]
    home, away = home[df.index], away[df.index]
    tip = pd.to_datetime(df["date"], utc=True)
    done = df["status_type_completed"].astype(bool)
    out = pd.DataFrame(
        {
            "game_key": tip.dt.tz_convert(ET).dt.strftime("%Y-%m-%d") + "_" + away + "_" + home,
            "espn_game_id": pd.to_numeric(df["game_id"], errors="coerce").astype("Int64"),
            "season": season,
            "season_type": df["season_type"].map(SEASON_TYPES),
            "tip": tip,
            "home": home,
            "away": away,
            "neutral": df["neutral_site"].astype(bool),
            "completed": done,
            "home_score": pd.to_numeric(df["home_score"], errors="coerce").where(done),
            "away_score": pd.to_numeric(df["away_score"], errors="coerce").where(done),
            "note": df["notes_headline"].fillna("").astype(str),
        }
    )
    return out.drop_duplicates("game_key").sort_values("tip").reset_index(drop=True)


def season_schedule(season: str, raw_dir: Path, refresh: bool = False) -> pd.DataFrame:
    y = season_end_year(season)
    p = _download(SCHEDULE_URL.format(y=y), raw_dir / "espn" / f"nba_schedule_{y}.parquet", refresh)
    return parse_schedule(pd.read_parquet(p), season)
