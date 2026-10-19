"""Parlays: leg builders shared by every page, and a model price that accounts for same-game correlation.

Legs from different games are independent, so their probabilities multiply. Legs from the same game are not
(a team winning and its RB going over his rushing line tend to happen together), so for each game:

    joint = Π(leg probabilities) × game-leg lift × TD lift × Π(yardage lifts)

* **Game legs** (moneyline, spread, game total, team total): simulated final scores (model margin and model total,
  normal errors), so combinations like "win and cover" or "win and team total over" are priced exactly.
* **TD legs**: the SGP game simulation (teammates compete for TDs, shootouts lift everyone) and its measured
  TD-vs-winner / TD-vs-total lifts (td/sgp.py). Spreads count as "win", team totals as the game total.
* **Yardage legs**: lifts measured on 2017-2025 games for legs at the model median ("over" = beat the median),
  shown below. Under legs use the complementary lift (at 50/50 legs, lift(under, B) = 2 − lift(over, B)).
"""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

from .odds import american_to_prob

MARGIN_SD = 13.6   # final margin around the model margin (see model/margins.py)
TOTAL_SD = 13.4    # final total around the model total
N_SIMS = 40000
GAME_MARKETS = ("Moneyline", "Spread", "Total", "Team total")
TD_MARKETS = {"Anytime TD": "anytime", "First TD": "first", "2+ TDs": "2plus"}
YARD_MARKETS = {"Rushing yards": "rush", "Receiving yards": "rec", "Passing yards": "pass", "Receptions": "recs",
                "Interceptions": "ints", "Rush attempts": "ratt", "Pass attempts": "patt", "Completions": "comp",
                "Passing TDs": "ptd", "Rush + rec yards": "rr", "Longest reception": "lrec", "Longest rush": "lrush"}

# Yardage "over the median" vs. game outcomes, by stat and position (2017-2025, 1,988-17,603 player-games each):
# win = his team wins, g_over = game goes over the closing total, tt_over = his team beats its implied total,
# td = he scores a TD himself.
YARD_GAME_LIFT = {
    ("pass", "QB"): {"win": 1.020, "g_over": 1.240, "tt_over": 1.214, "td": 1.090},
    ("rec", "RB"): {"win": 0.967, "g_over": 1.037, "tt_over": 1.004, "td": 1.132},
    ("rec", "TE"): {"win": 0.995, "g_over": 1.069, "tt_over": 1.055, "td": 1.451},
    ("rec", "WR"): {"win": 1.001, "g_over": 1.100, "tt_over": 1.081, "td": 1.544},
    ("rush", "QB"): {"win": 0.985, "g_over": 1.028, "tt_over": 1.035, "td": 1.253},
    ("rush", "RB"): {"win": 1.158, "g_over": 1.047, "tt_over": 1.155, "td": 1.413},
}
# Two players' yardage overs in the same game (same team / opponents), 2017-2025, 229-86,213 pairs each.
YARD_PAIR_LIFT = {
    ("same", "pass-rec"): 1.171, ("same", "pass-rush"): 0.950, ("same", "rec-rec"): 0.999,
    ("same", "rec-rush"): 0.977, ("same", "rush-rush"): 0.994,
    ("opp", "pass-pass"): 1.064, ("opp", "pass-rec"): 1.021, ("opp", "pass-rush"): 0.986,
    ("opp", "rec-rec"): 1.006, ("opp", "rec-rush"): 0.997, ("opp", "rush-rush"): 0.952,
}


def _flip(lift: float, neg_a: bool, neg_b: bool) -> float:
    """Lift for complements of two ~50/50 events: one negated → 2 − L, both → L."""
    if neg_a != neg_b:
        return max(2.0 - lift, 0.05)
    return lift


