"""Team model: home margin and game total = average of a LightGBM regression and a ridge regression on the
pre-game features (the average beat either alone on 2024-25 and 2025-26), with normal errors whose standard
deviations are fit from held-out residuals. Probabilities come from pricing.py."""

from __future__ import annotations

import pickle
from dataclasses import dataclass, field
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV

from .. import pricing
from .team_features import FEATURES, matrix

PARAMS = dict(
    objective="regression", learning_rate=0.02, num_leaves=15, min_child_samples=80, feature_fraction=0.8,
    bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, verbose=-1, seed=7,
)  # fmt: skip


@dataclass
class TeamModel:
    margin: lgb.Booster | None = None
    total: lgb.Booster | None = None
    ridge: dict = field(default_factory=dict)
    sigma_margin: float = 12.5
    sigma_total: float = 18.0
    trained_through: str | None = None
    info: dict = field(default_factory=dict)

    def fit(self, train: pd.DataFrame, valid: pd.DataFrame, rounds: int = 3000) -> TeamModel:
        """Fit on ``train`` (finished games), early-stop and fit the error SDs on ``valid`` (later games)."""
        for target in ("margin", "total"):
            dtr = lgb.Dataset(matrix(train), train[target])
            dva = lgb.Dataset(matrix(valid), valid[target], reference=dtr)
            b = lgb.train(PARAMS, dtr, rounds, valid_sets=[dva], callbacks=[lgb.early_stopping(150, verbose=False)])
            setattr(self, target, b)
            self.ridge[target] = RidgeCV(alphas=np.logspace(-2, 3, 12)).fit(matrix(train), train[target])
            resid = valid[target] - self._mu(target, valid)
            setattr(self, f"sigma_{target}", float(np.sqrt(np.mean(resid**2))))
            self.info[f"{target}_rounds"] = b.best_iteration
        self.trained_through = str(pd.Timestamp(valid["tip"].max()).date())
        return self

    def _mu(self, target: str, f: pd.DataFrame) -> np.ndarray:
        x = matrix(f)
        b = getattr(self, target)
        return 0.5 * b.predict(x, num_iteration=b.best_iteration) + 0.5 * self.ridge[target].predict(x)

    def predict(self, f: pd.DataFrame) -> pd.DataFrame:
        mu_m, mu_t = self._mu("margin", f), self._mu("total", f)
        out = f[["game_key", "tip", "home", "away"]].copy()
        out["mu_margin"], out["mu_total"] = mu_m, mu_t
        out["p_home"] = pricing.win_prob(mu_m, self.sigma_margin)
        return out

    def importance(self) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "feature": FEATURES,
                "margin_gain": self.margin.feature_importance("gain"),
                "total_gain": self.total.feature_importance("gain"),
            }
        ).sort_values("margin_gain", ascending=False)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(pickle.dumps(self))

    @staticmethod
    def load(path: Path) -> TeamModel:
        return pickle.loads(path.read_bytes())
