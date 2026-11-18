"""Build the (player, season) modelling table.

Every feature for season ``t`` uses only information available before week 1 of ``t``:
ADP (August drafts), stats through season ``t-1``, bio/draft data, and week-1 rosters.
The label uses season ``t`` regular-season PPR totals.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from leaguewinner.config import POSITIONS, TOP_N
from leaguewinner.data.stats import season_totals

FEATURES = [
    # draft market
    "adp", "pos_adp_rank", "adp_std_rel",
    # bio / career
    "age", "exp", "is_rookie", "draft_round", "draft_pick",
    # previous season production and usage
    "p1_games", "p1_ppg", "p1_ppr", "p1_pos_finish", "p1_targets_pg", "p1_carries_pg",
    "p1_attempts_pg", "p1_rush_yds_pg", "p1_target_share", "p1_air_yards_share", "p1_wopr",
    "p1_rush_share", "p1_rec_epa_per_tgt", "p1_rush_epa_per_carry", "p1_pass_epa_per_att",
    "p1_td_per_opp", "p1_ppg_trend", "p1_opp_trend", "p1_ppg_late",
    # longer history
    "p2_ppg", "p2_games", "career_best_ppg",
    # situation
    "changed_team", "team_vacated_tgt_share", "team_vacated_carry_share", "team_qb_changed",
    "n_teammates_ahead", "best_teammate_adp", "teammate_ahead_age",
    # position one-hots
    "is_QB", "is_RB", "is_WR", "is_TE",
]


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
    # best per-game season so far (min 6 games), through and including this season
    feats = feats.sort_values(["gsis_id", "season"])
    qual = feats["ppg"].where(feats["games"] >= 6)
    feats["career_best_ppg"] = qual.groupby(feats["gsis_id"]).cummax()
    feats["career_best_ppg"] = feats.groupby("gsis_id")["career_best_ppg"].ffill()
    return feats


def _team_context(weekly: pd.DataFrame, rosters: dict[int, pd.DataFrame | None]) -> pd.DataFrame:
    """Vacated targets/carries and QB change for each (season, team), from t-1 usage and the
    week-1 roster of t."""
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
            tgt, car = u["targets"].sum(), u["carries"].sum()
            qb = u.sort_values("attempts", ascending=False).iloc[0]
            rows.append(
                {
                    "season": season,
                    "team_t": team,
                    "team_vacated_tgt_share": u.loc[~stayed, "targets"].sum() / tgt if tgt else np.nan,
                    "team_vacated_carry_share": u.loc[~stayed, "carries"].sum() / car if car else np.nan,
                    "team_qb_changed": float(team_of.get(qb["player_id"]) != team),
                }
            )
    return pd.DataFrame(rows)


def label_frame(totals: pd.DataFrame) -> pd.DataFrame:
    """Season PPR total plus the top-12 threshold per (season, position)."""
    thr = (
        totals[totals["position"].isin(POSITIONS)]
        .groupby(["season", "position"])["ppr"]
        .apply(lambda s: s.nlargest(TOP_N).min())
        .rename("top12_threshold")
        .reset_index()
        .rename(columns={"position": "pos"})
    )
    return thr


def build_dataset(
    adp: pd.DataFrame,
    weekly: pd.DataFrame,
    players: pd.DataFrame,
    rosters: dict[int, pd.DataFrame | None],
    label_seasons: set[int] | None = None,
) -> pd.DataFrame:
    """Join ADP rows (with ``gsis_id``) to features and labels.

    ``label_seasons``: seasons whose outcome is known (have full stats). Others get NaN labels.
    """
    totals = season_totals(weekly)
    label_seasons = label_seasons or set(totals["season"].unique())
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
    # career best through t-1: last available value strictly before t
    cb = pf[["gsis_id", "season", "career_best_ppg"]].sort_values("season")
    df = df.sort_values("season")
    df = pd.merge_asof(
        df.assign(_s=df["season"] - 1).sort_values("_s"),
        cb.rename(columns={"season": "_s"}).sort_values("_s"),
        on="_s", by="gsis_id", direction="backward",
    ).drop(columns="_s")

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

    # team at season t (week-1 roster), falling back to the latest known team for future seasons
    team_t = pd.Series(np.nan, index=df.index, dtype=object)
    # on_roster_t: False for stale ADP listings of retired/unsigned players (e.g. Tom Brady in
    # 2023 drafts); NaN when the season's rosters are not published yet.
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

    # same-team, same-position competition as priced by the draft market
    df = df.sort_values(["season", "adp"]).reset_index(drop=True)
    n_ahead, best_adp, ahead_age = [], [], []
    for (season, team, pos), grp in df.groupby(["season", "team_t", "pos"], dropna=False, sort=False):
        for i, row in grp.iterrows():
            ahead = grp[grp["adp"] < row["adp"]] if pd.notna(team) else grp.iloc[0:0]
            n_ahead.append((i, len(ahead)))
            best_adp.append((i, ahead["adp"].min() if len(ahead) else 400.0))
            ahead_age.append((i, ahead.iloc[0]["age"] if len(ahead) else np.nan))
    for col, vals in [("n_teammates_ahead", n_ahead), ("best_teammate_adp", best_adp),
                      ("teammate_ahead_age", ahead_age)]:
        df[col] = pd.Series(dict(vals))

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
    df["league_winner"] = np.where(known, (df["ppr_t"] >= df["top12_threshold"]).astype(float), np.nan)
    pos_totals = totals[totals["position"].isin(POSITIONS)]
    df["finish_rank_t"] = [
        1 + int((pos_totals[(pos_totals["season"] == s) & (pos_totals["position"] == p)]["ppr"] > v).sum())
        if k else np.nan
        for s, p, v, k in zip(df["season"], df["pos"], df["ppr_t"], known)
    ]
    return df
