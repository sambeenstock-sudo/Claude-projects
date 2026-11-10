"""Standings, NFL tiebreakers, playoff seeding and draft order.

Implements the NFL tiebreaking procedures (division, wild card, and the
draft-order rules) from completed regular-season games. Where the official
procedure uses data we don't have (e.g. combined points ranking, net
touchdowns) we use net points as a documented approximation before the coin toss.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class TeamGames:
    results: list = field(default_factory=list)   # (opp, 'W'|'L'|'T', pf, pa)
    schedule: list = field(default_factory=list)  # all opponents incl. unplayed


def _pct(w, l, t):
    g = w + l + t
    return (w + 0.5 * t) / g if g else 0.0


class Standings:
    def __init__(self, games: pd.DataFrame, meta: pd.DataFrame, seed: int = 2027):
        self.meta = meta.set_index("team")
        self.teams = list(self.meta.index)
        self.rng = random.Random(seed)
        self.tg = {t: TeamGames() for t in self.teams}
        done = games.dropna(subset=["home_score", "away_score"])
        for _, g in games.iterrows():
            self.tg[g.home_team].schedule.append(g.away_team)
            self.tg[g.away_team].schedule.append(g.home_team)
        for _, g in done.iterrows():
            h, a, hs, as_ = g.home_team, g.away_team, int(g.home_score), int(g.away_score)
            hr = "W" if hs > as_ else "L" if hs < as_ else "T"
            ar = {"W": "L", "L": "W", "T": "T"}[hr]
            self.tg[h].results.append((a, hr, hs, as_))
            self.tg[a].results.append((h, ar, as_, hs))
        self.games_played = len(done)
        self.last_week = int(done["week"].max()) if len(done) else 0
        self.notes: list[str] = []
        self._compute()

    # ------------------------------------------------------------------ basic records
    def rec(self, team, opps=None):
        w = l = t = 0
        for o, r, _, _ in self.tg[team].results:
            if opps is not None and o not in opps:
                continue
            w += r == "W"; l += r == "L"; t += r == "T"
        return w, l, t

    def pct(self, team, opps=None):
        return _pct(*self.rec(team, opps))

    def div(self, t):
        return self.meta.at[t, "division"]

    def conf(self, t):
        return self.meta.at[t, "conference"]

    def div_teams(self, t):
        return {x for x in self.teams if self.div(x) == self.div(t) and x != t}

    def conf_teams(self, t):
        return {x for x in self.teams if self.conf(x) == self.conf(t) and x != t}

    def sov(self, team):
        beaten = [o for o, r, _, _ in self.tg[team].results if r == "W"]
        return self._combined(beaten)

    def sos(self, team):
        return self._combined(self.tg[team].schedule)

    def _combined(self, opps):
        w = l = t = 0
        for o in opps:
            a, b, c = self.rec(o)
            w += a; l += b; t += c
        return _pct(w, l, t)

    def net_pts(self, team, opps=None):
        return sum(pf - pa for o, _, pf, pa in self.tg[team].results if opps is None or o in opps)

    def common_opps(self, group):
        sets = [{o for o, *_ in self.tg[t].results} - set(group) for t in group]
        return set.intersection(*sets) if sets else set()

    # ------------------------------------------------------------------ tiebreak steps
    # Each step returns {team: value} (higher is better) or None if not applicable.
    def _h2h_div(self, group):
        vals = {t: self.pct(t, set(group) - {t}) for t in group}
        played = all(self.rec(t, set(group) - {t}) != (0, 0, 0) for t in group)
        return vals if played else None

    def _h2h_wc(self, group):
        if len(group) == 2:
            return self._h2h_div(group)
        # 3+ clubs: applies only if one club swept all the others or lost to all the others
        for t in group:
            others = set(group) - {t}
            beat = {o for o, r, *_ in self.tg[t].results if r == "W" and o in others}
            lost = {o for o, r, *_ in self.tg[t].results if r == "L" and o in others}
            if beat == others and not lost:
                return {x: (1.0 if x == t else 0.0) for x in group}
            if lost == others and not beat:
                return {x: (0.0 if x == t else 1.0) for x in group}
        return None

    def _div_rec(self, group):
        return {t: self.pct(t, self.div_teams(t)) for t in group}

    def _conf_rec(self, group):
        return {t: self.pct(t, self.conf_teams(t)) for t in group}

    def _common(self, min_games=0):
        def step(group):
            co = self.common_opps(group)
            if min_games and any(sum(self.rec(t, co)) < min_games for t in group):
                return None
            if not co:
                return None
            return {t: self.pct(t, co) for t in group}
        return step

    def _sov(self, group):
        return {t: self.sov(t) for t in group}

    def _sos(self, group):
        return {t: self.sos(t) for t in group}

    def _net_conf(self, group):
        return {t: self.net_pts(t, self.conf_teams(t)) for t in group}

    def _net_all(self, group):
        return {t: self.net_pts(t) for t in group}

    def steps(self, kind):
        if kind == "division":
            return [("head-to-head", self._h2h_div), ("division record", self._div_rec),
                    ("common games", self._common()), ("conference record", self._conf_rec),
                    ("strength of victory", self._sov), ("strength of schedule", self._sos),
                    ("net points (conference)", self._net_conf), ("net points (all)", self._net_all)]
        if kind == "wildcard":
            return [("head-to-head", self._h2h_wc), ("conference record", self._conf_rec),
                    ("common games (min 4)", self._common(4)), ("strength of victory", self._sov),
                    ("strength of schedule", self._sos), ("net points (conference)", self._net_conf),
                    ("net points (all)", self._net_all)]
        # inter-conference (draft only)
        return [("head-to-head", self._h2h_wc), ("common games (min 4)", self._common(4)),
                ("strength of victory", self._sov), ("net points (all)", self._net_all)]

    def pick_best(self, group, kind, why=None):
        group = list(group)
        if len(group) == 1:
            return group[0], why or "only club"
        for name, step in self.steps(kind):
            vals = step(group)
            if vals is None:
                continue
            top = max(vals.values())
            best = [t for t in group if vals[t] == top]
            if len(best) == 1:
                return best[0], name
            if len(best) < len(group):  # some clubs eliminated -> restart at step 1
                return self.pick_best(best, kind)
        return self.rng.choice(sorted(group)), "coin toss"

    def rank_group(self, group, kind):
        """Order a tied group best -> worst. Returns (order, [(team, reason)])."""
        remaining, order, why = list(group), [], []
        while remaining:
            best, reason = self.pick_best(remaining, kind)
            order.append(best); why.append((best, reason)); remaining.remove(best)
        return order, why

    # ------------------------------------------------------------------ standings & seeds
    def _sort_with_ties(self, teams, kind, note_prefix=""):
        """Sort by win pct desc, breaking ties with the given procedure."""
        by_pct: dict[float, list] = {}
        for t in teams:
            by_pct.setdefault(round(self.pct(t), 6), []).append(t)
        out = []
        for p in sorted(by_pct, reverse=True):
            grp = by_pct[p]
            if len(grp) > 1:
                order, why = self.rank_group(grp, kind)
                self.notes.append(f"{note_prefix}{', '.join(order)} tied at {p:.3f}: " +
                                  "; ".join(f"{t} by {r}" for t, r in why[:-1]))
                out += order
            else:
                out += grp
        return out

    def _compute(self):
        self.div_rank = {}
        divisions = sorted(self.meta["division"].unique())
        self.div_order = {}
        for d in divisions:
            teams = [t for t in self.teams if self.div(t) == d]
            order = self._sort_with_ties(teams, "division", f"[{d}] ")
            self.div_order[d] = order
            for i, t in enumerate(order, 1):
                self.div_rank[t] = i
        self.seeds = {}
        for conf in ("AFC", "NFC"):
            winners = [self.div_order[d][0] for d in divisions if d.startswith(conf)]
            seeded = self._seed_list(winners, f"[{conf} division winners] ")
            rest = [t for t in self.teams if self.conf(t) == conf and t not in winners]
            wc = self._seed_list(rest, f"[{conf} wild card] ")
            for i, t in enumerate(seeded + wc, 1):
                self.seeds[t] = i

    def _seed_list(self, teams, prefix):
        """Wild-card style ordering: only the top remaining club of each division is eligible each round."""
        remaining, out = list(teams), []
        while remaining:
            top_pct = max(self.pct(t) for t in remaining)
            tied = [t for t in remaining if round(self.pct(t), 6) == round(top_pct, 6)]
            # reduce to the highest-ranked club from each division
            cands = []
            for d in {self.div(t) for t in tied}:
                in_div = [t for t in tied if self.div(t) == d]
                cands.append(min(in_div, key=lambda t: self.div_rank[t]))
            best, reason = self.pick_best(cands, "wildcard")
            if len(cands) == 1:
                reason = "division tiebreaker"
            if len(tied) > 1:
                self.notes.append(f"{prefix}{best} wins tie among {', '.join(sorted(tied))} ({reason})")
            out.append(best); remaining.remove(best)
        return out

    def playoff_teams(self):
        return {t for t, s in self.seeds.items() if s <= 7}

    # ------------------------------------------------------------------ draft order
    def draft_order(self, project_playoffs: bool = False):
        """Return (ordered teams pick 1->32, explanation dict team->str)."""
        expl = {}
        if project_playoffs:
            po = self.playoff_teams()
            non = [t for t in self.teams if t not in po]
            order = self._draft_sort(non, expl) + self._draft_sort(sorted(po), expl)
            for t in po:
                expl[t] = (expl.get(t, "") + " Projected playoff team (picks 19-32).").strip()
        else:
            order = self._draft_sort(self.teams, expl)
        return order, expl

    def _draft_sort(self, teams, expl):
        by_pct: dict[float, list] = {}
        for t in teams:
            by_pct.setdefault(round(self.pct(t), 6), []).append(t)
        out = []
        for p in sorted(by_pct):
            grp = by_pct[p]
            if len(grp) == 1:
                out += grp
                continue
            # 1) strength of schedule: lower SOS picks first
            by_sos: dict[float, list] = {}
            for t in grp:
                by_sos.setdefault(round(self.sos(t), 6), []).append(t)
            for s in sorted(by_sos):
                sub = by_sos[s]
                if len(sub) == 1:
                    out += sub
                    expl[sub[0]] = f"Tied at {p:.3f} with {', '.join(x for x in grp if x != sub[0])}; SOS {s:.3f} decides."
                    continue
                # 2) division / conference / inter-conference tiebreakers, inverted
                if len({self.div(t) for t in sub}) == 1:
                    kind = "division"
                elif len({self.conf(t) for t in sub}) == 1:
                    kind = "wildcard"
                else:
                    kind = "inter"
                order, why = self.rank_group(sub, kind)
                order.reverse()  # the club that would win the tiebreak picks later
                reasons = dict(why)
                for t in order:
                    expl[t] = (f"Tied at {p:.3f} and SOS {s:.3f} with "
                               f"{', '.join(x for x in sub if x != t)}; {kind} tiebreak ({reasons[t]}).")
                out += order
        return out

    def table(self) -> pd.DataFrame:
        rows = []
        for t in self.teams:
            w, l, tie = self.rec(t)
            rows.append({"team": t, "name": self.meta.at[t, "name"], "conference": self.conf(t),
                         "division": self.div(t), "W": w, "L": l, "T": tie, "pct": round(self.pct(t), 3),
                         "div_rec": "-".join(map(str, self.rec(t, self.div_teams(t)))),
                         "conf_rec": "-".join(map(str, self.rec(t, self.conf_teams(t)))),
                         "net_pts": self.net_pts(t), "SOV": round(self.sov(t), 3), "SOS": round(self.sos(t), 3),
                         "div_rank": self.div_rank[t], "seed": self.seeds[t]})
        return pd.DataFrame(rows)
