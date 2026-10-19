"""Teasers: spreads and totals moved in the bettor's favor, priced from the key-number margin model.

A 6-point teaser moves every leg 6 points (favorite −7.5 → −1.5, dog +2.5 → +8.5, total 44 → over 38 / under 50) and
pays a fixed price per number of teams. Legs are graded like spread/total bets at the teased number; the teaser wins
only if every leg covers.

Moving through 3 and 7 is worth far more than moving across other numbers, which is why favorites of −7.5 to −8.5
and underdogs of +1.5 to +2.5 ("Wong" teasers) have historically been the only standard teasers that beat typical
prices. The margin model has those key numbers built in, so it prices each leg at its teased line directly.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .model.margins import default as margin_model
from .odds import devig, prob_to_american
from .totals.model import prob_over

# typical sportsbook teaser prices (American odds) by number of teams
DEFAULT_PRICES = {6.0: {2: -120, 3: 160, 4: 260, 5: 400, 6: 600},
                  6.5: {2: -130, 3: 150, 4: 240, 5: 360, 6: 550},
                  7.0: {2: -140, 3: 140, 4: 220, 5: 330, 6: 500}}


def is_wong(line: float) -> bool:
    """Spread that crosses both 3 and 7 when teased 6: favorites −7.5..−8.5, underdogs +1.5..+2.5."""
    return (-8.5 <= line <= -7.5) or (1.5 <= line <= 2.5)


def _no_push(c, a):
    return c / max(c + a, 1e-12)


def spread_legs(week: pd.DataFrame, points: float) -> pd.DataFrame:
    """Both sides of every game with a Vegas spread, teased ``points``: model and market cover chances at the new line.

    ``week``: a week_table (model_margin = expected home margin; home_spread in betting convention)."""
    mm = margin_model()
    rows = []
    for r in week.itertuples():
        if pd.isna(r.home_spread) or r.locked:
            continue
        ho = r.home_spread_odds if pd.notna(r.home_spread_odds) else -110
        ao = r.away_spread_odds if pd.notna(r.away_spread_odds) else -110
        mu_market = mm.mu_for_cover(devig(ho, ao)[0], float(r.home_spread))
        for team, home, line in ((r.home_team, True, float(r.home_spread)), (r.away_team, False, -float(r.home_spread))):
            teased = line + points
            h_line = teased if home else -teased  # home-perspective spread for the cover calc
            c, p, a = mm.cover(float(r.model_margin), h_line)
            kc, kp, ka = mm.cover(mu_market, h_line)
            pm = _no_push(c, a) if home else _no_push(a, c)
            pk = _no_push(kc, ka) if home else _no_push(ka, kc)
            rows.append({"game_id": r.game_id, "game": f"{r.away_team} @ {r.home_team}", "kind": "Spread", "team": team,
                         "home": home, "line": line, "teased": teased, "label": f"{team} {teased:+g}",
                         "model_p": pm, "market_p": pk, "push_p": p, "wong": is_wong(line),
                         "home_team": r.home_team, "away_team": r.away_team, "model_margin": float(r.model_margin)})
    return pd.DataFrame(rows)


def total_legs(tot: pd.DataFrame, points: float, sd: float, model_center) -> pd.DataFrame:
    """Over and under of every game total, teased ``points``. ``model_center(row)`` = the model's (market-shrunk) mean."""
    rows = []
    for _, r in tot.iterrows():
        if pd.isna(r["total_line"]) or r.get("locked"):
            continue
        L = float(r["total_line"])
        oo = r["over_odds"] if pd.notna(r["over_odds"]) else -110
        uo = r["under_odds"] if pd.notna(r["under_odds"]) else -110
        mkt = _center(devig(oo, uo)[0], L, sd)
        mod = model_center(r)
        for side, line in (("Over", L - points), ("Under", L + points)):
            po, pu, pp = prob_over(line, mod, sd)
            ko, ku, _ = prob_over(line, mkt, sd)
            pm = _no_push(po, pu) if side == "Over" else _no_push(pu, po)
            pk = _no_push(ko, ku) if side == "Over" else _no_push(ku, ko)
            rows.append({"game_id": r["game_id"], "game": r["matchup"], "kind": "Total", "team": None, "home": None,
                         "line": L, "teased": line, "label": f"{r['matchup']} {side} {line:g}", "side": side,
                         "model_p": pm, "market_p": pk, "push_p": pp, "wong": False,
                         "home_team": r["home_team"], "away_team": r["away_team"]})
    return pd.DataFrame(rows)


def _center(p_over: float, line: float, sd: float) -> float:
    lo, hi = line - 40, line + 40
    for _ in range(60):
        mid = (lo + hi) / 2
        po, pu, _ = prob_over(line, mid, sd)
        if po / max(po + pu, 1e-12) < p_over:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def price(legs: pd.DataFrame, odds: float) -> dict:
    """Teaser chance (legs from different games multiply) and EV per $100 at ``odds``, for model and market."""
    pm, pk = float(np.prod(legs["model_p"])), float(np.prod(legs["market_p"]))
    dec = 1 + (odds / 100 if odds > 0 else 100 / -odds)
    return {"model_p": pm, "market_p": pk, "model_fair": prob_to_american(pm) if 0 < pm < 1 else np.nan,
            "breakeven": 1 / dec, "ev_model": 100 * (pm * dec - 1), "ev_market": 100 * (pk * dec - 1),
            "leg_breakeven": (1 / dec) ** (1 / max(len(legs), 1))}
