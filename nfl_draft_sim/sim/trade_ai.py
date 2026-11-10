"""CPU trade logic: evaluating user proposals and generating CPU trade-up offers.

Values are in pick-chart points (see trade_value.py). A CPU team accepts when
what it receives (adjusted for its needs, with diminishing returns for piles of
lesser assets) beats what it gives up by a margin that grows with difficulty.
"""
from __future__ import annotations

import hashlib
import random
from itertools import combinations
from dataclasses import dataclass, field

from .trade_value import pick_value, value_to_pick


@dataclass
class TradeProposal:
    user_team: str
    cpu_team: str
    user_gives: list[str] = field(default_factory=list)   # asset ids: pick pids or player pids
    cpu_gives: list[str] = field(default_factory=list)


@dataclass
class TradeVerdict:
    accepted: bool
    message: str
    value_in: float      # what the CPU receives (its own valuation)
    value_out: float     # what the CPU gives up (its own valuation)
    required: float


def _noise(key: str, spread: float) -> float:
    """Deterministic per-proposal noise so resubmitting the same deal gets the same answer."""
    h = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return (h * 2 - 1) * spread


def margin_for(difficulty: float) -> float:
    """Premium over even value the CPU demands. difficulty 0 -> ~1%, 1 -> ~18%."""
    return 0.01 + 0.17 * difficulty


def _stack(values: list[float]) -> float:
    """Diminishing returns: teams prefer one great asset over several lesser ones."""
    return sum(v * (0.92 ** i) for i, v in enumerate(sorted(values, reverse=True)))


def cpu_valuation(engine, team: str, assets: list[str], receiving: bool) -> float:
    vals = []
    for a in assets:
        base = engine.asset_value(a)
        if engine.is_player(a):
            p = engine.player(a)
            need = engine.needs.need(team, p["group"])
            if receiving:
                base *= 0.8 + 0.5 * need
            else:
                base *= 0.9 + 0.4 * need
                if p["group"] == "QB" and engine.is_starting_qb(a):
                    base *= 1.6  # franchises don't give away their starter cheaply
        vals.append(base)
    return _stack(vals) if receiving else sum(vals)


def evaluate(engine, prop: TradeProposal, difficulty: float, seed: int = 0) -> TradeVerdict:
    if not prop.user_gives and not prop.cpu_gives:
        return TradeVerdict(False, "Empty proposal.", 0, 0, 0)
    v_in = cpu_valuation(engine, prop.cpu_team, prop.user_gives, receiving=True)
    v_out = cpu_valuation(engine, prop.cpu_team, prop.cpu_gives, receiving=False)
    key = f"{seed}|{prop.cpu_team}|{sorted(prop.user_gives)}|{sorted(prop.cpu_gives)}"
    margin = max(0.0, margin_for(difficulty) + _noise(key, 0.04))
    required = v_out * (1 + margin)
    name = engine.team_name(prop.cpu_team)
    if v_out == 0:
        return TradeVerdict(True, f"The {name} happily accept the gift.", v_in, v_out, required)
    if v_in >= required:
        tone = "jump at" if v_in > required * 1.15 else "accept"
        return TradeVerdict(True, f"The {name} {tone} the deal.", v_in, v_out, required)
    short = required - v_in
    ratio = v_in / required if required else 0
    if ratio < 0.6:
        msg = f"The {name} hang up the phone. That's nowhere close."
    elif ratio < 0.85:
        msg = f"The {name} decline. They'd need significantly more value."
    else:
        msg = f"The {name} decline, but it's close."
    chart = engine.s.chart
    if short >= pick_value(1, chart):
        msg += f" Gap is roughly {short:,.0f} points (more than the No. 1 overall pick is worth)."
    else:
        msg += f" Gap is roughly {short:,.0f} points (about the value of pick #{value_to_pick(short, chart)})."
    return TradeVerdict(False, msg, v_in, v_out, required)


def _package(pool, need_val: float, chart: str, current_year: int):
    """Pick the 1-3 pick package that covers ``need_val`` with the least overshoot.

    Current-year picks are preferred over future ones (teams trading up usually spend
    this year's capital first), and future firsts are only used when nothing else fits.
    """
    best, best_key = None, None
    for size in (1, 2, 3):
        for combo in combinations(pool, size):
            total = sum(p.value(chart) for p in combo)
            if total < need_val:
                continue
            future = sum(p.year > current_year for p in combo)
            future_firsts = sum(p.year > current_year and p.round == 1 for p in combo)
            key = (future_firsts, total / need_val - 1 + 0.06 * future + 0.03 * size)
            if best_key is None or key < best_key:
                best, best_key = combo, key
    return list(best) if best else None


def generate_offers(engine, max_offers: int = 2, seed: int = 0) -> list[TradeProposal]:
    """CPU teams picking soon after the user's current pick offer to trade up for it.

    Offers are priced on the market (Jimmy Johnson-style) chart by default, plus the
    premium teams typically pay to move up, which is how real trade-ups are priced.
    """
    pick = engine.current_pick()
    if pick is None or not engine.is_user_turn():
        return []
    chart = engine.s.chart
    rng = random.Random(f"{seed}-{pick.overall}")
    user = pick.owner
    upcoming = engine.upcoming_picks(20)
    seen, offers = set(), []
    for q in upcoming:
        t = q.owner
        if t in seen or t in engine.user_teams:
            continue
        seen.add(t)
        target = engine.cpu_target(t, pick.overall)
        if target is None:
            continue
        rank, need = target["rank"], target["need"]
        # motivated if a valued player is there now and might not last
        if rank > pick.overall + 4 or need < 0.45 or rng.random() > 0.45:
            continue
        # Real trade-ups pay ~1.02-1.10x the market value of the pick they get in total;
        # QB-hungry teams pay up more (2021 SF -> #3 was ~1.18x).
        premium = 1.0 + rng.uniform(0.02, 0.10)
        if target["pos"] == "QB" and need > 0.7:
            premium += 0.10
        need_val = pick.value(chart) * premium - q.value(chart)
        pool = [p for p in engine.team_picks(t) if p.pid != q.pid]
        pool.sort(key=lambda p: (p.year, p.overall or 999, p.round))
        pool = pool[:16]
        extras = _package(pool, need_val, chart, q.year)
        if not extras:
            continue
        offers.append(TradeProposal(user_team=user, cpu_team=t, user_gives=[pick.pid],
                                    cpu_gives=[q.pid] + [p.pid for p in extras]))
        if len(offers) >= max_offers:
            break
    return offers
