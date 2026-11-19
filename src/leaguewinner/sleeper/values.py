"""Per-player and per-pick values for a Sleeper league.

* ``dyn_value``: consensus dynasty trade value (DynastyProcess / FantasyPros, refreshed weekly).
  2-QB and superflex leagues use the superflex values.
* ``proj_ppg`` / ``ros_points``: rest-of-season projection under the league's own scoring, from
  this season's nflverse weekly stats (recent-weighted, shrunk for small samples, adjusted for
  injury status and remaining schedule through the fantasy playoffs).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from leaguewinner.config import NFLVERSE_URL
from leaguewinner.data.download import cached_download, raw_path
from leaguewinner.data.ids import normalize_name
from leaguewinner.data.stats import norm_team
from leaguewinner.sleeper.scoring import score

DP_URL = "https://raw.githubusercontent.com/dynastyprocess/data/master/files/{name}"
SKILL = ["QB", "RB", "WR", "TE"]
# expected games missed from the current injury designation
MISSED_GAMES = {"IR": 4.0, "PUP": 4.0, "Out": 1.0, "Sus": 1.0, "Doubtful": 0.75,
                "Questionable": 0.2, "NA": 0.0, "COV": 1.0}


def load_dp() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(values incl. picks, id map) from DynastyProcess, refreshed daily."""
    vals = pd.read_csv(cached_download(DP_URL.format(name="values.csv"),
                                       raw_path("dynastyprocess", "values.csv"), max_age_hours=24))
    ids = pd.read_csv(cached_download(DP_URL.format(name="db_playerids.csv"),
                                      raw_path("dynastyprocess", "db_playerids.csv"), max_age_hours=24),
                      dtype=str)
    return vals, ids


def load_season_weekly(season: int) -> pd.DataFrame:
    """All columns of nflverse weekly player stats for an in-progress season (refreshed daily)."""
    csv = raw_path("nflverse", f"stats_player_week_{season}_full.csv")
    cached_download(f"{NFLVERSE_URL}/stats_player/stats_player_week_{season}.csv", csv, max_age_hours=24)
    w = pd.read_csv(csv, low_memory=False)
    w = w[w["season_type"] == "REG"].copy()
    w["team"] = norm_team(w["team"])
    return w


def remaining_games(season: int, from_week: int, to_week: int) -> dict[str, int]:
    """Games each NFL team plays in weeks [from_week, to_week]."""
    from leaguewinner.data.extra import load_team_seasons  # noqa: F401  (ensures games cache)
    g = pd.read_parquet(raw_path("nflverse", "games_slim.parquet"))
    g = g[(g["season"] == season) & g["week"].between(from_week, to_week)]
    return g.groupby("team").size().to_dict()


def project_ros(weekly: pd.DataFrame, scoring: dict, recent_n: int = 3, prior_games: float = 2.0) -> pd.DataFrame:
    """Per gsis_id: games, season ppg, recent ppg, projected ppg (shrunk toward a low baseline)."""
    w = weekly.copy()
    w["pts"], unmodelled = score(w, scoring)
    w = w.sort_values("week")
    g = w.groupby("player_id")
    out = pd.DataFrame({
        "games": g["week"].nunique(),
        "season_ppg": g["pts"].mean(),
        "recent_ppg": g["pts"].apply(lambda s: s.tail(recent_n).mean()),
        "last_week_played": g["week"].max(),
        "pos": g["position"].last(),
    })
    raw = 0.5 * out["season_ppg"] + 0.5 * out["recent_ppg"]
    # small samples shrink toward a replacement-ish baseline (40th percentile at the position)
    base = out.groupby("pos")["season_ppg"].transform(lambda s: s.quantile(0.4))
    out["proj_ppg"] = (out["games"] * raw + prior_games * base) / (out["games"] + prior_games)
    out.attrs["unmodelled_scoring"] = unmodelled
    return out.rename_axis("gsis_id").reset_index()


