"""How much to trust the model against the betting market, and which disagreements have paid.

The Elo model alone is slightly worse than the closing line (log loss 0.622 vs 0.607 on 2020-25), so raw model-vs-Vegas
gaps mostly find games where the model is wrong. What history says (settings chosen on 2008-19, checked on 2020-25;
``study`` recomputes all of it and the Backtest page shows it):

- **Moneylines**: the best blend of the two is ``logit p = w·logit(model) + (1−w)·logit(Vegas)`` with w ≈ 0.25 in weeks
  1-9 (both periods) and ≈ 0.05 after. Value = blended EV ≥ 2% at the price, and the team is not a 7+ point underdog:
  +9.0% ROI on 2008-19 (400 bets) and +15.8% on 2020-25 (146). Value bets on 7+ point underdogs lost (−2.8% / −7.3%).
- **Spreads**: when the model's margin is 3+ points off the spread in weeks 1-9, the model's side covered 57.1%
  (2008-19, 431 games) and 58.2% (2020-25, 208); after week 9 it was 49-51%, and smaller gaps 48-52%. Cover chances
  use those records (shrunk toward 50%), not the model's own margin distribution, which is overconfident.

Early-season markets lean on last year and on preseason narratives; the model's prior + efficiency ratings adjust
faster. By midseason the market has caught up.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .odds import expected_value


@dataclass(frozen=True)
class MarketConfig:
    w_early: float = 0.25        # model weight in the logit blend, weeks 1..early_weeks
    w_late: float = 0.05         # ... and after
    early_weeks: int = 9
    min_ev: float = 0.02         # blended EV a moneyline needs to count as value
    max_dog: float = 7.0         # ... and the team must not be an underdog of this many points or more
    ats_gap: float = 3.0         # model margin vs spread (points) for a spread signal
    ats_hit_early: float = 0.574  # model side's cover rate, gap ≥ ats_gap in weeks 1-9 (2008-25, 639 games)
    ats_n_early: int = 639
    ats_prior_n: float = 300.0   # shrink the record toward 50% as if it had this many extra coin flips


MC = MarketConfig()


def model_weight(week, mc: MarketConfig = MC):
    """Model weight in the blend for regular-season ``week`` (playoffs count as late)."""
    wk = np.asarray(week, float)
    return np.where(wk <= mc.early_weeks, mc.w_early, mc.w_late)


def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def blend(p_model, p_vegas, week, mc: MarketConfig = MC):
    """Blended home win probability; the model alone where there's no Vegas price."""
    pm, pv = np.asarray(p_model, float), np.asarray(p_vegas, float)
    w = model_weight(week, mc)
    out = 1 / (1 + np.exp(-(w * _logit(pm) + (1 - w) * _logit(pv))))
    return np.where(np.isnan(pv), pm, out)


def ats_signal(gap, week, mc: MarketConfig = MC):
    """True where the model-vs-spread gap is the kind that has covered: ≥ ats_gap points in weeks 1-9."""
    return (np.abs(np.asarray(gap, float)) >= mc.ats_gap) & (np.asarray(week, float) <= mc.early_weeks)


def ats_side_prob(gap, week, mc: MarketConfig = MC):
    """Chance (pushes excluded) that the model's side covers: the shrunk historical record on signal games, 50%
    otherwise (smaller gaps and late-season gaps have been coin flips against the line)."""
    k = mc.ats_n_early / (mc.ats_n_early + mc.ats_prior_n)
    hit = 0.5 + k * (mc.ats_hit_early - 0.5)
    return np.where(ats_signal(gap, week, mc), hit, 0.5)


def home_cover_prob(gap, week, mc: MarketConfig = MC):
    """P(home covers | no push). ``gap`` = model margin − Vegas margin (+ = model likes home more)."""
    p = ats_side_prob(gap, week, mc)
    return np.where(np.asarray(gap, float) >= 0, p, 1 - p)


def ml_value(p_side: float, odds, team_line, mc: MarketConfig = MC) -> tuple[float, bool]:
    """(EV per $1 at ``odds`` with blended win chance ``p_side``, is it a value bet). ``team_line``: the team's own
    spread (+7 = 7-point underdog)."""
    if odds is None or pd.isna(odds) or p_side is None or pd.isna(p_side):
        return np.nan, False
    ev = expected_value(p_side, odds) / 100
    dog_ok = team_line is None or pd.isna(team_line) or team_line < mc.max_dog
    return ev, bool(ev >= mc.min_ev and dog_ok)


