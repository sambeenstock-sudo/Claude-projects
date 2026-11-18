"""nflverse stats, players and rosters (cached as parquet under data/raw/nflverse)."""
from __future__ import annotations

import pandas as pd

from leaguewinner.config import NFLVERSE_URL
from leaguewinner.data.download import cached_download, raw_path

WEEKLY_COLS = [
    "player_id", "player_display_name", "position", "season", "week", "season_type", "team",
    "attempts", "completions", "passing_yards", "passing_tds", "passing_interceptions",
    "passing_2pt_conversions", "passing_epa",
    "carries", "rushing_yards", "rushing_tds", "rushing_fumbles_lost", "rushing_2pt_conversions",
    "rushing_epa",
    "receptions", "targets", "receiving_yards", "receiving_tds", "receiving_fumbles_lost",
    "receiving_2pt_conversions", "receiving_air_yards", "receiving_epa",
    "target_share", "air_yards_share", "wopr",
    "sack_fumbles_lost", "special_teams_tds",
    "fantasy_points_ppr",
]


# nflverse sources disagree on team codes (rosters use ARZ/BLT/CLV/HST/SL in 2015, schedules
# use SD/OAK/STL, player stats use current codes). Normalize to current franchise codes.
TEAM_MAP = {"ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU", "SL": "LA", "STL": "LA",
            "LAR": "LA", "SD": "LAC", "OAK": "LV", "JAC": "JAX", "WSH": "WAS"}


def norm_team(s: pd.Series) -> pd.Series:
    return s.replace(TEAM_MAP)


def ppr_points(df: pd.DataFrame) -> pd.Series:
    """Standard full-PPR scoring (4-pt pass TD, -2 INT, -2 fumble lost)."""
    f = lambda c: df[c].fillna(0)  # noqa: E731
    return (
        0.04 * f("passing_yards") + 4 * f("passing_tds") - 2 * f("passing_interceptions")
        + 0.1 * f("rushing_yards") + 6 * f("rushing_tds")
        + 1.0 * f("receptions") + 0.1 * f("receiving_yards") + 6 * f("receiving_tds")
        + 2 * (f("passing_2pt_conversions") + f("rushing_2pt_conversions")
               + f("receiving_2pt_conversions"))
        - 2 * (f("rushing_fumbles_lost") + f("receiving_fumbles_lost") + f("sack_fumbles_lost"))
        + 6 * f("special_teams_tds")
    )


def load_weekly_season(season: int) -> pd.DataFrame:
    """Regular-season weekly player stats for one season."""
    pq = raw_path("nflverse", f"stats_player_week_{season}.parquet")
    if not pq.exists():
        csv = raw_path("nflverse", f"stats_player_week_{season}.csv")
        cached_download(f"{NFLVERSE_URL}/stats_player/stats_player_week_{season}.csv", csv)
        df = pd.read_csv(csv, low_memory=False)
        df = df[df["season_type"] == "REG"]
        df = df[[c for c in WEEKLY_COLS if c in df.columns]]
        df.to_parquet(pq, index=False)
        csv.unlink()
    df = pd.read_parquet(pq)
    df["team"] = norm_team(df["team"])
    df["ppr"] = ppr_points(df)
    return df


def load_weekly(seasons: list[int]) -> pd.DataFrame:
    return pd.concat([load_weekly_season(s) for s in seasons], ignore_index=True)


def load_players() -> pd.DataFrame:
    pq = raw_path("nflverse", "players.parquet")
    if not pq.exists():
        csv = raw_path("nflverse", "players.csv")
        cached_download(f"{NFLVERSE_URL}/players/players.csv", csv)
        df = pd.read_csv(csv, low_memory=False)
        keep = [
            "gsis_id", "display_name", "common_first_name", "first_name", "last_name",
            "football_name", "suffix", "birth_date", "position", "rookie_season",
            "last_season", "draft_year", "draft_round", "draft_pick", "latest_team", "pfr_id",
        ]
        df[keep].to_parquet(pq, index=False)
        csv.unlink()
    return pd.read_parquet(pq)


def load_week1_rosters(season: int) -> pd.DataFrame | None:
    """Team each player was on for the first regular-season week of ``season``.

    This is known before the season starts (rosters are set before week 1), so it is a
    legitimate pre-draft-ish signal for team changes and vacated opportunity.
    Returns None if the season's weekly rosters are not published yet.
    """
    pq = raw_path("nflverse", f"week1_roster_{season}.parquet")
    if not pq.exists():
        csv = raw_path("nflverse", f"roster_weekly_{season}.csv")
        try:
            cached_download(f"{NFLVERSE_URL}/weekly_rosters/roster_weekly_{season}.csv", csv)
        except RuntimeError:
            return None
        df = pd.read_csv(
            csv, low_memory=False,
            usecols=["season", "team", "position", "gsis_id", "week", "game_type", "status"],
        )
        df = df[(df["game_type"] == "REG") & df["gsis_id"].notna()]
        df = df[~df["status"].isin(["CUT", "RET", "TRD"])]
        # Each player's earliest roster entry in weeks 1-4: covers teams whose week-1 game moved
        # (e.g. MIA in 2017) and players suspended for the opener.
        first = df[df["week"] <= df["week"].min() + 3].sort_values("week")
        first = first.drop_duplicates("gsis_id")[["season", "gsis_id", "team", "position"]]
        first.to_parquet(pq, index=False)
        csv.unlink()
    out = pd.read_parquet(pq)
    out["team"] = norm_team(out["team"])
    return out


def season_totals(weekly: pd.DataFrame) -> pd.DataFrame:
    """Aggregate weekly stats to player-season rows, including usage shares."""
    w = weekly.copy()
    # team-level weekly totals for share-of-team features
    team_wk = (
        w.groupby(["season", "week", "team"])[["carries", "targets", "attempts"]]
        .sum()
        .rename(columns=lambda c: f"team_{c}")
        .reset_index()
    )
    w = w.merge(team_wk, on=["season", "week", "team"], how="left")
    w["rush_share"] = w["carries"] / w["team_carries"].where(w["team_carries"] > 0)
    w["late"] = w["week"] >= 10

    sums = [
        "attempts", "passing_yards", "passing_tds", "passing_interceptions", "passing_epa",
        "carries", "rushing_yards", "rushing_tds", "rushing_epa",
        "receptions", "targets", "receiving_yards", "receiving_tds", "receiving_air_yards",
        "receiving_epa", "ppr",
    ]
    g = w.groupby(["player_id", "season"])
    out = g[sums].sum()
    out["games"] = g["week"].nunique()
    out["team"] = g["team"].agg(lambda s: s.mode().iat[0] if len(s.mode()) else None)
    out["position"] = g["position"].agg(lambda s: s.mode().iat[0] if len(s.mode()) else None)
    out["name"] = g["player_display_name"].first()
    for c in ["target_share", "air_yards_share", "wopr", "rush_share"]:
        out[c] = g[c].mean()
    # first half vs second half of the season (role growth)
    for half, mask in [("early", ~w["late"]), ("late", w["late"])]:
        gh = w[mask].groupby(["player_id", "season"])
        out[f"ppg_{half}"] = gh["ppr"].mean()
        out[f"opp_pg_{half}"] = (gh["targets"].sum() + gh["carries"].sum()) / gh["week"].nunique()
    out = out.reset_index()
    out["ppg"] = out["ppr"] / out["games"].where(out["games"] > 0)
    return out
