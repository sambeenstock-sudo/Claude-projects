"""Out-of-sample test of the TD model.

    python -m nfl_elo.td.backtest --train 2017-2023 --test 2024-2026
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from . import model as tdm


def _ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def evaluate(p: pd.DataFrame, trx: pd.DataFrame, test_seasons) -> dict:
    """Metrics on completed test games for players who actually took a snap."""
    t = p[p["season"].isin(test_seasons) & p["completed"]]
    t = t.merge(tdm._played(), on=["game_id", "player_id"], how="inner")
    y = (t["tds"] > 0).astype(int).values
    base = 1 - np.exp(-t["tds_rate"].fillna(0).clip(0, 3))  # naive: recent TDs per game
    rate = y.mean()
    out = {
        "player_games": len(t), "td_rate": rate,
        "model_logloss": _ll(t["p_td"].values, y), "model_brier": float(np.mean((t["p_td"] - y) ** 2)),
        "naive_logloss": _ll(base.values, y), "naive_brier": float(np.mean((base - y) ** 2)),
        "constant_logloss": _ll(np.full(len(y), rate), y),
        "mean_pred": float(t["p_td"].mean()),
    }
    d = trx[trx["season"].isin(test_seasons) & trx["dst_td"].notna()]
    yd = (d["dst_td"] > 0).astype(int).values
    out.update({"dst_games": len(d), "dst_rate": float(yd.mean()), "dst_logloss": _ll(d["p_dst"].values, yd),
                "dst_constant_logloss": _ll(np.full(len(yd), yd.mean()), yd)})
    return out, t


def calibration(t: pd.DataFrame, bins=(0, .05, .1, .15, .2, .25, .3, .4, .5, .6, 1)) -> pd.DataFrame:
    y = (t["tds"] > 0).astype(int)
    b = pd.cut(t["p_td"], bins, include_lowest=True)
    return pd.DataFrame({"p": t["p_td"], "y": y, "bin": b}).groupby("bin", observed=True).agg(
        predicted=("p", "mean"), actual=("y", "mean"), n=("y", "size")).reset_index()


def by_position(t: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for g, d in t.groupby("pos_group"):
        y = (d["tds"] > 0).astype(int).values
        rows.append({"pos": g, "n": len(d), "actual": y.mean(), "predicted": d["p_td"].mean(),
                     "logloss": _ll(d["p_td"].values, y), "constant_logloss": _ll(np.full(len(y), y.mean()), y)})
    return pd.DataFrame(rows)


IMPORTANCE_GROUPS = {
    "Target share (receiving volume)": ("player", ["targets_sh"]),
    "Carry share (rushing volume)": ("player", ["carries_sh"]),
    "All receiving usage (targets, RZ, end zone)": ("player", ["targets_sh", "targets_rz_sh", "targets_ez_sh"]),
    "All rushing usage (carries, RZ, inside 10/5)": ("player", ["carries_sh", "carries_rz_sh", "carries_i10_sh", "carries_i5_sh"]),
    "Red-zone & goal-line usage": ("player", ["carries_rz_sh", "carries_i10_sh", "carries_i5_sh", "targets_rz_sh", "targets_ez_sh"]),
    "TD-scoring history": ("player", ["rush_td_sh", "rec_td_sh"]),
    "Return / fumble-recovery TDs": ("player", ["other_td_rate"]),
    "Vegas implied team total & spread": ("team", {"implied_pts": "league:implied_pts", "implied_margin": 0.0}),
    "Team TD form": ("team", {"team_off": "league:off_td"}),
    "Opponent TDs allowed": ("team", {"opp_allowed": "league:off_td"}),
    "Team rush/pass TD tendency": ("team", {"team_rush_frac": "league:rush_frac"}),
    "Opponent vs. position matchup": ("team", {f"opp_pos_{g}": 1.0 for g in ("QB", "RB", "WR", "TE")}),
}


def factor_importance(schedule, train, test, cfg=None) -> pd.DataFrame:
    """Refit without each factor group; report how much worse the out-of-sample log loss gets."""
    cfg = cfg or tdm.TDConfig()
    frames = tdm.build_frames(schedule, cfg)

    def score(fr):
        fit, f2 = tdm.fit_model(schedule, train, cfg, fr)
        p, trx = tdm.score_frame(fit, f2)
        return evaluate(p, trx, test)[0]["model_logloss"]

    base = score(frames)
    rows = []
    for name, (kind, spec) in IMPORTANCE_GROUPS.items():
        fr = dict(frames)
        if kind == "player":
            px = frames["px"].copy()
            px[spec] = 0.0
            fr["px"] = px
        else:
            tx = frames["tx"].copy()
            for c, v in spec.items():
                tx[c] = frames["league"][v.split(":")[1]] if isinstance(v, str) else v
            fr["tx"] = tx
        rows.append({"factor": name, "logloss_increase": score(fr) - base})
    return pd.DataFrame(rows).sort_values("logloss_increase", ascending=False)


def run(schedule, train, test, cfg=None):
    fit, frames = tdm.fit_model(schedule, train, cfg)
    p, trx = tdm.score_frame(fit, frames)
    m, t = evaluate(p, trx, test)
    return fit, m, t


def _rng(s):
    a, b = s.split("-")
    return list(range(int(a), int(b) + 1))


def main():
    from ..data.nflverse import load_schedules

    ap = argparse.ArgumentParser()
    ap.add_argument("--train", default="2017-2023")
    ap.add_argument("--test", default="2024-2026")
    a = ap.parse_args()
    fit, m, t = run(load_schedules(), _rng(a.train), _rng(a.test))
    for k, v in m.items():
        print(f"{k:24s} {v:.4f}" if isinstance(v, float) else f"{k:24s} {v}")
    print("\nweights rush", dict(zip(tdm.RUSH_FEATS, fit.w_rush.round(3))))
    print("weights rec ", dict(zip(tdm.REC_FEATS, fit.w_rec.round(3))), "other", round(fit.w_other, 3), "pos", fit.w_pos.round(3), "calib", np.round(fit.calib, 3),
          "gamma", round(fit.gamma, 3))
    print("team", fit.team_coef.round(3), "frac", fit.frac_coef.round(3), "dst", fit.dst_coef.round(3))
    print(calibration(t).round(3).to_string(index=False))
    print(by_position(t).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
