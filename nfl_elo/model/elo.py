"""Core Elo engine.

Each team carries two numbers per season:

* ``prior`` - the preseason rating: last season's final rating regressed toward the league
  mean, blended with last season's (regressed) win-loss record.
* ``form``  - an Elo rating that starts at ``prior`` and is updated after every game this
  season with a margin-of-victory multiplier.

The rating actually used for a game is ``w * prior + (1 - w) * form`` with
``w = prior_games / (prior_games + games_played)``: early in the season the prior dominates,
later the season's own results do. Situational adjustments (home field, travel, rest,
quarterback changes) are added per game and never stored in the rating.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

from ..config import ModelConfig
from ..odds import elo_prob
from .adjustments import game_adjustments


@dataclass
class TeamState:
    prior: float
    form: float
    games: int = 0
    wins: float = 0.0
    losses: int = 0
    ties: int = 0
    pf: float = 0.0
    pa: float = 0.0
    last_qb: str | None = None      # gsis id of last starting QB
    last_qb_name: str | None = None
    qb_value: float | None = None   # EWMA of the team's starting-QB value ("usual" QB)
    last_upset: bool = False        # last game: won as a 7+ point underdog (letdown spot)
    last_season: int | None = None  # season of the team's last game

    def weight(self, cfg: ModelConfig) -> float:
        return cfg.prior_games / (cfg.prior_games + self.games) if cfg.prior_games > 0 else 0.0

    def rating(self, cfg: ModelConfig) -> float:
        w = self.weight(cfg)
        return w * self.prior + (1 - w) * self.form


def mov_multiplier(mov: float, winner_elo_diff: float) -> float:
    """538's margin-of-victory multiplier; the second term damps favourites' blowouts."""
    if mov == 0:
        return 1.0
    return math.log(abs(mov) + 1) * 2.2 / (winner_elo_diff * 0.001 + 2.2)


def preseason_prior(last_rating: float, wins: float, games: int, cfg: ModelConfig) -> float:
    """Regress last season's final rating to the mean and blend in its (regressed) record."""
    m = cfg.mean_elo
    regressed = m + (1 - cfg.regress_to_mean) * (last_rating - m)
    n0 = cfg.record_regress_games
    wp = (wins + 0.5 * n0) / (games + n0) if games + n0 > 0 else 0.5
    wp = min(max(wp, 0.02), 0.98)
    record_elo = m + 400 * math.log10(wp / (1 - wp))
    record_elo = m + (1 - cfg.regress_to_mean) * (record_elo - m)
    return (1 - cfg.record_weight) * regressed + cfg.record_weight * record_elo


@dataclass
class QBTracker:
    """EWMA of each QB's per-game EPA (passing + rushing), shrunk toward replacement level."""
    cfg: ModelConfig
    replacement: float
    num: dict = field(default_factory=dict)
    den: dict = field(default_factory=dict)
    names: dict = field(default_factory=dict)

    def value(self, pid: str | None) -> float:
        if not pid:
            return self.replacement
        n0 = self.cfg.qb_prior_games
        return (self.num.get(pid, 0.0) + n0 * self.replacement) / (self.den.get(pid, 0.0) + n0)

    def update(self, pid: str, epa: float) -> None:
        a = 1 - 1 / self.cfg.qb_ewma_games
        self.num[pid] = a * self.num.get(pid, 0.0) + epa
        self.den[pid] = a * self.den.get(pid, 0.0) + 1.0


