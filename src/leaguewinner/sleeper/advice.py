"""Waiver and trade recommendations.

Each team's utility mixes two things, weighted by where the team stands:

    U = lam * (rest-of-season starting-lineup points / league average)
      + (1 - lam) * (depth-discounted dynasty value / league average)

lam is high for contenders (points now matter) and low for rebuilders (future value matters).
A trade is suggested only if it raises BOTH teams' utility and is roughly fair by consensus
dynasty value, so it has a realistic chance of being accepted.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np
import pandas as pd

from leaguewinner.sleeper.league import SLOT_ELIGIBLE, SLOT_ORDER, League

LAMBDA = {"contender": 0.6, "middle": 0.35, "rebuilder": 0.05}
FAIRNESS = 0.15          # max relative gap in consolidated consensus value
PACKAGE_WEIGHTS = (1.0, 0.75, 0.6)
DECAY = 0.96


def _lineup_total(items: list[tuple[str, str, float]], slots: list[str]) -> float:
    """items: (id, pos, points). Greedy fill of nested slot types (optimal for these slots)."""
    items = sorted(items, key=lambda x: -x[2])
    used: set[str] = set()
    total = 0.0
    for slot in sorted((s for s in slots if s in SLOT_ELIGIBLE), key=SLOT_ORDER.index):
        elig = SLOT_ELIGIBLE[slot]
        for pid, pos, pts in items:
            if pid not in used and pos in elig:
                used.add(pid)
                total += pts
                break
    return total


def _lineup_ids(items: list[tuple[str, str, float]], slots: list[str]) -> set[str]:
    items = sorted(items, key=lambda x: -x[2])
    used: set[str] = set()
    for slot in sorted((s for s in slots if s in SLOT_ELIGIBLE), key=SLOT_ORDER.index):
        for pid, pos, _ in items:
            if pid not in used and pos in SLOT_ELIGIBLE[slot]:
                used.add(pid)
                break
    return used


def _dyn_total(values: list[float]) -> float:
    v = np.sort(np.asarray(values, dtype=float))[::-1]
    return float((v * DECAY ** np.arange(len(v))).sum())


def package_value(values: list[float]) -> float:
    v = sorted(values, reverse=True)
    return sum(w * x for w, x in zip(PACKAGE_WEIGHTS, v))


@dataclass
class Asset:
    id: str
    label: str
    pos: str          # QB/RB/WR/TE or PICK
    dyn: float        # consensus dynasty value today (what the market / other managers see)
    ros: float
    startable: bool   # False for injured-reserve / taxi (can't start this week)
    future: float = 0.0   # value two seasons out: age curve + injury history (rebuild lens)
    age: float | None = None
    injury: str = ""
    ppg: float = 0.0  # projected points per game when healthy

    def value_for(self, status: str) -> float:
        """Dynasty value as this team would weigh it: rebuilders look two years out, contenders
        at today's value, bubble teams halfway between."""
        if status == "rebuilder":
            return self.future
        if status == "middle":
            return 0.5 * (self.dyn + self.future)
        return self.dyn


class TeamModel:
    def __init__(self, lg: League, rid: int):
        self.lg, self.rid = lg, rid
        self.status = lg.teams.loc[rid, "status"]
        self.lam = LAMBDA[self.status]
        t = lg.teams.loc[rid]
        roster = lg.roster(rid)
        def label(r):
            inj = r.injury_status if isinstance(r.injury_status, str) else ""
            return f"{r.name} ({inj})" if inj in ("IR", "Out", "PUP", "Sus", "Doubtful") else r.name

        self.assets = {r.sleeper_id: Asset(r.sleeper_id, label(r), r.pos, r.dyn_value, r.ros_points,
                                           r.sleeper_id not in t["taxi"], r.future_value,
                                           None if pd.isna(r.age) else float(r.age),
                                           r.injury_status if isinstance(r.injury_status, str) else "",
                                           r.proj_ppg)
                       for r in roster.itertuples()}
        for p in lg.picks[lg.picks["owner"] == rid].itertuples():
            # picks only gain value for a rebuilder as the draft nears; treat as worth today's value
            self.assets[p.pick_id] = Asset(p.pick_id, p.label, "PICK", p.dyn_value, 0.0, False, p.dyn_value)

    def utility(self, assets: dict[str, Asset], norm_ros: float, norm_dyn: float) -> float:
        lineup = _lineup_total([(a.id, a.pos, a.ros) for a in assets.values()
                                if a.pos != "PICK" and a.startable], self.lg.slots)
        dyn = _dyn_total([a.value_for(self.status) for a in assets.values()])
        return self.lam * lineup / norm_ros + (1 - self.lam) * dyn / norm_dyn

    def components(self, assets: dict[str, Asset]) -> tuple[float, float]:
        lineup = _lineup_total([(a.id, a.pos, a.ros) for a in assets.values()
                                if a.pos != "PICK" and a.startable], self.lg.slots)
        return lineup, _dyn_total([a.value_for(self.status) for a in assets.values()])


