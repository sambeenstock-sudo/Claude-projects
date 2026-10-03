"""College football weekly predictions: winners, spreads and totals vs the Vegas lines (CFBD consensus).

``build()`` runs the Elo and points models over every finished FBS game and fits the margin distribution used for
spreads. ``week_table()`` returns one row per game with model and Vegas numbers, picks, edges and EV; numbers for
games that have kicked off are the ones saved before kickoff (data/cfb_snapshots.json).

Spread cover chances use a margin distribution fit on college games (wider than the NFL's, with its own key-number
weights), centered on the model's margin and shrunk toward the Vegas line by ``spread_shrink`` (fit on 2014-2021:
the closing line knows things the model doesn't, so a pure-model cover probability is overconfident).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

from ..model import margins as mg
from ..odds import devig, expected_value, kelly_fraction
from ..snapshots import ET, lock_table
from ..td.odds import DATA_DIR
from . import data as cd
from .elo import ELO_PER_POINT, CFBConfig, CFBElo, build_inputs
from .totals import CFBTotals, CFBTotalsConfig, over_probs

SNAPSHOTS = DATA_DIR / "cfb_snapshots.json"
# On 2014-2021 the best fit trusts the closing line completely (shrink 1.0): the model adds nothing to cover chances
# once the line is known. Capped just below 1 so the pick still leans the model's way and the cover % stays honest
# (≈50-52%) instead of claiming an edge.
MAX_SHRINK = 0.9
# Win probabilities used for moneyline edges/EV = MODEL_WEIGHT × model + (1 − MODEL_WEIGHT) × Vegas no-vig.
# On 2014-2021 and 2022-2025 log loss is lowest at weight 0 (the closing line already knows what the model knows),
# so EVs are shown with only a modest weight on the model; the page lets you change it.
MODEL_WEIGHT = 0.25
TRAIN = (2014, 2021)
TEST = (2022, 2025)


@dataclass
class CFBModels:
    elo: CFBElo
    totals: CFBTotals
    margin: mg.MarginModel
    spread_shrink: float
    inputs: dict


def load_all():
    last = cd.current_season()
    sched = cd.schedule(cd.FIRST_SEASON, last)
    ti = cd.team_inputs(cd.FIRST_FEATURES, last)
    adv = cd.advanced_all(cd.FIRST_FEATURES, last)
    lines = cd.consensus_lines(range(cd.FIRST_LINES, last + 1))
    return sched, build_inputs(ti), adv, lines


def build(sched, inputs, adv, lines, cfg: CFBConfig | None = None, tcfg: CFBTotalsConfig | None = None) -> CFBModels:
    cfg, tcfg = cfg or CFBConfig(), tcfg or CFBTotalsConfig()
    elo = CFBElo(cfg).run(sched, inputs, adv)
    tot = CFBTotals(tcfg).run(sched, adv)
    h = elo.history_frame()
    tr = h[h["season"].between(*TRAIN)]
    mm = mg.fit(tr["model_margin"].values, (tr["home_score"] - tr["away_score"]).values.astype(int), max_abs=60)
    shrink = fit_spread_shrink(h.merge(lines[["game_id", "home_spread"]], on="game_id"), mm)
    return CFBModels(elo, tot, mm, shrink, inputs)


def blend_mu(model_margin, home_spread, shrink: float):
    """Margin used for cover chances: model margin pulled toward the market's (−spread) by ``shrink``."""
    return np.where(pd.isna(home_spread), model_margin, (1 - shrink) * np.asarray(model_margin, float)
                    + shrink * -np.asarray(home_spread, float))


def fit_spread_shrink(h: pd.DataFrame, mm: mg.MarginModel) -> float:
    """Shrink toward the line that minimizes the log loss of ATS outcomes on the training seasons."""
    d = h[h["season"].between(*TRAIN) & h["home_spread"].notna()]
    m = (d["home_score"] - d["away_score"]).values
    cover = m + d["home_spread"].values
    keep = cover != 0
    d, y = d[keep], (cover[keep] > 0).astype(float)
    best = (MAX_SHRINK, np.inf)
    for s in np.linspace(0, MAX_SHRINK, 19):
        mu = blend_mu(d["model_margin"].values, d["home_spread"].values, s)
        p = np.array([_cover_np(mm, u, sp) for u, sp in zip(mu, d["home_spread"].values)])
        p = np.clip(p, 1e-6, 1 - 1e-6)
        ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
        if ll < best[1]:
            best = (float(s), ll)
    return best[0]


def _cover_np(mm: mg.MarginModel, mu: float, home_spread: float) -> float:
    c, _, a = mm.cover(mu, home_spread)
    return c / max(c + a, 1e-12)


