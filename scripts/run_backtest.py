"""Walk-forward backtest on historical drafts. Writes CSVs, a chart and BACKTEST.md to reports/.

Usage: python scripts/run_backtest.py [--first-test-season 2017] [--refresh]
"""
from __future__ import annotations

import argparse
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from leaguewinner.backtest import (  # noqa: E402
    SCORE_COLS, by_season, calibration_table, hits_at_k, summarize, walk_forward,
)
from leaguewinner.config import ADP_YEARS, MAX_POS_ADP_RANK, MIN_POS_ADP_RANK, REPORTS_DIR, TOP_N  # noqa: E402
from leaguewinner.pipeline import build_historical_dataset  # noqa: E402

warnings.filterwarnings("ignore", category=UserWarning)

PICK_COLS = ["season", "pos", "adp_name", "team_t", "adp", "pos_adp_rank", "p_model",
             "finish_rank_t", "ppr_t", "league_winner"]


def precision_curve(preds: pd.DataFrame, max_k: int = 10) -> pd.DataFrame:
    rows = []
    for name, col in SCORE_COLS.items():
        if name in ("logit", "gbm"):
            continue
        for k in range(1, max_k + 1):
            h = hits_at_k(preds, col, k)
            rows.append({"method": name, "k": k, "precision": h["hits"].sum() / h["picks"].sum()})
    return pd.DataFrame(rows)


def plot_curve(curve: pd.DataFrame, base_rate: float, path) -> None:
    styles = {
        "model": dict(color="#2563eb", lw=2.5, marker="o"),
        "adp_order": dict(color="#64748b", lw=2, marker="s"),
        "prev_ppg": dict(color="#d97706", lw=1.5, ls="--"),
        "random": dict(color="#94a3b8", lw=1.5, ls=":"),
    }
    fig, ax = plt.subplots(figsize=(8, 5))
    for name, g in curve.groupby("method"):
        ax.plot(g["k"], g["precision"], label=name, **styles.get(name, {}))
    ax.axhline(base_rate, color="#94a3b8", lw=1, ls="-.", label="base rate")
    ax.set_xlabel("Top-k candidates per position per season")
    ax.set_ylabel(f"Share that finished top {TOP_N}")
    ax.set_title(
        f"Late picks (pos. ADP {MIN_POS_ADP_RANK}-{MAX_POS_ADP_RANK}) that became league winners\n"
        "walk-forward, out-of-sample"
    )
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--first-test-season", type=int, default=2017)
    ap.add_argument("--refresh", action="store_true", help="rebuild the cached dataset")
    args = ap.parse_args()

    df = build_historical_dataset(refresh=args.refresh)
    test_seasons = [s for s in ADP_YEARS if s >= args.first_test_season]
    preds, importance = walk_forward(df, test_seasons)

    REPORTS_DIR.mkdir(exist_ok=True)
    summary = summarize(preds)
    seasons = by_season(preds, k=3)
    calib = calibration_table(preds)
    curve = precision_curve(preds)
    picks = (
        preds.sort_values("p_model", ascending=False).groupby(["season", "pos"]).head(3)
        .sort_values(["season", "pos", "p_model"], ascending=[True, True, False])[PICK_COLS]
    )
    missed = preds[preds["league_winner"] == 1].copy()
    missed["model_rank_in_pos"] = (
        preds.groupby(["season", "pos"])["p_model"].rank(ascending=False).loc[missed.index]
    )
    missed = missed[PICK_COLS + ["model_rank_in_pos"]].sort_values(["season", "pos"])

    summary.to_csv(REPORTS_DIR / "backtest_summary.csv", index=False)
    seasons.to_csv(REPORTS_DIR / "backtest_by_season.csv", index=False)
    calib.to_csv(REPORTS_DIR / "calibration.csv", index=False)
    importance.to_csv(REPORTS_DIR / "feature_importance.csv")
    picks.to_csv(REPORTS_DIR / "model_top3_picks_by_season.csv", index=False)
    missed.to_csv(REPORTS_DIR / "league_winners_and_model_rank.csv", index=False)
    preds.to_csv(REPORTS_DIR / "backtest_predictions.csv", index=False)
    plot_curve(curve, preds["league_winner"].mean(), REPORTS_DIR / "precision_at_k.png")

    pd.set_option("display.width", 200)
    cols = ["method", "hits@3", "precision@3", "lift@3", "hits@3_vs_adp", "hits@3_vs_adp_ci95",
            "hits@5", "precision@5", "hits@5_vs_adp", "hits@5_vs_adp_ci95", "ppr_per_pick@3",
            "mean_avg_precision", "avg_precision_vs_adp_ci95", "brier"]
    print(summary[cols].round(3).to_string(index=False))
    print()
    print(seasons.to_string(index=False))
    print(f"\nWrote reports to {REPORTS_DIR}")


if __name__ == "__main__":
    main()
