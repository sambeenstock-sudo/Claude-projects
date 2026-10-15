"""Price every team market (moneyline, spread, total) at every book against the model and the de-vigged market.

For each book price we compute the model's (win, push, loss) at that book's own line, the market's fair chance at
the same line, the edge (model − market, on decided outcomes) and EV at the book's price. The market's fair chance at
an arbitrary line comes from SGO's consensus fair odds: we solve for the market's implied mean margin (or total) from
the fair line and fair odds, then read any other line off the same normal curve.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .. import pricing


def implied_mu(line: float, p_above: float, sigma: float) -> float:
    """Mean of a normal outcome that puts ``p_above`` (pushes split) above ``line``."""
    lo, hi = -400.0, 400.0
    for _ in range(80):
        mid = (lo + hi) / 2
        a, push, _ = pricing.over_line(mid, sigma, line)
        if float(a + push / 2) < p_above:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _fair(odds_a: float, odds_b: float) -> float | None:
    if pd.isna(odds_a) or pd.isna(odds_b):
        return None
    return pricing.devig(odds_a, odds_b)[0]


def market_means(quotes: pd.DataFrame, sigma_margin: float, sigma_total: float) -> dict:
    """From consensus rows of one game: implied home margin and total, and the fair home-win chance."""
    c = quotes[quotes["bookmaker"] == "consensus"].set_index("odd_id")
    out = {"mkt_margin": np.nan, "mkt_total": np.nan, "mkt_p_home": np.nan}
    if {"points-home-game-sp-home", "points-away-game-sp-away"} <= set(c.index):
        h, a = c.loc["points-home-game-sp-home"], c.loc["points-away-game-sp-away"]
        p = _fair(h["fair_odds"], a["fair_odds"])
        line = h["fair_line"] if pd.notna(h["fair_line"]) else h["line"]
        if p is not None and pd.notna(line):
            out["mkt_margin"] = implied_mu(-line, p, sigma_margin)
    if {"points-all-game-ou-over", "points-all-game-ou-under"} <= set(c.index):
        o, u = c.loc["points-all-game-ou-over"], c.loc["points-all-game-ou-under"]
        p = _fair(o["fair_odds"], u["fair_odds"])
        line = o["fair_line"] if pd.notna(o["fair_line"]) else o["line"]
        if p is not None and pd.notna(line):
            out["mkt_total"] = implied_mu(line, p, sigma_total)
    if {"points-home-game-ml-home", "points-away-game-ml-away"} <= set(c.index):
        p = _fair(c.loc["points-home-game-ml-home"]["fair_odds"], c.loc["points-away-game-ml-away"]["fair_odds"])
        out["mkt_p_home"] = p if p is not None else np.nan
    return out


def price_game(pred: pd.Series, quotes: pd.DataFrame, sigma_margin: float, sigma_total: float) -> pd.DataFrame:
    """One row per book price for ml / sp / total (game period) of one game.

    ``pred``: mu_margin, mu_total, p_home. ``quotes``: rows with odd_id, bookmaker, odds, line, fair_odds, fair_line
    (odds_snapshots layout)."""
    mk = market_means(quotes, sigma_margin, sigma_total)
    rows = []
    for q in quotes.itertuples():
        if q.period != "game" or q.entity not in ("home", "away", "all") or pd.isna(q.odds):
            continue
        if q.bet_type == "ml" and q.entity in ("home", "away"):
            home = q.side == "home"
            pm = pred["p_home"] if home else 1 - pred["p_home"]
            pf = mk["mkt_p_home"] if home else 1 - mk["mkt_p_home"]
            win, push = pm, 0.0
        elif q.bet_type == "sp" and pd.notna(q.line):
            home = q.side == "home"
            mu, mmu = pred["mu_margin"], mk["mkt_margin"]
            if not home:
                mu, mmu = -mu, -mmu
            win, push, _ = (float(x) for x in pricing.over_line(mu, sigma_margin, -q.line))
            fw, fp, _ = (float(x) for x in pricing.over_line(mmu, sigma_margin, -q.line)) if pd.notna(mmu) else (
                np.nan, np.nan, np.nan)  # fmt: skip
            pm, pf = win / max(1 - push, 1e-9), fw / max(1 - fp, 1e-9) if pd.notna(fw) else np.nan
        elif q.bet_type == "ou" and q.entity == "all" and pd.notna(q.line):
            a, push, b = (float(x) for x in pricing.over_line(pred["mu_total"], sigma_total, q.line))
            win = a if q.side == "over" else b
            if pd.notna(mk["mkt_total"]):
                fa, fpush, fb = (float(x) for x in pricing.over_line(mk["mkt_total"], sigma_total, q.line))
                pf = (fa if q.side == "over" else fb) / max(1 - fpush, 1e-9)
            else:
                pf = np.nan
            pm = win / max(1 - push, 1e-9)
        else:
            continue
        market = {"ml": "moneyline", "sp": "spread", "ou": "total"}[q.bet_type]
        rows.append({
            "market": market, "odd_id": q.odd_id, "side": q.side, "line": q.line, "bookmaker": q.bookmaker,
            "odds": q.odds, "p_model": pm, "p_push": push, "p_market": pf, "edge": pm - pf if pd.notna(pf) else np.nan,
            "ev": pricing.ev(win, q.odds, push), "kelly": pricing.kelly(win, q.odds, push),
        })  # fmt: skip
    return pd.DataFrame(rows)


LATEST_QUOTES = """
SELECT s.* FROM odds_snapshots s JOIN events e USING (event_id)
WHERE s.snapshot_ts < e.starts_at AND s.period = 'game' AND s.entity IN ('home', 'away', 'all')
QUALIFY row_number() OVER (PARTITION BY s.event_id, s.odd_id, s.bookmaker ORDER BY s.snapshot_ts DESC) = 1
"""


def latest_quotes(con) -> pd.DataFrame:
    """Most recent pre-tip snapshot of every team market at every book."""
    return con.execute(LATEST_QUOTES).df()