def vegas_prob(df: pd.DataFrame, mm: mg.MarginModel, with_ok: bool = False):
    """Vegas home win probability: no-vig moneylines when they agree with the spread (within 15 points of
    probability), otherwise the spread through the margin distribution. A few lines in the data have broken
    moneylines; the spread is the more reliable number."""
    out, ok = [], []
    for r in df.itertuples():
        from_spread = np.nan
        if pd.notna(r.home_spread):
            w, t = mm.win(-r.home_spread)
            from_spread = w + t / 2
        d = devig(r.home_ml, r.away_ml) if pd.notna(r.home_ml) and pd.notna(r.away_ml) else None
        if d and (pd.isna(from_spread) or abs(d[0] - from_spread) <= 0.15):
            out.append(d[0])
            ok.append(True)
        else:
            out.append(from_spread)
            ok.append(False)
    return (out, ok) if with_ok else out


def week_games(sched: pd.DataFrame, season: int, week_key: int) -> pd.DataFrame:
    return sched[(sched["season"] == season) & (sched["week_key"] == week_key)]


def week_table(models: CFBModels, sched: pd.DataFrame, lines: pd.DataFrame, season: int, week_key: int,
               now: datetime | None = None, model_weight: float = MODEL_WEIGHT) -> pd.DataFrame:
    now = now or datetime.now(ET)
    g = week_games(sched, season, week_key).copy()
    if g.empty:
        return g
    hist = models.elo.history_frame().set_index("game_id")
    th = models.totals.history_frame().set_index("game_id")
    done = g[g["completed"]]
    todo = g[~g["completed"]]
    parts = []
    if len(done):
        parts.append(hist.loc[hist.index.intersection(done["game_id"])].reset_index()
                     [["game_id", "home_elo", "away_elo", "adj_hfa", "adj_eff", "elo_diff", "p_home", "model_margin"]]
                     .merge(th.loc[th.index.intersection(done["game_id"])].reset_index()
                            [["game_id", "home_pts", "away_pts", "total"]].rename(columns={"total": "model_total"}),
                            on="game_id", how="left"))
    if len(todo):
        pe = models.elo.predict(todo, models.inputs)
        pt = models.totals.predict(todo).rename(columns={"total": "model_total"})
        parts.append(pe.merge(pt[["game_id", "home_pts", "away_pts", "model_total"]], on="game_id"))
    p = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["game_id"])
    df = g.merge(p, on="game_id", how="left").merge(lines, on="game_id", how="left")
    df["kickoff_str"] = df["kickoff"].dt.strftime("%a %b %d · %I:%M %p").where(~df["tbd"], df["kickoff"].dt.strftime(
        "%a %b %d · TBD"))
    return attach_picks(df, models, now, model_weight)