def build_player_table(players_db: dict, scoring: dict, superflex: bool, season: int,
                       from_week: int, to_week: int) -> pd.DataFrame:
    """One row per Sleeper player at QB/RB/WR/TE with dynasty and rest-of-season values."""
    vals, ids = load_dp()
    rows = []
    for pid, p in players_db.items():
        pos = p.get("position")
        if pos not in SKILL:
            continue
        rows.append({
            "sleeper_id": str(pid), "name": p.get("full_name") or f"{p.get('first_name')} {p.get('last_name')}",
            "pos": pos, "team": p.get("team"), "age": p.get("age"), "years_exp": p.get("years_exp"),
            "injury_status": p.get("injury_status"), "status": p.get("status"),
            "gsis_id_sleeper": p.get("gsis_id"), "search_rank": p.get("search_rank"),
        })
    pt = pd.DataFrame(rows)
    pt["team"] = norm_team(pt["team"].fillna("FA"))

    # dynasty values via FantasyPros id -> sleeper id; fall back to name + position
    col = "value_2qb" if superflex else "value_1qb"
    pv = vals[vals["pos"] != "PICK"].copy()
    pv["fp_id"] = pv["fp_id"].astype("Int64").astype(str)
    idmap = ids.dropna(subset=["fantasypros_id"]).drop_duplicates("fantasypros_id")
    pv = pv.merge(idmap[["fantasypros_id", "sleeper_id", "gsis_id"]], left_on="fp_id",
                  right_on="fantasypros_id", how="left")
    by_sleeper = pv.dropna(subset=["sleeper_id"]).drop_duplicates("sleeper_id").set_index("sleeper_id")[col]
    pt["dyn_value"] = pt["sleeper_id"].map(by_sleeper)
    pv["key"] = pv["player"].map(normalize_name) + "|" + pv["pos"]
    by_name = pv.drop_duplicates("key").set_index("key")[col]
    miss = pt["dyn_value"].isna()
    pt.loc[miss, "dyn_value"] = (pt.loc[miss, "name"].map(normalize_name) + "|" + pt.loc[miss, "pos"]).map(by_name)
    pt["dyn_value"] = pt["dyn_value"].fillna(0.0)

    # gsis ids for stats: Sleeper's own field, else the DynastyProcess map
    sl2gsis = ids.dropna(subset=["sleeper_id", "gsis_id"]).drop_duplicates("sleeper_id").set_index("sleeper_id")["gsis_id"]
    pt["gsis_id"] = pt["gsis_id_sleeper"].where(pt["gsis_id_sleeper"].notna(), pt["sleeper_id"].map(sl2gsis))

    weekly = load_season_weekly(season)
    proj = project_ros(weekly, scoring)
    pt = pt.merge(proj.drop(columns="pos"), on="gsis_id", how="left")
    for c in ["games", "season_ppg", "recent_ppg", "proj_ppg"]:
        pt[c] = pt[c].fillna(0.0)

    games_left = remaining_games(season, from_week, to_week)
    pt["games_left"] = pt["team"].map(games_left).fillna(0.0)
    missed = pt["injury_status"].map(MISSED_GAMES).fillna(0.0)
    pt["exp_games"] = (pt["games_left"] - missed).clip(lower=0)
    pt.loc[pt["team"] == "FA", "exp_games"] = 0.0
    pt["ros_points"] = pt["proj_ppg"] * pt["exp_games"]
    pt["missed_2y"] = games_missed_recent(pt, weekly, season)
    pt["future_value"] = pt["dyn_value"] * age_factor(pt["pos"], pt["age"]) * health_factor(
        pt["missed_2y"], pt["injury_status"])
    pt.attrs["unmodelled_scoring"] = proj.attrs.get("unmodelled_scoring", [])
    pt.attrs["last_stats_week"] = int(weekly["week"].max())
    return pt.drop(columns=["gsis_id_sleeper"])


# ----------------------------------------------------------------------------- rebuild lens
# Position age curves for value two seasons out: (peak age, yearly decline after it).
AGE_CURVE = {"RB": (25, 0.12), "WR": (27, 0.08), "TE": (28, 0.08), "QB": (30, 0.05)}


