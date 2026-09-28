"""Fantasy football projections, standard PPR scoring.

    points = 0.04 × passing yds + 4 × passing TD − 2 × INT + 0.1 × (rushing + receiving yds)
             + 6 × rushing/receiving TD + 1 × reception − 2 × fumble lost + 2 × two-point conversion

Every piece comes from a model already in the app, so the projection is the sum of their expectations:

* passing / rushing / receiving yards, receptions, interceptions: the stat-prop model (yards/model.py)
* rushing + receiving TDs: the TD model's calibrated expected TDs for the player
* passing TDs: the TD model's expected team passing TDs × the QB's share of pass attempts
* fumbles lost and 2-point conversions: per-touch / per-game rates by position, measured on past seasons

A final per-position scale (actual ÷ projected on the training seasons) removes any leftover bias, and the floor /
ceiling are the 10th / 90th percentiles of actual ÷ projected points on past games of the same size.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

PPR = {"pass_yds": 0.04, "pass_td": 4.0, "int": -2.0, "rush_yds": 0.1, "rec_yds": 0.1, "td": 6.0, "rec": 1.0,
       "fl": -2.0, "two_pt": 2.0}
POSITIONS = ("QB", "RB", "WR", "TE")
COMPONENTS = {  # column -> (label, points per unit)
    "x_pass_yds": ("Passing yards", PPR["pass_yds"]), "x_pass_td": ("Passing TDs", PPR["pass_td"]),
    "x_int": ("Interceptions", PPR["int"]), "x_rush_yds": ("Rushing yards", PPR["rush_yds"]),
    "x_rec": ("Receptions", PPR["rec"]), "x_rec_yds": ("Receiving yards", PPR["rec_yds"]),
    "x_td": ("Rushing + receiving TDs", PPR["td"]), "x_fl": ("Fumbles lost", PPR["fl"]),
    "x_two_pt": ("2-point conversions", PPR["two_pt"]),
}


@dataclass
class FantasyFit:
    fl_rate: dict = field(default_factory=dict)      # position -> fumbles lost per touch
    two_pt_rate: dict = field(default_factory=dict)  # position -> 2-pt conversions per expected TD
    pass_td_scale: float = 1.0
    pos_scale: dict = field(default_factory=dict)    # position -> actual / projected on training games
    edges: dict = field(default_factory=dict)        # position -> projection bucket edges
    q: dict = field(default_factory=dict)            # position -> [(p10, p50, p90) ratio per bucket]
    metrics: dict = field(default_factory=dict)


def ppr_points(df: pd.DataFrame, prefix: str = "") -> pd.Series:
    """PPR points from stat columns (actual box-score stats, or expectations with prefix 'x_')."""
    g = lambda c: df.get(prefix + c, 0.0)
    return (PPR["pass_yds"] * g("pass_yds") + PPR["pass_td"] * g("pass_td") + PPR["int"] * g("int")
            + PPR["rush_yds"] * g("rush_yds") + PPR["rec_yds"] * g("rec_yds") + PPR["td"] * g("td")
            + PPR["rec"] * g("rec") + PPR["fl"] * g("fl") + PPR["two_pt"] * g("two_pt"))


def expectations(yd: pd.DataFrame, td_lam: pd.Series, team_pass_td: pd.Series, fit: FantasyFit) -> pd.DataFrame:
    """Expected stat line per player-game (given he plays). ``yd`` = stat-model rows (exp_* columns, pos_group,
    attempts_sh), ``td_lam`` = expected rushing + receiving TDs, ``team_pass_td`` = team expected passing TDs."""
    x = pd.DataFrame(index=yd.index)
    qb = (yd["pos_group"] == "QB").values
    x["x_pass_yds"] = np.where(qb, yd["exp_pass"], 0.0)
    x["x_int"] = np.where(qb, yd["exp_ints"], 0.0)
    share = yd["attempts_sh"].fillna(0).clip(0, 1).values
    x["x_pass_td"] = np.where(qb, team_pass_td.fillna(0).values * share * fit.pass_td_scale, 0.0)
    x["x_rush_yds"] = yd["exp_rush"].values
    x["x_rec_yds"] = yd["exp_rec"].values
    x["x_rec"] = yd["exp_recs"].values
    x["x_td"] = td_lam.fillna(0).values
    touches = (yd["vol_carries"] * yd["carries_sh"].fillna(0) + x["x_rec"]
               + np.where(qb, yd["vol_attempts"] * share, 0.0))
    x["x_fl"] = touches * yd["pos_group"].map(fit.fl_rate).fillna(0.004).values
    x["x_two_pt"] = (x["x_td"] + x["x_pass_td"]) * yd["pos_group"].map(fit.two_pt_rate).fillna(0.0).values
    x["proj_raw"] = ppr_points(x, "x_")
    return x


def _bucket(fit: FantasyFit, pos: str, proj: np.ndarray) -> np.ndarray:
    e = np.asarray(fit.edges.get(pos, [-np.inf, np.inf]))
    return np.clip(np.searchsorted(e, proj, side="right") - 1, 0, len(e) - 2)


def finalize(x: pd.DataFrame, pos: pd.Series, fit: FantasyFit) -> pd.DataFrame:
    """Apply the per-position scale and add floor / median / ceiling."""
    x = x.copy()
    scale = pos.map(fit.pos_scale).fillna(1.0).values
    for c in COMPONENTS:
        x[c] = x[c] * scale
    x["proj"] = x["proj_raw"] * scale
    for col in ("floor", "median", "ceiling"):
        x[col] = np.nan
    for p in POSITIONS:
        m = (pos == p).values
        if not m.any() or p not in fit.q:
            continue
        b = _bucket(fit, p, x.loc[m, "proj"].values)
        qs = np.asarray(fit.q[p])[b]
        for i, col in enumerate(("floor", "median", "ceiling")):
            x.loc[m, col] = x.loc[m, "proj"].values * qs[:, i]
    return x


# ----------------------------------------------------------------------------- historical frames
def history_frame(schedule, train_seasons, frames_y=None, frames_td=None):
    """Projected components + actual PPR for every past player-game, using models fit on ``train_seasons``."""
    from .td import data as tdd
    from .td import model as tdm
    from .yards import model as ym

    yfit, yfr = ym.fit_model(schedule, train_seasons, frames=frames_y)
    tfit, tfr = tdm.fit_model(schedule, train_seasons, frames=frames_td)
    ys = ym.score(yfit, yfr)
    p, trx = tdm.score_frame(tfit, tfr)
    p = p.assign(x_td=tdm.lam_from_p(p["p_td"].values))[["game_id", "player_id", "x_td"]]
    ys = ys[ys["completed"] & ys["pos_group"].isin(POSITIONS)]
    ys = ys.merge(p, on=["game_id", "player_id"], how="left")
    ys = ys.merge(trx[["game_id", "team", "lam_pass"]], on=["game_id", "team"], how="left")
    played = tdd.load_played()[["game_id", "player_id"]].drop_duplicates()
    ys = ys.merge(played, on=["game_id", "player_id"])
    return ys


def _actual(ys: pd.DataFrame) -> pd.DataFrame:
    a = pd.DataFrame(index=ys.index)
    a["pass_yds"], a["pass_td"] = ys["act_passing_yards"], ys["act_passing_tds"]
    a["int"], a["rush_yds"] = ys["act_passing_interceptions"], ys["act_rushing_yards"]
    a["rec_yds"], a["rec"] = ys["act_receiving_yards"], ys["act_receptions"]
    a["td"] = ys["act_rushing_tds"].fillna(0) + ys["act_receiving_tds"].fillna(0)
    a["fl"] = ys["act_fumbles_lost_total"]
    a["two_pt"] = (ys["act_passing_2pt_conversions"].fillna(0) + ys["act_rushing_2pt_conversions"].fillna(0)
                   + ys["act_receiving_2pt_conversions"].fillna(0))
    return a.fillna(0)


def fit_fantasy(ys: pd.DataFrame, train_seasons) -> FantasyFit:
    fit = FantasyFit()
    tr = ys[ys["season"].isin(train_seasons)]
    a = _actual(tr)
    for p in POSITIONS:
        m = (tr["pos_group"] == p).values
        touches = tr.loc[m, "act_carries"].fillna(0) + a.loc[m, "rec"] + (tr.loc[m, "act_attempts"].fillna(0) if p == "QB" else 0)
        fit.fl_rate[p] = float(a.loc[m, "fl"].sum() / max(touches.sum(), 1))
        tds = a.loc[m, "td"].sum() + (a.loc[m, "pass_td"].sum() if p == "QB" else 0)
        fit.two_pt_rate[p] = float(a.loc[m, "two_pt"].sum() / max(tds, 1))
    qb = tr["pos_group"] == "QB"
    exp_ptd = (tr.loc[qb, "lam_pass"].fillna(0) * tr.loc[qb, "attempts_sh"].fillna(0).clip(0, 1)).sum()
    fit.pass_td_scale = float(a.loc[qb, "pass_td"].sum() / max(exp_ptd, 1e-9))
    x = expectations(tr, tr["x_td"], tr["lam_pass"], fit)
    act = ppr_points(a)
    for p in POSITIONS:
        m = (tr["pos_group"] == p).values & (x["proj_raw"].values > 1)
        fit.pos_scale[p] = float(act[m].sum() / max(x.loc[m, "proj_raw"].sum(), 1e-9))
        proj = x.loc[m, "proj_raw"].values * fit.pos_scale[p]
        edges = np.quantile(proj, [0, .25, .5, .75, 1.0])
        edges[0], edges[-1] = -np.inf, np.inf
        fit.edges[p] = edges.tolist()
        r = act[m].values / np.maximum(proj, 0.5)
        b = np.clip(np.searchsorted(edges, proj, side="right") - 1, 0, 3)
        fit.q[p] = [tuple(np.quantile(r[b == i], [0.1, 0.5, 0.9])) for i in range(4)]
    return fit


def evaluate(ys: pd.DataFrame, fit: FantasyFit, test_seasons) -> pd.DataFrame:
    te = ys[ys["season"].isin(test_seasons)]
    x = finalize(expectations(te, te["x_td"], te["lam_pass"], fit), te["pos_group"], fit)
    act = ppr_points(_actual(te))
    nflverse = te["act_fantasy_points_ppr"].fillna(0)
    rows = []
    for p in POSITIONS:
        m = (te["pos_group"] == p).values & (x["proj"].values >= {"QB": 10, "RB": 5, "WR": 5, "TE": 4}[p])
        rows.append({"pos": p, "player_games": int(m.sum()), "mean_proj": float(x.loc[m, "proj"].mean()),
                     "mean_actual": float(act[m].mean()), "mae": float(np.abs(act[m] - x.loc[m, "proj"]).mean()),
                     "corr": float(np.corrcoef(act[m], x.loc[m, "proj"])[0, 1]),
                     "below_floor": float((act[m] < x.loc[m, "floor"]).mean()),
                     "above_ceiling": float((act[m] > x.loc[m, "ceiling"]).mean()),
                     "scoring_check_mae": float(np.abs(act[m] - nflverse[m]).mean())})
    return pd.DataFrame(rows)


def main():
    from .data.nflverse import load_schedules
    s = load_schedules()
    train, test = list(range(2017, 2024)), [2024, 2025, 2026]
    ys = history_frame(s, train)
    fit = fit_fantasy(ys, train)
    pd.set_option("display.width", 200)
    print("fumbles lost / touch", {k: round(v, 4) for k, v in fit.fl_rate.items()}, "| pass TD scale", round(fit.pass_td_scale, 3))
    print("position scale", {k: round(v, 3) for k, v in fit.pos_scale.items()})
    print(evaluate(ys, fit, test).round(3).to_string(index=False))


if __name__ == "__main__":
    main()


# ----------------------------------------------------------------------------- weekly
def week_projections(yd: pd.DataFrame, td_players: pd.DataFrame, fit: FantasyFit) -> pd.DataFrame:
    """This week's projections. ``yd`` = yards.service.week_yards rows, ``td_players`` = td.ui.td_week players."""
    from .td import model as tdm

    yd = yd[yd["pos_group"].isin(POSITIONS)].copy()
    tdp = td_players[["game_id", "player_id", "p_if_plays", "play_prob", "status"]].drop_duplicates(["game_id", "player_id"])
    yd = yd.drop(columns=[c for c in ("status",) if c in yd]).merge(tdp, on=["game_id", "player_id"], how="left")
    team_pass = td_players.groupby(["game_id", "team"])["lam_pass"].first()
    tp = pd.Series([team_pass.get((g, t), np.nan) for g, t in zip(yd["game_id"], yd["team"])], index=yd.index)
    td_lam = pd.Series(tdm.lam_from_p(yd["p_if_plays"].fillna(0).values), index=yd.index)
    x = finalize(expectations(yd, td_lam, tp, fit), yd["pos_group"], fit)
    pp = yd["play_prob"].fillna(1.0).values
    out = yd[["game_id", "player_id", "player", "team", "pos_group", "position", "status", "opp", "matchup_str"]
             + [c for c in ("headshot",) if c in yd]].copy()
    out["play_prob"] = pp
    for c in list(COMPONENTS) + ["proj", "floor", "median", "ceiling"]:
        out[c] = x[c].values * (pp if c in COMPONENTS or c == "proj" else 1.0)
    out["proj_if_plays"] = x["proj"].values
    return out.sort_values("proj", ascending=False).reset_index(drop=True)