def attach_picks(df: pd.DataFrame, models: CFBModels, now: datetime, model_weight: float = MODEL_WEIGHT) -> pd.DataFrame:
    df = df.copy()
    mm = models.margin
    # Vegas win probability: no-vig moneylines, else from the spread through the margin distribution
    df["vegas_p_home"], ml_ok = vegas_prob(df, mm, with_ok=True)
    df.loc[~np.array(ml_ok, bool), ["home_ml", "away_ml"]] = np.nan  # broken moneylines: no ML price, no ML EV
    # straight up / moneyline value side
    df["su_pick"] = np.where(df["p_home"] >= 0.5, df["home_team"], df["away_team"])
    home_val = (df["p_home"] - df["vegas_p_home"]) >= 0
    df["p_used"] = np.where(df["vegas_p_home"].isna(), df["p_home"],
                            model_weight * df["p_home"] + (1 - model_weight) * df["vegas_p_home"])
    df["ml_side"] = np.where(df["vegas_p_home"].isna(), None, np.where(home_val, df["home_team"], df["away_team"]))
    df["ml_p"] = np.where(home_val, df["p_used"], 1 - df["p_used"])
    df["ml_edge"] = np.where(home_val, df["p_used"] - df["vegas_p_home"], df["vegas_p_home"] - df["p_used"])
    df["ml_odds"] = np.where(home_val, df["home_ml"], df["away_ml"])
    df["ml_ev"] = [expected_value(p, o) if pd.notna(o) else np.nan for p, o in zip(df["ml_p"], df["ml_odds"])]
    # spread: model margin shrunk toward the line, key-number distribution
    mu = blend_mu(df["model_margin"].values, df["home_spread"].values, models.spread_shrink)
    df["spread_diff_tmp"] = df["model_margin"] + df["home_spread"]  # >0: model likes home more than Vegas
    cov, push = [], []
    for u, sp in zip(mu, df["home_spread"]):
        if pd.isna(sp) or pd.isna(u):
            cov.append(np.nan)
            push.append(np.nan)
            continue
        c, ps, a = mm.cover(u, sp)
        cov.append(c / max(c + a, 1e-12))
        push.append(ps)
    df["home_cover_p"], df["push_p"] = cov, push
    home_ats = df["spread_diff_tmp"] >= 0  # the pick follows the model; the cover % says how much that is worth
    df["ats_side"] = np.where(df["home_spread"].isna(), None, np.where(home_ats, df["home_team"], df["away_team"]))
    df["ats_line"] = np.where(home_ats, df["home_spread"], -df["home_spread"])
    df["ats_p"] = np.where(home_ats, df["home_cover_p"], 1 - df["home_cover_p"])
    df["ats_ev"] = [expected_value(p, -110) if pd.notna(p) else np.nan for p in df["ats_p"]]
    df["spread_diff"] = df.pop("spread_diff_tmp")
    # totals
    tcfg = models.totals.cfg
    probs = [over_probs(L, t, tcfg) for L, t in zip(df["total"], df["model_total"])]
    df["p_over"] = [x[0] for x in probs]
    df["p_under"] = [x[1] for x in probs]
    over = df["model_total"] >= df["total"]
    df["ou_pick"] = np.where(df["total"].isna(), None, np.where(over, "Over", "Under"))
    df["ou_p"] = np.where(over, df["p_over"], df["p_under"]) / (df["p_over"] + df["p_under"])
    df["ou_ev"] = [expected_value(p, -110) if pd.notna(p) else np.nan for p in df["ou_p"]]
    df["total_diff"] = df["model_total"] - df["total"]
    df["kelly_ml"] = [kelly_fraction(p, o) if pd.notna(o) else np.nan for p, o in zip(df["ml_p"], df["ml_odds"])]
    # lock pre-kickoff numbers
    games = df[["game_id", "gameday", "kickoff"]].copy()
    games["gametime"] = df["kickoff"].dt.strftime("%H:%M")
    vals = ["p_home", "model_margin", "model_total", "home_pts", "away_pts", "elo_diff", "home_elo", "away_elo",
            "home_spread", "total", "home_ml", "away_ml", "vegas_p_home", "home_cover_p", "push_p", "p_over", "p_under"]
    started = (df["kickoff"] <= pd.Timestamp(now)).fillna(False)
    out = lock_table(df.assign(game_id=df["game_id"].astype(str)), games.assign(game_id=games["game_id"].astype(str)),
                     ["game_id"], vals, SNAPSHOTS, now=now) if len(df) else df
    out["game_id"] = out["game_id"].astype(int)
    out["locked"] = started.values
    return out


def backtest_frame(models: CFBModels, sched: pd.DataFrame, lines: pd.DataFrame) -> pd.DataFrame:
    """Every finished game with the model's pre-game numbers, the closing line and results (for the Backtest page)."""
    h = models.elo.history_frame().merge(models.totals.history_frame()[["game_id", "total"]].rename(
        columns={"total": "model_total"}), on="game_id", how="left")
    h = h.merge(lines, on="game_id", how="left")
    h["margin"] = h["home_score"] - h["away_score"]
    h["actual_total"] = h["home_score"] + h["away_score"]
    h["vegas_p_home"] = vegas_prob(h, models.margin)
    mu = blend_mu(h["model_margin"].values, h["home_spread"].values, models.spread_shrink)
    h["home_cover_p"] = [(_cover_np(models.margin, u, s) if pd.notna(s) else np.nan) for u, s in zip(mu, h["home_spread"])]
    h["ats_result"] = np.where(h["home_spread"].isna() | (h["margin"] + h["home_spread"] == 0), np.nan,
                               ((h["margin"] + h["home_spread"] > 0) == (h["model_margin"] + h["home_spread"] >= 0))
                               .astype(float))
    h["ou_result"] = np.where(h["total"].isna() | (h["actual_total"] == h["total"]), np.nan,
                              ((h["actual_total"] > h["total"]) == (h["model_total"] >= h["total"])).astype(float))
    h["su_result"] = np.where(h["margin"] == 0, np.nan, ((h["margin"] > 0) == (h["p_home"] >= 0.5)).astype(float))
    h["spread_gap"] = (h["model_margin"] + h["home_spread"]).abs()
    h["total_gap"] = (h["model_total"] - h["total"]).abs()
    return h


ELO_PER_POINT = ELO_PER_POINT
