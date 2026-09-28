"""First-half and first-quarter lines, derived from the full-game margin and total.

Fitted on 2016+ games (play-by-play quarter scores) against the closing full-game spread and total:

    period margin = a + b × full-game expected margin + noise
    period total  = c + d × full-game expected total  + noise

The noise is the *empirical* distribution of residuals (not a normal curve), so the pile-ups on 0, 3 and 7 in
first-half margins, and the 0-0 / 7-0 first quarters, come out at their real rates. Probabilities for any line
(cover, push, over, under) are read off that distribution after rounding to whole points.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .td import data as tdd

PERIODS = {"h1": "1st half", "q1": "1st quarter"}


@dataclass
class HalvesFit:
    coef: dict = field(default_factory=dict)    # (period, 'margin'|'total') -> (intercept, slope)
    resid: dict = field(default_factory=dict)   # (period, kind) -> sorted residuals
    train_seasons: tuple = ()


def history(sched: pd.DataFrame, first: int = tdd.FIRST_SEASON) -> pd.DataFrame:
    """Finished games with quarter scores and the closing full-game line (home-perspective expected margin)."""
    q = []
    for s in range(first, int(sched.loc[sched["completed"], "season"].max()) + 1):
        try:
            q.append(tdd.quarters_table(s))
        except Exception:
            continue
    if not q:
        return pd.DataFrame()
    q = pd.concat(q, ignore_index=True)
    g = sched[sched["completed"]][["game_id", "season", "week", "spread_line", "total_line", "home_score",
                                   "away_score"]]
    d = g.merge(q, on="game_id").dropna(subset=["spread_line", "total_line", "home_h1", "away_h1"])
    d["mu"] = d["spread_line"]  # nflverse: positive = home favored = expected home margin
    for p in PERIODS:
        d[f"{p}_margin"] = d[f"home_{p}"] - d[f"away_{p}"]
        d[f"{p}_total"] = d[f"home_{p}"] + d[f"away_{p}"]
    return d


def fit(hist: pd.DataFrame, train_seasons) -> HalvesFit:
    tr = hist[hist["season"].isin(train_seasons)]
    f = HalvesFit(train_seasons=tuple(train_seasons))
    for p in PERIODS:
        for kind, x in (("margin", tr["mu"]), ("total", tr["total_line"])):
            y = tr[f"{p}_{kind}"].values.astype(float)
            X = np.column_stack([np.ones(len(x)), x.values.astype(float)])
            a, b = np.linalg.lstsq(X, y, rcond=None)[0]
            f.coef[(p, kind)] = (float(a), float(b))
            f.resid[(p, kind)] = np.sort(y - (a + b * x.values))
    return f


def expected(f: HalvesFit, period: str, full_margin: float, full_total: float) -> tuple[float, float]:
    a, b = f.coef[(period, "margin")]
    c, d = f.coef[(period, "total")]
    return a + b * full_margin, c + d * full_total


def _dist(f: HalvesFit, period: str, kind: str, mean: float) -> np.ndarray:
    return np.round(mean + f.resid[(period, kind)])


def cover(f: HalvesFit, period: str, mean_margin: float, home_spread: float) -> tuple[float, float, float]:
    """(P home covers, P push, P away covers) for a period spread in betting convention."""
    v = _dist(f, period, "margin", mean_margin) + home_spread
    return float((v > 0).mean()), float((v == 0).mean()), float((v < 0).mean())


def win(f: HalvesFit, period: str, mean_margin: float) -> tuple[float, float, float]:
    """(P home leads, P tied, P away leads) at the end of the period."""
    return cover(f, period, mean_margin, 0.0)


def over(f: HalvesFit, period: str, mean_total: float, line: float) -> tuple[float, float, float]:
    t = np.clip(_dist(f, period, "total", mean_total), 0, None)
    return float((t > line).mean()), float((t == line).mean()), float((t < line).mean())


def backtest(hist: pd.DataFrame, f: HalvesFit, test_seasons) -> pd.DataFrame:
    """Holdout accuracy and calibration: MAE of the expected margin / total, and how often results land over the
    model's own median (want 50%) and outside its 10th-90th percentile range (want 20%)."""
    te = hist[hist["season"].isin(test_seasons)]
    rows = []
    for p, label in PERIODS.items():
        for kind, x in (("margin", te["mu"]), ("total", te["total_line"])):
            a, b = f.coef[(p, kind)]
            mean = a + b * x.values
            y = te[f"{p}_{kind}"].values
            r = f.resid[(p, kind)]
            q10, q50, q90 = np.quantile(r, [0.1, 0.5, 0.9])
            rows.append({"Period": label, "What": kind, "Games": len(te), "Slope": b, "Intercept": a,
                         "Avg actual": float(y.mean()), "Avg predicted": float(mean.mean()),
                         "MAE": float(np.abs(y - mean).mean()),
                         "Above median": float((y > mean + q50).mean()),
                         "Outside 10–90%": float(((y < mean + q10) | (y > mean + q90)).mean())})
    return pd.DataFrame(rows)


def main():
    from .data.nflverse import load_schedules
    h = history(load_schedules())
    last = int(h["season"].max())
    f = fit(h, range(2016, last - 2))
    pd.set_option("display.width", 200)
    print(backtest(h, f, range(last - 2, last + 1)).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
