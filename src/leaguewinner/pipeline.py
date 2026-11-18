"""End-to-end data assembly: download/cached loads -> modelling table."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from leaguewinner.config import ADP_SOURCE, ADP_YEARS, FIRST_STATS_SEASON, RAW_DIR
from leaguewinner.data.adp import load_adp_season, load_ffc_season
from leaguewinner.data.extra import (
    load_college_profiles, load_combine, load_draft_picks, load_snap_share, load_team_seasons,
    load_week1_depth,
)
from leaguewinner.data.ids import match_adp_to_ids
from leaguewinner.data.stats import load_players, load_week1_rosters, load_weekly, season_totals
from leaguewinner.features import Extras, build_dataset

COLLEGE_FIRST_SEASON = 2014  # first season in the cfbfastR player_stats files


def _available_stats_seasons(last: int) -> list[int]:
    seasons = []
    for s in range(FIRST_STATS_SEASON, last + 1):
        try:
            load_weekly([s])
            seasons.append(s)
        except RuntimeError:
            break
    return seasons


def load_extras(seasons: list[int], players: pd.DataFrame, last_stats_season: int) -> Extras:
    snaps = [load_snap_share(s, players) for s in range(seasons[0] - 1, last_stats_season + 1)]
    snaps = [s for s in snaps if s is not None]
    return Extras(
        depth={s: load_week1_depth(s) for s in seasons},
        snaps=pd.concat(snaps, ignore_index=True) if snaps else None,
        team_seasons=load_team_seasons(),
        combine=load_combine(players),
        college=load_college_profiles(
            load_draft_picks(), list(range(COLLEGE_FIRST_SEASON, max(max(seasons), COLLEGE_FIRST_SEASON + 1)))
        ),
    )


def build_historical_dataset(refresh: bool = False) -> pd.DataFrame:
    """Modelling table for all historical ADP seasons (cached to data/raw/dataset.parquet)."""
    cache = RAW_DIR / f"dataset_{ADP_SOURCE}.parquet"
    if cache.exists() and not refresh:
        return pd.read_parquet(cache)
    seasons = list(range(FIRST_STATS_SEASON, max(ADP_YEARS) + 1))
    weekly = load_weekly(seasons)
    players = load_players()
    totals = season_totals(weekly)
    loader = load_ffc_season if ADP_SOURCE == "ffc" else load_adp_season
    adp = pd.concat([loader(s) for s in ADP_YEARS], ignore_index=True)
    adp = match_adp_to_ids(adp, players, set(zip(totals.player_id, totals.season)))
    rosters = {s: load_week1_rosters(s) for s in ADP_YEARS}
    extras = load_extras(ADP_YEARS, players, max(ADP_YEARS))
    df = build_dataset(adp, weekly, players, rosters, label_seasons=set(ADP_YEARS), extras=extras)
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
    extras = load_extras([season], players, max(stats_seasons))
    return build_dataset(adp, weekly, players, rosters, label_seasons=set(), extras=extras)
