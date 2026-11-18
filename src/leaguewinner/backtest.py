"""Walk-forward backtest: for each season Y, train on seasons < Y and score season Y's drafts."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss

from leaguewinner.config import MAX_POS_ADP_RANK, MIN_POS_ADP_RANK
from leaguewinner.model import LeagueWinnerModel

SCORE_COLS = {
    "model": "p_model",
    "logit": "p_logit",
    "gbm": "p_gbm",
    "reg (pts over slot)": "p_reg",
    "adp_order": "score_adp",
    "prev_ppg": "score_prev_ppg",
    "random": "score_random",
}
TIERS = [(24, 36), (37, 48), (49, 60)]


def in_band(df: pd.DataFrame, lo: int, hi: int) -> pd.Series:
    """Rows within a positional-ADP band, excluding stale listings of players who were not on
    any early-season NFL roster that season."""
    return df["pos_adp_rank"].between(lo, hi) & (df["on_roster_t"] != 0)


def walk_forward(
    df: pd.DataFrame, test_seasons: list[int], seed: int = 0, tune: bool = True
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Out-of-sample scores for every rostered player in each test season.

    Returns (predictions [all ranks, with ``in_eval_band``], averaged feature importance,
    chosen hyperparameters per season).
    """
    preds, imps, chosen = [], [], []
    rng = np.random.default_rng(seed)
    for season in test_seasons:
        train = df[(df["season"] < season) & df["league_winner"].notna()]
        test = df[(df["season"] == season) & (df["on_roster_t"] != 0)].copy()
        model = LeagueWinnerModel(tune=tune).fit(train)
        test = test.join(model.predict_components(test))
        imps.append(model.feature_importance().assign(season=season))
        chosen.append({"season": season, "ensemble": "+".join(model.ensemble),
                       **{k: str(v) for k, v in model.params.items()}})
        preds.append(test)
    out = pd.concat(preds)
    out["in_eval_band"] = in_band(out, MIN_POS_ADP_RANK, MAX_POS_ADP_RANK)
    out = add_baseline_scores(out, rng)
    imp = (pd.concat(imps).groupby("feature")[["clf_gain_share", "reg_gain_share", "logit_coef_std"]]
           .mean().sort_values("clf_gain_share", ascending=False))
    return out, imp, pd.DataFrame(chosen)


def add_baseline_scores(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    df = df.copy()
    df["score_adp"] = -df["adp"]  # "trust the market": earlier ADP is better
    med = df.groupby(["season", "pos"])["p1_ppg"].transform("median")
    df["score_prev_ppg"] = df["p1_ppg"].fillna(med)
    df["score_random"] = rng.random(len(df))
    return df


def eval_band(preds: pd.DataFrame) -> pd.DataFrame:
    return preds[preds["in_eval_band"]] if "in_eval_band" in preds else preds


def hits_at_k(preds: pd.DataFrame, score: str, k: int, by=("season", "pos")) -> pd.DataFrame:
    """League winners among the top-k scored candidates in each group.

    For the random baseline this returns the exact expectation (k * winners / candidates)
    rather than one noisy draw."""
    if score == "score_random":
        g = preds.groupby(list(by))
        n = g["league_winner"].size()
        kk = np.minimum(k, n)
        return pd.DataFrame({
            "hits": kk * g["league_winner"].sum() / n,
            "picks": kk,
            "ppr": kk * g["ppr_t"].mean(),
        }).reset_index()
    top = preds.sort_values(score, ascending=False).groupby(list(by)).head(k)
    return (
        top.groupby(list(by))
        .agg(hits=("league_winner", "sum"), picks=("league_winner", "count"), ppr=("ppr_t", "sum"))
        .reset_index()
    )


def _group_ap(preds: pd.DataFrame, col: str) -> np.ndarray:
    if col == "score_random":  # expected AP of a random ranking: average many shuffles
        rng = np.random.default_rng(0)
        out = []
        for _, g in preds.groupby(["season", "pos"]):
            if g["league_winner"].sum() > 0:
                y = g["league_winner"].to_numpy()
                out.append(np.mean([average_precision_score(y, rng.random(len(y))) for _ in range(200)]))
        return np.array(out)
    return np.array([
        average_precision_score(g["league_winner"], g[col])
        for _, g in preds.groupby(["season", "pos"]) if g["league_winner"].sum() > 0
    ])


def summarize(preds: pd.DataFrame, ks=(1, 3, 5), n_boot: int = 2000, seed: int = 0) -> pd.DataFrame:
    """Pooled metrics per method on the evaluation band, with paired bootstrap CIs (resampling
    season-position groups) for the difference versus the ADP-order baseline."""
    preds = eval_band(preds)
    rng = np.random.default_rng(seed)
    groups = preds[["season", "pos"]].drop_duplicates().sort_values(["season", "pos"])
    base_rate = preds["league_winner"].mean()
    per_group = {(n, k): hits_at_k(preds, c, k).merge(groups, on=["season", "pos"])
                 for n, c in SCORE_COLS.items() for k in ks}
    ap_adp = _group_ap(preds, SCORE_COLS["adp_order"])
    rows = []
    for name, col in SCORE_COLS.items():
        row = {"method": name, "base_rate": base_rate}
        ap = _group_ap(preds, col)
        row["mean_avg_precision"] = float(ap.mean())
        if name != "adp_order":
            d = ap - ap_adp
            boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(n_boot)]
            row["avg_precision_vs_adp"] = float(d.mean())
            row["avg_precision_vs_adp_ci95"] = (
                f"[{np.percentile(boots, 2.5):+.3f}, {np.percentile(boots, 97.5):+.3f}]")
        if col.startswith("p_"):
            row["brier"] = brier_score_loss(preds["league_winner"], preds[col])
        for k in ks:
            g = per_group[(name, k)]
            row[f"hits@{k}"] = round(float(g["hits"].sum()), 1)
            row[f"picks@{k}"] = int(g["picks"].sum())
            row[f"precision@{k}"] = g["hits"].sum() / g["picks"].sum()
            row[f"ppr_per_pick@{k}"] = g["ppr"].sum() / g["picks"].sum()
            if name != "adp_order":
                diff = g["hits"].to_numpy() - per_group[("adp_order", k)]["hits"].to_numpy()
                boots = [diff[rng.integers(0, len(diff), len(diff))].sum() for _ in range(n_boot)]
                row[f"hits@{k}_vs_adp"] = round(float(diff.sum()), 1)
                row[f"hits@{k}_vs_adp_ci95"] = (
                    f"[{np.percentile(boots, 2.5):.0f}, {np.percentile(boots, 97.5):.0f}]")
        rows.append(row)
    return pd.DataFrame(rows)


