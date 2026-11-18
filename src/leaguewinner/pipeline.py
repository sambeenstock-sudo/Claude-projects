"""End-to-end data assembly: download/cached loads -> modelling table."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from leaguewinner.config import ADP_YEARS, FIRST_STATS_SEASON, RAW_DIR
from leaguewinner.data.adp import load_adp, load_adp_season
from leaguewinner.data.ids import match_adp_to_ids
from leaguewinner.data.stats import load_players, load_week1_rosters, load_weekly, season_totals
from leaguewinner.features import build_dataset


def _available_stats_seasons(last: int) -> list[int]:
    seasons = []
    for s in range(FIRST_STATS_SEASON, last + 1):
        try:
            load_weekly([s])
            seasons.append(s)
        except RuntimeError:
            break
    return seasons


def build_historical_dataset(refresh: bool = False) -> pd.DataFrame:
    """Modelling table for all historical ADP seasons (cached to data/raw/dataset.parquet)."""
    cache = RAW_DIR / "dataset.parquet"
    if cache.exists() and not refresh:
        return pd.read_parquet(cache)
    seasons = list(range(FIRST_STATS_SEASON, max(ADP_YEARS) + 1))
    weekly = load_weekly(seasons)
    players = load_players()
    totals = season_totals(weekly)
    adp = match_adp_to_ids(load_adp(ADP_YEARS), players, set(zip(totals.player_id, totals.season)))
    rosters = {s: load_week1_rosters(s) for s in ADP_YEARS}
    df = build_dataset(adp, weekly, players, rosters, label_seasons=set(ADP_YEARS))
    cache.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(cache, index=False)
    return df


def build_prediction_rows(season: int, adp_csv: Path) -> pd.DataFrame:
    """Feature rows for an upcoming ``season`` from a FantasyPros-format ADP CSV."""
    stats_seasons = _available_stats_seasons(season - 1)
    weekly = load_weekly(stats_seasons)
    players = load_players()
    totals = season_totals(weekly)
    adp = match_adp_to_ids(
        load_adp_season(season, adp_csv), players, set(zip(totals.player_id, totals.season))
    )
    rosters = {season: load_week1_rosters(season)}
    return build_dataset(adp, weekly, players, rosters, label_seasons=set())