def _norms(lg: League) -> tuple[float, float]:
    return float(lg.teams["ros_lineup"].mean()), float(lg.teams["dyn_roster"].mean())


def find_trades(lg: League, my_rid: int, top_mine: int = 18, top_theirs: int = 20,
                per_team: int = 2) -> pd.DataFrame:
    norm_ros, norm_dyn = _norms(lg)
    me = TeamModel(lg, my_rid)
    u_me0 = me.utility(me.assets, norm_ros, norm_dyn)
    ros_me0, dyn_me0 = me.components(me.assets)

    def pool(tm: TeamModel, n: int) -> list[Asset]:
        players = sorted((a for a in tm.assets.values() if a.pos != "PICK"),
                         key=lambda a: -(a.dyn + 25 * a.ros))[:n]
        picks = sorted((a for a in tm.assets.values() if a.pos == "PICK" and a.dyn >= 100),
                       key=lambda a: -a.dyn)[:6]
        return players + picks

    def starters(tm: TeamModel) -> set[str]:
        """Their healthy-lineup starters (per-game projection, ignoring this week's injuries), so
        a starting QB who is out short-term still counts as a starter."""
        ids = _lineup_ids([(a.id, a.pos, a.ppg) for a in tm.assets.values()
                           if a.pos != "PICK" and a.startable], lg.slots)
        # QBs are scarce when two can start: also keep the QB who covers byes and injuries
        n_qb = sum(s_ in ("QB", "SUPER_FLEX") for s_ in lg.slots) + 1
        qbs = sorted((a for a in tm.assets.values() if a.pos == "QB" and a.startable), key=lambda a: -a.ppg)
        return ids | {a.id for a in qbs[:n_qb]}

    selling = me.status == "rebuilder"
    if selling:
        # sell mode: offer only healthy veterans who are helping now or about to lose value to age
        mine = sorted((a for a in me.assets.values() if a.pos != "PICK" and a.ros > 0
                       and a.injury not in INJURED
                       and ((a.age or 0) >= 26 or a.future < 0.9 * a.dyn)),
                      key=lambda a: -a.dyn)[:12]
        shapes = [(1, 1), (1, 2), (1, 3), (2, 2), (2, 3)]
    else:
        mine = pool(me, top_mine)
        shapes = [(1, 1), (2, 1), (1, 2)]
    rows = []
    for rid in lg.teams.index:
        if rid == my_rid:
            continue
        them = TeamModel(lg, rid)
        u_th0 = them.utility(them.assets, norm_ros, norm_dyn)
        ros_th0, dyn_th0 = them.components(them.assets)
        if them.status != "rebuilder":
            # teams chasing a title don't give up their current starters
            protected = starters(them)
            if selling:
                their_players = sorted((a for a in them.assets.values()
                                        if a.pos != "PICK" and a.id not in protected),
                                       key=lambda a: -a.future)[:12]
                their_picks = sorted((a for a in them.assets.values() if a.pos == "PICK" and a.dyn >= 40),
                                     key=lambda a: -a.dyn)[:8]
                theirs = their_players + their_picks
            else:
                theirs = [a for a in pool(them, top_theirs + 8) if a.id not in protected][:top_theirs + 6]
        else:
            theirs = pool(them, top_theirs)
        found = []
        for n_give, n_get in shapes:
            for give in combinations(mine, n_give):
                if all(a.pos == "PICK" for a in give) and n_give == 2:
                    continue
                pv_give = package_value([a.dyn for a in give])
                if pv_give < 150:
                    continue
                for get in combinations(theirs, n_get):
                    if me.status == "rebuilder" and not rebuild_ok(give, get):
                        continue
                    pv_get = package_value([a.dyn for a in get])
                    if abs(pv_give - pv_get) > FAIRNESS * max(pv_give, pv_get):
                        continue
                    new_me = {k: v for k, v in me.assets.items() if k not in {a.id for a in give}}
                    new_me.update({a.id: a for a in get})
                    new_th = {k: v for k, v in them.assets.items() if k not in {a.id for a in get}}
                    new_th.update({a.id: a for a in give})
                    d_me = me.utility(new_me, norm_ros, norm_dyn) - u_me0
                    d_th = them.utility(new_th, norm_ros, norm_dyn) - u_th0
                    if d_me <= 0.002 or d_th < 0.002:
                        continue
                    ros_me, dyn_me = me.components(new_me)
                    ros_th, dyn_th = them.components(new_th)
                    found.append({
                        "partner_roster": rid, "partner": lg.teams.loc[rid, "team_name"],
                        "partner_status": them.status,
                        "give": " + ".join(_desc(a) for a in give),
                        "get": " + ".join(_desc(a) for a in get),
                        "give_ids": [a.id for a in give], "get_ids": [a.id for a in get],
                        "give_value": pv_give, "get_value": pv_get,
                        "give_raw": sum(a.dyn for a in give), "get_raw": sum(a.dyn for a in get),
                        "my_gain": d_me, "their_gain": d_th,
                        "my_dyn_change": dyn_me - dyn_me0, "my_ros_change": ros_me - ros_me0,
                        "their_ros_change": ros_th - ros_th0, "their_dyn_change": dyn_th - dyn_th0,
                    })
        found.sort(key=lambda r: -r["my_gain"])
        seen: set[str] = set()
        for r in found:
            lead = r["give_ids"][0] + "|" + r["get_ids"][0]
            if lead in seen:
                continue
            seen.add(lead)
            r["why"] = _explain(lg, r)
            rows.append(r)
            if sum(x["partner_roster"] == rid for x in rows) >= per_team:
                break
    return pd.DataFrame(rows).sort_values("my_gain", ascending=False).reset_index(drop=True) if rows else pd.DataFrame()


