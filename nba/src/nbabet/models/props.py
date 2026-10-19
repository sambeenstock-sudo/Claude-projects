"""Player props: stat = minutes × per-minute rate, simulated jointly so combos (PRA) are consistent.

1. Minutes model (LightGBM, games played): recent and season minutes, starting role, rest, expected margin from his
   team's side (blowout risk), teammates and opponents missing. Error SD by projected-minutes band.
2. Rate models (LightGBM per stat, target = stat per minute, weighted by minutes): season / last-10 / last-3 / career
   rates, shrunk blends toward the position prior, opponent's allowed rate to his position, game pace vs league,
   teammates missing (usage redistribution) and his share of team scoring.
3. Distribution: minutes ~ Normal(projection, SD) clipped to [0, 48]; each stat | minutes ~ negative binomial with
   mean rate × minutes and a dispersion fit on held-out games. One shared draw of minutes (and a shared game-level
   multiplier) feeds all three stats, so PRA = P + R + A in every simulation.
"""

from __future__ import annotations

import pickle
from dataclasses import dataclass, field
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from .player_features import STATS

POS_CODE = {"G": 0, "F": 1, "C": 2}
K_SEASON, K_CAREER = 250.0, 400.0  # shrinkage pseudo-minutes

MIN_FEATURES = [
    "min_l3", "min_l10", "min_season", "start_l10", "started_last", "games_season", "career_games", "rest",
    "abs_margin", "team_margin", "team_missing_min", "team_missing_starters", "opp_missing_min", "home", "pos_code",
    "b2b",
]  # fmt: skip


def base_minutes(d: pd.DataFrame) -> pd.Series:
    """Naive projection the minutes model corrects: mostly last 10, some last 3 and season."""
    m10 = d["min_l10"]
    return (0.6 * m10 + 0.2 * d["min_l3"].fillna(m10) + 0.2 * d["min_season"].fillna(m10)).fillna(0.0)


def base_rate(d: pd.DataFrame, st: str) -> pd.Series:
    """Naive per-minute rate the rate model scales: half last 10 games, half the shrunk season/career blend."""
    l10 = d[f"{st}_l10"].fillna(d[f"{st}_shrunk"])
    return (0.5 * l10 + 0.5 * d[f"{st}_shrunk"]).clip(lower=1e-3)


def rate_features(st: str) -> list[str]:
    return [
        f"{st}_l3", f"{st}_l10", f"{st}_season", f"{st}_career", f"{st}_pos", f"{st}_shrunk", f"{st}_season_min",
        f"opp_{st}_factor", "pace_ratio", "exp_total", "team_missing_pts", "team_missing_min", "opp_missing_min",
        "pts_share", "min_l10", "start_l10", "abs_margin", "home", "pos_code", "rest",
    ]  # fmt: skip


LGB = dict(learning_rate=0.03, num_leaves=31, min_child_samples=200, feature_fraction=0.8, bagging_fraction=0.8,
           bagging_freq=1, lambda_l2=10.0, verbose=-1, seed=11)  # fmt: skip


def add_context(pf: pd.DataFrame, opp: pd.DataFrame, team_f: pd.DataFrame) -> pd.DataFrame:
    """Join opponent position factors and team-level context onto the player frame; derive shrunk rates."""
    d = pf.merge(opp, on=["game_key", "opp", "pos"], how="left")
    t = team_f[["game_key", "home", "away", "exp_total", "exp_margin", "home_pace", "away_pace", "lg_pace",
                "home_missing_min", "home_missing_pts", "home_missing_starters", "away_missing_min",
                "away_missing_pts", "away_missing_starters", "home_b2b", "away_b2b"]]  # fmt: skip
    t = t.rename(columns={"home": "home_team", "away": "away_team"})
    d = d.merge(t, on="game_key", how="left")
    is_home = d["team"] == d["home_team"]
    sel = lambda h, a: np.where(is_home, d[h], d[a])  # noqa: E731
    d["team_margin"] = np.where(is_home, d["exp_margin"], -d["exp_margin"])
    d["abs_margin"] = d["team_margin"].abs()
    d["pace_ratio"] = (d["home_pace"] + d["away_pace"]) / 2 / d["lg_pace"]
    d["team_missing_min"], d["opp_missing_min"] = (
        sel("home_missing_min", "away_missing_min"),
        sel("away_missing_min", "home_missing_min"),
    )
    d["team_missing_pts"] = sel("home_missing_pts", "away_missing_pts")
    d["team_missing_starters"] = sel("home_missing_starters", "away_missing_starters")
    d["b2b"] = sel("home_b2b", "away_b2b").astype(float)
    d["home"] = is_home.astype(float)
    d["pos_code"] = d["pos"].map(POS_CODE).astype(float)
    for st in STATS:
        career = (d[f"{st}_career"] * d[f"{st}_career_min"]).fillna(0) + K_CAREER * d[f"{st}_pos"]
        career = career / (d[f"{st}_career_min"].fillna(0) + K_CAREER)
        season = (d[f"{st}_season"] * d[f"{st}_season_min"]).fillna(0) + K_SEASON * career
        d[f"{st}_shrunk"] = season / (d[f"{st}_season_min"].fillna(0) + K_SEASON)
        d[f"opp_{st}_factor"] = d[f"opp_{st}_factor"].fillna(1.0)
    d["pts_share"] = d["pts_shrunk"] * d["min_l10"] / (d["exp_total"] / 2)
    return d


