"""Shrink prop probabilities toward the sportsbook's no-vig price before computing edges.

A model that disagrees with the market by 20-30 points is almost always missing information the market has
(late injury news, role changes). So edges and EV use

    p_used = w × p_model + (1 − w) × p_book

The weight ``w`` starts at DEFAULT (half model, half market) and is re-fit on this app's own graded bets: every
pre-kickoff book price the app saved (TD and stat props) is compared with what happened, and ``w`` is the value that
minimizes log loss. With few graded bets the fit is shrunk toward the default (PRIOR_N pseudo-bets), so it moves
only as evidence builds up. The scorecard page refreshes the fit (data/blend_fit.json).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .td.odds import DATA_DIR

FIT_PATH = DATA_DIR / "blend_fit.json"
DEFAULT = {"td": 0.5, "stat": 0.5}
PRIOR_N = 300.0


def _ll(p, y) -> float:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit_weight(p_model, p_book, y) -> tuple[float, float]:
    """(best w on a 0..1 grid, its log loss) for p = w·model + (1−w)·book."""
    p_model, p_book, y = (np.asarray(a, float) for a in (p_model, p_book, y))
    grid = np.linspace(0, 1, 21)
    losses = [_ll(w * p_model + (1 - w) * p_book, y) for w in grid]
    i = int(np.argmin(losses))
    return float(grid[i]), float(losses[i])


def load() -> dict:
    try:
        return json.loads(FIT_PATH.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def weight(kind: str) -> float:
    """Current model weight for 'td' or 'stat' props: the fitted value shrunk toward DEFAULT by sample size."""
    f = load().get(kind) or {}
    n, w = float(f.get("n", 0)), f.get("w")
    if w is None or n <= 0:
        return DEFAULT[kind]
    return (n * w + PRIOR_N * DEFAULT[kind]) / (n + PRIOR_N)


def update(kind: str, p_model, p_book, y) -> dict:
    """Refit ``kind`` from graded bets (arrays of model prob, book no-vig prob, outcome 0/1) and save."""
    d = pd.DataFrame({"m": p_model, "b": p_book, "y": y}).dropna()
    if d.empty:
        return {}
    w, ll = fit_weight(d["m"], d["b"], d["y"])
    out = load()
    out[kind] = {"w": w, "n": int(len(d)), "logloss": ll, "model_ll": _ll(d["m"], d["y"]), "book_ll": _ll(d["b"], d["y"])}
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    FIT_PATH.write_text(json.dumps(out))
    return out[kind]


def blend(p_model, p_book, kind: str):
    """Blended probability; where there's no book price the model's own probability is kept."""
    w = weight(kind)
    pm = np.asarray(p_model, float)
    pb = np.asarray(p_book, float)
    return np.where(np.isnan(pb), pm, w * pm + (1 - w) * pb)