# ----------------------------------------------------------------------------- leg builders
def _base(season, week, game_id, market, label, vegas_odds, model_prob, **kw) -> dict:
    vo = float(vegas_odds) if vegas_odds is not None and pd.notna(vegas_odds) and abs(vegas_odds) >= 100 else None
    mp = float(model_prob) if model_prob is not None and pd.notna(model_prob) and 0 < model_prob < 1 else None
    return {"season": int(season), "week": int(week), "game_id": game_id, "market": market, "label": label,
            "vegas_odds": vo, "model_prob": mp, **kw}


def game_legs(w, t=None, spread_prob=None) -> dict:
    """Moneyline / spread / total legs for one game.

    ``w``: a week_table row (model margin, win %, Vegas lines). ``t``: optional totals row (model total, lines,
    over/under probabilities ``p_over``/``p_under``). ``spread_prob(margin, line, home)``: model cover chance, used
    when the row has no market-calibrated ``ats_home_p``. Moneylines use the blended ``p_blend`` when present
    (see market.py).
    """
    def _num(k):
        v = w.get(k)
        return float(v) if v is not None and pd.notna(v) else None

    p_home, ats_home = _num("p_blend"), _num("ats_home_p")
    p_home = float(w["p_home"]) if p_home is None else p_home
    ctx = {"home_team": w["home_team"], "away_team": w["away_team"], "mu_margin": float(w["model_margin"])}
    if t is not None and pd.notna(t.get("total")):
        ctx["mu_total"] = float(t["total"])
    out = {}
    for team, home in ((w["away_team"], False), (w["home_team"], True)):
        p = p_home if home else 1 - p_home
        ml = w["home_ml"] if home else w["away_ml"]
        out[f"{team} ML"] = _base(w["season"], w["week"], w["game_id"], "Moneyline", f"{team} ML", ml, p,
                                  selection=team, team=team, ctx=ctx)
        line = w["home_spread"] if home else (-w["home_spread"] if pd.notna(w["home_spread"]) else np.nan)
        if pd.notna(line) and spread_prob is not None:
            so = w.get("home_spread_odds") if home else w.get("away_spread_odds")
            out[f"{team} {line:+g}"] = _base(w["season"], w["week"], w["game_id"], "Spread", f"{team} {line:+g}",
                                             so if so is not None and pd.notna(so) else -110.0,
                                             (ats_home if home else 1 - ats_home) if ats_home is not None
                                             else spread_prob(w["model_margin"], line, home),
                                             selection=team, team=team, line=float(line), ctx=ctx)
    if t is not None:
        line = t.get("total_line")
        if line is not None and pd.notna(line):
            for side, pk, ok in (("Over", "p_over", "over_odds"), ("Under", "p_under", "under_odds")):
                po, pu = t.get("p_over"), t.get("p_under")
                p = (t[pk] / (po + pu)) if po is not None and pu is not None and pd.notna(po) and (po + pu) > 0 else None
                vo = t.get(ok)
                out[f"{side} {line:g}"] = _base(w["season"], w["week"], w["game_id"], "Total",
                                                f"{w['away_team']}/{w['home_team']} {side} {line:g}",
                                                vo if vo is not None and pd.notna(vo) else -110.0, p,
                                                selection=side, side=side, line=float(line),
                                                teams=[w["away_team"], w["home_team"]], ctx=ctx)
    return out


def td_leg(r, market: str) -> dict:
    """Anytime / First / 2+ TD leg from a td_week player row (after market_view is NOT applied)."""
    pp = max(float(r["play_prob"]), 1e-9)
    p = {"Anytime TD": r["p_if_plays"], "First TD": r["p_first_td"] / pp, "2+ TDs": r["p_2plus"] / pp}[market]
    odds = r.get({"Anytime TD": "best_odds", "First TD": "best_odds_first", "2+ TDs": "best_odds_2plus"}[market])
    ctx = {"lam": float(-np.log(1 - min(float(r["p_if_plays"]), 0.999))), "lam_off": float(r["lam_off"]),
           "pos": r["pos_group"], "home_team": r["home_team"], "away_team": r["away_team"]}
    return _base(r["season"], r["week"], r["game_id"], market, f"{r['player']} {market}", odds, p,
                 selection=r["player"], player_id=r["player_id"], team=r["team"], ctx=ctx)


