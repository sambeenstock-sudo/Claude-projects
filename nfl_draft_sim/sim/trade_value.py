"""Draft pick value chart.

A smooth curve fitted to the shape of the Fitzgerald-Spielberger chart (which
is based on second-contract earnings and is flatter than the old Jimmy Johnson
chart). Values are interpolated in log space between anchor points.
"""
from __future__ import annotations

import math

import numpy as np

_ANCHORS = np.array([
    (1, 3000), (2, 2600), (3, 2370), (5, 2200), (10, 1800), (16, 1550), (20, 1450),
    (32, 1180), (40, 1040), (50, 900), (64, 740), (80, 600), (100, 450), (128, 330),
    (150, 240), (175, 175), (200, 120), (230, 75), (262, 40), (300, 25), (400, 10),
])

FUTURE_DISCOUNT = 0.85  # per year in the future


def pick_value(overall: float) -> float:
    overall = max(1.0, float(overall))
    return float(math.exp(np.interp(overall, _ANCHORS[:, 0], np.log(_ANCHORS[:, 1]))))


def future_pick_value(rnd: int, projected_slot: float, years_out: int) -> float:
    """Value of a future pick in round ``rnd`` with an estimated slot (1-32) in that round."""
    overall = (rnd - 1) * 32 + projected_slot
    return pick_value(overall) * (FUTURE_DISCOUNT ** years_out)


def value_to_pick(value: float) -> int:
    """Inverse lookup: the overall pick whose chart value is closest to ``value``."""
    best, best_d = 1, float("inf")
    for p in range(1, 300):
        d = abs(pick_value(p) - value)
        if d < best_d:
            best, best_d = p, d
    return best
