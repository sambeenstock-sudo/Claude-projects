"""College football Elo (FBS vs FBS games only).

Each team has one rating (Elo points, league mean 1500; ELO_PER_POINT Elo ≈ 1 point of margin).

* **Preseason:** last season's rating is pulled back toward the mean (``regress``), then nudged by roster inputs:
  the recruiting **talent composite** (z-score within the season) and **returning production** (share of last
  season's offensive PPA that's back). Rosters turn over every year, so these matter far more than in the NFL.
* **In-season updates:** K × margin-of-victory multiplier × (result − expected). K is larger for a team's first few
  games (its preseason rating is least certain then). The MOV multiplier is capped so 60-point routs don't count
  much more than 35-point ones, and damped for heavy favorites (538 style).
* **Home field:** a running average of what home teams actually gained beyond the rating gap, like the NFL model.
  Zero at neutral sites.
* **Efficiency:** opponent-adjusted offensive and defensive PPA per play (exponentially weighted over the team's
  recent games, carried into next season at a discount) adds to the rating gap; it predicts better than wins and
  margins alone.

Win probability = 1 / (1 + 10^(−diff/scale)); the margin is diff / ELO_PER_POINT.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

ELO_PER_POINT = 23.5  # fit on 2014-2021: actual margin per Elo point of rating gap


@dataclass(frozen=True)
class CFBConfig:
    mean: float = 1500.0
    k: float = 18.0
    k_early: float = 1.0          # extra K multiplier for a team's first games of a season, fading with games played
    k_early_games: float = 3.0
    mov_cap: float = 32.0
    regress: float = 0.25         # share of last season's rating pulled back to the mean
    talent_w: float = 50.0        # Elo per standard deviation of the talent composite
    returning_w: float = 200.0     # Elo per (returning PPA share − 0.5)
    hfa: float = 50.0             # starting home-field value (2005); then re-estimated
    hfa_halflife: float = 10000.0  # games
    eff_w: float = 750.0          # Elo per point of net PPA/play advantage (offense − defense, both teams)
    eff_halflife: float = 5.0     # games
    eff_carry: float = 0.7        # share of last season's efficiency carried into the new season
    scale: float = 490.0

    def key(self) -> tuple:
        return tuple(sorted(asdict(self).items()))


def win_prob(diff, scale: float = 400.0):
    return 1.0 / (1.0 + 10.0 ** (-np.asarray(diff, float) / scale))


def _mov_mult(mov: float, diff_winner: float, cap: float) -> float:
    m = min(abs(mov), cap)
    return math.log(m + 1.0) * 2.2 / (0.001 * diff_winner + 2.2)


class CFBElo:
    def __init__(self, cfg: CFBConfig | None = None):
        self.cfg = cfg or CFBConfig()
        self.r: dict[str, float] = {}
        self.games: dict[str, int] = {}
        self.season: int | None = None
        self.hfa = self.cfg.hfa
        # efficiency states: team -> [off_ppa, def_ppa] EWMA (opponent-adjusted), league means
        self.eff: dict[str, list] = {}
        self.history: list[dict] = []

    # ----------------------------------------------------------------- seasons
    def start_season(self, season: int, inputs: dict | None = None) -> None:
        c = self.cfg
        inputs = inputs or {}
        tal = inputs.get("talent_z", {})
        ret = inputs.get("returning", {})
        for t in set(self.r) | set(tal) | set(ret):
            last = self.r.get(t, c.mean - 100.0)  # new to FBS: start below average
            p = c.mean + (1 - c.regress) * (last - c.mean)
            if t in tal and np.isfinite(tal[t]):
                p += c.talent_w * tal[t]
            if t in ret and np.isfinite(ret[t]):
                p += c.returning_w * (ret[t] - 0.5)
            self.r[t] = p
            self.games[t] = 0
        for t, e in self.eff.items():
            self.eff[t] = [e[0] * c.eff_carry, e[1] * c.eff_carry]
        self.season = season

    # ----------------------------------------------------------------- games
    def _rating(self, t: str) -> float:
        if t not in self.r:
            self.r[t] = self.cfg.mean - 100.0
            self.games[t] = 0
        return self.r[t]

    def eff_diff(self, home: str, away: str) -> float:
        eh, ea = self.eff.get(home, [0.0, 0.0]), self.eff.get(away, [0.0, 0.0])
        # net = own offense PPA − own defense PPA allowed
        return (eh[0] - eh[1]) - (ea[0] - ea[1])

    def matchup(self, home: str, away: str, neutral: bool) -> dict:
        rh, ra = self._rating(home), self._rating(away)
        hfa = 0.0 if neutral else self.hfa
        eff = self.cfg.eff_w * self.eff_diff(home, away)
        diff = rh - ra + hfa + eff
        return {"home_elo": rh, "away_elo": ra, "adj_hfa": hfa, "adj_eff": eff, "elo_diff": diff,
                "p_home": float(win_prob(diff, self.cfg.scale)), "model_margin": diff / ELO_PER_POINT}

    def play(self, g, adv: dict | None = None) -> dict:
        c = self.cfg
        if self.season != g.season:
            self.start_season(int(g.season))
        pre = self.matchup(g.home_team, g.away_team, bool(g.neutral))
        mov = float(g.home_score) - float(g.away_score)
        s = 1.0 if mov > 0 else 0.0 if mov < 0 else 0.5
        dw = pre["elo_diff"] if mov > 0 else -pre["elo_diff"]
        mult = _mov_mult(mov, dw, c.mov_cap) if mov != 0 else 1.0
        for t, sign in ((g.home_team, 1.0), (g.away_team, -1.0)):
            n = self.games.get(t, 0)
            k = c.k * (1 + c.k_early * math.exp(-n / c.k_early_games))
            self.r[t] += sign * k * mult * (s - pre["p_home"])
            self.games[t] = n + 1
        if not bool(g.neutral):
            seen = ELO_PER_POINT * max(-c.mov_cap, min(c.mov_cap, mov)) - (pre["elo_diff"] - pre["adj_hfa"])
            self.hfa += (seen - self.hfa) * (1 - 0.5 ** (1 / c.hfa_halflife))
        if adv:
            self._update_eff(g.home_team, g.away_team, adv)
        row = {"game_id": g.game_id, "season": g.season, "week_key": g.week_key, "home_team": g.home_team,
               "away_team": g.away_team, "home_score": g.home_score, "away_score": g.away_score, **pre}
        self.history.append(row)
        return row

    def _update_eff(self, home: str, away: str, adv: dict) -> None:
        """adv: team -> (off_ppa, def_ppa) for this game. Opponent adjustment: a team's offense is credited relative
        to what the opponent's defense usually allows (and vice versa)."""
        a = 1 - 0.5 ** (1 / self.cfg.eff_halflife)
        cur = {t: list(self.eff.get(t, [0.0, 0.0])) for t in (home, away)}
        for t, o in ((home, away), (away, home)):
            if t not in adv or o not in adv:
                continue
            off, dfn = adv[t]
            if off is None or dfn is None or not np.isfinite(off) or not np.isfinite(dfn):
                continue
            # league-average offensive PPA ~ 0.2 drifts by season; ratings are relative so subtract it
            lg = adv.get("_lg", 0.2)
            off_adj = (off - lg) - cur[o][1]   # vs the opponent's usual defense
            def_adj = (dfn - lg) - cur[o][0]   # vs the opponent's usual offense
            e = self.eff.setdefault(t, [0.0, 0.0])
            e[0] += a * (off_adj - e[0])
            e[1] += a * (def_adj - e[1])

    # ----------------------------------------------------------------- run
    def run(self, sched: pd.DataFrame, inputs: dict, adv: pd.DataFrame | None = None) -> "CFBElo":
        """Play every completed game in order. ``inputs``: season -> {'talent_z': {team: z}, 'returning': {...}}."""
        done = sched[sched["completed"]].sort_values(["kickoff", "game_id"])
        advm = {}
        if adv is not None and len(adv):
            lg = adv.groupby("season")["off_ppa"].mean().to_dict()
            for r in adv.itertuples(index=False):
                advm.setdefault(r.game_id, {"_lg": lg.get(r.season, 0.2)})[r.team] = (r.off_ppa, r.def_ppa)
        for g in done.itertuples(index=False):
            if self.season != g.season:
                self.start_season(int(g.season), inputs.get(int(g.season)))
            self.play(g, advm.get(g.game_id))
        return self

    def predict(self, games: pd.DataFrame, inputs: dict | None = None) -> pd.DataFrame:
        """Pre-game numbers for games not yet played (rolls into a new season on a copy if needed)."""
        import copy
        m = self
        if len(games) and (games["season"] != self.season).any():
            m = copy.deepcopy(self)
            m.start_season(int(games["season"].max()), (inputs or {}).get(int(games["season"].max())))
        rows = [{"game_id": g.game_id, **m.matchup(g.home_team, g.away_team, bool(g.neutral))}
                for g in games.itertuples(index=False)]
        return pd.DataFrame(rows)

    def history_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.history)

    def ratings(self) -> pd.DataFrame:
        rows = [{"team": t, "elo": r, "games": self.games.get(t, 0),
                 "off_ppa": self.eff.get(t, [np.nan, np.nan])[0], "def_ppa": self.eff.get(t, [np.nan, np.nan])[1]}
                for t, r in self.r.items()]
        return pd.DataFrame(rows).sort_values("elo", ascending=False).reset_index(drop=True)


def build_inputs(team_inputs: pd.DataFrame) -> dict:
    """season -> {'talent_z': {team: z}, 'returning': {team: share}} from data.team_inputs()."""
    out = {}
    for s, d in team_inputs.groupby("season"):
        z = {}
        if "talent" in d and d["talent"].notna().sum() > 10:
            t = d.dropna(subset=["talent"])
            z = dict(zip(t["team"], (t["talent"] - t["talent"].mean()) / t["talent"].std()))
        ret = {}
        if "percentPPA" in d:
            r = d.dropna(subset=["percentPPA"])
            ret = dict(zip(r["team"], r["percentPPA"].clip(0, 1)))
        out[int(s)] = {"talent_z": z, "returning": ret}
    return out