def yard_leg(r, market: str, side: str, line: float, p_over: float, odds=None) -> dict:
    """Rushing / receiving / passing yards over/under leg from a week_yards row."""
    ctx = {"pos": r["pos_group"], "home_team": r["home_team"], "away_team": r["away_team"]}
    p = p_over if side == "Over" else 1 - p_over
    return _base(r["season"], r["week"], r["game_id"], market, f"{r['player']} {side} {line:g} {market.lower()}",
                 odds, p, selection=r["player"], player_id=r["player_id"], team=r["team"], side=side,
                 line=float(line), ctx=ctx)


# ----------------------------------------------------------------------------- pricing
def _game_indicator(leg: dict, home_pts: np.ndarray, away_pts: np.ndarray, ctx: dict) -> np.ndarray:
    home = leg.get("team") == ctx["home_team"]
    margin = home_pts - away_pts if home else away_pts - home_pts
    m = leg["market"]
    if m == "Moneyline":
        return margin > 0
    if m == "Spread":
        return margin + leg["line"] > 0
    if m == "Total":
        tot = home_pts + away_pts
        return tot > leg["line"] if leg.get("side") == "Over" else tot < leg["line"]
    pts = home_pts if home else away_pts
    return pts > leg["line"] if leg.get("side") == "Over" else pts < leg["line"]


def _game_lift(legs: list[dict], seed: int = 11) -> tuple[float, str | None]:
    """Joint / product of marginals for the game-level legs of one game, from simulated final scores."""
    if len(legs) < 2:
        return 1.0, None
    ctx = {}
    for l in legs:  # legs may come from different pages; merge what each one knows about the game
        for k, v in (l.get("ctx") or {}).items():
            ctx.setdefault(k, v)
    if "mu_margin" not in ctx or "home_team" not in ctx:
        return 1.0, None
    rng = np.random.default_rng(seed)
    margin = rng.normal(ctx["mu_margin"], MARGIN_SD, N_SIMS)
    total = rng.normal(ctx.get("mu_total", 44.0), TOTAL_SD, N_SIMS)
    hp, ap = (total + margin) / 2, (total - margin) / 2
    ind = np.column_stack([_game_indicator(l, hp, ap, ctx) for l in legs])
    marg = ind.mean(axis=0)
    both = ind.all(axis=1).mean()
    if both == 0:
        return 0.0, "These game legs can't all win together."
    return float(both / np.prod(marg)), None


def _td_lift(td: list[dict], game: list[dict]) -> tuple[float, str | None]:
    """TD legs with each other (SGP simulation) and with the game legs (measured lifts)."""
    from .td import sgp

    if not td or any("pos" not in (l.get("ctx") or {}) for l in td):
        return 1.0, None
    legs = [sgp.Leg(kind=TD_MARKETS[l["market"]], prob=l["model_prob"], player_id=l["player_id"], team=l["team"],
                    pos=l["ctx"]["pos"], label=l["label"]) for l in td]
    for g in game:
        m = g["market"]
        # A moneyline, or a favorite's spread, behaves like "team wins"; an underdog spread doesn't (PHI ML with
        # CHI +7.5 is fine). Team totals aren't mapped: game Over with a team-total Under can both hit.
        if m == "Moneyline" or (m == "Spread" and g.get("line", 0) < 0):
            legs.append(sgp.Leg(kind="win", prob=g["model_prob"], team=g["team"], label=g["label"]))
        elif m == "Total":
            legs.append(sgp.Leg(kind=g["side"].lower(), prob=g["model_prob"], label=g["label"]))
    sim = None
    if len(td) >= 2 and all("lam" in l["ctx"] and "lam_off" in l["ctx"] for l in td):
        players = pd.DataFrame({"player_id": [l["player_id"] for l in td], "team": [l["team"] for l in td],
                                "lam": [l["ctx"]["lam"] for l in td]}).drop_duplicates("player_id")
        lam_off = {l["team"]: l["ctx"]["lam_off"] for l in td}
        ctx = td[0]["ctx"]
        for t in (ctx["home_team"], ctx["away_team"]):
            lam_off.setdefault(t, 2.4)
        sim = sgp.simulate_game(players, lam_off, n_sims=20000)
    res = sgp.joint_probability(legs, sim)
    if res.get("impossible"):
        return 0.0, res["impossible"]
    # sgp multiplies the game legs' own probabilities too; keep only its lift (joint / independent)
    return float(res["joint"] / res["independent"]) if res["independent"] else 1.0, None