class EloModel:
    def __init__(self, cfg: ModelConfig, qb_games: pd.DataFrame | None = None,
                 efficiency: pd.DataFrame | None = None, injuries: pd.DataFrame | None = None):
        self.cfg = cfg
        # (game_id, team) -> non-QB injury penalty from that week's official report (injury_history.py)
        from .injury_history import team_penalty
        self.inj = team_penalty(injuries, cfg) if injuries is not None else {}
        # (game_id, team) -> (net pass EPA/play, net rush EPA/play), pre-game (see efficiency.py)
        self.eff = {} if efficiency is None else {
            (r.game_id, r.team): (r.net_pass, r.net_rush) for r in efficiency.itertuples(index=False)}
        self.teams: dict[str, TeamState] = {}
        self.season: int | None = None
        self.history: list[dict] = []
        self.rating_log: list[dict] = []
        self.qb_epa: dict[tuple, float] = {}
        repl = 0.0
        if qb_games is not None and not qb_games.empty:
            starters = qb_games[qb_games["attempts"].fillna(0) >= 15]
            repl = float(starters["epa"].quantile(0.25))
            self.qb_epa = {(int(r.season), int(r.week), r.player_id): float(r.epa)
                           for r in qb_games.itertuples()}
        self.qb = QBTracker(cfg, repl)
        self.div_first: dict[tuple, float] = {}  # (season, team, opponent) -> margin in their first division meeting
        self.hfa = float(cfg.hfa)  # current home-field value (re-estimated from results when cfg.hfa_rolling)

    # --- season handling ----------------------------------------------------
    def _team(self, abbr: str) -> TeamState:
        if abbr not in self.teams:
            m = self.cfg.mean_elo
            self.teams[abbr] = TeamState(prior=m, form=m)
        return self.teams[abbr]

    def start_season(self, season: int, first_day=None) -> None:
        for abbr, t in self.teams.items():
            last = t.rating(self.cfg)
            p = preseason_prior(last, t.wins, t.games, self.cfg)
            t.prior = t.form = p
            t.games, t.wins, t.losses, t.ties, t.pf, t.pa = 0, 0.0, 0, 0, 0.0, 0.0
            if first_day is not None:
                self.rating_log.append({"team": abbr, "season": season, "week": 0,
                                        "gameday": first_day - pd.Timedelta(days=1), "elo": p})
        self.season = season

    # --- per-game pieces ------------------------------------------------------
    def qb_adjustment(self, team: str, qb_id: str | None) -> float:
        """Elo delta for this game's starter relative to the team's usual QB."""
        t = self._team(team)
        if not qb_id or t.qb_value is None:
            return 0.0
        return self.cfg.qb_scale * (self.qb.value(qb_id) - t.qb_value)

    def matchup(self, g, report_injuries: bool = True) -> dict:
        """Pre-game ratings, adjustments and probability for a schedule row.

        ``report_injuries``: apply the historical official-report injury penalty (backtests and
        rating updates). Live predictions pass False and apply the current report instead.
        """
        home, away = g.home_team, g.away_team
        th, ta = self._team(home), self._team(away)
        adj = game_adjustments(home, away, bool(g.neutral), g.home_rest, g.away_rest, self.cfg)
        if self.cfg.hfa_rolling and not bool(g.neutral):
            adj["hfa"] = self.hfa
        adj["qb"] = self.qb_adjustment(home, getattr(g, "home_qb_id", None)) - \
            self.qb_adjustment(away, getattr(g, "away_qb_id", None))
        if self.eff and (self.cfg.eff_pass_w or self.cfg.eff_rush_w):
            hp, hr = self.eff.get((g.game_id, home), (0.0, 0.0))
            ap, ar = self.eff.get((g.game_id, away), (0.0, 0.0))
            adj["efficiency"] = self.cfg.eff_pass_w * (hp - ap) + self.cfg.eff_rush_w * (hr - ar)
        adj["situational"] = self._spot(g, home, away, th) - self._spot(g, away, home, ta)
        if report_injuries and self.inj:
            adj["injuries"] = self.inj.get((g.game_id, away), 0.0) - self.inj.get((g.game_id, home), 0.0)
        rh, ra = th.rating(self.cfg), ta.rating(self.cfg)
        diff = rh - ra + sum(adj.values())
        return {
            "home_elo": rh, "away_elo": ra, "home_prior_w": th.weight(self.cfg),
            "away_prior_w": ta.weight(self.cfg), **{f"adj_{k}": v for k, v in adj.items()},
            "elo_diff": diff, "p_home": elo_prob(diff),
        }

    def _spot(self, g, team: str, opp: str, t: TeamState) -> float:
        """Situational Elo for ``team`` (fit on 2008-19): a letdown after an upset win as a 7+ point underdog, and
        revenge in a division rematch after losing the first meeting this season."""
        v = 0.0
        if t.last_upset and t.last_season == g.season:
            v -= self.cfg.letdown_upset
        first = self.div_first.get((g.season, team, opp))
        if first is not None and first < 0 and bool(getattr(g, "div_game", 0) == 1):
            v += self.cfg.div_revenge
        return v

    def _record_spots(self, g, hs: float, as_: float) -> None:
        line = g.spread_line if hasattr(g, "spread_line") else None
        for team, opp, t, margin, home in ((g.home_team, g.away_team, self._team(g.home_team), hs - as_, True),
                                           (g.away_team, g.home_team, self._team(g.away_team), as_ - hs, False)):
            dog = None if line is None or pd.isna(line) else (-line if home else line)  # + = underdog by that much
            t.last_upset = bool(margin > 0 and dog is not None and dog >= 7)
            t.last_season = int(g.season)
            if bool(getattr(g, "div_game", 0) == 1):
                self.div_first.setdefault((int(g.season), team, opp), margin)

    def _update_qbs(self, g) -> None:
        for side in ("home", "away"):
            team = getattr(g, f"{side}_team")
            pid = getattr(g, f"{side}_qb_id", None)
            if not isinstance(pid, str) or not pid:
                continue
            t = self._team(team)
            epa = self.qb_epa.get((int(g.season), int(g.week), pid))
            if epa is not None:
                self.qb.update(pid, epa)
            v = self.qb.value(pid)
            a = 1 - 1 / self.cfg.team_qb_ewma_games
            t.qb_value = v if t.qb_value is None else a * t.qb_value + (1 - a) * v
            t.last_qb = pid
            t.last_qb_name = getattr(g, f"{side}_qb_name", None)

    def play(self, g) -> dict:
        if self.season != g.season:
            self.start_season(int(g.season), g.gameday)
        pre = self.matchup(g)
        hs, as_ = float(g.home_score), float(g.away_score)
        mov = hs - as_
        s = 1.0 if mov > 0 else 0.0 if mov < 0 else 0.5
        mult = 1.0
        if self.cfg.use_mov:
            mult = mov_multiplier(mov, pre["elo_diff"] if mov > 0 else -pre["elo_diff"])
        shift = self.cfg.k * mult * (s - pre["p_home"])

        if self.cfg.hfa_rolling and not bool(g.neutral):
            # what the home team gained beyond the rest of the rating gap, in Elo (25 per point)
            cap = self.cfg.hfa_cap_mov
            seen = 25.0 * max(-cap, min(cap, mov)) - (pre["elo_diff"] - pre["adj_hfa"])
            self.hfa += (seen - self.hfa) * (1 - 0.5 ** (1 / self.cfg.hfa_halflife_games))

        th, ta = self._team(g.home_team), self._team(g.away_team)
        th.form += shift
        ta.form -= shift
        for t, pts_for, pts_against, res in ((th, hs, as_, s), (ta, as_, hs, 1 - s)):
            t.games += 1
            t.pf += pts_for
            t.pa += pts_against
            if res == 1:
                t.wins += 1
            elif res == 0:
                t.losses += 1
            else:
                t.wins += 0.5
                t.ties += 1
        self._update_qbs(g)
        self._record_spots(g, hs, as_)

        row = {"game_id": g.game_id, "season": g.season, "week": g.week, "game_type": g.game_type,
               "gameday": g.gameday, "home_team": g.home_team, "away_team": g.away_team,
               "home_score": hs, "away_score": as_, **pre, "elo_shift": shift}
        self.history.append(row)
        for team, t in ((g.home_team, th), (g.away_team, ta)):
            self.rating_log.append({"team": team, "season": g.season, "week": g.week,
                                    "gameday": g.gameday, "elo": t.rating(self.cfg)})
        return row

    def run(self, schedule: pd.DataFrame) -> "EloModel":
        done = schedule[schedule["completed"]]
        for g in done.itertuples(index=False):
            self.play(g)
        return self

    # --- outputs ------------------------------------------------------------------
    def history_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.history)

    def ratings_frame(self) -> pd.DataFrame:
        rows = []
        for abbr, t in self.teams.items():
            rows.append({
                "team": abbr, "elo": t.rating(self.cfg), "prior": t.prior, "form": t.form,
                "prior_weight": t.weight(self.cfg), "games": t.games,
                "record": f"{int(t.wins - 0.5 * t.ties)}-{t.losses}" + (f"-{t.ties}" if t.ties else ""),
                "point_diff": t.pf - t.pa, "qb": t.last_qb_name,
                "qb_value": self.qb.value(t.last_qb) if t.last_qb else None,
            })
        df = pd.DataFrame(rows).sort_values("elo", ascending=False).reset_index(drop=True)
        df.index += 1
        return df
