"""Team needs by position.

``NeedsModel`` keeps each team's ratings per position group and recomputes a
single (team, group) cell when a player is drafted or traded, so needs evolve
during the draft without recomputing the whole league. League averages are
frozen at draft start.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .players import PEAK_AGE, STARTERS

FILL_RATING = 45.0  # rating used for an empty starting slot
DRAFTABLE = list(STARTERS)


class NeedsModel:
    def __init__(self, rosters: pd.DataFrame):
        r = rosters[~rosters["expiring"]]  # players gone by the draft don't count
        self.teams = sorted(rosters["team"].unique())
        self.players: dict[tuple[str, str], list[tuple[float, float, str]]] = {
            (t, g): [] for t in self.teams for g in STARTERS}
        for row in r.itertuples():
            if row.group in STARTERS:
                self.players[(row.team, row.group)].append((float(row.rating), float(row.age), row.pid))
        self.drafted: dict[tuple[str, str], int] = {}
        self.base: dict[str, tuple[float, float]] = {}
        for g in STARTERS:
            vals = [self.quality(t, g) for t in self.teams]
            self.base[g] = (float(np.mean(vals)), float(np.std(vals)) or 1.0)

    def quality(self, team: str, group: str) -> float:
        n = STARTERS[group]
        top = sorted((p[0] for p in self.players[(team, group)]), reverse=True)[:n]
        top += [FILL_RATING] * (n - len(top))
        return float(np.average(top, weights=np.linspace(1.0, 0.7, n)))

    def need(self, team: str, group: str) -> float:
        if group not in STARTERS:
            return 0.05  # K / P
        q = self.quality(team, group)
        starters = sorted(self.players[(team, group)], reverse=True)[:STARTERS[group]]
        if group == "QB":
            # QB need is absolute: a good starter means little need; an old one adds urgency.
            need = (86.0 - q) / 12.0
            if starters and starters[0][1] >= 35:
                need += 0.3
        else:
            avg, sd = self.base[group]
            need = 1 / (1 + np.exp(-1.3 * (avg - q) / sd))
            if starters and np.mean([s[1] for s in starters]) > PEAK_AGE[group] + 3:
                need += 0.12  # aging starters
        # each rookie already drafted at this position this draft sharply reduces the need
        n = self.drafted.get((team, group), 0)
        if n:
            need *= (0.2 if group == "QB" else 0.5) ** n
        return float(np.clip(need, 0.0, 1.0))

    def note_draft(self, team: str, group: str) -> None:
        self.drafted[(team, group)] = self.drafted.get((team, group), 0) + 1

    def add(self, team: str, group: str, rating: float, age: float, pid: str) -> None:
        if (team, group) in self.players:
            self.players[(team, group)].append((rating, age, pid))

    def remove(self, team: str, group: str, pid: str) -> None:
        if (team, group) in self.players:
            self.players[(team, group)] = [p for p in self.players[(team, group)] if p[2] != pid]

    def team_needs(self, team: str) -> dict[str, float]:
        return {g: self.need(team, g) for g in STARTERS}

    def table(self) -> pd.DataFrame:
        return pd.DataFrame({t: self.team_needs(t) for t in self.teams}).T