def _yard_lift(yd: list[dict], td: list[dict], game: list[dict]) -> float:
    f = 1.0
    for y in yd:
        stat, pos = YARD_MARKETS[y["market"]], (y.get("ctx") or {}).get("pos")
        lifts = YARD_GAME_LIFT.get((stat, pos))
        neg_y = y.get("side") == "Under"
        if lifts:
            for g in game:
                m = g["market"]
                if m in ("Moneyline", "Spread"):
                    f *= _flip(lifts["win"], neg_y, g["team"] != y["team"])
                elif m == "Total":
                    f *= _flip(lifts["g_over"], neg_y, g["side"] == "Under")
                elif m == "Team total":
                    key = "tt_over" if g["team"] == y["team"] else "g_over"
                    f *= _flip(lifts[key], neg_y, g["side"] == "Under")
            for t in td:
                if t.get("player_id") == y.get("player_id"):
                    f *= _flip(lifts["td"], neg_y, False)
    for a, b in combinations(yd, 2):
        if a.get("player_id") == b.get("player_id"):
            continue
        rel = "same" if a["team"] == b["team"] else "opp"
        kind = "-".join(sorted([YARD_MARKETS[a["market"]], YARD_MARKETS[b["market"]]]))
        lift = YARD_PAIR_LIFT.get((rel, kind), 1.0)
        f *= _flip(lift, a.get("side") == "Under", b.get("side") == "Under")
    return f


def price(legs: list[dict]) -> dict:
    """Model probability of the whole parlay, with same-game correlation. Returns joint, independent, per-game detail."""
    probs = [l.get("model_prob") for l in legs]
    if not legs or any(p is None or pd.isna(p) for p in probs):
        return {"joint": None, "independent": None, "games": [], "note": "Some legs have no model probability."}
    independent = float(np.prod(probs))
    joint, games = 1.0, []
    by_game: dict = {}
    for l in legs:
        by_game.setdefault(l.get("game_id"), []).append(l)
    for gid, gl in by_game.items():
        p_ind = float(np.prod([l["model_prob"] for l in gl]))
        if len(gl) == 1 or gid is None:
            joint *= p_ind
            continue
        game = [l for l in gl if l["market"] in GAME_MARKETS]
        td = [l for l in gl if l["market"] in TD_MARKETS]
        yd = [l for l in gl if l["market"] in YARD_MARKETS]
        other = [l for l in gl if l not in game + td + yd]
        lg, why = _game_lift(game)
        lt, why2 = _td_lift(td, game) if why is None else (1.0, None)
        ly = _yard_lift(yd, td, game)
        lift = lg * lt * ly
        why = why or why2
        p_game = 0.0 if why else min(p_ind * lift, min(l["model_prob"] for l in gl))
        joint *= p_game
        games.append({"game_id": gid, "legs": len(gl), "independent": p_ind, "joint": p_game, "lift": lift,
                      "impossible": why, "unmodeled": len(other)})
    return {"joint": joint, "independent": independent, "games": games,
            "note": None if not any(g["unmodeled"] for g in games) else "'Other' legs are treated as independent."}


def book_parlay_odds(legs: list[dict]):
    """The book's price if every leg is priced independently (how books price cross-game parlays)."""
    ps = [american_to_prob(l.get("vegas_odds")) for l in legs]
    if not legs or any(p is None for p in ps):
        return None
    dec = float(np.prod([1 / p for p in ps]))
    return (dec - 1) * 100 if dec >= 2 else -100 / (dec - 1)
