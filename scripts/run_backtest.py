"""Walk-forward backtest on historical drafts. Writes CSVs, a chart and BACKTEST.md to reports/.

Usage: python scripts/run_backtest.py [--first-test-season 2017] [--sims 300] [--refresh]
"""
from __future__ import annotations

import argparse
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from leaguewinner.backtest import (  # noqa: E402
    SCORE_COLS, by_season, calibration_table, eval_band, hits_at_k, summarize, tier_eval,
    walk_forward,
)
from leaguewinner.config import (  # noqa: E402
    ADP_SOURCE, ADP_YEARS, MAX_POS_ADP_RANK, MIN_POS_ADP_RANK, REPORTS_DIR, TOP_N,
)
from leaguewinner.data.stats import load_weekly  # noqa: E402
from leaguewinner.pipeline import build_historical_dataset  # noqa: E402
from leaguewinner.simulate import add_selected_policy, simulate_season, summarize_sims  # noqa: E402

warnings.filterwarnings("ignore", category=UserWarning)

PICK_COLS = ["season", "pos", "adp_name", "team_t", "adp", "pos_adp_rank", "p_model", "pred_ppr",
             "slot_ppr", "finish_rank_t", "ppr_t", "league_winner"]
CURVE_METHODS = ["model", "reg (pts over slot)", "adp_order", "prev_ppg", "random"]


def precision_curve(preds: pd.DataFrame, max_k: int = 10) -> pd.DataFrame:
    preds = eval_band(preds)
    rows = []
    for name in CURVE_METHODS:
        for k in range(1, max_k + 1):
            h = hits_at_k(preds, SCORE_COLS[name], k)
            rows.append({"method": name, "k": k, "precision": h["hits"].sum() / h["picks"].sum()})
    return pd.DataFrame(rows)


def plot_curve(curve: pd.DataFrame, base_rate: float, path) -> None:
    styles = {
        "model": dict(color="#2563eb", lw=2.5, marker="o"),
        "reg (pts over slot)": dict(color="#7c3aed", lw=1.8, marker="^"),
        "adp_order": dict(color="#64748b", lw=2, marker="s"),
        "prev_ppg": dict(color="#d97706", lw=1.5, ls="--"),
        "random": dict(color="#94a3b8", lw=1.5, ls=":"),
    }
    fig, ax = plt.subplots(figsize=(8, 5))
    for name in CURVE_METHODS:
        g = curve[curve["method"] == name]
        ax.plot(g["k"], g["precision"], label=name, **styles[name])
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


def run_sims(preds: pd.DataFrame, seasons: list[int], n_sims: int) -> pd.DataFrame:
    out = []
    for s in seasons:
        weekly = load_weekly([s]).rename(columns={"player_id": "gsis_id"})
        sims = simulate_season(preds[preds["season"] == s], weekly, n_sims=n_sims, seed=s)
        out.append(sims.assign(season=s))
    return pd.concat(out, ignore_index=True)


