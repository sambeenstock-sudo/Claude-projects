"""Walk-forward backtest: for each season Y, train on seasons < Y and score season Y's drafts."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss

from leaguewinner.config import (
    MAX_POS_ADP_RANK, MIN_POS_ADP_RANK, TRAIN_MAX_POS_ADP_RANK, TRAIN_MIN_POS_ADP_RANK,
)
from leaguewinner.model import LeagueWinnerModel

SCORE_COLS = {
    "model": "p_model",
    "logit": "p_logit",
    "gbm": "p_gbm",
    "adp_order": "score_adp",
    "prev_ppg": "score_prev_ppg",
    "random": "score_random",
}


def in_band(df: pd.DataFrame, lo: int, hi: int) -> pd.Series:
    """Rows within a positional-ADP band, excluding stale listings of players who were not on
    any week-1 NFL roster that season."""
    return df["pos_adp_rank"].between(lo, hi) & (df["on_roster_t"] != 0)


def walk_forward(df: pd.DataFrame, test_seasons: list[int], seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (out-of-sample predictions for the evaluation band, averaged importances)."""
    preds, imps = [], []
    rng = np.random.default_rng(seed)
    for season in test_seasons:
        train = df[(df["season"] < season) & in_band(df, TRAIN_MIN_POS_ADP_RANK, TRAIN_MAX_POS_ADP_RANK)]
        train = train[train["league_winner"].notna()]
        test = df[(df["season"] == season) & in_band(df, MIN_POS_ADP_RANK, MAX_POS_ADP_RANK)].copy()
        model = LeagueWinnerModel().fit(train, train["league_winner"])
        test = test.join(model.predict_components(test))
        imps.append(model.feature_importance().assign(season=season))
        preds.append(test)
    out = pd.concat(preds)
    out = add_baseline_scores(out, rng)
    imp = pd.concat(imps).groupby("feature")[["gbm_gain_share", "logit_coef_std"]].mean()
    return out, imp.sort_values("gbm_gain_share", ascending=False)


def add_baseline_scores(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    df = df.copy()
    # "trust the market": earlier ADP is better
    df["score_adp"] = -df["adp"]
    # naive production: last season's PPR/game (rookies/no history -> position-season median)
    med = df.groupby(["season", "pos"])["p1_ppg"].transform("median")
    df["score_prev_ppg"] = df["p1_ppg"].fillna(med)
    df["score_random"] = rng.random(len(df))
    return df


def hits_at_k(preds: pd.DataFrame, score: str, k: int, by=("season", "pos")) -> pd.DataFrame:
    """Number of league winners among the top-k scored candidates in each group."""
    top = preds.sort_values(score, ascending=False).groupby(list(by)).head(k)
    return (
        top.groupby(list(by))
        .agg(hits=("league_winner", "sum"), picks=("league_winner", "count"), ppr=("ppr_t", "sum"))
        .reset_index()
    )


def summarize(preds: pd.DataFrame, ks=(3, 5), n_boot: int = 2000, seed: int = 0) -> pd.DataFrame:
    """Pooled metrics per method, with a paired bootstrap CI (over season-position groups)
    for the hit difference versus the ADP-order baseline."""
    rng = np.random.default_rng(seed)
    rows = []
    groups = preds[["season", "pos"]].drop_duplicates().reset_index(drop=True)
    base_rate = preds["league_winner"].mean()
    per_group = {}
    for name, col in SCORE_COLS.items():
        for k in ks:
            per_group[(name, k)] = hits_at_k(preds, col, k).merge(groups, on=["season", "pos"])
    ap_adp = np.array([
        average_precision_score(g["league_winner"], g[SCORE_COLS["adp_order"]])
        for _, g in preds.groupby(["season", "pos"])
        if g["league_winner"].sum() > 0
    ])
    for name, col in SCORE_COLS.items():
        row = {"method": name, "base_rate": base_rate}
        ap = np.array([
            average_precision_score(g["league_winner"], g[col])
            for _, g in preds.groupby(["season", "pos"])
            if g["league_winner"].sum() > 0
        ])
        row["mean_avg_precision"] = float(np.mean(ap))
        if name != "adp_order":
            ap_diff = ap - ap_adp
            boots = [ap_diff[rng.integers(0, len(ap_diff), len(ap_diff))].mean() for _ in range(n_boot)]
            row["avg_precision_vs_adp"] = float(ap_diff.mean())
            row["avg_precision_vs_adp_ci95"] = (
                f"[{np.percentile(boots, 2.5):+.3f}, {np.percentile(boots, 97.5):+.3f}]"
            )
        if col.startswith("p_"):
            row["brier"] = brier_score_loss(preds["league_winner"], preds[col])
        for k in ks:
            g = per_group[(name, k)]
            row[f"hits@{k}"] = int(g["hits"].sum())
            row[f"picks@{k}"] = int(g["picks"].sum())
            row[f"precision@{k}"] = g["hits"].sum() / g["picks"].sum()
            row[f"lift@{k}"] = row[f"precision@{k}"] / base_rate
            row[f"ppr_per_pick@{k}"] = g["ppr"].sum() / g["picks"].sum()
            if name != "adp_order":
                diff = g["hits"].to_numpy() - per_group[("adp_order", k)]["hits"].to_numpy()
                boots = [diff[rng.integers(0, len(diff), len(diff))].sum() for _ in range(n_boot)]
                row[f"hits@{k}_vs_adp"] = int(diff.sum())
                row[f"hits@{k}_vs_adp_ci95"] = (
                    f"[{np.percentile(boots, 2.5):.0f}, {np.percentile(boots, 97.5):.0f}]"
                )
        rows.append(row)
    return pd.DataFrame(rows)


def by_season(preds: pd.DataFrame, k: int = 5) -> pd.DataFrame:
    """Hits@k per season (summed over positions) for each method."""
    out = None
    for name, col in SCORE_COLS.items():
        h = hits_at_k(preds, col, k).groupby("season")["hits"].sum().rename(name)
        out = h.to_frame() if out is None else out.join(h)
    out["league_winners_in_band"] = preds.groupby("season")["league_winner"].sum()
    return out.reset_index()


def calibration_table(preds: pd.DataFrame, col: str = "p_model", bins: int = 8) -> pd.DataFrame:
    q = pd.qcut(preds[col], bins, duplicates="drop")
    return (
        preds.groupby(q, observed=True)
        .agg(n=("league_winner", "size"), predicted=(col, "mean"), actual=("league_winner", "mean"))
        .reset_index(drop=True)
    )
