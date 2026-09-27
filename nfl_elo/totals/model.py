"""Points model for game totals and team totals.

Each team has an **offense** rating (points it scores above the league average) and a
**defense** rating (points it allows above average, so negative = good defense). For a game:

    team points = league avg + own offense + opponent defense ± home/2 + QB change
                  + (indoor bonus + weather effect) / 2
    total       = home points + away points

After each game the prediction error updates both ratings (offense of the scoring team,
defense of the opponent), like Elo. Between seasons ratings are regressed toward zero, so last
season is the prior and this season's games take over as they're played. The final score is
modeled as Normal(total, σ), which gives P(over), P(under) and P(push) at any line.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd

from ..model.elo import QBTracker
from ..odds import normal_cdf


@dataclass(frozen=True)
class TotalsConfig:
    k: float = 0.035                 # rating update per point of error
    k_early: float = 0.05           # larger update for a team's first games of a season
    early_games: int = 4
    regress: float = 0.4           # share of ratings pulled back to 0 each offseason
    resid_cap: float = 99.0         # cap on a single game's error (tested: no cap is best)
    league_halflife: float = 1000.0  # team-games; league scoring environment memory
    home: float = 2.4               # home-field points (margin)
    indoor: float = 1.0             # extra total points in domes / closed roofs
    wind_per_mph: float = 0.25      # total points lost per mph of wind above wind_floor
    wind_floor: float = 5.0
    cold_per_deg: float = 0.0       # tested: cold adds nothing beyond wind, so off by default
    cold_floor: float = 40.0
    # Measured on outdoor games 2016-2025 vs. the model: rain −4.8 ± 1.1 pts (129 games),
    # snow −2.5 ± 2.2 (26 games). Applied × the forecast chance of rain/snow at kickoff.
    rain_total: float = -4.5
    snow_total: float = -2.5
    qb_scale: float = 0.6           # points per EPA/game of starter vs. usual QB
    qb_ewma_games: float = 20.0
    qb_prior_games: float = 6.0
    team_qb_ewma_games: float = 16.0
    sd_total: float = 13.4          # SD of actual total around the projection
    sd_team: float = 9.55            # SD of a team's points around its projection
    # How much the model's disagreement with a line is worth, fit by maximum likelihood against
    # closing lines (2008-2019). Much wider than sd_total because the line already knows most of
    # what the model knows: a 3-point disagreement is ~54%, not ~59%.
    sd_lean_total: float = 31.8
    sd_lean_team: float = 77.8
    use_weather: bool = True

    def key(self) -> tuple:
        return tuple(sorted(self.__dict__.items()))


@dataclass
class _Team:
    off: float = 0.0
    dfn: float = 0.0
    games: int = 0
    qb_value: float | None = None


def weather_effect(roof, wind, temp, cfg: TotalsConfig, rain_p: float = 0.0, snow_p: float = 0.0) -> dict:
    """Total-points adjustments for roof and weather. Unknown weather = no adjustment."""
    r = roof.lower() if isinstance(roof, str) else ""
    indoor = r in ("dome", "closed")
    out = {"indoor": cfg.indoor if indoor else 0.0, "wind": 0.0, "cold": 0.0, "rain": 0.0, "snow": 0.0}
    if indoor or not cfg.use_weather:
        return out
    out["rain"] = cfg.rain_total * float(rain_p or 0)
    out["snow"] = cfg.snow_total * float(snow_p or 0)
    if wind is not None and not (isinstance(wind, float) and math.isnan(wind)):
        out["wind"] = -cfg.wind_per_mph * max(0.0, float(wind) - cfg.wind_floor)
    if temp is not None and not (isinstance(temp, float) and math.isnan(temp)):
        out["cold"] = -cfg.cold_per_deg * max(0.0, cfg.cold_floor - float(temp))
    return out


def prob_over(line: float, mean: float, sd: float) -> tuple[float, float, float]:
    """(P(over), P(under), P(push)) for an integer-valued score vs. a line."""
    if line is None or (isinstance(line, float) and math.isnan(line)):
        return (float("nan"),) * 3
    if abs(line - round(line)) < 1e-9:  # whole number: pushes possible
        hi = normal_cdf((line + 0.5 - mean) / sd)
        lo = normal_cdf((line - 0.5 - mean) / sd)
        return 1 - hi, lo, hi - lo
    under = normal_cdf((line - mean) / sd)
    return 1 - under, under, 0.0


def recorded_weather() -> pd.DataFrame:
    """Rain/snow flags for past games (from play-by-play weather text); empty if unavailable."""
    try:
        from ..td import data as tdd
        frames = []
        for s in range(2016, tdd.current_season() + 1):
            try:
                frames.append(tdd.weather_table(s)[["game_id", "rain", "snow"]])
            except Exception:
                continue
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["game_id", "rain", "snow"])
    except Exception:
        return pd.DataFrame(columns=["game_id", "rain", "snow"])


def lean_probs(line: float, proj: float, sd_lean: float, sd_push: float) -> tuple[float, float, float]:
    """Calibrated (P over, P under, P push) of a projection vs. a betting line."""
    if line is None or proj is None or pd.isna(line) or pd.isna(proj):
        return (float("nan"),) * 3
    push = prob_over(line, proj, sd_push)[2]
    p_over_cond = normal_cdf((proj - line) / sd_lean)
    return p_over_cond * (1 - push), (1 - p_over_cond) * (1 - push), push


class TotalsModel:
    def __init__(self, cfg: TotalsConfig, qb_games: pd.DataFrame | None = None):
        self.cfg = cfg
        self.teams: dict[str, _Team] = {}
        self.season: int | None = None
        self.league = 21.5
        self._lw = 0.0
        self.history: list[dict] = []
        self.qb_epa: dict = {}
        repl = 0.0
        if qb_games is not None and not qb_games.empty:
            repl = float(qb_games.loc[qb_games["attempts"].fillna(0) >= 15, "epa"].quantile(0.25))
            self.qb_epa = {(int(r.season), int(r.week), r.player_id): float(r.epa) for r in qb_games.itertuples()}
        from ..config import ModelConfig
        qcfg = ModelConfig(qb_ewma_games=cfg.qb_ewma_games, qb_prior_games=cfg.qb_prior_games)
        self.qb = QBTracker(qcfg, repl)

    def _t(self, abbr: str) -> _Team:
        return self.teams.setdefault(abbr, _Team())

    def start_season(self, season: int) -> None:
        for t in self.teams.values():
            t.off *= 1 - self.cfg.regress
            t.dfn *= 1 - self.cfg.regress
            t.games = 0
        self.season = season

    def _qb_adj(self, team: str, qb_id) -> float:
        t = self._t(team)
        if not isinstance(qb_id, str) or not qb_id or t.qb_value is None:
            return 0.0
        return self.cfg.qb_scale * (self.qb.value(qb_id) - t.qb_value)

    def project(self, g, weather: dict | None = None) -> dict:
        """Projection for a schedule row. ``weather`` overrides g.wind/g.temp (forecasts)."""
        cfg = self.cfg
        h, a = self._t(g.home_team), self._t(g.away_team)
        home_adv = 0.0 if bool(g.neutral) else cfg.home
        wind = weather.get("wind") if weather else getattr(g, "wind", None)
        temp = weather.get("temp") if weather else getattr(g, "temp", None)
        # Rain/snow only from a forecast: recorded conditions aren't known before kickoff.
        rain_p = (weather or {}).get("rain_p", 0.0)
        snow_p = (weather or {}).get("snow_p", 0.0)
        wx = weather_effect(getattr(g, "roof", None), wind, temp, cfg, rain_p, snow_p)
        env = sum(wx.values()) / 2
        qh = self._qb_adj(g.home_team, getattr(g, "home_qb_id", None))
        qa = self._qb_adj(g.away_team, getattr(g, "away_qb_id", None))
        hp = self.league + h.off + a.dfn + home_adv / 2 + qh + env
        ap = self.league + a.off + h.dfn - home_adv / 2 + qa + env
        return {
            "league_avg": self.league, "home_off": h.off, "home_def": h.dfn, "away_off": a.off, "away_def": a.dfn,
            "home_adv": home_adv, "qb_home": qh, "qb_away": qa, "wx_indoor": wx["indoor"], "wx_wind": wx["wind"],
            "wx_cold": wx["cold"], "wx_rain": wx["rain"], "wx_snow": wx["snow"], "wind": wind, "temp": temp,
            "rain_p": rain_p, "snow_p": snow_p,
            "home_pts": hp, "away_pts": ap, "total": hp + ap, "margin": hp - ap,
        }

    def _update_qbs(self, g) -> None:
        for side in ("home", "away"):
            pid = getattr(g, f"{side}_qb_id", None)
            if not isinstance(pid, str) or not pid:
                continue
            t = self._t(getattr(g, f"{side}_team"))
            epa = self.qb_epa.get((int(g.season), int(g.week), pid))
            if epa is not None:
                self.qb.update(pid, epa)
            v = self.qb.value(pid)
            a = 1 - 1 / self.cfg.team_qb_ewma_games
            t.qb_value = v if t.qb_value is None else a * t.qb_value + (1 - a) * v

    def play(self, g) -> dict:
        if self.season != g.season:
            self.start_season(int(g.season))
        pre = self.project(g)
        cfg = self.cfg
        hs, as_ = float(g.home_score), float(g.away_score)
        cap = cfg.resid_cap
        # After the game we know if it rained/snowed: don't let the weather dent the teams' ratings.
        post = weather_effect(getattr(g, "roof", None), None, None, cfg,
                              float(bool(getattr(g, "rain", False))), float(bool(getattr(g, "snow", False))))
        wx_after = (post["rain"] + post["snow"]) / 2
        rh = max(-cap, min(cap, hs - pre["home_pts"] - wx_after))
        ra = max(-cap, min(cap, as_ - pre["away_pts"] - wx_after))
        h, a = self._t(g.home_team), self._t(g.away_team)
        kh = cfg.k_early if h.games < cfg.early_games else cfg.k
        ka = cfg.k_early if a.games < cfg.early_games else cfg.k
        h.off += kh * rh
        a.dfn += ka * rh
        a.off += ka * ra
        h.dfn += kh * ra
        h.games += 1
        a.games += 1
        # league scoring environment (EWMA over team-games)
        alpha = 1 - 0.5 ** (1 / cfg.league_halflife)
        for pts in (hs, as_):
            self.league += alpha * (pts - self.league)
        self._update_qbs(g)
        row = {"game_id": g.game_id, "season": g.season, "week": g.week, "home_team": g.home_team,
               "away_team": g.away_team, "home_score": hs, "away_score": as_, **pre}
        self.history.append(row)
        return row

    def run(self, schedule: pd.DataFrame) -> "TotalsModel":
        done = schedule[schedule["completed"]]
        if "rain" not in done:
            done = done.merge(recorded_weather(), on="game_id", how="left")
        for g in done.itertuples(index=False):
            self.play(g)
        return self

    def history_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.history)

    def ratings_frame(self) -> pd.DataFrame:
        rows = [{"team": k, "off_pts": t.off, "def_pts": t.dfn} for k, t in self.teams.items()]
        return pd.DataFrame(rows)
