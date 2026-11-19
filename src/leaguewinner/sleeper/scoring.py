"""Score nflverse weekly stats with a Sleeper league's own scoring settings."""
from __future__ import annotations

import pandas as pd

# Sleeper scoring key -> nflverse weekly column (or a callable on the frame)
STAT_MAP = {
    "pass_yd": "passing_yards",
    "pass_td": "passing_tds",
    "pass_int": "passing_interceptions",
    "pass_2pt": "passing_2pt_conversions",
    "pass_cmp": "completions",
    "pass_inc": lambda d: d["attempts"] - d["completions"],
    "pass_att": "attempts",
    "pass_fd": "passing_first_downs",
    "pass_sack": "sacks_suffered",
    "rush_yd": "rushing_yards",
    "rush_td": "rushing_tds",
    "rush_2pt": "rushing_2pt_conversions",
    "rush_att": "carries",
    "rush_fd": "rushing_first_downs",
    "rec": "receptions",
    "rec_yd": "receiving_yards",
    "rec_td": "receiving_tds",
    "rec_2pt": "receiving_2pt_conversions",
    "rec_fd": "receiving_first_downs",
    "rec_tgt": "targets",
    "fum_lost": lambda d: d["rushing_fumbles_lost"] + d["receiving_fumbles_lost"] + d["sack_fumbles_lost"],
    "fum": lambda d: d["rushing_fumbles"] + d["receiving_fumbles"] + d["sack_fumbles"],
    "st_td": "special_teams_tds",
    # position-specific reception bonuses (e.g. TE premium)
    "bonus_rec_te": lambda d: d["receptions"] * (d["position"] == "TE"),
    "bonus_rec_rb": lambda d: d["receptions"] * (d["position"] == "RB"),
    "bonus_rec_wr": lambda d: d["receptions"] * (d["position"] == "WR"),
    # yardage-milestone bonuses
    "bonus_pass_yd_300": lambda d: (d["passing_yards"] >= 300).astype(float),
    "bonus_pass_yd_400": lambda d: (d["passing_yards"] >= 400).astype(float),
    "bonus_rush_yd_100": lambda d: (d["rushing_yards"] >= 100).astype(float),
    "bonus_rush_yd_200": lambda d: (d["rushing_yards"] >= 200).astype(float),
    "bonus_rec_yd_100": lambda d: (d["receiving_yards"] >= 100).astype(float),
    "bonus_rec_yd_200": lambda d: (d["receiving_yards"] >= 200).astype(float),
}
# Keys that matter only for kickers / defenses / IDP, which this tool does not value.
IGNORED_PREFIXES = ("fg", "xp", "pts_allow", "yds_allow", "def_", "idp_", "sack", "int", "ff",
                    "fum_rec", "safe", "blk_kick", "tkl", "kr_", "pr_", "fgm", "fga", "fgmiss",
                    "xpm", "xpmiss", "bonus_def", "bonus_tkl", "bonus_sack")


def score(weekly: pd.DataFrame, scoring_settings: dict) -> tuple[pd.Series, list[str]]:
    """Fantasy points per row of ``weekly`` and the list of offensive scoring keys not modelled."""
    pts = pd.Series(0.0, index=weekly.index)
    unmodelled = []
    for key, weight in (scoring_settings or {}).items():
        if not weight:
            continue
        src = STAT_MAP.get(key)
        if src is None:
            if not key.startswith(IGNORED_PREFIXES):
                unmodelled.append(key)
            continue
        if callable(src):
            vals = src(weekly)
        elif src in weekly:
            vals = weekly[src]
        else:
            unmodelled.append(key)
            continue
        pts += float(weight) * pd.to_numeric(vals, errors="coerce").fillna(0.0)
    return pts, sorted(unmodelled)


STANDARD_PPR = {
    "pass_yd": 0.04, "pass_td": 4, "pass_int": -2, "pass_2pt": 2,
    "rush_yd": 0.1, "rush_td": 6, "rush_2pt": 2,
    "rec": 1, "rec_yd": 0.1, "rec_td": 6, "rec_2pt": 2,
    "fum_lost": -2, "st_td": 6,
}
