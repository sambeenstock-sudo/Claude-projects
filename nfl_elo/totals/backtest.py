"""Backtest the totals model against Vegas closing totals and over/under prices.

    python -m nfl_elo.totals.backtest --seasons 2020-2025
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from ..odds import american_payout, devig
from .model import TotalsConfig, TotalsModel, prob_over


def scored(model: TotalsModel, schedule: pd.DataFrame) -> pd.DataFrame:
    lines = schedule[["game_id", "total_line", "over_odds", "under_odds", "spread_line", "roof", "wind", "temp"]]
    df = model.history_frame().drop(columns=["wind", "temp"], errors="ignore").merge(lines, on="game_id", how="left")
    df["actual"] = df["home_score"] + df["away_score"]
    sd = model.cfg.sd_total
    probs = [prob_over(L, m, sd) for L, m in zip(df["total_line"], df["total"])]
    df["p_over"], df["p_under"], df["p_push"] = zip(*probs) if probs else ([], [], [])
    df["vegas_p_over"] = [(devig(o, u) or (np.nan,))[0] if pd.notna(o) and pd.notna(u) else np.nan
                          for o, u in zip(df["over_odds"], df["under_odds"])]
    return df


def bet_results(df: pd.DataFrame, min_diff: float) -> dict:
    """Bet the side the model prefers whenever |model total − line| ≥ min_diff, at the posted price."""
    d = df.dropna(subset=["total_line"]).copy()
    d["diff"] = d["total"] - d["total_line"]
    d = d[d["diff"].abs() >= min_diff]
    over = d["diff"] > 0
    odds = np.where(over, d["over_odds"].fillna(-110), d["under_odds"].fillna(-110))
    res = np.sign(d["actual"] - d["total_line"]) * np.where(over, 1, -1)  # +1 win, -1 loss, 0 push
    profit = np.where(res > 0, [american_payout(o) for o in odds], np.where(res < 0, -100.0, 0.0))
    decided = res != 0
    return {"bets": int(len(d)), "win_rate": float((res[decided] > 0).mean()) if decided.any() else np.nan,
            "roi": float(profit.sum() / (100 * len(d))) if len(d) else np.nan}


def metrics(df: pd.DataFrame) -> dict:
    v = df.dropna(subset=["total_line"])
    err_m = v["actual"] - v["total"]
    err_v = v["actual"] - v["total_line"]
    y = (v["actual"] > v["total_line"]).astype(float)
    nopush = v["actual"] != v["total_line"]
    pc = (v["p_over"] / (1 - v["p_push"]))[nopush].clip(1e-4, 1 - 1e-4)
    out = {
        "games": len(v),
        "model_mae": float(err_m.abs().mean()), "vegas_mae": float(err_v.abs().mean()),
        "model_rmse": float(np.sqrt((err_m ** 2).mean())), "vegas_rmse": float(np.sqrt((err_v ** 2).mean())),
        "model_bias": float(err_m.mean()),
        "corr_model_vs_line": float(np.corrcoef(v["total"], v["total_line"])[0, 1]),
        "ou_logloss": float(-(y[nopush] * np.log(pc) + (1 - y[nopush]) * np.log(1 - pc)).mean()),
    }
    for t in (0, 2, 3, 5):
        r = bet_results(df, t)
        out[f"bets_diff_{t}"] = r["bets"]
        out[f"win_diff_{t}"] = r["win_rate"]
        out[f"roi_diff_{t}"] = r["roi"]
    team = pd.concat([
        pd.DataFrame({"pred": df["home_pts"], "act": df["home_score"]}),
        pd.DataFrame({"pred": df["away_pts"], "act": df["away_score"]})])
    out["team_rmse"] = float(np.sqrt(((team["act"] - team["pred"]) ** 2).mean()))
    return out


def run(schedule, qb_games, cfg: TotalsConfig | None = None, seasons=None):
    m = TotalsModel(cfg or TotalsConfig(), qb_games).run(schedule)
    df = scored(m, schedule)
    if seasons is not None:
        df = df[df["season"].isin(seasons)]
    return m, df


def calibration(df: pd.DataFrame) -> pd.DataFrame:
    v = df.dropna(subset=["total_line"])
    v = v[v["actual"] != v["total_line"]]
    p = v["p_over"] / (1 - v["p_push"])
    y = (v["actual"] > v["total_line"]).astype(float)
    b = pd.cut(p, [0, .3, .4, .45, .5, .55, .6, .7, 1])
    return pd.DataFrame({"p": p, "y": y, "b": b}).groupby("b", observed=True).agg(
        predicted=("p", "mean"), actual=("y", "mean"), n=("y", "size")).reset_index(drop=True)


def main():
    from ..data.nflverse import load_qb_games, load_schedules

    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", default="2020-2025")
    a, b = ap.parse_args().seasons.split("-")
    sched = load_schedules()
    qb = load_qb_games(list(range(1999, int(sched["season"].max()) + 1)))
    _, df = run(sched, qb, seasons=list(range(int(a), int(b) + 1)))
    for k, v in metrics(df).items():
        print(f"{k:22s} {v:.4f}" if isinstance(v, float) else f"{k:22s} {v}")


if __name__ == "__main__":
    main()
