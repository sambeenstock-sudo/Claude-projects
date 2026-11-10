"""Draft pick inventory for the current draft plus two future years."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .data_sources import DRAFT_YEAR, FUTURE_YEARS
from .trade_value import future_pick_value, pick_value


@dataclass
class Pick:
    year: int
    round: int
    original: str
    owner: str
    overall: int | None = None        # known for the current draft only
    in_round: int | None = None
    comp: bool = False
    proj_slot: float = 16.5           # projected slot within the round (future picks)
    used: bool = False

    @property
    def pid(self) -> str:
        if self.overall is not None:
            return f"{self.year}-{self.overall:03d}"
        return f"{self.year}-R{self.round}-{self.original}"

    def label(self, with_owner: bool = False) -> str:
        if self.overall is not None:
            s = f"{self.year} R{self.round} #{self.overall}"
            if self.comp:
                s += " (comp)"
        else:
            s = f"{self.year} R{self.round}"
        if self.original != self.owner or with_owner:
            s += f" (via {self.original})" if self.original != self.owner else f" ({self.owner})"
        return s

    def value(self, chart: str = "analytics") -> float:
        if self.overall is not None:
            return pick_value(self.overall, chart)
        return future_pick_value(self.round, self.proj_slot, self.year - DRAFT_YEAR, chart)


def build_picks(order: list[str], trades: pd.DataFrame, comp: pd.DataFrame,
                rounds: int = 7) -> list[Pick]:
    """Build all picks. ``order`` is the round-1 draft order (pick 1 -> 32)."""
    slot = {t: i + 1 for i, t in enumerate(order)}
    picks: list[Pick] = []

    # Current draft: 7 rounds of the base order, comp picks appended to rounds 3-7.
    for rnd in range(1, 8):
        rnd_picks = [Pick(DRAFT_YEAR, rnd, t, t) for t in order]
        comp_rows = comp[comp["round"] == rnd] if len(comp) else comp
        # comp picks ordered by the receiving team's draft slot (approximation of the formula order)
        for t in sorted(comp_rows["team"].tolist(), key=lambda x: slot[x]) if len(comp_rows) else []:
            rnd_picks.append(Pick(DRAFT_YEAR, rnd, t, t, comp=True))
        picks.extend(rnd_picks)
    overall = 0
    in_round: dict[int, int] = {}
    for p in picks:
        overall += 1
        in_round[p.round] = in_round.get(p.round, 0) + 1
        p.overall, p.in_round = overall, in_round[p.round]

    # Future drafts: slots unknown; project from current standing, regressed toward the middle.
    for year in FUTURE_YEARS:
        regress = 0.5 if year == DRAFT_YEAR + 1 else 0.25
        for rnd in range(1, 8):
            for t in order:
                proj = 16.5 + (slot[t] - 16.5) * regress
                picks.append(Pick(year, rnd, t, t, proj_slot=proj))

    _apply_trades(picks, trades)
    return picks


def _apply_trades(picks: list[Pick], trades: pd.DataFrame) -> None:
    def find(year, rnd, orig):
        return [p for p in picks if p.year == year and p.round == rnd and p.original == orig and not p.comp]

    conditional = []
    for _, tr in trades.iterrows():
        if tr["condition"]:
            conditional.append(tr)
            continue
        for p in find(tr["year"], tr["round"], tr["original_team"]):
            p.owner = tr["new_owner"]
    # e.g. "earlier_of:DAL;GB" -> new owner gets the earlier of those two picks
    for tr in conditional:
        kind, _, arg = tr["condition"].partition(":")
        if kind != "earlier_of":
            continue
        cands = [p for t in arg.split(";") for p in find(tr["year"], tr["round"], t)]
        if not cands:
            continue
        key = (lambda p: p.overall) if cands[0].overall is not None else (lambda p: p.proj_slot)
        min(cands, key=key).owner = tr["new_owner"]
