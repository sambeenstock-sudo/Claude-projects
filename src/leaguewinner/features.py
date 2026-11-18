"""Build the (player, season) modelling table.

Every feature for season ``t`` uses only information available before week 1 of ``t``:
ADP (August drafts), stats through season ``t-1``, bio/draft/combine/college data, early-season
rosters, the week-1 depth chart, week-1 Vegas lines and the week-1 head coach.
The labels use season ``t`` regular-season PPR totals.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from leaguewinner.config import POSITIONS, TOP_N
from leaguewinner.data.stats import season_totals

FEATURES = [
    # draft market
    "adp", "pos_adp_rank", "adp_std_rel",
    # bio / career
    "age", "exp", "is_rookie", "draft_round", "draft_pick",
    # athletic + college profile (college fields only for players in their first 3 seasons)
    "weight", "height_in", "forty", "speed_score", "vertical_jump", "broad_jump",
    "college_final_dominator", "college_best_dominator", "college_final_rec_share",
    "college_final_age",
    # previous season production and usage
    "p1_games", "p1_ppg", "p1_ppr", "p1_pos_finish", "p1_targets_pg", "p1_carries_pg",
    "p1_attempts_pg", "p1_rush_yds_pg", "p1_target_share", "p1_air_yards_share", "p1_wopr",
    "p1_rush_share", "p1_rec_epa_per_tgt", "p1_rush_epa_per_carry", "p1_pass_epa_per_att",
    "p1_td_per_opp", "p1_ppg_trend", "p1_opp_trend", "p1_ppg_late", "p1_snap_pct",
    # longer history
    "p2_ppg", "p2_games", "career_best_ppg",
    # situation
    "changed_team", "team_vacated_tgt_share", "team_vacated_carry_share", "team_qb_changed",
    "team_pass_rate_p1", "team_implied_pts_wk1", "hc_changed", "depth_rank_t",
    # competition and injury upside: the same-position teammate drafted just ahead
    "n_teammates_ahead", "best_teammate_adp", "adp_gap_to_teammate", "teammate_ahead_age",
    "teammate_ahead_missed_2y", "teammate_ahead_p1_ppg",
    # position one-hots
    "is_QB", "is_RB", "is_WR", "is_TE",
]


@dataclass
class Extras:
    """Optional context tables (see leaguewinner.data.extra)."""

    depth: dict[int, pd.DataFrame | None] = field(default_factory=dict)
    snaps: pd.DataFrame | None = None
    team_seasons: pd.DataFrame | None = None
    combine: pd.DataFrame | None = None
    college: pd.DataFrame | None = None


def _safe_div(a, b):
    return a / b.where(b > 0)


def player_season_features(totals: pd.DataFrame) -> pd.DataFrame:
    """Per (player, season) stats that become 'previous season' features for season+1."""
    t = totals.copy()
    g = t["games"]
    opp = t["targets"] + t["carries"]
    t["pos_finish"] = t.groupby(["season", "position"])["ppr"].rank(ascending=False, method="min")
    feats = pd.DataFrame(
        {
            "gsis_id": t["player_id"],
            "season": t["season"],
            "team": t["team"],
            "games": g,
            "ppg": t["ppg"],
            "ppr": t["ppr"],
            "pos_finish": t["pos_finish"],
            "targets_pg": _safe_div(t["targets"], g),
            "carries_pg": _safe_div(t["carries"], g),
            "attempts_pg": _safe_div(t["attempts"], g),
            "rush_yds_pg": _safe_div(t["rushing_yards"], g),
            "target_share": t["target_share"],
            "air_yards_share": t["air_yards_share"],
            "wopr": t["wopr"],
            "rush_share": t["rush_share"],
            "rec_epa_per_tgt": _safe_div(t["receiving_epa"], t["targets"]),
            "rush_epa_per_carry": _safe_div(t["rushing_epa"], t["carries"]),
            "pass_epa_per_att": _safe_div(t["passing_epa"], t["attempts"]),
            "td_per_opp": _safe_div(t["rushing_tds"] + t["receiving_tds"], opp),
            "ppg_trend": t["ppg_late"] - t["ppg_early"],
            "opp_trend": t["opp_pg_late"] - t["opp_pg_early"],
            "ppg_late": t["ppg_late"],
        }
    )
    feats = feats.sort_values(["gsis_id", "season"])
    qual = feats["ppg"].where(feats["games"] >= 6)
    feats["career_best_ppg"] = qual.groupby(feats["gsis_id"]).cummax()
    feats["career_best_ppg"] = feats.groupby("gsis_id")["career_best_ppg"].ffill()
    return feats


def _team_context(weekly: pd.DataFrame, rosters: dict[int, pd.DataFrame | None]) -> pd.DataFrame:
    """Per (season t, team): vacated targets/carries, QB change, and t-1 pass rate."""
    rows = []
    usage = (
        weekly.groupby(["season", "team", "player_id"])[["targets", "carries", "attempts"]]
        .sum()
        .reset_index()
    )
    for season, roster in rosters.items():
        if roster is None:
            continue
        team_of = dict(zip(roster["gsis_id"], roster["team"]))
        prev = usage[usage["season"] == season - 1]
        for team, u in prev.groupby("team"):
            stayed = u["player_id"].map(team_of) == team
            tgt, car, att = u["targets"].sum(), u["carries"].sum(), u["attempts"].sum()
            qb = u.sort_values("attempts", ascending=False).iloc[0]
            rows.append(
                {
                    "season": season,
                    "team_t": team,
                    "team_vacated_tgt_share": u.loc[~stayed, "targets"].sum() / tgt if tgt else np.nan,
                    "team_vacated_carry_share": u.loc[~stayed, "carries"].sum() / car if car else np.nan,
                    "team_qb_changed": float(team_of.get(qb["player_id"]) != team),
                    "team_pass_rate_p1": att / (att + car) if att + car else np.nan,
                }
            )
    return pd.DataFrame(rows)


def label_frame(totals: pd.DataFrame) -> pd.DataFrame:
    """Top-12 threshold per (season, position)."""
    return (
        totals[totals["position"].isin(POSITIONS)]
        .groupby(["season", "position"])["ppr"]
        .apply(lambda s: s.nlargest(TOP_N).min())
        .rename("top12_threshold")
        .reset_index()
        .rename(columns={"position": "pos"})
    )


def _add_teammate_features(df: pd.DataFrame, totals: pd.DataFrame) -> pd.DataFrame:
    """Same-team, same-position players drafted ahead (as priced by ADP), and how fragile the
    nearest one ahead is: the injury/contingency upside that produces many league winners."""
    sched = np.where(totals["season"] >= 2021, 17, 16)
    missed = pd.Series((sched - totals["games"]).clip(lower=0).to_numpy(),
                       index=pd.MultiIndex.from_arrays([totals["player_id"], totals["season"]]))
    ppg = pd.Series(totals["ppg"].to_numpy(),
                    index=pd.MultiIndex.from_arrays([totals["player_id"], totals["season"]]))

    def lookup(series, gid, season):
        return series.get((gid, season), np.nan)

    df = df.sort_values(["season", "adp"]).reset_index(drop=True)
    cols = {c: pd.Series(np.nan, index=df.index) for c in [
        "n_teammates_ahead", "best_teammate_adp", "adp_gap_to_teammate", "teammate_ahead_age",
        "teammate_ahead_missed_2y", "teammate_ahead_p1_ppg"]}
    for (season, team, pos), grp in df.groupby(["season", "team_t", "pos"], dropna=False, sort=False):
        for i, row in grp.iterrows():
            ahead = grp[grp["adp"] < row["adp"]] if pd.notna(team) else grp.iloc[0:0]
            cols["n_teammates_ahead"][i] = len(ahead)
            if len(ahead) == 0:
                cols["best_teammate_adp"][i] = 400.0
                continue
            # the teammate immediately ahead is the one whose role this player inherits first
            nearest = ahead.iloc[-1]
            cols["best_teammate_adp"][i] = ahead["adp"].min()
            cols["adp_gap_to_teammate"][i] = row["adp"] - nearest["adp"]
            cols["teammate_ahead_age"][i] = nearest["age"]
            m1, m2 = lookup(missed, nearest["gsis_id"], season - 1), lookup(missed, nearest["gsis_id"], season - 2)
            cols["teammate_ahead_missed_2y"][i] = np.nansum([m1, m2]) if not (np.isnan(m1) and np.isnan(m2)) else np.nan
            cols["teammate_ahead_p1_ppg"][i] = lookup(ppg, nearest["gsis_id"], season - 1)
    for c, s in cols.items():
        df[c] = s
    return df


def build_dataset(
    adp: pd.DataFrame,
    weekly: pd.DataFrame,
    players: pd.DataFrame,
    rosters: dict[int, pd.DataFrame | None],
    label_seasons: set[int] | None = None,
    extras: Extras | None = None,
) -> pd.DataFrame:
    """Join ADP rows (with ``gsis_id``) to features and labels.

    ``label_seasons``: seasons whose outcome is known (have full stats). Others get NaN labels.
    """
    extras = extras or Extras()
    totals = season_totals(weekly)
    label_seasons = label_seasons if label_seasons is not None else set(totals["season"].unique())
    pf = player_season_features(totals)

    df = adp[adp["pos"].isin(POSITIONS) & adp["gsis_id"].notna()].copy()

    # previous-season and two-seasons-ago features
    p1 = pf.drop(columns=["career_best_ppg"]).rename(
        columns={c: f"p1_{c}" for c in pf.columns if c not in ("gsis_id", "season")}
    )
    p1["season"] += 1
    df = df.merge(p1, on=["gsis_id", "season"], how="left")
    p2 = pf[["gsis_id", "season", "ppg", "games"]].rename(columns={"ppg": "p2_ppg", "games": "p2_games"})
    p2["season"] += 2
    df = df.merge(p2, on=["gsis_id", "season"], how="left")
    cb = pf[["gsis_id", "season", "career_best_ppg"]].sort_values("season")
    df = pd.merge_asof(
        df.assign(_s=df["season"] - 1).sort_values("_s"),
        cb.rename(columns={"season": "_s"}).sort_values("_s"),
        on="_s", by="gsis_id", direction="backward",
    ).drop(columns="_s")
    if extras.snaps is not None:
        sn = extras.snaps[["gsis_id", "season", "snap_pct"]].rename(columns={"snap_pct": "p1_snap_pct"})
        df = df.merge(sn.assign(season=sn["season"] + 1), on=["gsis_id", "season"], how="left")
    else:
        df["p1_snap_pct"] = np.nan

    # bio
    pl = players.drop_duplicates("gsis_id").set_index("gsis_id")
    birth = pd.to_datetime(df["gsis_id"].map(pl["birth_date"]), errors="coerce")
    season_start = pd.to_datetime(df["season"].astype(str) + "-09-01")
    df["age"] = (season_start - birth).dt.days / 365.25
    first = df["gsis_id"].map(pl["rookie_season"]).fillna(df["gsis_id"].map(pl["draft_year"]))
    first_stats = totals.groupby("player_id")["season"].min()
    first = first.fillna(df["gsis_id"].map(first_stats)).fillna(df["season"])
    df["exp"] = (df["season"] - first).clip(lower=0)
    df["is_rookie"] = (df["exp"] == 0).astype(float)
    df["draft_round"] = df["gsis_id"].map(pl["draft_round"]).fillna(8)
    df["draft_pick"] = df["gsis_id"].map(pl["draft_pick"]).fillna(262)
    df["adp_std_rel"] = df["adp_std"] / df["adp"]

    # athletic + college profile
    comb_cols = ["weight", "height_in", "forty", "speed_score", "vertical_jump", "broad_jump"]
    if extras.combine is not None:
        df = df.merge(extras.combine, on="gsis_id", how="left")
    else:
        df[comb_cols] = np.nan
    col_cols = ["college_final_dominator", "college_best_dominator", "college_final_rec_share"]
    if extras.college is not None and len(extras.college):
        df = df.merge(extras.college, on="gsis_id", how="left")
        dec1 = pd.to_datetime(df["college_final_season"].astype("Int64").astype(str) + "-12-01", errors="coerce")
        birth_now = pd.to_datetime(df["gsis_id"].map(pl["birth_date"]), errors="coerce")
        df["college_final_age"] = (dec1 - birth_now).dt.days / 365.25
        df = df.drop(columns="college_final_season")
    else:
        df[col_cols + ["college_final_age"]] = np.nan
    late_career = df["exp"] > 2
    df.loc[late_career, col_cols + ["college_final_age"]] = np.nan

    # team at season t (early-season roster), falling back to the latest known team
    team_t = pd.Series(np.nan, index=df.index, dtype=object)
    df["on_roster_t"] = np.nan
    for season, roster in rosters.items():
        if roster is None:
            continue
        m = df["season"] == season
        team_t[m] = df.loc[m, "gsis_id"].map(dict(zip(roster["gsis_id"], roster["team"])))
        df.loc[m, "on_roster_t"] = team_t[m].notna().astype(float)
    df["team_t"] = team_t.fillna(df["gsis_id"].map(pl["latest_team"]))
    df["changed_team"] = np.where(
        df["p1_team"].isna() | df["team_t"].isna(), np.nan, (df["p1_team"] != df["team_t"]).astype(float)
    )
    df = df.merge(_team_context(weekly, rosters), on=["season", "team_t"], how="left")

    # week-1 depth chart rank
    df["depth_rank_t"] = np.nan
    for season, depth in extras.depth.items():
        if depth is None:
            continue
        m = df["season"] == season
        df.loc[m, "depth_rank_t"] = df.loc[m, "gsis_id"].map(dict(zip(depth["gsis_id"], depth["depth_rank"])))

    # Vegas week-1 implied points and head-coach change
    if extras.team_seasons is not None:
        ts = extras.team_seasons
        cur = ts.rename(columns={"team": "team_t"})
        prev = ts.assign(season=ts["season"] + 1).rename(
            columns={"team": "team_t", "head_coach": "head_coach_prev"})[["season", "team_t", "head_coach_prev"]]
        df = df.merge(cur, on=["season", "team_t"], how="left").merge(prev, on=["season", "team_t"], how="left")
        df["hc_changed"] = np.where(
            df["head_coach"].isna() | df["head_coach_prev"].isna(), np.nan,
            (df["head_coach"] != df["head_coach_prev"]).astype(float))
        df = df.drop(columns=["head_coach", "head_coach_prev"])
    else:
        df["team_implied_pts_wk1"] = np.nan
        df["hc_changed"] = np.nan

    df = _add_teammate_features(df, totals)

    for p in POSITIONS:
        df[f"is_{p}"] = (df["pos"] == p).astype(float)

    # labels
    cur = totals[["player_id", "season", "ppr", "games"]].rename(
        columns={"player_id": "gsis_id", "ppr": "ppr_t", "games": "games_t"}
    )
    df = df.merge(cur, on=["gsis_id", "season"], how="left")
    df = df.merge(label_frame(totals), on=["season", "pos"], how="left")
    known = df["season"].isin(label_seasons)
    df.loc[known, "ppr_t"] = df.loc[known, "ppr_t"].fillna(0.0)
    df.loc[~known, ["ppr_t", "top12_threshold"]] = np.nan
    df["league_winner"] = np.where(known, (df["ppr_t"] >= df["top12_threshold"]).astype(float), np.nan)
    pos_totals = totals[totals["position"].isin(POSITIONS)]
    df["finish_rank_t"] = [
        1 + int((pos_totals[(pos_totals["season"] == s) & (pos_totals["position"] == p)]["ppr"] > v).sum())
        if k else np.nan
        for s, p, v, k in zip(df["season"], df["pos"], df["ppr_t"], known)
    ]
    return df
