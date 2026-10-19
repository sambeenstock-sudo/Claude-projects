"""Odds and probability helpers: American odds, vig removal, normal-margin probabilities with pushes, EV, Kelly."""

from __future__ import annotations

import math

import numpy as np


def american_to_decimal(odds: float) -> float:
    return 1 + (odds / 100 if odds > 0 else 100 / -odds)


def implied_prob(odds: float) -> float:
    return 1 / american_to_decimal(odds)


def prob_to_american(p: float) -> float:
    if not 0 < p < 1:
        return float("nan")
    return -100 * p / (1 - p) if p >= 0.5 else 100 * (1 - p) / p


def devig(odds_a: float, odds_b: float) -> tuple[float, float]:
    """Multiplicative (proportional) vig removal for a two-way market."""
    pa, pb = implied_prob(odds_a), implied_prob(odds_b)
    return pa / (pa + pb), pb / (pa + pb)


def _phi(x):
    return 0.5 * (1 + np.vectorize(math.erf)(np.asarray(x, float) / math.sqrt(2)))


def over_line(mu, sigma: float, line):
    """(P above, P push, P below) for a normally distributed integer outcome against ``line``. Whole-number lines
    push when the outcome lands exactly on them (a ±0.5 band); half-point lines never push."""
    mu, line = np.asarray(mu, float), np.asarray(line, float)
    whole = np.isclose(line, np.round(line))
    lo = np.where(whole, line - 0.5, line)
    hi = np.where(whole, line + 0.5, line)
    below = _phi((lo - mu) / sigma)
    above = 1 - _phi((hi - mu) / sigma)
    return above, 1 - above - below, below


def margin_probs(mu_home, sigma: float, home_spread):
    """(home covers, push, away covers) for a home spread in betting convention (-5.5 = home favored by 5.5):
    home covers when margin + spread > 0, i.e. margin above -spread."""
    return over_line(mu_home, sigma, -np.asarray(home_spread, float))


def win_prob(mu_home, sigma: float):
    """P(home wins); NBA games can't tie, so the probability mass at 0 is split evenly."""
    above, push, _ = over_line(mu_home, sigma, 0.0)
    return above + push / 2


def ev(p_win: float, odds: float, p_push: float = 0.0) -> float:
    """Expected profit per $1 staked (pushes refund the stake)."""
    return p_win * (american_to_decimal(odds) - 1) - (1 - p_win - p_push)


def kelly(p_win: float, odds: float, p_push: float = 0.0, fraction: float = 0.25, cap: float = 0.03) -> float:
    """Fractional Kelly stake as a share of bankroll (never negative, capped). With pushes, the bet is scored on
    the decided outcomes: p = p_win / (1 - p_push)."""
    b = american_to_decimal(odds) - 1
    p = p_win / max(1 - p_push, 1e-9)
    f = (b * p - (1 - p)) / b
    return float(min(max(f, 0.0) * fraction, cap))