# ----------------------------------------------------------------------------- matchups, start/sit, rest of season
GRADES = [(1.15, "A"), (1.05, "B"), (0.95, "C"), (0.85, "D"), (0.0, "F")]


def points_allowed(px: pd.DataFrame, season: int, prior_games: float = 4.0) -> pd.DataFrame:
    """PPR points each defense allows per game to each position, relative to the league (1.0 = average).

    This season's games, shrunk toward last season's rate with ``prior_games`` games of weight (early-season samples
    are tiny)."""
    d = px[px["completed"].astype(bool) & px["season"].isin([season - 1, season]) & px["pos_group"].isin(POSITIONS)]
    g = d.groupby(["season", "game_id", "opp", "pos_group"])["act_fantasy_points_ppr"].sum().reset_index()
    per = g.groupby(["season", "opp", "pos_group"])["act_fantasy_points_ppr"].agg(["mean", "size"]).reset_index()
    lg = g.groupby(["season", "pos_group"])["act_fantasy_points_ppr"].mean().rename("lg").reset_index()
    per = per.merge(lg, on=["season", "pos_group"])
    per["ratio"] = per["mean"] / per["lg"]
    cur = per[per["season"] == season].set_index(["opp", "pos_group"])
    prev = per[per["season"] == season - 1].set_index(["opp", "pos_group"])
    idx = cur.index.union(prev.index)
    out = []
    for key in idx:
        pr = prev["ratio"].get(key, 1.0)
        pr = 1.0 + 0.5 * (pr - 1.0)  # last season carries over only partly
        if key in cur.index:
            n, r = cur.at[key, "size"], cur.at[key, "ratio"]
            val = (n * r + prior_games * pr) / (n + prior_games)
            games = int(n)
        else:
            val, games = pr, 0
        out.append({"opp": key[0], "pos_group": key[1], "ratio": float(val), "games": games})
    return pd.DataFrame(out)


