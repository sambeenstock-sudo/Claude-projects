"""College football points model for over/unders.

Each team has an offense and a defense rating in points (above / below the league average) and a pace (offensive
plays per game, relative to the league). Expected points:

    home pts = (league avg + home offense + away defense) × pace factor + home field / 2
    away pts = (league avg + away offense + home defense) × pace factor − home field / 2
    pace factor = ((home pace + away pace) / 2) ^ pace_exp

After each game both teams' ratings move toward what happened (learning rate ``lr``, larger for a team's first few
games), opponent-adjusted because the error is shared between one team's offense and the other's defense. Ratings
are pulled back toward average between seasons. Weather (wind, rain/snow) comes from the NFL totals model's
forecast adjustments at prediction time.

Probabilities vs a betting line are calibrated on past closing totals (``sd_lean``), so they stay near 50% unless
the model really disagrees with the market, as with the NFL totals model.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from ..odds import normal_cdf


@dataclass(frozen=True)
class CFBTotalsConfig:
    lr: float = 0.16
    lr_early: float = 0.0
    regress: float = 0.4
    hfa_pts: float = 2.5
    pace_exp: float = 0.25
    pace_lr: float = 0.05
    league_lr: float = 0.003
    sd_total: float = 17.3      # spread of actual totals around the projection (pushes)
    sd_lean: float = 60.0       # calibration vs closing lines: on 2014-2021 log loss kept improving as this grew
                                # (the market knows more), so probabilities stay close to 50%

    def key(self) -> tuple:
        return tuple(sorted(asdict(self).items()))


class CFBTotals:
    def __init__(self, cfg: CFBTotalsConfig | None = None):
        self.cfg = cfg or CFBTotalsConfig()
        self.off: dict[str, float] = {}
        self.dfn: dict[str, float] = {}
        self.pace: dict[str, float] = {}
        self.n: dict[str, int] = {}
        self.league = 28.0
        self.lg_plays = 70.0
        self.season = None
        self.history: list[dict] = []

    def start_season(self, season: int) -> None:
        r = self.cfg.regress
        for t in list(self.off):
            self.off[t] *= 1 - r
            self.dfn[t] *= 1 - r
            self.pace[t] = 1 + (self.pace.get(t, 1.0) - 1) * (1 - r)
            self.n[t] = 0
        self.season = season

    def project(self, home: str, away: str, neutral: bool) -> dict:
        c = self.cfg
        pf = ((self.pace.get(home, 1.0) + self.pace.get(away, 1.0)) / 2) ** c.pace_exp
        h = c.hfa_pts / 2 * (0 if neutral else 1)
        hp = (self.league + self.off.get(home, 0.0) + self.dfn.get(away, 0.0)) * pf + h
        ap = (self.league + self.off.get(away, 0.0) + self.dfn.get(home, 0.0)) * pf - h
        return {"home_pts": hp, "away_pts": ap, "total": hp + ap, "pace_factor": pf}

    def play(self, g, plays: dict | None = None) -> dict:
        c = self.cfg
        if self.season != g.season:
            self.start_season(int(g.season))
        pre = self.project(g.home_team, g.away_team, bool(g.neutral))
        eh = float(g.home_score) - pre["home_pts"]
        ea = float(g.away_score) - pre["away_pts"]
        for t, o, err_for, err_against in ((g.home_team, g.away_team, eh, ea), (g.away_team, g.home_team, ea, eh)):
            n = self.n.get(t, 0)
            a = c.lr * (1 + c.lr_early * np.exp(-n / 3))
            self.off[t] = self.off.get(t, 0.0) + a * err_for / 2
            self.dfn[t] = self.dfn.get(t, 0.0) + a * err_against / 2
            self.n[t] = n + 1
        self.league += c.league_lr * (eh + ea) / 2
        if plays:
            for t in (g.home_team, g.away_team):
                if t in plays and plays[t] and np.isfinite(plays[t]):
                    rel = plays[t] / self.lg_plays
                    self.pace[t] = self.pace.get(t, 1.0) + c.pace_lr * (rel - self.pace.get(t, 1.0))
            vals = [v for v in plays.values() if v and np.isfinite(v)]
            if vals:
                self.lg_plays += 0.01 * (np.mean(vals) - self.lg_plays)
        row = {"game_id": g.game_id, "season": g.season, **pre,
               "actual": float(g.home_score) + float(g.away_score)}
        self.history.append(row)
        return row

    def run(self, sched: pd.DataFrame, adv: pd.DataFrame | None = None) -> "CFBTotals":
        plays = {}
        if adv is not None and len(adv):
            for r in adv.itertuples(index=False):
                plays.setdefault(r.game_id, {})[r.team] = r.off_plays
        for g in sched[sched["completed"]].sort_values(["kickoff", "game_id"]).itertuples(index=False):
            self.play(g, plays.get(g.game_id))
        return self

    def predict(self, games: pd.DataFrame) -> pd.DataFrame:
        import copy
        m = self
        if len(games) and (games["season"] != self.season).any():
            m = copy.deepcopy(self)
            m.start_season(int(games["season"].max()))
        return pd.DataFrame([{"game_id": g.game_id, **m.project(g.home_team, g.away_team, bool(g.neutral))}
                             for g in games.itertuples(index=False)])

    def history_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.history)


def over_probs(line: float, proj: float, cfg: CFBTotalsConfig) -> tuple[float, float, float]:
    """Calibrated (P over, P under, P push) of a projection vs a betting line."""
    if line is None or proj is None or pd.isna(line) or pd.isna(proj):
        return (np.nan,) * 3
    if abs(line - round(line)) < 1e-9:
        push = normal_cdf((line + 0.5 - proj) / cfg.sd_total) - normal_cdf((line - 0.5 - proj) / cfg.sd_total)
    else:
        push = 0.0
    po = normal_cdf((proj - line) / cfg.sd_lean)
    return po * (1 - push), (1 - po) * (1 - push), push
