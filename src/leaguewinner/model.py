"""Models that score P(league winner) for a candidate.

Three components, averaged:

* ``logit``  - regularized logistic regression on the binary label (top 12 or not)
* ``gbm``    - seed-bagged shallow LightGBM classifier on the binary label
* ``reg``    - "points above draft slot" regression. The target is season PPR minus what the
               player's positional ADP slot historically scores (an isotonic curve fit on the
               training seasons). It learns from every drafted player, so it sees far more
               signal than the ~6% of rows that are league winners. The predicted points are
               turned into P(top 12) with a per-position normal error model whose spread comes
               from out-of-fold residuals.

Hyperparameters, and which components go into the final average, are chosen by nested
leave-one-season-out CV *inside* each training window, so walk-forward results never see the
test season during tuning.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from scipy.stats import norm
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from leaguewinner.config import (
    MAX_POS_ADP_RANK, MIN_POS_ADP_RANK, POSITIONS, TRAIN_MAX_POS_ADP_RANK, TRAIN_MIN_POS_ADP_RANK,
)
from leaguewinner.features import FEATURES

# Regression trains on (nearly) every drafted player at the position.
REG_MIN_POS_ADP_RANK = 1

GRIDS = {
    "logit": [{"C": c} for c in (0.03, 0.1, 0.3)],
    "gbm": [
        {"num_leaves": nl, "n_estimators": ne, "min_child_samples": mc}
        for nl, ne, mc in [(3, 200, 20), (7, 250, 25), (7, 500, 40), (15, 300, 30)]
    ],
    "reg_gbm": [
        {"num_leaves": nl, "n_estimators": ne, "min_child_samples": mc}
        for nl, ne, mc in [(3, 200, 20), (7, 250, 25), (7, 500, 40), (15, 300, 30)]
    ],
    "reg_ridge": [{"alpha": a} for a in (3.0, 30.0, 300.0)],
}
DEFAULTS = {"logit": GRIDS["logit"][1], "gbm": GRIDS["gbm"][1],
            "reg_gbm": GRIDS["reg_gbm"][1], "reg_ridge": GRIDS["reg_ridge"][1]}


def _band(df: pd.DataFrame, lo: int, hi: int) -> pd.Series:
    return df["pos_adp_rank"].between(lo, hi) & (df["on_roster_t"] != 0)


def _X(df: pd.DataFrame) -> pd.DataFrame:
    return df[FEATURES].astype(float)


def make_logit(C: float):
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                         LogisticRegression(C=C, max_iter=5000))


def make_ridge(alpha: float):
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                         Ridge(alpha=alpha))


def _gbm_common(seed: int) -> dict:
    return dict(learning_rate=0.03, max_depth=4, subsample=0.8, subsample_freq=1,
                colsample_bytree=0.7, reg_lambda=5.0, random_state=seed, verbose=-1)


def make_gbm_clf(params: dict, seed: int = 0):
    return LGBMClassifier(**params, **_gbm_common(seed))


def make_gbm_reg(params: dict, seed: int = 0):
    return LGBMRegressor(**params, **_gbm_common(seed))


class SlotCurve:
    """Expected season PPR by (position, positional ADP rank): monotone decreasing fit."""

    def fit(self, df: pd.DataFrame) -> "SlotCurve":
        self.curves = {}
        for pos in POSITIONS:
            d = df[df["pos"] == pos]
            self.curves[pos] = IsotonicRegression(increasing=False, out_of_bounds="clip").fit(
                d["pos_adp_rank"], d["ppr_t"])
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        out = np.full(len(df), np.nan)
        for pos, curve in self.curves.items():
            m = (df["pos"] == pos).to_numpy()
            if m.any():
                out[m] = curve.predict(df.loc[m, "pos_adp_rank"])
        return out


def mean_group_ap(df: pd.DataFrame, score: np.ndarray) -> float:
    d = df.assign(_s=score)
    aps = [average_precision_score(g["league_winner"], g["_s"])
           for _, g in d.groupby(["season", "pos"]) if g["league_winner"].sum() > 0]
    return float(np.mean(aps)) if aps else np.nan


@dataclass
class LeagueWinnerModel:
    n_seeds: int = 5
    tune: bool = True
    # Learned component selection was tried and was unstable year to year (inner validation has
    # only 2-7 seasons), so the default is a fixed equal-weight average of all three components.
    select_ensemble: bool = False
    params: dict = field(default_factory=lambda: dict(DEFAULTS))

    # ------------------------------------------------------------------ fitting
    def _fit_components(self, train: pd.DataFrame, params: dict, n_seeds: int) -> dict:
        clf = train[_band(train, TRAIN_MIN_POS_ADP_RANK, TRAIN_MAX_POS_ADP_RANK)]
        reg = train[_band(train, REG_MIN_POS_ADP_RANK, TRAIN_MAX_POS_ADP_RANK)]
        curve = SlotCurve().fit(reg)
        resid = reg["ppr_t"].to_numpy() - curve.predict(reg)
        y = clf["league_winner"]
        return {
            "curve": curve,
            "logit": make_logit(**params["logit"]).fit(_X(clf), y),
            "gbm": [make_gbm_clf(params["gbm"], s).fit(_X(clf), y) for s in range(n_seeds)],
            "reg_ridge": make_ridge(**params["reg_ridge"]).fit(_X(reg), resid),
            "reg_gbm": [make_gbm_reg(params["reg_gbm"], s).fit(_X(reg), resid) for s in range(n_seeds)],
        }

    @staticmethod
    def _raw_predict(comp: dict, df: pd.DataFrame) -> pd.DataFrame:
        X = _X(df)
        slot = comp["curve"].predict(df)
        d_ridge = comp["reg_ridge"].predict(X)
        d_gbm = np.mean([m.predict(X) for m in comp["reg_gbm"]], axis=0)
        return pd.DataFrame({
            "p_logit": comp["logit"].predict_proba(X)[:, 1],
            "p_gbm": np.mean([m.predict_proba(X)[:, 1] for m in comp["gbm"]], axis=0),
            "slot_ppr": slot,
            "pred_ppr_ridge": slot + d_ridge,
            "pred_ppr_gbm": slot + d_gbm,
            "pred_ppr": slot + (d_ridge + d_gbm) / 2,
        }, index=df.index)

    def _tune(self, train: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
        """Leave-one-season-out over the training seasons; choose each component's params by
        mean average precision on the evaluation band. Returns (params, out-of-fold preds)."""
        seasons = sorted(train["season"].unique())
        scores: dict[tuple[str, int], list[float]] = {}
        oof = {}
        clf_preds: dict[int, dict] = {}
        for held in seasons:
            tr, va = train[train["season"] != held], train[train["season"] == held]
            va_band = va[_band(va, MIN_POS_ADP_RANK, MAX_POS_ADP_RANK)]
            if va_band["league_winner"].sum() == 0:
                continue
            clf = tr[_band(tr, TRAIN_MIN_POS_ADP_RANK, TRAIN_MAX_POS_ADP_RANK)]
            reg = tr[_band(tr, REG_MIN_POS_ADP_RANK, TRAIN_MAX_POS_ADP_RANK)]
            curve = SlotCurve().fit(reg)
            resid = reg["ppr_t"].to_numpy() - curve.predict(reg)
            Xc, Xr, Xv = _X(clf), _X(reg), _X(va_band)
            slot_v = curve.predict(va_band)
            clf_preds[held] = {}
            for i, p in enumerate(GRIDS["logit"]):
                s = make_logit(**p).fit(Xc, clf["league_winner"]).predict_proba(Xv)[:, 1]
                clf_preds[held][("logit", i)] = s
                scores.setdefault(("logit", i), []).append(mean_group_ap(va_band, s))
            for i, p in enumerate(GRIDS["gbm"]):
                s = make_gbm_clf(p).fit(Xc, clf["league_winner"]).predict_proba(Xv)[:, 1]
                clf_preds[held][("gbm", i)] = s
                scores.setdefault(("gbm", i), []).append(mean_group_ap(va_band, s))
            # regression components are scored by how well predicted PPR ranks league winners
            # (ranking within season/position is threshold-free)
            reg_preds = {}
            for i, p in enumerate(GRIDS["reg_ridge"]):
                s = slot_v + make_ridge(**p).fit(Xr, resid).predict(Xv)
                reg_preds[("reg_ridge", i)] = s
                scores.setdefault(("reg_ridge", i), []).append(mean_group_ap(va_band, s))
            for i, p in enumerate(GRIDS["reg_gbm"]):
                s = slot_v + make_gbm_reg(p).fit(Xr, resid).predict(Xv)
                reg_preds[("reg_gbm", i)] = s
                scores.setdefault(("reg_gbm", i), []).append(mean_group_ap(va_band, s))
            oof[held] = (va_band, reg_preds)

        best = {}
        for name in GRIDS:
            cands = [(np.nanmean(v), i) for (n, i), v in scores.items() if n == name]
            best[name] = GRIDS[name][max(cands)[1]] if cands else DEFAULTS[name]
        i_r = GRIDS["reg_ridge"].index(best["reg_ridge"])
        i_g = GRIDS["reg_gbm"].index(best["reg_gbm"])
        i_l = GRIDS["logit"].index(best["logit"])
        i_c = GRIDS["gbm"].index(best["gbm"])
        rows = [va.assign(oof_pred_ppr=(preds[("reg_ridge", i_r)] + preds[("reg_gbm", i_g)]) / 2,
                          oof_p_logit=clf_preds[held][("logit", i_l)],
                          oof_p_gbm=clf_preds[held][("gbm", i_c)])
                for held, (va, preds) in oof.items()]
        return best, (pd.concat(rows) if rows else pd.DataFrame())

    def _choose_ensemble(self, oof: pd.DataFrame) -> tuple[str, ...]:
        """Pick which components to average, by out-of-fold mean AP (never the test season)."""
        thr = oof["pos"].map(self.thresholds)
        sig = oof["pos"].map(self.sigma)
        comp = {
            "logit": oof["oof_p_logit"].to_numpy(),
            "gbm": oof["oof_p_gbm"].to_numpy(),
            "reg": 1 - norm.cdf(((thr - oof["oof_pred_ppr"]) / sig).to_numpy()),
        }
        options = [c for r in (1, 2, 3) for c in combinations(comp, r)]
        scored = [(mean_group_ap(oof, np.mean([comp[c] for c in opt], axis=0)), len(opt), opt)
                  for opt in options]
        # ties -> prefer larger (more stable) ensembles
        return max(scored)[2]

    def fit(self, train: pd.DataFrame) -> "LeagueWinnerModel":
        train = train[train["league_winner"].notna()]
        oof = pd.DataFrame()
        if self.tune and train["season"].nunique() >= 2:
            self.params, oof = self._tune(train)
        self.components = self._fit_components(train, self.params, self.n_seeds)
        # P(top 12) from predicted points: per-position threshold and out-of-fold error spread
        self.thresholds = train.groupby("pos")["top12_threshold"].mean().to_dict()
        self.ensemble = ("logit", "gbm", "reg")
        if len(oof):
            err = oof["ppr_t"] - oof["oof_pred_ppr"]
            self.sigma = err.groupby(oof["pos"]).std().to_dict()
            if self.select_ensemble:
                self.ensemble = self._choose_ensemble(oof)
        else:
            band = train[_band(train, MIN_POS_ADP_RANK, MAX_POS_ADP_RANK)]
            err = band["ppr_t"] - self._raw_predict(self.components, band)["pred_ppr"]
            self.sigma = (err.groupby(band["pos"]).std() * 1.3).to_dict()  # in-sample is optimistic
        return self

    # ------------------------------------------------------------------ prediction
    def predict_components(self, df: pd.DataFrame) -> pd.DataFrame:
        out = self._raw_predict(self.components, df)
        thr = df["pos"].map(self.thresholds).to_numpy()
        sig = df["pos"].map(self.sigma).to_numpy()
        out["p_reg"] = 1 - norm.cdf((thr - out["pred_ppr"].to_numpy()) / sig)
        out["p_model"] = out[[f"p_{c}" for c in self.ensemble]].mean(axis=1)
        return out

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        return self.predict_components(df)["p_model"].to_numpy()

    def feature_importance(self) -> pd.DataFrame:
        gain = np.mean([m.booster_.feature_importance("gain") for m in self.components["gbm"]], axis=0)
        rgain = np.mean([m.booster_.feature_importance("gain") for m in self.components["reg_gbm"]], axis=0)
        coefs = self.components["logit"][-1].coef_[0][: len(FEATURES)]
        return (
            pd.DataFrame({"feature": FEATURES, "clf_gain": gain, "reg_gain": rgain,
                          "logit_coef_std": coefs})
            .assign(clf_gain_share=lambda d: d["clf_gain"] / d["clf_gain"].sum(),
                    reg_gain_share=lambda d: d["reg_gain"] / d["reg_gain"].sum())
            .sort_values("clf_gain_share", ascending=False)
        )