def md_table(df: pd.DataFrame) -> str:
    return df.to_markdown(index=False, floatfmt=".3f")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--first-test-season", type=int, default=2017)
    ap.add_argument("--sims", type=int, default=300, help="simulated drafts per season (0 = skip)")
    ap.add_argument("--no-tune", action="store_true", help="skip nested hyperparameter tuning")
    ap.add_argument("--refresh", action="store_true", help="rebuild the cached dataset")
    args = ap.parse_args()

    df = build_historical_dataset(refresh=args.refresh)
    test_seasons = [s for s in ADP_YEARS if s >= args.first_test_season and s in set(df["season"])]
    preds, importance, chosen = walk_forward(df, test_seasons, tune=not args.no_tune)
    band = eval_band(preds)

    REPORTS_DIR.mkdir(exist_ok=True)
    summary = summarize(preds)
    seasons = by_season(preds, k=3)
    tiers = tier_eval(preds)
    calib = calibration_table(preds)
    curve = precision_curve(preds)
    picks = (
        band.sort_values("p_model", ascending=False).groupby(["season", "pos"]).head(3)
        .sort_values(["season", "pos", "p_model"], ascending=[True, True, False])[PICK_COLS]
    )
    winners = band[band["league_winner"] == 1].copy()
    winners["model_rank_in_pos"] = (
        band.groupby(["season", "pos"])["p_model"].rank(ascending=False).loc[winners.index])
    winners = winners[PICK_COLS + ["model_rank_in_pos"]].sort_values(["season", "pos"])

    summary.to_csv(REPORTS_DIR / "backtest_summary.csv", index=False)
    seasons.to_csv(REPORTS_DIR / "backtest_by_season.csv", index=False)
    tiers.to_csv(REPORTS_DIR / "tier_equal_cost.csv", index=False)
    calib.to_csv(REPORTS_DIR / "calibration.csv", index=False)
    importance.to_csv(REPORTS_DIR / "feature_importance.csv")
    chosen.to_csv(REPORTS_DIR / "chosen_hyperparameters.csv", index=False)
    picks.to_csv(REPORTS_DIR / "model_top3_picks_by_season.csv", index=False)
    winners.to_csv(REPORTS_DIR / "league_winners_and_model_rank.csv", index=False)
    band.to_csv(REPORTS_DIR / "backtest_predictions.csv", index=False)
    plot_curve(curve, band["league_winner"].mean(), REPORTS_DIR / "precision_at_k.png")

    sim_summary = None
    if args.sims:
        sims, selected = add_selected_policy(run_sims(preds, test_seasons, args.sims))
        sim_summary = summarize_sims(sims)
        sim_summary.to_csv(REPORTS_DIR / "draft_simulation.csv", index=False)
        selected.to_csv(REPORTS_DIR / "draft_simulation_selected_policy.csv", index=False)

    # ------------------------------------------------------------------ markdown report
    cols = ["method", "hits@1", "hits@3", "hits@3_vs_adp", "hits@3_vs_adp_ci95", "hits@5",
            "hits@5_vs_adp_ci95", "ppr_per_pick@3", "mean_avg_precision",
            "avg_precision_vs_adp_ci95", "brier"]
    lines = [
        "# Backtest report",
        "",
        f"ADP source: `{ADP_SOURCE}`. Walk-forward test seasons: {test_seasons[0]}-{test_seasons[-1]}. "
        f"Evaluation band: positional ADP {MIN_POS_ADP_RANK}-{MAX_POS_ADP_RANK}; "
        f"{int(band['league_winner'].sum())} league winners among {len(band)} candidates.",
        "",
        "## Ranking quality (top-k per position per season)",
        md_table(summary[cols]),
        "",
        "## Equal-cost comparison (one pick per ADP tier per position per season)",
        md_table(tiers),
        "",
        "## Top-3 hits by season",
        md_table(seasons),
    ]
    if sim_summary is not None:
        pooled = sim_summary[sim_summary["season"] == "all"].drop(columns="season")
        lines += ["", "## Draft simulation (12 teams, test team's policy applies from round 8)",
                  "Pooled over seasons (CIs resample seasons):", md_table(pooled), "",
                  "Walk-forward selected policy per season:", md_table(selected), "",
                  "Per season:", md_table(sim_summary[sim_summary["season"] != "all"])]
    lines += ["", "## Calibration", md_table(calib), "",
              "## Hyperparameters chosen by nested CV", md_table(chosen), "",
              "## Feature importance (top 20)", md_table(importance.head(20).reset_index())]
    (REPORTS_DIR / "BACKTEST.md").write_text("\n".join(lines) + "\n")

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(summary[cols].round(3).to_string(index=False))
    print()
    print(tiers[tiers["tier"] == "all"].to_string(index=False))
    if sim_summary is not None:
        print()
        print(sim_summary[sim_summary["season"] == "all"].round(3).to_string(index=False))
        print(selected.to_string(index=False))
    print(f"\nWrote reports to {REPORTS_DIR}")


if __name__ == "__main__":
    main()
