"""Draft grades from big-board value, team need, and trade value."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .trade_value import pick_value

LETTERS = [(97, "A+"), (92, "A"), (88, "A-"), (84, "B+"), (80, "B"), (76, "B-"), (72, "C+"),
           (68, "C"), (64, "C-"), (58, "D+"), (52, "D"), (0, "F")]


def letter(score: float) -> str:
    for cut, l in LETTERS:
        if score >= cut:
            return l
    return "F"


def pick_score(overall: int, rank: int, need: float) -> float:
    """~80 for a fair pick at a moderate need; steals and need fits push it up."""
    ratio = pick_value(rank) / pick_value(overall)
    s = 80 + 18 * math.log2(ratio) + 14 * (need - 0.4)
    return max(30.0, min(100.0, s))


def trade_score(gave: float, got: float) -> float:
    if gave <= 0:
        return 100.0
    return max(30.0, min(100.0, 80 + 28 * math.log2(max(got, 1) / gave)))


def pick_note(overall: int, rank: int) -> str:
    d = overall - rank
    if d >= 25:
        return "Big steal"
    if d >= 8:
        return "Value"
    if d <= -40:
        return "Major reach"
    if d <= -15:
        return "Reach"
    return "Fair"


@dataclass
class TeamReport:
    team: str
    picks: list[dict]
    trades: list[dict]
    class_score: float
    overall_score: float

    @property
    def grade(self) -> str:
        return letter(self.overall_score)


def team_report(engine, team: str) -> TeamReport:
    picks = []
    for s in engine.selections:
        if s.team != team:
            continue
        sc = pick_score(s.overall, s.rank, s.need)
        picks.append({"round": s.round, "pick": s.overall, "in_round": s.in_round, "name": s.name, "pos": s.pos,
                      "school": s.school, "rank": s.rank, "need": s.need, "score": sc, "grade": letter(sc),
                      "note": pick_note(s.overall, s.rank)})
    trades = []
    for t in engine.trades:
        if team not in (t.team_a, t.team_b):
            continue
        mine_a = t.team_a == team
        gave, got = (t.a_value, t.b_value) if mine_a else (t.b_value, t.a_value)
        partner = t.team_b if mine_a else t.team_a
        sc = trade_score(gave, got)
        trades.append({"partner": partner, "gave": t.a_gives if mine_a else t.b_gives,
                       "got": t.b_gives if mine_a else t.a_gives, "gave_value": gave, "got_value": got,
                       "score": sc, "grade": letter(sc), "at": t.at_overall, "initiated_by": t.initiated_by})
    if picks:
        w = [pick_value(p["pick"]) for p in picks]
        class_score = sum(p["score"] * wi for p, wi in zip(picks, w)) / sum(w)
    else:
        class_score = 70.0
    adj = sum(0.15 * (t["score"] - 80) for t in trades)
    overall = max(30.0, min(100.0, class_score + max(-10.0, min(10.0, adj))))
    return TeamReport(team, picks, trades, class_score, overall)
