"""Out-of-sample test of the yardage model.  python -m nfl_elo.yards.backtest"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..td import data as tdd
from . import model as ym

MIN_EXP = ym.MIN_LINE_EXP  # only players a book would post a line for


def evaluate(fit, scored: pd.DataFrame, test_seasons) -> pd.DataFrame:
    played = tdd.load_played()[["game_id", "player_id"]].drop_duplicates()
    t = scored[scored["season"].isin(test_seasons) & scored["completed"]].merge(played, on=["game_id", "player_id"])
    rows = []
    for k, v in ym.STATS.items():
        d = t[t[f"exp_{k}"] >= MIN_EXP[k]]
        if k in ym.QB_ONLY:
            d = d[d["pos_group"] == "QB"]
        if "longest" in v:
            d = d[d[f"act_{v['yds']}"].notna()]
        y = d[f"act_{v['yds']}"].fillna(0).values
        mu = d[f"exp_{k}"].values
        if "vol" in v:
            naive_vol = d[f"{v['vol']}_sh"].fillna(0) * d[f"vol_{v['vol']}"] * d[f"eff_{k}"].fillna(0)
        else:
            naive_vol = pd.Series(mu, index=d.index)
        med = ym.quantile(0.5, mu, fit, k)
        q10, q90 = ym.quantile(0.1, mu, fit, k), ym.quantile(0.9, mu, fit, k)
        pit = 1 - ym.prob_over(y, mu, fit, k)
        rows.append({
            "stat": v["label"], "player_games": len(d), "mean_actual": float(y.mean()), "mean_pred": float(mu.mean()),
            "mae": float(np.abs(y - mu).mean()), "naive_mae": float(np.abs(y - naive_vol.values).mean()),
            "below_median": float((y < med).mean()), "below_p10": float((y < q10).mean()),
            "above_p90": float((y > q90).mean()),
            "pit_sd": float(np.std(pit)),  # uniform = 0.289
        })
    return pd.DataFrame(rows)


def pit_calibration(fit, scored, test_seasons, stat: str) -> pd.DataFrame:
    """Share of outcomes over lines set at the model's own 20th..80th percentiles."""
    played = tdd.load_played()[["game_id", "player_id"]].drop_duplicates()
    t = scored[scored["season"].isin(test_seasons) & scored["completed"]].merge(played, on=["game_id", "player_id"])
    d = t[t[f"exp_{stat}"] >= MIN_EXP[stat]]
    if "longest" in ym.STATS[stat]:
        d = d[d[f"act_{ym.STATS[stat]['yds']}"].notna()]
    y = d[f"act_{ym.STATS[stat]['yds']}"].fillna(0).values
    mu = d[f"exp_{stat}"].values
    rows = []
    for q in (0.2, 0.35, 0.5, 0.65, 0.8):
        line = np.floor(ym.quantile(q, mu, fit, stat)) + 0.5
        p_over = ym.prob_over(line, mu, fit, stat)
        rows.append({"line_at_percentile": q, "predicted_over": float(p_over.mean()), "actual_over": float((y > line).mean())})
    return pd.DataFrame(rows)


def main():
    from ..data.nflverse import load_schedules
    sch = load_schedules()
    fit, frames = ym.fit_model(sch, list(range(2017, 2024)))
    s = ym.score(fit, frames)
    pd.set_option("display.width", 200)
    print(evaluate(fit, s, [2024, 2025, 2026]).round(3).to_string(index=False))
    for k in ym.STATS:
        if k in fit.eff_coef:
            print(k, "eff", np.round(fit.eff_coef[k], 3))
        print(pit_calibration(fit, s, [2024, 2025, 2026], k).round(3).to_string(index=False))
    print({k: np.round(v, 2) for k, v in fit.vol_coef.items()})


if __name__ == "__main__":
    main()
