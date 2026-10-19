"""Final-margin distribution that knows NFL key numbers (3, 7, 10, 14, ...).

A normal curve around the predicted margin gets the overall spread right but not the shape:
NFL games end on 3 and 7 far more often (and on 1, 2, 5, 9 less often) than a smooth curve says.
We model

    P(margin = m | predicted μ) ∝ Normal-pmf(m; μ, σ) × w(|m|)

where the key-number weights w are "how often a final margin of |m| really happens ÷ how often the
smooth curve says it should", estimated on past games. This gives cover, push and loss
probabilities for any spread, which matters most around −3 and −7.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.stats import norm

M = np.arange(-70, 71)  # possible final margins (home − away)


@dataclass
class MarginModel:
    sigma: float = 13.4
    weights: dict = field(default_factory=dict)  # |margin| -> weight (1.0 = as smooth curve)

    def w(self) -> np.ndarray:
        return np.array([self.weights.get(abs(int(m)), 1.0) for m in M])

    def pmf(self, mu: float) -> np.ndarray:
        base = norm.cdf((M + 0.5 - mu) / self.sigma) - norm.cdf((M - 0.5 - mu) / self.sigma)
        p = base * self.w()
        return p / p.sum()

    def cover(self, mu: float, home_spread: float) -> tuple[float, float, float]:
        """(P home covers, P push, P away covers) for a home spread in betting convention (−3 = home favored by 3)."""
        p = self.pmf(mu)
        v = M + home_spread
        return float(p[v > 0].sum()), float(p[v == 0].sum()), float(p[v < 0].sum())

    def win(self, mu: float) -> tuple[float, float]:
        """(P home wins, P tie)."""
        p = self.pmf(mu)
        return float(p[M > 0].sum()), float(p[M == 0].sum())

    def mu_for_cover(self, p_cover_no_push: float, home_spread: float) -> float:
        """Predicted margin that makes P(home covers | no push) equal the given probability."""
        lo, hi = -40.0, 40.0
        for _ in range(60):
            mid = (lo + hi) / 2
            c, _, a = self.cover(mid, home_spread)
            if c / max(c + a, 1e-12) < p_cover_no_push:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2


def fit(mu: np.ndarray, margin: np.ndarray, sigma: float | None = None, iters: int = 4,
        max_abs: int = 45, shrink: float = 20.0) -> MarginModel:
    """Estimate σ and key-number weights from predicted vs. actual margins."""
    mu, margin = np.asarray(mu, float), np.asarray(margin, int)
    sigma = sigma or float(np.std(margin - mu))
    mm = MarginModel(sigma=sigma)
    absm = np.abs(margin)
    for _ in range(iters):
        expected = np.zeros(max_abs + 1)
        for m_i in mu:
            p = mm.pmf(m_i)
            a = np.minimum(np.abs(M), max_abs)
            np.add.at(expected, a, p)
        observed = np.bincount(np.minimum(absm, max_abs), minlength=max_abs + 1).astype(float)
        # shrink toward the previous weight when a margin is rare
        new = {}
        for k in range(max_abs + 1):
            prev = mm.weights.get(k, 1.0)
            ratio = observed[k] / expected[k] if expected[k] > 0 else 1.0
            new[k] = float(prev * (observed[k] + shrink) / (expected[k] + shrink)) if expected[k] > 0 else prev
            del ratio
        mm.weights = new
    return mm


# Fit on 2008-2019 Elo-model predicted margins vs. final margins (see scripts in the README).
DEFAULT: MarginModel | None = None


def default() -> MarginModel:
    """Lazily fitted model shipped as constants (refresh with fit())."""
    global DEFAULT
    if DEFAULT is None:
        from ._margin_weights import SIGMA, WEIGHTS
        DEFAULT = MarginModel(sigma=SIGMA, weights=WEIGHTS)
    return DEFAULT