INJURED = {"IR", "PUP", "Out", "Sus", "Doubtful"}


def _desc(a: Asset) -> str:
    return a.label if a.pos == "PICK" or a.age is None else f"{a.label}, {a.age:.0f}"


def _value_age(assets) -> float | None:
    """Value-weighted age of the players in a package (picks count as age 21)."""
    pairs = [((a.age if a.age is not None else 25) if a.pos != "PICK" else 21.0, a.dyn) for a in assets]
    tot = sum(v for _, v in pairs)
    return sum(a * v for a, v in pairs) / tot if tot else None


def rebuild_ok(give, get) -> bool:
    """Guardrails when I'm rebuilding: never get older, never take on injured veterans, and
    don't buy players whose value is about to fall off the age cliff."""
    for a in get:
        if a.pos == "PICK":
            continue
        if a.injury in INJURED and (a.age or 99) > 24:
            return False
        if a.future < 0.85 * a.dyn:
            return False
    g_age, r_age = _value_age(give), _value_age(get)
    return g_age is None or r_age is None or r_age <= g_age


def _explain(lg: League, r: dict) -> str:
    t = lg.teams.loc[r["partner_roster"]]
    parts = []
    record = f"{t['wins']}-{t['losses']}"
    who = {"contender": f"they're contending ({record})", "middle": f"they're on the playoff bubble ({record})",
           "rebuilder": f"they're rebuilding ({record})"}[r["partner_status"]]
    if r["their_ros_change"] >= 5:
        parts.append(f"{who} and add {r['their_ros_change']:+.0f} projected starting points the rest of the way")
    elif r["their_dyn_change"] > 0:
        parts.append(f"{who} and gain long-term value")
    else:
        parts.append(who)
    needs = [p for p in ("QB", "RB", "WR", "TE") if t[f"{p}_need"] < -0.1]
    if needs:
        parts.append("their weak spots: " + "/".join(needs))
    n_give, n_get = len(r["give_ids"]), len(r["get_ids"])
    diff = r["get_raw"] - r["give_raw"]
    if n_give > n_get:
        mine = f"you turn {n_give} pieces into 1 better one (raw value {diff:+,.0f})"
    elif n_get > n_give:
        mine = f"you get {n_get} pieces for 1 (raw value {diff:+,.0f})"
    else:
        mine = f"raw value {diff:+,.0f} for you"
    if r["my_ros_change"] <= -5:
        mine += f"; you give up {-r['my_ros_change']:.0f} projected points this season"
    elif r["my_ros_change"] >= 5:
        mine += f"; you add {r['my_ros_change']:.0f} projected points this season"
    parts.append(mine)
    return "; ".join(parts)


