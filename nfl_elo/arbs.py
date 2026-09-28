"""Arbitrage and middles across sportsbooks, from the per-book prices saved by the last odds refresh.

* **Arbitrage**: the best prices on both sides imply less than 100% together, so staking both sides in the right
  proportion locks a profit whatever happens.
* **Middle**: books disagree on the number (e.g. home −2.5 at one book, away +3.5 at another). Bet both sides and a
  final result inside the window (a 3-point home win here) wins both bets; otherwise one wins and one loses, which
  costs about the vig. Worth it when the window is likely enough.

Middle chances for game spreads use the key-number margin model centered on the consensus line; totals use a normal
curve around the consensus total; player props use a normal curve around the consensus line (σ per stat).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .odds import american_to_prob, normal_cdf

PROP_SD = {"rush": 30.0, "rec": 30.0, "pass": 65.0, "recs": 2.2, "ints": 0.8, "ratt": 5.0, "patt": 7.0, "comp": 5.0,
           "ptd": 1.0, "rr": 35.0, "lrec": 11.0, "lrush": 8.0}


def _dec(o) -> float:
    return 1 + (o / 100 if o > 0 else 100 / -o)


def _arb(o1, o2) -> float | None:
    """Guaranteed return (e.g. 0.012 = 1.2%) when two prices on opposite sides are an arbitrage, else None."""
    if o1 is None or o2 is None:
        return None
    s = 1 / _dec(o1) + 1 / _dec(o2)
    return 1 / s - 1 if s < 1 else None


def _middle_ev(p_mid: float, p_a_only: float, p_b_only: float, oa: float, ob: float) -> float:
    """EV per $100 on each side for a middle: both win with p_mid; otherwise one wins, one loses."""
    wa, wb = _dec(oa) - 1, _dec(ob) - 1
    return 100 * (p_mid * (wa + wb) + p_a_only * (wa - 1) + p_b_only * (wb - 1))  # rest: pushes, ~no net


def game_opportunities(store: dict, labels: dict) -> pd.DataFrame:
    """Arbs and middles in moneylines, spreads and totals. ``labels``: game_id -> 'AWY @ HOM'."""
    from .model.margins import default as margins
    mm = margins()
    rows = []
    for gid, line in store.items():
        if gid not in labels:
            continue
        books = line.get("books") or []
        if len(books) < 2:
            continue
        game = labels[gid]
        home, away = line.get("home_team"), line.get("away_team")
        # moneyline arbitrage
        hm = [(b["home_ml"], b["book"]) for b in books if b.get("home_ml") is not None]
        am = [(b["away_ml"], b["book"]) for b in books if b.get("away_ml") is not None]
        if hm and am:
            bh, ba = max(hm, key=lambda x: _dec(x[0])), max(am, key=lambda x: _dec(x[0]))
            r = _arb(bh[0], ba[0])
            if r is not None and bh[1] != ba[1]:
                rows.append({"Type": "Arbitrage", "Market": "Moneyline", "Game": game,
                             "Bets": f"{home} {bh[0]:+.0f} ({bh[1]}) + {away} {ba[0]:+.0f} ({ba[1]})",
                             "Window": "—", "Chance both win": np.nan, "Return": r, "EV / $100 each": np.nan})
        mu = line.get("home_spread")
        mu = -mu if mu is not None else None  # expected home margin from the consensus spread
        # spreads: home line hA at book A, away line aB at book B; both win when -hA < margin < aB
        hs = [(b["home_spread"], b.get("home_spread_odds"), b["book"]) for b in books if b.get("home_spread") is not None]
        as_ = [(b["away_spread"], b.get("away_spread_odds"), b["book"]) for b in books if b.get("away_spread") is not None]
        for hA, oa, ba in hs:
            for aB, ob, bb in as_:
                if ba == bb or oa is None or ob is None or mu is None:
                    continue
                if aB + hA > 0:  # a window of margins that wins both
                    p = mm.pmf(mu)
                    m = np.arange(-70, 71)
                    both = float(p[(m + hA > 0) & (-m + aB > 0)].sum())
                    a_only = float(p[(m + hA > 0) & ~(-m + aB > 0)].sum())
                    b_only = float(p[~(m + hA > 0) & (-m + aB > 0)].sum())
                    ev = _middle_ev(both, a_only, b_only, oa, ob)
                    rows.append({"Type": "Middle", "Market": "Spread", "Game": game,
                                 "Bets": f"{home} {hA:+g} {oa:+.0f} ({ba}) + {away} {aB:+g} {ob:+.0f} ({bb})",
                                 "Window": f"{home} wins by {int(np.floor(-hA)) + 1}–{int(np.ceil(aB)) - 1}"
                                 if aB - (-hA) > 1 else f"{home} by {-hA:+g}…{aB:g}",
                                 "Chance both win": both, "Return": np.nan, "EV / $100 each": ev})
                elif abs(aB + hA) < 1e-9:
                    r = _arb(oa, ob)
                    if r is not None:
                        rows.append({"Type": "Arbitrage", "Market": "Spread", "Game": game,
                                     "Bets": f"{home} {hA:+g} {oa:+.0f} ({ba}) + {away} {aB:+g} {ob:+.0f} ({bb})",
                                     "Window": "—", "Chance both win": np.nan, "Return": r, "EV / $100 each": np.nan})
        # totals: over tA at book A, under tB at book B; both win when tA < total < tB
        ov = [(b["total_over"], b.get("over_odds"), b["book"]) for b in books if b.get("total_over") is not None]
        un = [(b["total_under"], b.get("under_odds"), b["book"]) for b in books if b.get("total_under") is not None]
        T = line.get("total")
        for tA, oa, ba in ov:
            for tB, ob, bb in un:
                if ba == bb or oa is None or ob is None or T is None:
                    continue
                if tB > tA:
                    both, a_only, b_only = _normal_window(T, 13.4, tA, tB)
                    rows.append({"Type": "Middle", "Market": "Total", "Game": game,
                                 "Bets": f"Over {tA:g} {oa:+.0f} ({ba}) + Under {tB:g} {ob:+.0f} ({bb})",
                                 "Window": f"total {tA:g}–{tB:g}", "Chance both win": both, "Return": np.nan,
                                 "EV / $100 each": _middle_ev(both, a_only, b_only, oa, ob)})
                elif tB == tA:
                    r = _arb(oa, ob)
                    if r is not None:
                        rows.append({"Type": "Arbitrage", "Market": "Total", "Game": game,
                                     "Bets": f"Over {tA:g} {oa:+.0f} ({ba}) + Under {tB:g} {ob:+.0f} ({bb})",
                                     "Window": "—", "Chance both win": np.nan, "Return": r, "EV / $100 each": np.nan})
    return pd.DataFrame(rows)


def _normal_window(mu: float, sd: float, lo: float, hi: float) -> tuple[float, float, float]:
    """For integer outcomes: P(lo < X < hi), P(X > lo only), P(X < hi only), normal with continuity correction."""
    def cdf(x):
        return normal_cdf((x - mu) / sd)
    below_lo = cdf(np.floor(lo) + 0.5) if lo != np.floor(lo) else cdf(lo + 0.5)
    above_hi = 1 - (cdf(np.ceil(hi) - 0.5) if hi != np.ceil(hi) else cdf(hi - 0.5))
    both = max(0.0, 1 - below_lo - above_hi)
    return both, above_hi, below_lo


def prop_opportunities(store: dict, labels: dict) -> pd.DataFrame:
    """Arbs and middles in player props (over at a low line at one book, under at a higher line at another)."""
    rows = []
    for gid, v in store.items():
        if gid not in labels:
            continue
        df = pd.DataFrame(v.get("rows") or [])
        if df.empty or "point" not in df:
            continue
        for (player, stat), d in df.groupby(["player", "stat"]):
            ov, un = d[d["side"] == "Over"], d[d["side"] == "Under"]
            if ov.empty or un.empty or d["book"].nunique() < 2:
                continue
            center = float(d["point"].median())
            sd = PROP_SD.get(stat, 10.0)
            best = None
            for o in ov.itertuples():
                for u in un.itertuples():
                    if o.book == u.book:
                        continue
                    if u.point > o.point:
                        both, a_only, b_only = _normal_window(center, sd, o.point, u.point)
                        ev = _middle_ev(both, a_only, b_only, o.price, u.price)
                        cand = ("Middle", f"Over {o.point:g} {o.price:+.0f} ({o.book}) + Under {u.point:g} {u.price:+.0f} "
                                          f"({u.book})", f"{o.point:g}–{u.point:g}", both, np.nan, ev)
                    elif u.point == o.point and _arb(o.price, u.price) is not None:
                        cand = ("Arbitrage", f"Over {o.point:g} {o.price:+.0f} ({o.book}) + Under {u.point:g} "
                                             f"{u.price:+.0f} ({u.book})", "—", np.nan, _arb(o.price, u.price), np.nan)
                    else:
                        continue
                    score = cand[4] if cand[0] == "Arbitrage" else cand[5] / 100
                    if best is None or score > best[0]:
                        best = (score, cand)
            if best:
                t, bets, win, both, ret, ev = best[1]
                rows.append({"Type": t, "Market": f"{player} {stat}", "Game": labels[gid], "Bets": bets, "Window": win,
                             "Chance both win": both, "Return": ret, "EV / $100 each": ev})
    return pd.DataFrame(rows)


def implied(o) -> float:
    return american_to_prob(o) or np.nan