def age_factor(pos: pd.Series, age: pd.Series, horizon: float = 2.0) -> pd.Series:
    """Multiplier on today's dynasty value for what the player is worth ``horizon`` seasons out.
    Past the position's peak, value decays (RBs fastest; QBs also drop faster after 34); before
    it, a small bonus for appreciation, capped at +9%."""
    out = []
    for p, a in zip(pos, age):
        if pd.isna(a) or p not in AGE_CURVE:
            out.append(1.0)
            continue
        peak, decline = AGE_CURVE[p]
        future_age = a + horizon
        if future_age <= peak:
            out.append(min(1.09, 1 + 0.03 * (peak - future_age)))
            continue
        years_past = future_age - max(a, peak)
        f = (1 - decline) ** years_past
        if p == "QB" and future_age > 34:
            f *= 0.85 ** (future_age - max(a, 34))
        out.append(max(0.2, f))
    return pd.Series(out, index=pos.index)


def health_factor(missed_2y: pd.Series, injury_status: pd.Series) -> pd.Series:
    """Discount for recent missed games (2% each, max 30%) and a current IR/Out designation."""
    f = (1 - 0.02 * missed_2y.fillna(0)).clip(lower=0.7)
    now = injury_status.map({"IR": 0.88, "PUP": 0.88, "Out": 0.96, "Doubtful": 0.98, "Sus": 0.97}).fillna(1.0)
    return f * now


def games_missed_recent(pt: pd.DataFrame, weekly_now: pd.DataFrame, season: int) -> pd.Series:
    """Games missed last season plus this season so far, for players already in the league."""
    from leaguewinner.data.stats import load_weekly

    missed = pd.Series(0.0, index=pt.index)
    for yr, wk in [(season - 1, load_weekly([season - 1])), (season, weekly_now)]:
        team_games = wk.groupby("team")["week"].nunique()
        played = wk.groupby("player_id")["week"].nunique()
        in_league = pt["years_exp"].fillna(0) >= (season - yr)
        sched = pt["team"].map(team_games).fillna(17 if yr < season else team_games.median())
        g = pt["gsis_id"].map(played).fillna(0)
        missed += ((sched - g).clip(lower=0) * in_league).fillna(0)
    return missed


# ----------------------------------------------------------------------------- draft picks
ORDINAL = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th"}


def pick_value(vals: pd.DataFrame, season: int, rnd: int, projected_slot: int | None,
               n_teams: int, superflex: bool, upcoming_season: int) -> tuple[str, float]:
    """Consensus value of a future rookie pick. The upcoming draft uses Early/Mid/Late by the
    original owner's projected finish; later years use the generic round value (2 years out:
    the latest listed year, discounted 10%)."""
    col = "value_2qb" if superflex else "value_1qb"
    pv = vals[vals["pos"] == "PICK"].set_index("player")[col]
    years = sorted({int(m.group(1)) for s in pv.index
                    if (m := re.match(r"^(\d{4}) (?:Early |Mid |Late )?\d(?:st|nd|rd|th)$", s))})
    year = season if season in years else max(y for y in years) if years else season
    discount = 0.9 ** max(0, season - year)
    label_round = f"{year} {ORDINAL.get(rnd, str(rnd) + 'th')}"
    if season == upcoming_season and projected_slot is not None and rnd <= 2:
        third = n_teams / 3
        tier = "Early" if projected_slot <= third else ("Mid" if projected_slot <= 2 * third else "Late")
        key = f"{year} {tier} {ORDINAL[rnd]}"
        if key in pv:
            return f"{season} {tier.lower()} {ORDINAL[rnd]}", float(pv[key]) * discount
    if label_round in pv:
        return f"{season} {ORDINAL.get(rnd, str(rnd))}", float(pv[label_round]) * discount
    return f"{season} {ORDINAL.get(rnd, str(rnd))}", 0.0
