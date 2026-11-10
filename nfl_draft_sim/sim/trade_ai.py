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
    counter: "TradeProposal | None" = None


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


CPU_TRADE_RATE = {1: 0.11, 2: 0.06, 3: 0.04}


def cpu_trade_up(engine, seed: int = 0) -> TradeProposal | None:
    """Maybe arrange a trade-up between two CPU teams for the pick on the clock.

    The team on the clock trades down only if its board is flat at the top (several
    similarly valued options). The team moving up must covet a player who won't last:
    a strong need at his position, or a QB for a QB-needy team. Priced on the market
    chart plus the usual trade-up premium.
    """
    pick = engine.current_pick()
    if pick is None or pick.owner in engine.user_teams:
        return None
    rng = random.Random(f"cpu-{seed}-{pick.overall}")
    if rng.random() > CPU_TRADE_RATE.get(pick.round, 0.0):
        return None
    chart = engine.s.chart
    seller = pick.owner
    mine = engine._team_view(seller, engine.available_board())
    from . import cpu_drafter
    s_scores = cpu_drafter.score_players(mine, engine.needs.team_needs(seller), engine.pos_value,
                                         pick.overall)["score"].tolist()
    if len(s_scores) >= 3 and s_scores[0] > 1.35 * s_scores[2]:
        return None   # a clear favorite at this pick: stay and take him
    best = None
    for q in engine.upcoming_picks(14)[2:]:
        buyer = q.owner
        if buyer in engine.user_teams or buyer == seller:
            continue
        tgt = engine.cpu_target(buyer, pick.overall)
        if tgt is None:
            continue
        qb = tgt["pos"] == "QB" and tgt["need"] > 0.7
        if not (qb or (tgt["need"] >= 0.6 and tgt["rank"] <= pick.overall + 3)):
            continue
        motive = tgt["need"] * (1.5 if qb else 1.0) / (1 + (q.overall - pick.overall) / 10)
        if best is None or motive > best[0]:
            best = (motive, buyer, q, qb)
    if best is None:
        return None
    _, buyer, q, qb = best
    premium = 1.0 + rng.uniform(0.02, 0.10) + (0.10 if qb else 0.0)
    need_val = pick.value(chart) * premium - q.value(chart)
    pool = [p for p in engine.team_picks(buyer) if p.pid != q.pid][:16]
    extras = _package(pool, need_val, chart, q.year)
    if not extras:
        return None
    return TradeProposal(user_team=seller, cpu_team=buyer, user_gives=[pick.pid],
                         cpu_gives=[q.pid] + [p.pid for p in extras])


# ----------------------------------------------------------------------------------------------- trade finder
def _user_pool(engine, team: str, exclude: list[str], limit: int = 22):
    """A team's most valuable tradable picks, for building packages."""
    picks = [p for p in engine.team_picks(team) if p.pid not in exclude]
    picks.sort(key=lambda p: -p.value(engine.s.chart))
    return picks[:limit]


def counter_offer(engine, prop: TradeProposal) -> TradeProposal | None:
    """The cheapest addition of the user's picks (1-2) that would make the CPU accept."""
    if engine.evaluate(prop).accepted:
        return None
    chart = engine.s.chart
    pool = _user_pool(engine, prop.user_team, prop.user_gives + prop.cpu_gives)
    best, best_val = None, None
    for size in (1, 2, 3):
        for combo in combinations(pool[:16] if size == 3 else pool, size):
            trial = TradeProposal(prop.user_team, prop.cpu_team, prop.user_gives + [p.pid for p in combo],
                                  list(prop.cpu_gives))
            if trade_ai_accepts(engine, trial):
                add = sum(p.value(chart) for p in combo)
                if best_val is None or add < best_val:
                    best, best_val = trial, add
        if best is not None:
            break
    return best


def trade_ai_accepts(engine, prop: TradeProposal) -> bool:
    return evaluate(engine, prop, engine.s.difficulty, engine.s.seed).accepted


def what_it_takes(engine, user_team: str, target_pid: str) -> TradeProposal | None:
    """Cheapest package of the user's picks (up to 3) the target pick's owner accepts."""
    target = engine.pick_by_id[target_pid]
    if target.owner in engine.user_teams or target.used:
        return None
    chart = engine.s.chart
    pool = _user_pool(engine, user_team, [], limit=14)
    best, best_key = None, None
    for size in (1, 2, 3):
        for combo in combinations(pool, size):
            trial = TradeProposal(user_team, target.owner, [p.pid for p in combo], [target_pid])
            if trade_ai_accepts(engine, trial):
                total = sum(p.value(chart) for p in combo)
                future = sum(p.year > target.year for p in combo)
                key = (total * (1 + 0.04 * future), size)
                if best_key is None or key < best_key:
                    best, best_key = trial, key
    return best


@dataclass
class ShopOffer:
    proposal: TradeProposal
    value: float          # chart value the user receives
    motivated: bool       # the team covets a player at this pick


def shop_pick(engine, user_team: str, pick_pid: str) -> list[ShopOffer]:
    """Call every CPU team: what would you give for this pick? Best offers first.

    Motivated teams (a player they want is likely there) pay a trade-up premium; the rest
    only offer what they'd accept themselves, i.e. a bit under chart value.
    """
    pick = engine.pick_by_id[pick_pid]
    chart = engine.s.chart
    rng = random.Random(f"shop-{engine.s.seed}-{pick_pid}")
    offers = []
    for team in engine.meta.index:
        if team in engine.user_teams:
            continue
        pool = [p for p in engine.team_picks(team)][:40]
        pool.sort(key=lambda p: (p.year, p.overall or 999, p.round))
        pool = pool[:12]
        motivated = False
        if pick.year == engine.order[0].year and not pick.used:
            tgt = engine.cpu_target(team, pick.overall)
            motivated = tgt is not None and tgt["need"] >= 0.55 and tgt["rank"] <= pick.overall + 3
        best, best_val = None, 0.0
        if motivated:
            cap = pick.value(chart) * (1.0 + rng.uniform(0.02, 0.10))
            for size in (1, 2, 3):
                for combo in combinations(pool, size):
                    v = sum(p.value(chart) for p in combo)
                    if cap * 0.97 <= v <= cap * 1.08 and (best is None or abs(v - cap) < abs(best_val - cap)):
                        best, best_val = combo, v
        if best is None:
            motivated = False
            for size in (1, 2, 3):
                for combo in combinations(pool, size):
                    v = sum(p.value(chart) for p in combo)
                    if v <= best_val or v > pick.value(chart) * 1.02:
                        continue
                    trial = TradeProposal(user_team, team, [pick_pid], [p.pid for p in combo])
                    if trade_ai_accepts(engine, trial):
                        best, best_val = combo, v
        if best:
            offers.append(ShopOffer(TradeProposal(user_team, team, [pick_pid], [p.pid for p in best]),
                                    best_val, motivated))
    offers.sort(key=lambda o: -o.value)
    return offers