def grade(ratio: float) -> str:
    if ratio is None or pd.isna(ratio):
        return "—"
    return next(g for cut, g in GRADES if ratio >= cut)


def beat_prob(a: pd.Series, b: pd.Series) -> float:
    """P(player a outscores player b), treating each as normal with sd from his 10th-90th percentile range."""
    from .odds import normal_cdf
    sa = max((a["ceiling"] - a["floor"]) / 2.563, 1.0)
    sb = max((b["ceiling"] - b["floor"]) / 2.563, 1.0)
    return normal_cdf((a["proj"] - b["proj"]) / float(np.hypot(sa, sb)))


def rest_of_season(proj: pd.DataFrame, sched: pd.DataFrame, season: int, week: int, allowed: pd.DataFrame) -> pd.DataFrame:
    """Projected PPR points for the rest of the regular season (this week included): this week's projection per game
    if he plays, scaled by each remaining opponent's points allowed to his position vs this week's opponent."""
    rest = sched[(sched["season"] == season) & (sched["game_type"] == "REG") & (sched["week"] >= week)]
    opp_games = {}
    for r in rest.itertuples():
        opp_games.setdefault(r.home_team, []).append(r.away_team)
        opp_games.setdefault(r.away_team, []).append(r.home_team)
    ratio = allowed.set_index(["opp", "pos_group"])["ratio"].to_dict()
    rows = []
    for r in proj.itertuples():
        base = r.proj_if_plays / max(ratio.get((r.opp, r.pos_group), 1.0), 0.5)  # neutral-opponent projection
        opps = opp_games.get(r.team, [])
        pts = sum(base * ratio.get((o, r.pos_group), 1.0) for o in opps)
        # this week's availability counts for this week only
        pts -= r.proj_if_plays - r.proj
        rows.append({"player": r.player, "team": r.team, "pos_group": r.pos_group, "games_left": len(opps),
                     "ros_pts": pts, "per_game": pts / max(len(opps), 1),
                     "sos": np.mean([ratio.get((o, r.pos_group), 1.0) for o in opps]) if opps else np.nan})
    out = pd.DataFrame(rows)
    out["rank"] = out.groupby("pos_group")["ros_pts"].rank(ascending=False, method="first").astype(int)
    return out.sort_values("ros_pts", ascending=False)
