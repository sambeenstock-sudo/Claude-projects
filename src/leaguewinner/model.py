"""Models that score P(league winner) for a candidate.

Hyperparameters were fixed up front (small, heavily regularized models for ~1-2k rows and
~100 positives) and NOT tuned on the backtest seasons, so the walk-forward results are honest.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from leaguewinner.features import FEATURES


def make_logit():
    return make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True),
        StandardScaler(),
        LogisticRegression(C=0.1, max_iter=5000),
    )


def make_lgbm(seed: int = 0):
    return LGBMClassifier(
        n_estimators=250,
        learning_rate=0.03,
        num_leaves=7,
        max_depth=3,
        min_child_samples=25,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.7,
        reg_lambda=5.0,
        random_state=seed,
        verbose=-1,
    )


class LeagueWinnerModel:
    """Average of a regularized logistic regression and a seed-bagged shallow GBM."""

    def __init__(self, n_seeds: int = 5):
        self.n_seeds = n_seeds

    def fit(self, df: pd.DataFrame, y: pd.Series) -> "LeagueWinnerModel":
        X = df[FEATURES].astype(float)
        self.logit = make_logit().fit(X, y)
        self.gbms = [make_lgbm(seed).fit(X, y) for seed in range(self.n_seeds)]
        return self

    def predict_components(self, df: pd.DataFrame) -> pd.DataFrame:
        X = df[FEATURES].astype(float)
        p_logit = self.logit.predict_proba(X)[:, 1]
        p_gbm = np.mean([m.predict_proba(X)[:, 1] for m in self.gbms], axis=0)
        return pd.DataFrame(
            {"p_logit": p_logit, "p_gbm": p_gbm, "p_model": (p_logit + p_gbm) / 2},
            index=df.index,
        )

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        return self.predict_components(df)["p_model"].to_numpy()

    def feature_importance(self) -> pd.DataFrame:
        gain = np.mean([m.booster_.feature_importance("gain") for m in self.gbms], axis=0)
        coefs = self.logit[-1].coef_[0][: len(FEATURES)]
        return (
            pd.DataFrame({"feature": FEATURES, "gbm_gain": gain, "logit_coef_std": coefs})
            .assign(gbm_gain_share=lambda d: d["gbm_gain"] / d["gbm_gain"].sum())
            .sort_values("gbm_gain", ascending=False)
        )