# ----------------------------------------------------------------------------- history
def _dec(o):
    return 1 + (o / 100 if o > 0 else 100 / -o)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def study(df: pd.DataFrame, train: tuple[int, int] = (2008, 2019), test: tuple[int, int] = (2020, 2030),
          mc: MarketConfig = MC) -> dict[str, pd.DataFrame]:
    """Recompute the evidence from a backtest frame (backtest.scored_games plus ``week``/``model_margin``):
    blend weight by period/stage, spread record by gap and stage, value-moneyline ROI. Tables keyed by name."""
    d = df[df["season"] >= train[0]].copy()
    d["period"] = np.where(d["season"] <= train[1], f"{train[0]}-{str(train[1])[2:]}", f"{test[0]}-{str(min(test[1], int(d['season'].max())))[2:]}")
    d["stage"] = np.where(d["week"] <= mc.early_weeks, f"Weeks 1-{mc.early_weeks}", f"Weeks {mc.early_weeks + 1}+")
    out = {}

    v = d.dropna(subset=["vegas_p_home"])
    rows = []
    grid = np.linspace(0, 0.5, 11)
    for (per, stage), x in v.groupby(["period", "stage"]):
        y = x["home_win"].values
        ls = [_ll(1 / (1 + np.exp(-(w * _logit(x["p_home"]) + (1 - w) * _logit(x["vegas_p_home"])))), y) for w in grid]
        rows.append({"Seasons": per, "Stage": stage, "Games": len(x), "Best model weight": grid[int(np.argmin(ls))],
                     "Model LL": _ll(x["p_home"], y), "Vegas LL": ls[0], "Blend LL": min(ls)})
    out["blend"] = pd.DataFrame(rows)

    s = d.dropna(subset=["spread_line"]).copy()
    s["cover"] = s["home_score"] - s["away_score"] - s["spread_line"]
    s = s[s["cover"] != 0]
    s["gap"] = s["model_margin"] - s["spread_line"]
    s["won"] = ((s["gap"] > 0) == (s["cover"] > 0)).astype(float)
    s["Gap"] = np.where(s["gap"].abs() >= mc.ats_gap, f"{mc.ats_gap:g}+ pts", f"under {mc.ats_gap:g}")
    out["ats"] = (s.groupby(["Gap", "stage", "period"])["won"].agg(["mean", "size"]).reset_index()
                  .rename(columns={"stage": "Stage", "period": "Seasons", "mean": "Model side covered", "size": "Games"}))

    # flagged spreads (3+ pts, weeks 1-early_weeks) by the picked team's own line: the model's margins are smaller
    # than Vegas's, so most flags are underdogs
    sig = s[(s["gap"].abs() >= mc.ats_gap) & (s["week"] <= mc.early_weeks)].copy()
    line = np.where(sig["gap"] > 0, -sig["spread_line"], sig["spread_line"])  # + = picked team is the underdog
    sig["Picked team"] = pd.cut(line, [-99, -mc.max_dog, 0, mc.max_dog - 0.01, 99], right=False,
                                labels=[f"Favorite by {mc.max_dog:g}+", f"Favorite by < {mc.max_dog:g}",
                                        f"Underdog by < {mc.max_dog:g}", f"Underdog by {mc.max_dog:g}+"])
    out["ats_by_line"] = (sig.groupby(["Picked team", "period"], observed=True)["won"].agg(["mean", "size"])
                          .reset_index().rename(columns={"period": "Seasons", "mean": "Covered", "size": "Games"}))

    # teams that were bad last season (win % ≤ .350): does the model overrate them?
    reg = d[d["week"] <= 18]
    rec = pd.concat([pd.DataFrame({"season": reg["season"] + 1, "team": reg["home_team"],
                                   "w": (reg["home_score"] > reg["away_score"]).astype(float)}),
                     pd.DataFrame({"season": reg["season"] + 1, "team": reg["away_team"],
                                   "w": (reg["away_score"] > reg["home_score"]).astype(float)})])
    prev = rec.groupby(["season", "team"])["w"].mean()
    picked = np.where(s["gap"] > 0, s["home_team"], s["away_team"])
    s["prev"] = [prev.get((se, t), np.nan) for se, t in zip(s["season"], picked)]
    b = s[s["prev"].notna() & (s["gap"].abs() >= mc.ats_gap)].copy()
    b["Picked team was"] = np.where(b["prev"] <= 0.35, "bad last season (≤ .350)", "everyone else")
    out["bad_last_year"] = (b.groupby(["Picked team was", "stage", "period"])["won"].agg(["mean", "size"])
                            .reset_index().rename(columns={"stage": "Stage", "period": "Seasons", "mean": "Covered",
                                                           "size": "Games"}))

    rows = []
    for r in v.itertuples():
        pb = float(blend(r.p_home, r.vegas_p_home, r.week, mc))
        for home in (True, False):
            o = r.home_moneyline if home else r.away_moneyline
            if pd.isna(o):
                continue
            p = pb if home else 1 - pb
            line = (-r.spread_line if home else r.spread_line) if pd.notna(r.spread_line) else np.nan
            ev, _ = ml_value(p, o, None, mc)
            if ev < mc.min_ev:
                continue
            won = r.home_win == (1 if home else 0)
            rows.append({"Seasons": r.period, "Kind": f"{mc.max_dog:g}+ pt underdogs" if line >= mc.max_dog
                         else f"Not {mc.max_dog:g}+ pt underdogs", "ret": _dec(o) * won - 1, "won": float(won)})
    m = pd.DataFrame(rows, columns=["Seasons", "Kind", "ret", "won"])
    out["ml"] = (m.groupby(["Kind", "Seasons"]).agg(Bets=("ret", "size"), Won=("won", "mean"), ROI=("ret", "mean"))
                 .reset_index())
    return out
