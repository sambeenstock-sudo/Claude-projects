"""Replay history and score the model against Vegas closing lines.

    python -m nfl_elo.model.backtest --seasons 2015-2025
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from ..config import ModelConfig
from ..odds import devig
from .predict import build_model


def _logloss(p: pd.Series, y: pd.Series) -> float:
    p = p.clip(1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def scored_games(history: pd.DataFrame, schedule: pd.DataFrame) -> pd.DataFrame:
    """History joined with closing lines; drops ties."""
    lines = schedule[["game_id", "home_moneyline", "away_moneyline", "spread_line"]]
    df = history.merge(lines, on="game_id", how="left")
    df = df[df["home_score"] != df["away_score"]].copy()
    df["home_win"] = (df["home_score"] > df["away_score"]).astype(int)
    df["vegas_p_home"] = [
        (devig(h, a) or (np.nan,))[0] if pd.notna(h) and pd.notna(a) else np.nan
        for h, a in zip(df["home_moneyline"], df["away_moneyline"])
    ]
    return df


def metrics(df: pd.DataFrame) -> dict:
    y = df["home_win"]
    out = {
        "games": len(df),
        "model_logloss": _logloss(df["p_home"], y),
        "model_brier": float(((df["p_home"] - y) ** 2).mean()),
        "model_accuracy": float(((df["p_home"] > 0.5) == (y == 1)).mean()),
    }
    v = df.dropna(subset=["vegas_p_home"])
    if len(v):
        yv = v["home_win"]
        out.update({
            "vegas_games": len(v),
            "vegas_logloss": _logloss(v["vegas_p_home"], yv),
            "vegas_brier": float(((v["vegas_p_home"] - yv) ** 2).mean()),
            "vegas_accuracy": float(((v["vegas_p_home"] > 0.5) == (yv == 1)).mean()),
            "model_logloss_same_games": _logloss(v["p_home"], yv),
            "model_brier_same_games": float(((v["p_home"] - yv) ** 2).mean()),
        })
    s = df.dropna(subset=["spread_line"])
    if len(s):
        actual = s["home_score"] - s["away_score"]
        model_home = (s["elo_diff"] / 25) > s["spread_line"]
        cover = actual - s["spread_line"]
        decided = cover != 0
        wins = ((cover > 0) == model_home)[decided]
        out["ats_win_rate"] = float(wins.mean())
        out["ats_games"] = int(decided.sum())
    return out


def by_season(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([{"season": s, **metrics(g)} for s, g in df.groupby("season")])


def calibration(df: pd.DataFrame, bins: int = 10) -> pd.DataFrame:
    d = df.copy()
    # Fold to the favourite's perspective so bins are well populated.
    fav_p = np.where(d["p_home"] >= 0.5, d["p_home"], 1 - d["p_home"])
    fav_win = np.where(d["p_home"] >= 0.5, d["home_win"], 1 - d["home_win"])
    edges = np.linspace(0.5, 1.0, bins // 2 + 1)
    idx = np.clip(np.digitize(fav_p, edges) - 1, 0, len(edges) - 2)
    out = pd.DataFrame({"bin": idx, "p": fav_p, "win": fav_win}).groupby("bin").agg(
        predicted=("p", "mean"), actual=("win", "mean"), games=("win", "size")).reset_index(drop=True)
    return out


def run_backtest(cfg: ModelConfig, schedule: pd.DataFrame, qb_games, seasons: list[int],
                 efficiency: pd.DataFrame | None = None, injuries: pd.DataFrame | None = None
                 ) -> tuple[pd.DataFrame, pd.DataFrame]:
    model = build_model(cfg, schedule, qb_games, efficiency, injuries)
    df = scored_games(model.history_frame(), schedule)
    df = df[df["season"].isin(seasons)]
    return df, by_season(df)


def _parse_seasons(s: str) -> list[int]:
    if "-" in s:
        a, b = s.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in s.split(",")]


def main() -> None:
    from ..data.nflverse import load_qb_games, load_schedules

    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", default="2015-2025")
    args = ap.parse_args()
    seasons = _parse_seasons(args.seasons)
    schedule = load_schedules()
    qb = load_qb_games(list(range(1999, int(schedule["season"].max()) + 1)))
    from . import efficiency, injury_history
    df, seasonal = run_backtest(ModelConfig(), schedule, qb, seasons, efficiency.team_ratings(schedule),
                                injury_history.history(schedule))
    pd.set_option("display.width", 200)
    print(seasonal.round(4).to_string(index=False))
    print("\nOverall:")
    for k, v in metrics(df).items():
        print(f"  {k:28s} {v:.4f}" if isinstance(v, float) else f"  {k:28s} {v}")


if __name__ == "__main__":
    main()