def waiver_targets(lg: League, my_rid: int, n: int = 15) -> pd.DataFrame:
    """Free agents ranked by how much they raise my utility after dropping my least useful
    non-IR, non-taxi player."""
    norm_ros, norm_dyn = _norms(lg)
    me = TeamModel(lg, my_rid)
    u0 = me.utility(me.assets, norm_ros, norm_dyn)
    reserve = lg.teams.loc[my_rid, "reserve"]
    taxi = lg.teams.loc[my_rid, "taxi"]
    droppable = [a for a in me.assets.values() if a.pos != "PICK" and a.id not in reserve and a.id not in taxi]
    # best drop = the one whose removal costs the least utility
    drop_cost = []
    for a in droppable:
        rest = {k: v for k, v in me.assets.items() if k != a.id}
        drop_cost.append((u0 - me.utility(rest, norm_ros, norm_dyn), a))
    drop_cost.sort(key=lambda x: x[0])
    drop_options = [a for _, a in drop_cost[:3]]

    fa = lg.players[~lg.players["sleeper_id"].isin(lg.roster_of.keys())]
    fa = fa[(fa["team"] != "FA") | (fa["dyn_value"] > 0)]
    fa = fa.assign(_s=fa["dyn_value"] + 25 * fa["ros_points"]).nlargest(80, "_s")
    rows = []
    for r in fa.itertuples():
        add = Asset(r.sleeper_id, r.name, r.pos, r.dyn_value, r.ros_points, True)
        best = None
        for drop in drop_options:
            new = {k: v for k, v in me.assets.items() if k != drop.id}
            new[add.id] = add
            gain = me.utility(new, norm_ros, norm_dyn) - u0
            if best is None or gain > best[0]:
                best = (gain, drop)
        rows.append({"add": r.name, "pos": r.pos, "team": r.team, "age": r.age,
                     "dyn_value": r.dyn_value, "proj_ppg": r.proj_ppg, "ros_points": r.ros_points,
                     "injury": r.injury_status, "trending_adds": lg.trending.get(r.sleeper_id, 0),
                     "drop": best[1].label, "gain": best[0]})
    out = pd.DataFrame(rows)
    return out[out["gain"] > 0].nlargest(n, "gain").reset_index(drop=True)


def drop_candidates(lg: League, my_rid: int, n: int = 5) -> pd.DataFrame:
    norm_ros, norm_dyn = _norms(lg)
    me = TeamModel(lg, my_rid)
    u0 = me.utility(me.assets, norm_ros, norm_dyn)
    rows = []
    for a in me.assets.values():
        if a.pos == "PICK":
            continue
        rest = {k: v for k, v in me.assets.items() if k != a.id}
        rows.append({"player": a.label, "pos": a.pos, "dyn_value": a.dyn, "ros_points": a.ros,
                     "cost_to_drop": u0 - me.utility(rest, norm_ros, norm_dyn)})
    return pd.DataFrame(rows).nsmallest(n, "cost_to_drop").reset_index(drop=True)


def diversify(trades: pd.DataFrame, n: int = 8, max_per_asset: int = 2) -> pd.DataFrame:
    """Pick a varied shortlist: one idea per partner first, then seconds; none of my assets in
    more than ``max_per_asset`` ideas."""
    if trades.empty:
        return trades
    chosen, used, partners = [], {}, {}
    for limit in (1, 2):
        for i, r in trades.iterrows():
            if len(chosen) >= n or i in chosen:
                continue
            if partners.get(r["partner_roster"], 0) >= limit:
                continue
            if any(used.get(a, 0) >= max_per_asset for a in r["give_ids"]):
                continue
            chosen.append(i)
            partners[r["partner_roster"]] = partners.get(r["partner_roster"], 0) + 1
            for a in r["give_ids"]:
                used[a] = used.get(a, 0) + 1
    return trades.loc[chosen].sort_values("my_gain", ascending=False).reset_index(drop=True)
