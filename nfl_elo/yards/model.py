"""Yardage model built on usage shares.

    expected yards = team volume × player share × player efficiency

* **Team volume** (carries, targets or pass attempts) = fitted blend of the team's recent volume,
  what the opponent usually faces, and game script (spread): favorites run more, underdogs throw.
* **Share** = the player's recent share of that volume (weighted to recent games, shrunk toward his
  position's average share when he has little history).
* **Efficiency** = yards per carry / target / attempt, shrunk hard toward the position average
  (efficiency is much noisier than volume) and adjusted for the opponent's yards allowed; the
  strength of both is fitted.
* **Wind** lowers passing and receiving efficiency in outdoor games (fitted on past games).

P(over a line) comes from the real distribution of actual ÷ expected yards on past games (by
size of projection), which keeps zero-catch games, blowouts and early exits at their true rates.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import nbinom

from ..data.cache import cached_frame
from ..data.nflverse import FRANCHISE
from ..td import data as tdd
from ..td.model import _asof, _ewm_state, _shrink, _team_games

STATS = {
    "rush": {"vol": "carries", "yds": "rushing_yards", "label": "Rushing yards", "prior_vol": 40.0},
    "rec": {"vol": "targets", "yds": "receiving_yards", "label": "Receiving yards", "prior_vol": 30.0},
    "pass": {"vol": "attempts", "yds": "passing_yards", "label": "Passing yards", "prior_vol": 150.0},
    # Counting stats on the same "volume × share × rate" frame: receptions = targets × catch rate; interceptions =
    # pass attempts × INT rate (shrunk very hard: INT rates are mostly noise, ~400 attempts of prior).
    "recs": {"vol": "targets", "yds": "receptions", "label": "Receptions", "prior_vol": 40.0, "unit": "rec"},
    "ints": {"vol": "attempts", "yds": "passing_interceptions", "label": "Interceptions", "prior_vol": 400.0,
             "unit": "INT"},
    # Volume props: the rate is 1 per carry / attempt, so these are team volume × player share.
    "ratt": {"vol": "carries", "yds": "carries", "label": "Rush attempts", "prior_vol": 1.0, "unit": "att"},
    "patt": {"vol": "attempts", "yds": "attempts", "label": "Pass attempts", "prior_vol": 1.0, "unit": "att"},
    "comp": {"vol": "attempts", "yds": "completions", "label": "Completions", "prior_vol": 150.0, "unit": "cmp"},
    "ptd": {"vol": "attempts", "yds": "passing_tds", "label": "Passing TDs", "prior_vol": 300.0, "unit": "TD"},
    # Derived props (no volume/rate of their own):
    "rr": {"parts": ("rush", "rec"), "yds": "rush_rec_yards", "label": "Rush + rec yards"},
    # longest play: E[max of N gains], N ~ Poisson(expected catches / carries), gains from the position's real
    # distribution stretched by the player's yards per touch (see longest_expected)
    "lrec": {"longest": "rec", "yds": "long_rec", "label": "Longest reception"},
    "lrush": {"longest": "rush", "yds": "long_rush", "label": "Longest rush"},
}
BASE = {k: v for k, v in STATS.items() if "vol" in v}  # stats with their own volume × share × rate model
QB_ONLY = ("pass", "ints", "patt", "comp", "ptd")
NB_STATS = ("ints", "ptd")  # priced with a negative binomial instead of the empirical ratio distribution
STAT_COLS = sorted({v["yds"] for v in BASE.values()} - {"carries", "targets", "attempts"})  # volumes kept separately
POS_GROUP = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE"}
MIN_LINE_EXP = {"rush": 15.0, "rec": 15.0, "pass": 120.0, "recs": 1.5, "ints": 0.3, "ratt": 6.0, "patt": 20.0,
                "comp": 12.0, "ptd": 0.8, "rr": 25.0, "lrec": 9.0, "lrush": 7.0}  # roughly who books list
# Efficiency lost in games that turned out rainy / snowy (outdoor games 2017-2025, relative to this
# model incl. wind): passing −16%, receiving −15% in rain; −7% / −8% in snow; rushing unaffected.
# Applied × the forecast chance of rain / snow at kickoff.
RAIN_EFFECT = {"rush": 0.0, "rec": 0.15, "pass": 0.16, "recs": 0.0, "ints": 0.0, "ratt": 0.0, "patt": 0.0,
               "comp": 0.0, "ptd": 0.0}
SNOW_EFFECT = {"rush": 0.0, "rec": 0.08, "pass": 0.07, "recs": 0.0, "ints": 0.0, "ratt": 0.0, "patt": 0.0,
               "comp": 0.0, "ptd": 0.0}
LONG_BASE = {"rec": ("recs", "rec"), "rush": ("ratt", "rush")}  # longest kind -> (count stat, yards stat)


def hist_col(stat: str) -> str:
    """Column of past actual values for ``stat`` in the frames (for trend sparklines)."""
    return f"act_{STATS[stat]['yds']}"


@dataclass
class YardsConfig:
    player_halflife: float = 4.0
    team_halflife: float = 8.0
    share_prior_games: float = 1.0
    team_prior_games: float = 4.0
    candidate_window: int = 4


@dataclass
class YardsFit:
    cfg: YardsConfig
    league: dict = field(default_factory=dict)
    pos_prior: dict = field(default_factory=dict)
    vol_coef: dict = field(default_factory=dict)
    eff_coef: dict = field(default_factory=dict)   # stat -> (c, a_player, b_opp, wind)
    resid: dict = field(default_factory=dict)      # stat -> empirical actual/expected ratios by bucket
    train_seasons: tuple = ()
    gain_cdf: dict = field(default_factory=dict)   # (kind, pos group) -> P(gain <= L) for L = 0..99


# ----------------------------------------------------------------------------- data
def load_stats(first: int = tdd.FIRST_SEASON, last: int | None = None) -> pd.DataFrame:
    last = last or tdd.current_season()
    cols = ["player_id", "player_display_name", "position", "season", "week", "game_id", "team", "opponent_team",
            "attempts", "completions", "passing_yards", "carries", "rushing_yards", "targets", "receptions",
            "receiving_yards",
            "passing_tds", "passing_interceptions", "rushing_tds", "receiving_tds", "fumbles_lost_total",
            "passing_2pt_conversions", "rushing_2pt_conversions", "receiving_2pt_conversions", "fantasy_points_ppr"]
    frames = []
    for s in range(first, last + 1):
        def _load(s=s):
            import nflreadpy as nfl
            return nfl.load_player_stats([s]).to_pandas()[cols]
        try:
            frames.append(cached_frame(f"pstats3_{s}", tdd._ttl(s), _load))
        except Exception:
            if s != last:
                raise
    df = pd.concat(frames, ignore_index=True)
    df["team"] = df["team"].replace(FRANCHISE)
    df[["attempts", "carries", "targets"]] = df[["attempts", "carries", "targets"]].fillna(0)
    for c in cols[8:]:
        if c in df:
            df[c] = df[c].fillna(0)
    return df


def _ratio_state(df, by, num, den, halflife, name):
    """EWMA of numerator and denominator separately -> volume-weighted ratio."""
    st = _ewm_state(df.assign(**{f"_n_{name}": df[num], f"_d_{name}": df[den]}), by,
                    [f"_n_{name}", f"_d_{name}"], halflife)
    st[name] = st[f"_n_{name}"] / st[f"_d_{name}"].replace(0, np.nan)
    st[f"{name}_vol"] = st[f"_d_{name}"] * np.minimum(st["n_games"], 2 * halflife)  # effective sample
    return st.drop(columns=[f"_n_{name}", f"_d_{name}"])


# ----------------------------------------------------------------------------- frames
def build_frames(schedule, cfg: YardsConfig | None = None) -> dict:
    cfg = cfg or YardsConfig()
    ps = load_stats()
    tg = _team_games(schedule)
    ps = ps.merge(tg[["game_id", "team", "order", "opp"]], on=["game_id", "team"], how="inner")
    ps["pos_group"] = ps["position"].map(POS_GROUP)

    team = ps.groupby(["game_id", "team", "order", "opp"], as_index=False)[
        ["carries", "targets", "attempts"] + STAT_COLS].sum()
    league = {f"team_{v['vol']}": float(team[v["vol"]].mean()) for v in BASE.values()}
    for k, v in BASE.items():
        league[f"eff_{k}"] = float(team[v["yds"]].sum() / team[v["vol"]].sum())

    # team offense volume + defense (what opponents do against it)
    kt = cfg.team_prior_games
    off = _ewm_state(team, "team", ["carries", "targets", "attempts"], cfg.team_halflife)
    d = team.rename(columns={"team": "_t", "opp": "team"})
    dstate = [_ewm_state(d, "team", ["carries", "targets", "attempts"], cfg.team_halflife)
              .rename(columns={"carries": "faced_carries", "targets": "faced_targets", "attempts": "faced_attempts"})]
    for k, v in BASE.items():
        dstate.append(_ratio_state(d, "team", v["yds"], v["vol"], cfg.team_halflife, f"allow_{k}")
                      [["team", "order", f"allow_{k}", f"allow_{k}_vol"]])

    x = _asof(tg, off, "team")
    for v in BASE.values():
        x[f"team_{v['vol']}"] = _shrink(x[v["vol"]].values, x["n_games"].values, league[f"team_{v['vol']}"], kt)
    x = x.drop(columns=["carries", "targets", "attempts", "n_games", "state_order"])
    o = tg[["game_id", "team", "opp", "order"]].rename(columns={"team": "_team", "opp": "team"})
    o = _asof(o, dstate[0], "team")
    for v in BASE.values():
        o[f"opp_faced_{v['vol']}"] = _shrink(o[f"faced_{v['vol']}"].values, o["n_games"].values,
                                             league[f"team_{v['vol']}"], kt)
    o = o.drop(columns=["n_games", "state_order"])
    for k, st in zip(BASE, dstate[1:]):
        o = _asof(o, st, "team")
        kv = BASE[k]["prior_vol"] * 5
        o[f"opp_eff_{k}"] = (_shrink(o[f"allow_{k}"].values, o[f"allow_{k}_vol"].values, league[f"eff_{k}"], kv)
                             / league[f"eff_{k}"])
        o = o.drop(columns=["state_order"])
    o = o.rename(columns={"team": "opp", "_team": "team"})
    keep = ["game_id", "team"] + [c for c in o.columns if c.startswith(("opp_faced_", "opp_eff_"))]
    x = x.merge(o[keep], on=["game_id", "team"], how="left")
    x = x.merge(schedule[["game_id", "roof", "wind"]], on="game_id", how="left")
    x = x.merge(team[["game_id", "team", "carries", "targets", "attempts"]], on=["game_id", "team"], how="left")

    # player shares + efficiency
    ps = ps.merge(team[["game_id", "team", "carries", "targets", "attempts"]].rename(
        columns={"carries": "t_carries", "targets": "t_targets", "attempts": "t_attempts"}), on=["game_id", "team"])
    for v in BASE.values():
        ps[f"{v['vol']}_sh"] = ps[v["vol"]] / ps[f"t_{v['vol']}"].replace(0, np.nan)
    pst = _ewm_state(ps, "player_id", [f"{v['vol']}_sh" for v in BASE.values()], cfg.player_halflife)
    for k, v in BASE.items():
        r = _ratio_state(ps, "player_id", v["yds"], v["vol"], cfg.player_halflife, f"eff_{k}")
        pst = pst.merge(r[["player_id", "order", f"eff_{k}", f"eff_{k}_vol"]], on=["player_id", "order"])

    # candidates: had volume for this team in one of its last N games
    tgs = tg.sort_values(["team", "order"]).copy()
    tgs["tidx"] = tgs.groupby("team").cumcount()
    active = ps[(ps["carries"] + ps["targets"] + ps["attempts"]) > 0][["team", "order", "player_id"]]
    ui = active.merge(tgs[["team", "order", "tidx"]], on=["team", "order"])
    cand = pd.concat([ui.assign(tidx=ui["tidx"] + k) for k in range(1, cfg.candidate_window + 1)])
    cand = cand[["team", "tidx", "player_id"]].drop_duplicates().merge(
        tgs[["team", "tidx", "game_id", "order", "season", "week", "opp", "completed"]], on=["team", "tidx"]).drop(columns="tidx")
    last_team = ps.sort_values("order").groupby("player_id").tail(1)[["player_id", "team", "order"]]
    cand = cand.merge(last_team.rename(columns={"team": "lt", "order": "lo"}), on="player_id")
    cand = cand[(cand["team"] == cand["lt"]) | (cand["order"] <= cand["lo"])].drop(columns=["lt", "lo"])
    px = _asof(cand, pst, "player_id").drop(columns=["state_order"])
    info = ps.sort_values("order").groupby("player_id").tail(1)[["player_id", "player_display_name", "position"]]
    px = px.merge(info, on="player_id", how="left").rename(columns={"player_display_name": "player"})
    px["pos_group"] = px["position"].map(POS_GROUP)
    px = px[px["pos_group"].notna()]
    extra = ["passing_tds", "rushing_tds", "receiving_tds", "fumbles_lost_total", "passing_2pt_conversions",
             "rushing_2pt_conversions", "receiving_2pt_conversions", "fantasy_points_ppr"]
    out = ps[["game_id", "player_id", "carries", "targets", "attempts"] + STAT_COLS
             + [c for c in extra if c in ps and c not in STAT_COLS]].rename(
        columns=lambda c: c if c in ("game_id", "player_id") else f"act_{c}")
    px = px.merge(out, on=["game_id", "player_id"], how="left")
    px["act_rush_rec_yards"] = px["act_rushing_yards"] + px["act_receiving_yards"]
    gains = load_gains()
    if not gains.empty:
        lg = gains.assign(yards=gains["yards"].clip(lower=0)).pivot_table(
            index=["game_id", "player_id"], columns="kind", values="yards", aggfunc="max").reset_index()
        lg = lg.rename(columns={"rec": "act_long_rec", "rush": "act_long_rush"})
        px = px.merge(lg, on=["game_id", "player_id"], how="left")
        played = px["act_carries"].notna()
        for c in ("act_long_rec", "act_long_rush"):
            if c not in px:
                px[c] = np.nan
            px.loc[played & px[c].isna(), c] = 0.0  # played but no catch / carry: longest = 0
    else:
        px["act_long_rec"], px["act_long_rush"] = np.nan, np.nan
    return {"tx": x, "px": px, "league": league, "gains": gains}


def load_gains(first: int = tdd.FIRST_SEASON, last: int | None = None) -> pd.DataFrame:
    last = last or tdd.current_season()
    out = []
    for s_ in range(first, last + 1):
        try:
            out.append(tdd.gains_table(s_))
        except Exception:
            if s_ != last:
                raise
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["game_id", "player_id", "kind", "yards"])





# ----------------------------------------------------------------------------- fitting
def _vol_design(t, v, league):
    return np.column_stack([np.ones(len(t)), t[f"team_{v}"] - league[f"team_{v}"],
                            t[f"opp_faced_{v}"] - league[f"team_{v}"], t["implied_margin"] / 7.0])


def team_volume(tx, fit: YardsFit) -> pd.DataFrame:
    t = tx.copy()
    for v in ("carries", "targets", "attempts"):
        t[f"vol_{v}"] = np.clip(_vol_design(t, v, fit.league) @ fit.vol_coef[v], 5, None)
    return t


def _wind_excess(w):
    w = pd.to_numeric(w, errors="coerce").fillna(0)
    return np.maximum(0.0, w - 10.0)


GRID = np.arange(100)  # longest-play support, yards 0..99


def longest_expected(lam, scale, cdf: np.ndarray) -> np.ndarray:
    """E[max of N gains] with N ~ Poisson(lam) and gains ~ the position's distribution stretched by ``scale``:
    P(max <= L) = exp(−lam·(1 − F(L / scale))), so E[max] = Σ_L P(max > L)."""
    lam = np.clip(np.asarray(lam, float), 0, None)[:, None]
    scale = np.clip(np.asarray(scale, float), 0.6, 1.6)[:, None]
    F = np.interp(GRID[None, :] / scale, GRID, cdf)
    return (1 - np.exp(-lam * (1 - F))).sum(axis=1)


def expected_yards(px_t: pd.DataFrame, fit: YardsFit, stat: str) -> np.ndarray:
    v = STATS[stat]
    if "parts" in v:
        return sum(expected_yards(px_t, fit, k) for k in v["parts"])
    if "longest" in v:
        count, yds = LONG_BASE[v["longest"]]
        n = expected_yards(px_t, fit, count)
        per = expected_yards(px_t, fit, yds) / np.maximum(n, 1e-6)  # yards per catch / carry
        out = np.zeros(len(px_t))
        for g in pd.unique(px_t["pos_group"].dropna()):
            key = f"{v['longest']}_{g}"
            if key not in fit.gain_cdf:
                continue
            m = (px_t["pos_group"] == g).values
            cdf = np.asarray(fit.gain_cdf[key]["cdf"])
            scale = per[m] / fit.gain_cdf[key]["mean"]
            out[m] = longest_expected(n[m], np.where(n[m] > 0.05, scale, 1.0), cdf)
        return out
    vol = v["vol"]
    c, a, b, wcoef = fit.eff_coef[stat]
    pp = px_t["pos_group"].map(lambda g: fit.pos_prior.get(g, {}).get(stat, {}))
    share_prior = pp.map(lambda d: d.get("share", 0.0)).values
    eff_prior = pp.map(lambda d: d.get("eff", fit.league[f"eff_{stat}"])).values
    share = _shrink(px_t[f"{vol}_sh"].astype(float).values, px_t["n_games"].values, share_prior, fit.cfg.share_prior_games)
    eff_p = _shrink(px_t[f"eff_{stat}"].astype(float).values, px_t[f"eff_{stat}_vol"].fillna(0).values, eff_prior,
                    v["prior_vol"])
    ratio = np.clip(eff_p / np.maximum(eff_prior, 1e-6), 0.3, 3.0)  # rates can be tiny (INT ≈ 0.023)
    opp = np.clip(px_t[f"opp_eff_{stat}"].fillna(1.0).values, 0.5, 2.0)
    indoor = px_t["roof"].isin(["dome", "closed"]).values if "roof" in px_t else np.zeros(len(px_t), bool)
    wind = np.where(indoor, 0.0, _wind_excess(px_t["wind"]).values if "wind" in px_t else 0.0)
    eff = c * eff_prior * ratio ** a * opp ** b * np.exp(-wcoef * wind)
    rain = np.where(indoor, 0.0, px_t["rain_p"].fillna(0).values) if "rain_p" in px_t else 0.0
    snow = np.where(indoor, 0.0, px_t["snow_p"].fillna(0).values) if "snow_p" in px_t else 0.0
    eff = eff * (1 - RAIN_EFFECT[stat] * rain) * (1 - SNOW_EFFECT[stat] * snow)
    return px_t[f"vol_{vol}"].values * share * eff


def fit_model(schedule, train_seasons, cfg: YardsConfig | None = None, frames: dict | None = None):
    cfg = cfg or YardsConfig()
    frames = frames or build_frames(schedule, cfg)
    tx, px, league = frames["tx"], frames["px"], frames["league"]
    fit = YardsFit(cfg=cfg, league=league, train_seasons=tuple(train_seasons))
    tr = tx[tx["season"].isin(train_seasons) & tx["carries"].notna()]
    for v in ("carries", "targets", "attempts"):
        X = _vol_design(tr, v, league)
        fit.vol_coef[v] = np.linalg.lstsq(X, tr[v].values, rcond=None)[0]
    tv = team_volume(tx, fit)
    pxt = px.merge(tv[["game_id", "team", "vol_carries", "vol_targets", "vol_attempts", "implied_margin", "roof", "wind"]
                      + [f"opp_eff_{k}" for k in BASE]], on=["game_id", "team"], how="left")
    played = tdd.load_played()[["game_id", "player_id"]].drop_duplicates()
    ptr = pxt[pxt["season"].isin(train_seasons) & pxt["completed"]].merge(played, on=["game_id", "player_id"])
    for g, d in ptr.groupby("pos_group"):
        fit.pos_prior[g] = {}
        for k, v in BASE.items():
            vol = d[f"act_{v['vol']}"].fillna(0).sum()
            fit.pos_prior[g][k] = {"share": float(d[f"{v['vol']}_sh"].mean()),
                                   "eff": float(d[f"act_{v['yds']}"].fillna(0).sum() / vol) if vol > 0 else league[f"eff_{k}"]}
    # longest play: each position's distribution of gains per catch / carry (training seasons only)
    gains = frames.get("gains")
    if gains is not None and not gains.empty:
        pos = px.drop_duplicates("player_id")[["player_id", "pos_group"]]
        gt = gains.merge(pos, on="player_id").merge(px[["game_id", "season"]].drop_duplicates(), on="game_id")
        gt = gt[gt["season"].isin(train_seasons)]
        for (kind, g), d in gt.groupby(["kind", "pos_group"]):
            yd = d["yards"].clip(lower=0).values
            if len(yd) >= 200:
                fit.gain_cdf[f"{kind}_{g}"] = {"cdf": [float(np.mean(yd <= L)) for L in GRID], "mean": float(yd.mean())}
    for k, v in STATS.items():
        d = ptr if k not in QB_ONLY else ptr[ptr["pos_group"] == "QB"]
        y = d[f"act_{v['yds']}"].fillna(0).values if f"act_{v['yds']}" in d else np.zeros(len(d))
        if k in BASE:
            def mse(theta, d=d, y=y, k=k):
                fit.eff_coef[k] = tuple(theta)
                return float(np.mean((expected_yards(d, fit, k) - y) ** 2))

            res = minimize(mse, [1.0, 0.5, 0.5, 0.01], method="L-BFGS-B",
                           bounds=[(0.5, 3.0), (0, 1.5), (0, 1.5), (0, 0.05)])
            fit.eff_coef[k] = tuple(res.x)
        elif "longest" in v:
            if not any(key.startswith(v["longest"]) for key in fit.gain_cdf):
                continue
            has = d[f"act_{v['yds']}"].notna().values
            d, y = d[has], y[has]
        # Spread of outcomes: the empirical distribution of actual / expected yards on past games,
        # in buckets of expected yards (low projections are relatively more volatile). This keeps
        # zero-catch games, blowouts and early exits exactly as often as they really happen.
        mu = expected_yards(d, fit, k)
        keep = mu >= MIN_LINE_EXP[k] * 0.5
        mu_k, y_k = mu[keep], np.clip(y[keep], -10, None)
        edges = np.quantile(mu_k, [0, .25, .5, .75, 1.0])
        edges[0], edges[-1] = -np.inf, np.inf
        fit.resid[k] = {"edges": edges.tolist(),
                        "ratios": [np.sort(y_k[(mu_k >= lo) & (mu_k < hi)] / mu_k[(mu_k >= lo) & (mu_k < hi)])
                                   for lo, hi in zip(edges[:-1], edges[1:])]}
        if k in NB_STATS:  # small counts (mostly 0-2): negative binomial with a fitted dispersion
            yy = np.clip(y, 0, None).round()
            nll = lambda lr: -float(np.sum(nbinom.logpmf(yy, np.exp(lr), np.exp(lr) / (np.exp(lr) + np.maximum(mu, 1e-3)))))
            fit.resid[k]["nb_r"] = float(np.exp(minimize(lambda v: nll(v[0]), [1.0], method="Nelder-Mead").x[0]))
    frames["pxt"] = pxt
    return fit, frames


def _bucket(mu, fit: YardsFit, stat: str) -> np.ndarray:
    edges = np.asarray(fit.resid[stat]["edges"])
    return np.clip(np.searchsorted(edges, np.asarray(mu, float), side="right") - 1, 0, len(edges) - 2)


def _nb(mu, fit, stat):
    r = fit.resid[stat]["nb_r"]
    mu = np.maximum(np.atleast_1d(np.asarray(mu, float)), 1e-3)
    return r, r / (r + mu)


def prob_over(line, mu, fit: YardsFit, stat: str) -> np.ndarray:
    """P(stat > line): negative binomial for small counts, else the empirical actual/expected ratio distribution."""
    if stat in NB_STATS and "nb_r" in fit.resid.get(stat, {}):
        n, p = _nb(mu, fit, stat)
        line = np.broadcast_to(np.atleast_1d(np.asarray(line, float)), p.shape)
        return 1 - nbinom.cdf(np.floor(line), n, p)
    mu = np.maximum(np.atleast_1d(np.asarray(mu, float)), 0.5)
    line = np.broadcast_to(np.atleast_1d(np.asarray(line, float)), mu.shape)
    out = np.empty(len(mu))
    for i, (m, L, b) in enumerate(zip(mu, line, _bucket(mu, fit, stat))):
        r = fit.resid[stat]["ratios"][b]
        out[i] = 1 - np.searchsorted(r, L / m, side="right") / len(r)
    return out


def quantile(q, mu, fit: YardsFit, stat: str) -> np.ndarray:
    if stat in NB_STATS and "nb_r" in fit.resid.get(stat, {}):
        n, p = _nb(mu, fit, stat)
        return nbinom.ppf(q, n, p).astype(float)
    mu = np.maximum(np.atleast_1d(np.asarray(mu, float)), 0.5)
    return np.array([np.quantile(fit.resid[stat]["ratios"][b], q) * m for m, b in zip(mu, _bucket(mu, fit, stat))])


def score(fit: YardsFit, frames: dict) -> pd.DataFrame:
    tv = team_volume(frames["tx"], fit)
    pxt = frames["px"].merge(tv[["game_id", "team", "vol_carries", "vol_targets", "vol_attempts", "implied_margin",
                                 "roof", "wind"] + [f"opp_eff_{k}" for k in BASE]], on=["game_id", "team"], how="left")
    for k in STATS:
        pxt[f"exp_{k}"] = expected_yards(pxt, fit, k)
    pxt.loc[pxt["pos_group"] != "QB", [f"exp_{k}" for k in QB_ONLY]] = 0.0
    return pxt
