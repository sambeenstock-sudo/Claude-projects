"""Integration tests against real (cached/downloaded) nflverse + ADP data."""
import pandas as pd
import pytest

from leaguewinner.data.adp import load_adp_season
from leaguewinner.data.ids import match_adp_to_ids
from leaguewinner.data.stats import load_players, load_week1_rosters, load_weekly, season_totals
from leaguewinner.features import FEATURES, build_dataset
from leaguewinner.pipeline import build_historical_dataset, load_extras


@pytest.fixture(scope="module")
def dataset():
    return build_historical_dataset()


def test_ppr_scoring_matches_nflverse():
    w = load_weekly([2023])
    diff = (w["ppr"] - w["fantasy_points_ppr"]).abs()
    assert (diff < 0.05).mean() > 0.995


def test_known_season_totals():
    t = season_totals(load_weekly([2023]))
    puka = t[t["name"] == "Puka Nacua"].iloc[0]
    assert puka["games"] == 17
    assert puka["ppr"] == pytest.approx(298.5, abs=0.5)


@pytest.mark.parametrize(
    "season,name,winner",
    [
        (2023, "Puka Nacua", 1),        # drafted WR90, finished WR4
        (2017, "Alvin Kamara", 1),      # RB52 -> RB3
        (2024, "Brian Thomas Jr.", 1),  # WR48 -> WR4
        (2020, "Christian McCaffrey", 0),  # RB1 who got hurt
    ],
)
def test_known_labels(dataset, season, name, winner):
    row = dataset[(dataset["season"] == season) & (dataset["adp_name"] == name)]
    assert len(row) == 1
    assert row["league_winner"].iat[0] == winner


def test_team_codes_consistent(dataset):
    # relocated franchises must not look like team changes (OAK->LV, SD->LAC, STL->LA)
    carr = dataset[(dataset["adp_name"] == "Derek Carr") & dataset["season"].between(2016, 2022)]
    assert (carr["changed_team"] == 0).all()
    assert dataset["team_t"].isin(["OAK", "SD", "STL", "ARZ", "BLT", "CLV", "HST", "SL"]).sum() == 0


def test_context_features_present(dataset):
    band = dataset[dataset["pos_adp_rank"].between(24, 60) & (dataset["on_roster_t"] != 0)]
    assert band["team_implied_pts_wk1"].notna().mean() > 0.95
    assert band["depth_rank_t"].notna().mean() > 0.8
    rookies = band[band["is_rookie"] == 1]
    assert rookies["college_final_dominator"].notna().mean() > 0.6
    # 2018 James Conner was drafted as Le'Veon Bell's backup; Bell had missed games in 2016-17
    conner = dataset[(dataset["adp_name"] == "James Conner") & (dataset["season"] == 2018)].iloc[0]
    assert conner["n_teammates_ahead"] == 1 and conner["teammate_ahead_missed_2y"] > 0


def test_eval_band_matching_coverage(dataset):
    # nearly every QB/RB/WR/TE in the evaluated band must be matched to an nflverse id
    adp = load_adp_season(2022)
    band = adp[adp["pos"].isin(["RB", "WR"]) & adp["pos_adp_rank"].between(24, 60)]
    got = dataset[(dataset["season"] == 2022) & dataset["pos"].isin(["RB", "WR"])
                  & dataset["pos_adp_rank"].between(24, 60)]
    assert len(got) >= 0.97 * len(band)


def test_no_future_leakage():
    """Features for season t must not change when season t's stats are removed."""
    season = 2023
    players = load_players()
    full_weekly = load_weekly(list(range(2013, season + 1)))
    totals = season_totals(full_weekly)
    adp = match_adp_to_ids(load_adp_season(season), players, set(zip(totals.player_id, totals.season)))
    rosters = {season: load_week1_rosters(season)}
    # context tables built only from seasons < t (snap counts) or pre-season data
    extras = load_extras([season], players, season - 1)
    with_future = build_dataset(adp, full_weekly, players, rosters, extras=extras)
    without = build_dataset(
        adp, full_weekly[full_weekly["season"] < season], players, rosters, label_seasons=set(),
        extras=extras,
    )
    a = with_future.set_index("gsis_id").sort_index()[FEATURES]
    b = without.set_index("gsis_id").sort_index()[FEATURES]
    pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9)
    assert a["depth_rank_t"].notna().mean() > 0.6  # all ADP rows, incl. stale deep listings
    assert a["team_implied_pts_wk1"].notna().mean() > 0.95
    assert with_future["league_winner"].notna().all()
    assert without["league_winner"].isna().all()
