"""Rank league-winner candidates for an upcoming season.

Usage:
    python scripts/predict_season.py --season 2026 --adp path/to/FantasyPros_2026_ADP.csv

The ADP file must be a FantasyPros "Overall ADP Rankings" CSV export (same format as the
historical files). The model is trained on every historical season, then scores the new ADP.
"""
from __future__ import annotations

import argparse
import warnings
from pathlib import Path

import pandas as pd

from leaguewinner.backtest import in_band
from leaguewinner.config import MAX_POS_ADP_RANK, MIN_POS_ADP_RANK, REPORTS_DIR
from leaguewinner.model import LeagueWinnerModel
from leaguewinner.pipeline import build_historical_dataset, build_prediction_rows

warnings.filterwarnings("ignore", category=UserWarning)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--adp", type=Path, required=True)
    ap.add_argument("--top", type=int, default=10, help="rows to print per position")
    args = ap.parse_args()

    hist = build_historical_dataset()
    # the model applies its own training bands (classifier vs points-over-slot regression)
    train = hist[(hist["season"] < args.season) & hist["league_winner"].notna()]
    model = LeagueWinnerModel().fit(train)
    print("Chosen hyperparameters:", model.params)

    rows = build_prediction_rows(args.season, args.adp)
    rows = rows[in_band(rows, MIN_POS_ADP_RANK, MAX_POS_ADP_RANK)].copy()
    rows = rows.join(model.predict_components(rows))
    rows = rows.sort_values("p_model", ascending=False)

    out = REPORTS_DIR / f"predictions_{args.season}.csv"
    REPORTS_DIR.mkdir(exist_ok=True)
    cols = ["pos", "adp_name", "team_t", "adp", "pos_adp_rank", "p_model", "p_logit", "p_gbm",
            "p_reg", "slot_ppr", "pred_ppr"]
    rows[cols].to_csv(out, index=False)
    pd.set_option("display.width", 200)
    for pos, g in rows.groupby("pos"):
        print(f"\n== {pos} ==")
        print(g[cols].head(args.top).round(3).to_string(index=False))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