def tier_eval(preds: pd.DataFrame, n_boot: int = 2000, seed: int = 0) -> pd.DataFrame:
    """Equal-cost comparison: within each ADP tier (e.g. RB24-36) every method takes ONE player,
    so no method can win by simply preferring earlier (pricier) or later (cheaper) picks."""
    preds = eval_band(preds)
    rng = np.random.default_rng(seed)
    rows = []
    hits = {}
    for lo, hi in TIERS:
        t = preds[preds["pos_adp_rank"].between(lo, hi)]
        for name, col in SCORE_COLS.items():
            h = hits_at_k(t, col, 1).sort_values(["season", "pos"])
            hits[(name, lo)] = h
            rows.append({"tier": f"{lo}-{hi}", "method": name, "hits": round(float(h["hits"].sum()), 1),
                         "picks": int(h["picks"].sum()), "ppr_per_pick": h["ppr"].mean(),
                         "league_winners_in_tier": int(t["league_winner"].sum())})
    out = pd.DataFrame(rows)
    # pooled across tiers, with CI vs ADP order
    total = []
    for name in SCORE_COLS:
        diff = np.concatenate([hits[(name, lo)]["hits"].to_numpy() - hits[("adp_order", lo)]["hits"].to_numpy()
                               for lo, _ in TIERS])
        boots = [diff[rng.integers(0, len(diff), len(diff))].sum() for _ in range(n_boot)]
        total.append({"tier": "all", "method": name,
                      "hits": round(float(sum(hits[(name, lo)]["hits"].sum() for lo, _ in TIERS)), 1),
                      "picks": int(sum(hits[(name, lo)]["picks"].sum() for lo, _ in TIERS)),
                      "ppr_per_pick": float(np.mean([hits[(name, lo)]["ppr"].mean() for lo, _ in TIERS])),
                      "hits_vs_adp": round(float(diff.sum()), 1),
                      "hits_vs_adp_ci95": f"[{np.percentile(boots, 2.5):.0f}, {np.percentile(boots, 97.5):.0f}]"})
    return pd.concat([out, pd.DataFrame(total)], ignore_index=True)


def by_season(preds: pd.DataFrame, k: int = 3) -> pd.DataFrame:
    """Hits@k per season (summed over positions) for each method."""
    preds = eval_band(preds)
    out = None
    for name, col in SCORE_COLS.items():
        h = hits_at_k(preds, col, k).groupby("season")["hits"].sum().rename(name)
        out = h.to_frame() if out is None else out.join(h)
    out["league_winners_in_band"] = preds.groupby("season")["league_winner"].sum()
    return out.reset_index()


def calibration_table(preds: pd.DataFrame, col: str = "p_model", bins: int = 8) -> pd.DataFrame:
    preds = eval_band(preds)
    q = pd.qcut(preds[col], bins, duplicates="drop")
    return (
        preds.groupby(q, observed=True)
        .agg(n=("league_winner", "size"), predicted=(col, "mean"), actual=("league_winner", "mean"))
        .reset_index(drop=True)
    )