@dataclass
class PropsModel:
    minutes: lgb.Booster | None = None
    rates: dict = field(default_factory=dict)
    min_sd: dict = field(default_factory=dict)  # band upper edge -> SD
    nb_k: dict = field(default_factory=dict)
    game_sd: float = 0.0  # SD of the shared log multiplier across stats
    info: dict = field(default_factory=dict)

    def fit(self, train: pd.DataFrame, valid: pd.DataFrame, rounds: int = 3000) -> PropsModel:
        tr, va = train.dropna(subset=["min_l10"]), valid.dropna(subset=["min_l10"])
        # targets relative to each player's own recent numbers, so league-wide drifts (minutes have been falling)
        # carry through instead of being learned as fixed levels
        btr, bva = base_minutes(tr), base_minutes(va)
        self.minutes = self._train(tr[MIN_FEATURES], tr["minutes"] - btr, va[MIN_FEATURES], va["minutes"] - bva, rounds)
        pm = bva + self.minutes.predict(va[MIN_FEATURES], num_iteration=self.minutes.best_iteration)
        bands = [12, 20, 28, 34, 49]
        res = va["minutes"] - pm
        lo = 0
        for hi in bands:
            m = (pm >= lo) & (pm < hi)
            self.min_sd[hi] = float(np.sqrt(np.mean(res[m] ** 2))) if m.sum() > 50 else 6.0
            lo = hi
        rate_pred = {}
        for st in STATS:
            feats = rate_features(st)
            rtr, rva = base_rate(tr, st), base_rate(va, st)
            ytr, yva = tr[st] / tr["minutes"] / rtr, va[st] / va["minutes"] / rva
            b = self._train(tr[feats], ytr, va[feats], yva, rounds, tr["minutes"] * rtr, va["minutes"] * rva)
            self.rates[st] = b
            rate_pred[st] = rva * b.predict(va[feats], num_iteration=b.best_iteration)
            mu = rate_pred[st] * va["minutes"]  # dispersion of the count given minutes played
            y = va[st].to_numpy()
            inv_k = np.sum((y - mu) ** 2 - mu) / np.sum(mu**2)
            self.nb_k[st] = float(1 / inv_k) if inv_k > 1e-4 else 1e4
        self.info = {"min_rounds": self.minutes.best_iteration,
                     **{f"{st}_rounds": self.rates[st].best_iteration for st in STATS}}  # fmt: skip
        return self

    @staticmethod
    def _train(xtr, ytr, xva, yva, rounds, wtr=None, wva=None):
        dtr = lgb.Dataset(xtr, ytr, weight=wtr)
        dva = lgb.Dataset(xva, yva, weight=wva, reference=dtr)
        return lgb.train({**LGB, "objective": "regression"}, dtr, rounds, valid_sets=[dva],
                         callbacks=[lgb.early_stopping(100, verbose=False)])  # fmt: skip

    def predict_means(self, d: pd.DataFrame) -> pd.DataFrame:
        out = d[["player_key", "game_key", "team", "opp", "pos"]].copy()
        adj = self.minutes.predict(d[MIN_FEATURES], num_iteration=self.minutes.best_iteration)
        out["mu_min"] = np.clip(base_minutes(d).to_numpy() + adj, 0, 48)
        out["sd_min"] = [self._sd(m) for m in out["mu_min"]]
        for st in STATS:
            b = self.rates[st]
            mult = b.predict(d[rate_features(st)], num_iteration=b.best_iteration)
            out[f"rate_{st}"] = np.clip(base_rate(d, st).to_numpy() * mult, 0, None)
            out[f"mu_{st}"] = out[f"rate_{st}"] * out["mu_min"]
        return out

    def _sd(self, m: float) -> float:
        for hi, sd in sorted(self.min_sd.items()):
            if m < hi:
                return sd
        return list(self.min_sd.values())[-1]

    def simulate(self, row: pd.Series, n: int = 4000, seed: int = 0) -> dict[str, np.ndarray]:
        """Joint draws of pts, reb, ast (and PRA etc.) for one player-game from predict_means output."""
        rng = np.random.default_rng(seed)
        mins = np.clip(rng.normal(row["mu_min"], row["sd_min"], n), 0, 48)
        shared = np.exp(rng.normal(-0.5 * self.game_sd**2, self.game_sd, n)) if self.game_sd > 0 else 1.0
        draws = {}
        for st in STATS:
            k = self.nb_k[st]
            lam = row[f"rate_{st}"] * mins * shared * rng.gamma(k, 1 / k, n)
            draws[st] = rng.poisson(lam)
        draws["pra"] = draws["pts"] + draws["reb"] + draws["ast"]
        draws["pr"], draws["pa"], draws["ra"] = (draws["pts"] + draws["reb"], draws["pts"] + draws["ast"],
                                                  draws["reb"] + draws["ast"])  # fmt: skip
        return draws

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(pickle.dumps(self))

    @staticmethod
    def load(path: Path) -> PropsModel:
        return pickle.loads(path.read_bytes())


def p_over(draws: np.ndarray, line: float) -> tuple[float, float, float]:
    """(P over, P push, P under) of simulated outcomes against a line."""
    over, push = float(np.mean(draws > line)), float(np.mean(draws == line))
    return over, push, 1 - over - push
