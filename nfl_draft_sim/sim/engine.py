"""Draft state machine. Pure Python; the Streamlit UI holds one DraftEngine in session state."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import cpu_drafter, trade_ai
from .data_sources import DRAFT_YEAR
from .needs import NeedsModel
from .picks import Pick
from .players import player_trade_value, prospect_rating


@dataclass
class Selection:
    overall: int
    round: int
    in_round: int
    team: str
    original: str
    pid: str
    name: str
    pos: str
    school: str
    rank: int
    need: float
    by_user: bool


@dataclass
class TradeRecord:
    at_overall: int | None
    team_a: str
    team_b: str
    a_gives: list[str]
    b_gives: list[str]
    a_value: float           # neutral value of what team A gave
    b_value: float           # neutral value of what team B gave
    initiated_by: str        # "user" or "cpu"


@dataclass
class Settings:
    rounds: int = 3
    difficulty: float = 0.5
    randomness: float = 0.35
    seed: int = 2027
    chart: str = "market"   # trade market chart: "market" (Jimmy Johnson-style) or "analytics"
    cpu_trades: bool = True  # CPU teams trade with each other during the draft
    clock: int = 0           # seconds on the clock for user picks (0 = no clock)


class DraftEngine:
    def __init__(self, board: pd.DataFrame, rosters: pd.DataFrame, picks: list[Pick], meta: pd.DataFrame,
                 pos_value: dict[str, float], user_teams: list[str], settings: Settings,
                 qb_overrides: pd.DataFrame | None = None):
        self.board = board.set_index("pid", drop=False)
        self.rosters = rosters.set_index("pid", drop=False)
        self.picks = picks
        self.pick_by_id = {p.pid: p for p in picks}
        self.meta = meta.set_index("team")
        self.pos_value = pos_value
        self.user_teams = list(user_teams)
        self.s = settings
        self.rng = random.Random(settings.seed)
        self.needs = NeedsModel(rosters, qb_overrides)
        self.team_ranks = self._team_boards()
        self.order = sorted((p for p in picks if p.year == DRAFT_YEAR and p.round <= settings.rounds),
                            key=lambda p: p.overall)
        self.idx = 0
        self.available = set(self.board.index)
        self.selections: list[Selection] = []
        self.trades: list[TradeRecord] = []
        self.offers: dict[str, list[trade_ai.TradeProposal]] = {}
        self.starting_needs = {t: self.needs.team_needs(t) for t in self.meta.index}

    # ------------------------------------------------------------------ lookups
    def team_name(self, t: str) -> str:
        return self.meta.at[t, "nickname"]

    def current_pick(self) -> Pick | None:
        return self.order[self.idx] if self.idx < len(self.order) else None

    def is_complete(self) -> bool:
        return self.idx >= len(self.order)

    def is_user_turn(self) -> bool:
        p = self.current_pick()
        return p is not None and p.owner in self.user_teams

    def upcoming_picks(self, n: int) -> list[Pick]:
        return self.order[self.idx + 1: self.idx + 1 + n]

    def available_board(self) -> pd.DataFrame:
        return self.board.loc[sorted(self.available, key=lambda pid: self.board.at[pid, "rank"])]

    def team_picks(self, team: str, include_current: bool = True) -> list[Pick]:
        cur = self.current_pick()
        out = [p for p in self.picks if p.owner == team and not p.used]
        if not include_current and cur is not None:
            out = [p for p in out if p.pid != cur.pid]
        return sorted(out, key=lambda p: (p.year, p.round, p.overall or 0))

    def team_players(self, team: str, tradable_only: bool = True) -> pd.DataFrame:
        r = self.rosters[self.rosters["team"] == team]
        if tradable_only:
            r = r[~r["expiring"] & ~r["drafted_2027"]]
        return r.sort_values("rating", ascending=False)

    def is_player(self, asset: str) -> bool:
        return asset in self.rosters.index

    def player(self, pid: str):
        return self.rosters.loc[pid]

    def is_starting_qb(self, pid: str) -> bool:
        p = self.player(pid)
        qbs = self.rosters[(self.rosters["team"] == p["team"]) & (self.rosters["group"] == "QB")]
        return qbs["rating"].idxmax() == pid

    def asset_value(self, asset: str) -> float:
        """Trade value in the active chart's points."""
        if asset in self.pick_by_id:
            return self.pick_by_id[asset].value(self.s.chart)
        return player_trade_value(self.player(asset), self.pos_value, self.s.chart)

    def asset_label(self, asset: str) -> str:
        if asset in self.pick_by_id:
            return self.pick_by_id[asset].label()
        p = self.player(asset)
        return f"{p['name']} ({p['group']}, {p['rating']:.0f} OVR)"

    def asset_owner(self, asset: str) -> str:
        if asset in self.pick_by_id:
            return self.pick_by_id[asset].owner
        return self.player(asset)["team"]

    # ------------------------------------------------------------------ drafting
    def _team_boards(self) -> dict[str, pd.Series]:
        """Each CPU team's own view of the board: consensus rank with team-specific noise.

        Noise scales with how much the source boards disagree on a player (default ~12% when
        only one board lists him); injured prospects slide on some teams' boards.
        """
        rng = np.random.default_rng(self.s.seed)
        b = self.board
        rank = b["rank"].astype(float)
        spread = b["spread"] if "spread" in b else pd.Series(np.nan, index=b.index)
        sigma = (spread / rank).clip(0.05, 0.45).fillna(0.12)
        sev = b["injury_severity"].fillna("") if "injury_severity" in b else pd.Series("", index=b.index)
        shift = sev.map({"major": 0.30, "moderate": 0.08, "minor": 0.02}).fillna(0.0)
        sigma = sigma + sev.map({"major": 0.15, "moderate": 0.05}).fillna(0.0)
        if "filler" in b:
            sigma = sigma.where(~b["filler"].astype(bool), 0.0)
        out = {}
        for t in self.meta.index:
            z = rng.standard_normal(len(b))
            out[t] = rank * np.exp(shift + sigma * z)
        return out

    def _team_view(self, team: str, avail: pd.DataFrame) -> pd.DataFrame:
        view = avail.copy()
        view["rank"] = self.team_ranks[team].reindex(view.index).values
        return view

    def cpu_target(self, team: str, overall: int):
        avail = self.available_board()
        if avail.empty:
            return None
        scored = cpu_drafter.score_players(self._team_view(team, avail), self.needs.team_needs(team),
                                           self.pos_value, overall)
        top = scored.iloc[0].copy()
        top["rank"] = self.board.at[top["pid"], "rank"]  # report the consensus rank
        return top

    def make_pick(self, pid: str, by_user: bool) -> Selection:
        pick = self.current_pick()
        if pick is None:
            raise ValueError("Draft is complete")
        if pid not in self.available:
            raise ValueError("Player already taken")
        pr = self.board.loc[pid]
        team = pick.owner
        group = pr["pos"]
        sel = Selection(pick.overall, pick.round, pick.in_round, team, pick.original, pid, pr["name"], group,
                        pr["school"], int(pr["rank"]), self.needs.need(team, group), by_user)
        self.selections.append(sel)
        self.available.discard(pid)
        pick.used = True
        # rookie joins the roster -> needs update
        rating = prospect_rating(int(pr["rank"]))
        self.needs.add(team, group, rating, 22.0, pid)
        self.needs.note_draft(team, group)
        self.rosters.loc[pid] = {"gsis_id": None, "name": pr["name"], "team": team, "group": group, "depth": None,
                                 "age": 22.0, "years_exp": 0, "college": pr["school"], "draft_number": pick.overall,
                                 "rookie_deal": True, "expiring": False, "rating": rating, "headshot_url": None,
                                 "pid": pid, "drafted_2027": True}
        self.idx += 1
        return sel

    def cpu_pick(self) -> Selection:
        if self.s.cpu_trades:
            self.maybe_cpu_trade()
        pick = self.current_pick()
        avail = self._team_view(pick.owner, self.available_board())
        pid = cpu_drafter.choose(avail, self.needs.team_needs(pick.owner), self.pos_value,
                                 pick.overall, self.s.randomness, self.rng)
        return self.make_pick(pid, by_user=False)

    def maybe_cpu_trade(self) -> TradeRecord | None:
        """Before a CPU pick, a team picking a bit later may trade up for a player it covets.

        About 2-4 deals in round 1 and fewer later, which is typical of real drafts.
        """
        prop = trade_ai.cpu_trade_up(self, seed=self.s.seed)
        if prop is None:
            return None
        return self.execute(prop, initiated_by="cpu-cpu")

    def step(self) -> Selection | None:
        """Make one CPU pick if a CPU team is on the clock."""
        if self.is_complete() or self.is_user_turn():
            return None
        return self.cpu_pick()

    def sim_to_user(self) -> list[Selection]:
        made = []
        while not self.is_complete() and not self.is_user_turn():
            made.append(self.cpu_pick())
        return made

    def auto_pick_for_user(self) -> Selection:
        """Let the CPU logic pick for the user's team (e.g. 'auto-draft' button)."""
        return self.cpu_pick()

    # ------------------------------------------------------------------ trades
    def evaluate(self, prop: trade_ai.TradeProposal) -> trade_ai.TradeVerdict:
        self._validate(prop)
        return trade_ai.evaluate(self, prop, self.s.difficulty, self.s.seed)

    def propose(self, prop: trade_ai.TradeProposal) -> trade_ai.TradeVerdict:
        verdict = self.evaluate(prop)
        if verdict.accepted:
            self.execute(prop, initiated_by="user")
        else:
            verdict.counter = trade_ai.counter_offer(self, prop)
            if verdict.counter is None:
                verdict.message += " They won't counter: adding up to three of your picks wouldn't close the gap."
            else:
                verdict.message += " They've sent back a counter-offer below."
        return verdict

    def shop_pick(self, user_team: str, pick_pid: str) -> list[trade_ai.ShopOffer]:
        return trade_ai.shop_pick(self, user_team, pick_pid)

    def what_it_takes(self, user_team: str, target_pid: str) -> trade_ai.TradeProposal | None:
        return trade_ai.what_it_takes(self, user_team, target_pid)

    def _validate(self, prop: trade_ai.TradeProposal) -> None:
        for a in prop.user_gives:
            if self.asset_owner(a) != prop.user_team:
                raise ValueError(f"{self.asset_label(a)} isn't owned by {prop.user_team}")
        for a in prop.cpu_gives:
            if self.asset_owner(a) != prop.cpu_team:
                raise ValueError(f"{self.asset_label(a)} isn't owned by {prop.cpu_team}")
        for a in prop.user_gives + prop.cpu_gives:
            if a in self.pick_by_id and self.pick_by_id[a].used:
                raise ValueError(f"{self.asset_label(a)} has already been used")

    def execute(self, prop: trade_ai.TradeProposal, initiated_by: str) -> TradeRecord:
        self._validate(prop)
        rec = TradeRecord(
            at_overall=self.current_pick().overall if self.current_pick() else None,
            team_a=prop.user_team, team_b=prop.cpu_team,
            a_gives=[self.asset_label(a) for a in prop.user_gives],
            b_gives=[self.asset_label(a) for a in prop.cpu_gives],
            a_value=sum(self.asset_value(a) for a in prop.user_gives),
            b_value=sum(self.asset_value(a) for a in prop.cpu_gives),
            initiated_by=initiated_by)
        for assets, new_owner in ((prop.user_gives, prop.cpu_team), (prop.cpu_gives, prop.user_team)):
            for a in assets:
                if a in self.pick_by_id:
                    self.pick_by_id[a].owner = new_owner
                else:
                    p = self.player(a)
                    self.needs.remove(p["team"], p["group"], a)
                    self.needs.add(new_owner, p["group"], float(p["rating"]), float(p["age"]), a)
                    self.rosters.at[a, "team"] = new_owner
        self.trades.append(rec)
        self.offers.clear()
        return rec

    def current_offers(self) -> list[trade_ai.TradeProposal]:
        pick = self.current_pick()
        if pick is None or not self.is_user_turn():
            return []
        if pick.pid not in self.offers:
            self.offers[pick.pid] = trade_ai.generate_offers(self, seed=self.s.seed)
        return self.offers[pick.pid]

    def accept_offer(self, prop: trade_ai.TradeProposal) -> TradeRecord:
        rec = self.execute(prop, initiated_by="cpu")
        return rec

    def decline_offer(self, prop: trade_ai.TradeProposal) -> None:
        pick = self.current_pick()
        if pick and pick.pid in self.offers:
            self.offers[pick.pid] = [o for o in self.offers[pick.pid] if o is not prop]
