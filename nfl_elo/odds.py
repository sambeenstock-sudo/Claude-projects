"""Odds conversions: American odds, implied/no-vig probabilities, spreads, edge and EV."""
from __future__ import annotations

import math

from .config import ELO_PER_POINT


def american_to_prob(odds: float | None) -> float | None:
    """Implied probability including the vig."""
    if odds is None or (isinstance(odds, float) and math.isnan(odds)) or odds == 0:
        return None
    return 100 / (odds + 100) if odds > 0 else -odds / (-odds + 100)


def prob_to_american(p: float) -> float:
    if p <= 0 or p >= 1:
        raise ValueError("probability must be in (0, 1)")
    return -100 * p / (1 - p) if p >= 0.5 else 100 * (1 - p) / p


def american_payout(odds: float) -> float:
    """Profit on a $100 winning bet."""
    return odds if odds > 0 else 100 * 100 / -odds


def devig(home_odds: float | None, away_odds: float | None) -> tuple[float, float, float] | None:
    """No-vig (normalized) probabilities. Returns (home_p, away_p, overround)."""
    ph, pa = american_to_prob(home_odds), american_to_prob(away_odds)
    if ph is None or pa is None:
        return None
    total = ph + pa
    return ph / total, pa / total, total - 1


def normal_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def margin_to_prob(home_margin: float, sd: float = 13.5) -> float:
    """P(home wins) given an expected home margin in points."""
    return normal_cdf(home_margin / sd)


def prob_to_margin(p: float, sd: float = 13.5) -> float:
    """Inverse of margin_to_prob (bisection; avoids a scipy dependency)."""
    lo, hi = -60.0, 60.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if margin_to_prob(mid, sd) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def elo_prob(diff: float) -> float:
    """P(win) for an Elo advantage of ``diff``."""
    return 1 / (1 + 10 ** (-diff / 400))


def elo_to_margin(diff: float) -> float:
    return diff / ELO_PER_POINT


def expected_value(p_win: float, odds: float | None) -> float | None:
    """Expected profit per $100 staked at American ``odds`` if the true win prob is ``p_win``."""
    if odds is None or (isinstance(odds, float) and math.isnan(odds)):
        return None
    return p_win * american_payout(odds) - (1 - p_win) * 100


def kelly_fraction(p_win: float, odds: float | None) -> float | None:
    if odds is None or (isinstance(odds, float) and math.isnan(odds)):
        return None
    b = american_payout(odds) / 100
    return max(0.0, (b * p_win - (1 - p_win)) / b)
