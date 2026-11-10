"""Draft pick value charts.

Two charts:

* ``market`` — Jimmy Johnson-style chart. Draft-day trades are still priced on it
  (or on close cousins like the Rich Hill chart), so it's what CPU teams use to
  negotiate. It's steep at the top: moving up from #9 to #4 costs roughly an
  early-2nd-round pick, not a 5th.
* ``analytics`` — curve shaped like the Fitzgerald-Spielberger chart (based on
  second-contract value). Much flatter. Used to grade how much *value* a pick
  produced, and selectable as an "analytics GM" trade market.
"""
from __future__ import annotations

import math

import numpy as np

# Jimmy Johnson chart, round 1 exactly, later rounds as anchors (log-interpolated).
_JJ_R1 = [3000, 2600, 2200, 1800, 1700, 1600, 1500, 1400, 1350, 1300, 1250, 1200, 1150, 1100, 1050, 1000,
          950, 900, 875, 850, 800, 780, 760, 740, 720, 700, 680, 660, 640, 620, 600, 590]
_MARKET = np.array([(i + 1, v) for i, v in enumerate(_JJ_R1)] + [
    (33, 580), (40, 500), (48, 420), (56, 340), (64, 270), (72, 230), (80, 190), (88, 150), (96, 116),
    (100, 100), (112, 70), (128, 44), (144, 34), (160, 27), (176, 20), (192, 14), (208, 8), (224, 3),
    (262, 1.5), (400, 1)], dtype=float)

_ANALYTICS = np.array([
    (1, 3000), (2, 2600), (3, 2370), (5, 2200), (10, 1800), (16, 1550), (20, 1450),
    (32, 1180), (40, 1040), (50, 900), (64, 740), (80, 600), (100, 450), (128, 330),
    (150, 240), (175, 175), (200, 120), (230, 75), (262, 40), (300, 25), (400, 10),
], dtype=float)

CHARTS = {"market": _MARKET, "analytics": _ANALYTICS}
CHART_LABELS = {"market": "Market (Jimmy Johnson-style — how real draft-day trades are priced)",
                "analytics": "Analytics (Fitzgerald–Spielberger-style — flatter, values depth)"}

# Per-year discount on future picks. Teams routinely treat "next year's 2nd" as
# roughly a late-2nd/early-3rd this year.
FUTURE_DISCOUNT = {"market": 0.75, "analytics": 0.85}


def pick_value(overall: float, chart: str = "analytics") -> float:
    a = CHARTS[chart]
    overall = max(1.0, float(overall))
    return float(math.exp(np.interp(overall, a[:, 0], np.log(a[:, 1]))))


def future_pick_value(rnd: int, projected_slot: float, years_out: int, chart: str = "analytics") -> float:
    """Value of a future pick in round ``rnd`` with an estimated slot (1-32) in that round."""
    overall = (rnd - 1) * 32 + projected_slot
    return pick_value(overall, chart) * (FUTURE_DISCOUNT[chart] ** years_out)


def value_to_pick(value: float, chart: str = "analytics") -> int:
    """Inverse lookup: the overall pick whose chart value is closest to ``value``."""
    return min(range(1, 300), key=lambda p: abs(pick_value(p, chart) - value))
