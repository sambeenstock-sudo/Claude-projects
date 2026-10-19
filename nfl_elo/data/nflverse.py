"""nflverse loaders: schedules/results/lines, QB game stats, snap counts, injury reports."""
from __future__ import annotations

import pandas as pd

from .cache import cached_frame

# Relocated franchises -> current abbreviation so ratings carry over.
FRANCHISE = {"OAK": "LV", "SD": "LAC", "STL": "LA", "LAR": "LA", "WSH": "WAS", "JAC": "JAX"}

# Stadium coordinates (lat, lon) for travel distance.
STADIUMS = {
    "ARI": (33.528, -112.263), "ATL": (33.755, -84.401), "BAL": (39.278, -76.623),
    "BUF": (42.774, -78.787), "CAR": (35.226, -80.853), "CHI": (41.862, -87.617),
    "CIN": (39.095, -84.516), "CLE": (41.506, -81.700), "DAL": (32.748, -97.093),
    "DEN": (39.744, -105.020), "DET": (42.340, -83.046), "GB": (44.501, -88.062),
    "HOU": (29.685, -95.411), "IND": (39.760, -86.164), "JAX": (30.324, -81.637),
    "KC": (39.049, -94.484), "LA": (33.953, -118.339), "LAC": (33.953, -118.339),
    "LV": (36.091, -115.184), "MIA": (25.958, -80.239), "MIN": (44.974, -93.258),
    "NE": (42.091, -71.264), "NO": (29.951, -90.081), "NYG": (40.814, -74.074),
    "NYJ": (40.814, -74.074), "PHI": (39.901, -75.168), "PIT": (40.447, -80.016),
    "SEA": (47.595, -122.332), "SF": (37.403, -121.970), "TB": (27.976, -82.503),
    "TEN": (36.166, -86.771), "WAS": (38.908, -76.864),
}


def _norm_team(s: pd.Series) -> pd.Series:
    return s.replace(FRANCHISE)


def load_schedules(ttl_hours: float = 3.0) -> pd.DataFrame:
    """Every game since 1999 incl. scores, rest days, QB starters and closing lines."""
    def _load():
        import nflreadpy as nfl
        return nfl.load_schedules().to_pandas()

    df = cached_frame("schedules", ttl_hours, _load).copy()
    for c in ("home_team", "away_team"):
        df[c] = _norm_team(df[c])
    df["gameday"] = pd.to_datetime(df["gameday"])
    df["neutral"] = df["location"].eq("Neutral")
    df["completed"] = df["home_score"].notna() & df["away_score"].notna()
    df = df.sort_values(["season", "gameday", "gametime", "game_id"]).reset_index(drop=True)
    return df


def _season_ttl(season: int, current_ttl: float) -> float:
    """Past seasons never change: keep them a year. Only the current season refreshes."""
    from ..td.data import current_season
    return current_ttl if season >= current_season() else 24 * 365


def load_qb_games(seasons: list[int], ttl_hours: float = 12.0) -> pd.DataFrame:
    """Per-game QB EPA (passing + rushing) keyed by (season, week, player_id). Cached per season."""
    def _load(season):
        import nflreadpy as nfl
        ps = nfl.load_player_stats([season]).to_pandas()
        ps = ps[ps["position"] == "QB"]
        out = ps[["season", "week", "player_id", "player_display_name", "team",
                  "attempts", "passing_epa", "rushing_epa"]].copy()
        out["epa"] = out["passing_epa"].fillna(0) + out["rushing_epa"].fillna(0)
        return out

    frames = []
    for season in seasons:
        try:
            frames.append(cached_frame(f"qbg_{season}", _season_ttl(season, ttl_hours), lambda s=season: _load(s)))
        except Exception:
            if season != max(seasons):  # the current season may not be published yet
                raise
    return pd.concat(frames, ignore_index=True)


def load_snap_counts(seasons: list[int], ttl_hours: float = 12.0) -> pd.DataFrame:
    def _load(season):
        import nflreadpy as nfl
        return nfl.load_snap_counts([season]).to_pandas()

    frames = []
    for season in seasons:
        try:
            frames.append(cached_frame(f"snapc_{season}", _season_ttl(season, ttl_hours), lambda s=season: _load(s)))
        except Exception:
            if season != max(seasons):
                raise
    df = pd.concat(frames, ignore_index=True)
    df["team"] = _norm_team(df["team"])
    return df


def load_injury_reports(season: int, ttl_hours: float = 3.0) -> pd.DataFrame:
    """Official NFL injury reports via nflverse (fallback when ESPN is unreachable)."""
    def _load():
        import nflreadpy as nfl
        return nfl.load_injuries([season]).to_pandas()

    df = cached_frame(f"injuries_{season}", _season_ttl(season, ttl_hours), _load).copy()
    df["team"] = _norm_team(df["team"])
    return df
