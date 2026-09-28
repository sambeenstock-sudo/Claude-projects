"""Produce this week's anytime-TD probabilities (players + D/ST) with a factor breakdown."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..model.injuries import norm_name
from ..odds import prob_to_american
from . import data as tdd
from . import model as tdm

INACTIVE_ROSTER = {"RES", "CUT", "RET", "EXE", "DEV", "INA", "SUS", "NON", "TRD", "UFA"}


def fit_production(schedule, cfg: tdm.TDConfig | None = None):
    """Fit on every season from 2017 through the current one (completed games only)."""
    cfg = cfg or tdm.TDConfig()
    frames = tdm.build_frames(schedule, cfg)
    last = int(schedule.loc[schedule["completed"], "season"].max())
    fit, frames = tdm.fit_model(schedule, list(range(2017, last + 1)), cfg, frames)
    return fit, frames


def _extra_candidates(week_rows, frames, rosters, week_games):
    """Active roster players with a usage history who aren't already candidates this week
    (returning from injury, or just traded)."""
    if rosters is None or rosters.empty:
        return week_rows.iloc[0:0]
    state = frames["state"]
    last = state.sort_values("order").groupby("player_id").tail(1)
    horizon = week_games["order"].min() - 300  # roughly one season of games
    last = last[last["order"] >= horizon]
    act = rosters[~rosters["status"].isin(INACTIVE_ROSTER)][["gsis_id", "team"]].rename(columns={"gsis_id": "player_id"})
    add = act.merge(last[["player_id"]], on="player_id")
    add = add[~add["player_id"].isin(week_rows["player_id"])]
    add = add.merge(week_games, on="team")
    if add.empty:
        return week_rows.iloc[0:0]
    return tdm.attach_player_state(add, state, tdm.player_positions())


def _roster_filter(rows, rosters):
    if rosters is None or rosters.empty:
        return rows
    r = rosters.drop_duplicates("gsis_id").set_index("gsis_id")
    team = rows["player_id"].map(r["team"])
    status = rows["player_id"].map(r["status"])
    keep = (team.isna() | (team == rows["team"])) & ~status.isin(INACTIVE_ROSTER)
    return rows[keep.values]


# Players' rush / receiving TD parts summed over a team, relative to the team's expected TDs, among players who
# played (2024-26 holdout): median 0.83 / 1.02, 99th percentile 1.17 / 1.29. The fitted weights don't sum to 1, so
# capping at 1.0 (the old rule) cut every team's receiving TDs by ~25% and rushing by ~20% each week, a bias the
# model was never trained with. Only trim beyond the historical 99th percentile (double-counted returning starters).
CAP_RATIO = {"lam_rush_part": 1.17, "lam_rec_part": 1.29}


def _cap_team_parts(p):
    """If a team's players claim far more than the team's expected rush/receiving TDs (a returning starter's old
    shares overlapping his replacement's), scale down to the historical 99th-percentile ratio."""
    for part, team_col in (("lam_rush_part", "lam_rush"), ("lam_rec_part", "lam_pass")):
        tot = p.groupby(["game_id", "team"])[part].transform("sum")
        limit = p[team_col] * CAP_RATIO[part]
        scale = np.where(tot > limit, limit / tot.replace(0, np.nan), 1.0)
        p[part] = p[part] * np.nan_to_num(scale, nan=1.0)
    return p


def _availability(p, injuries, cfg: tdm.TDConfig):
    p["status"], p["play_prob"] = None, 1.0
    if injuries is None or injuries.empty:
        return p
    inj = injuries.copy()
    if "name_key" not in inj:
        inj["name_key"] = inj["player"].map(norm_name)
    inj = inj.drop_duplicates(["team", "name_key"], keep="last").set_index(["team", "name_key"])["status"]
    keys = list(zip(p["team"], p["player"].map(norm_name)))
    status = [inj.get(k) for k in keys]
    p["status"] = status

    def prob(s):
        s = (s or "").lower()
        if s.startswith(("out", "ir", "injured", "pup", "suspend", "nfi", "reserve")):
            return 0.0
        if s.startswith("doubt"):
            return cfg.doubtful_play_prob
        if s.startswith("quest"):
            return cfg.questionable_play_prob
        return 1.0

    p["play_prob"] = [prob(s) for s in status]
    return p


# Share of an unavailable player's expected TDs that his same-position teammates pick up beyond what their own
# recent usage already shows. Fitted on 2017-2026 absences (Poisson MLE on actual TDs): a *new* absence (he played
# the team's previous game) moves ~26%; an ongoing one ~0%, because backups' recent shares already reflect it.
# Giving 100% (the old rule) predicted 33% TD rates for boosted players who actually scored 24%.
REDISTRIBUTE_FRESH = 0.26
REDISTRIBUTE_ONGOING = 0.0


def _played_last_game(p: pd.DataFrame, schedule: pd.DataFrame) -> pd.Series:
    """True when the player played in his team's most recent completed game (so an absence now is new)."""
    done = schedule[schedule["completed"]].sort_values(["gameday", "game_id"])
    last = {}
    for g in done.itertuples():
        last[g.home_team] = g.game_id
        last[g.away_team] = g.game_id
    try:
        played = set(map(tuple, tdd.load_played()[["game_id", "player_id"]].values))
    except Exception:
        return pd.Series(True, index=p.index)
    return pd.Series([(last.get(t), pid) in played for t, pid in zip(p["team"], p["player_id"])], index=p.index)


def _redistribute(p, fresh: pd.Series | None = None):
    """Give part of an unavailable player's expected TDs to teammates at his position (see REDISTRIBUTE_*)."""
    p["lam_boost"] = 0.0
    fresh = fresh if fresh is not None else pd.Series(True, index=p.index)
    for (gid, team), t in p.groupby(["game_id", "team"]):
        for i, r in t[t["play_prob"] < 1].iterrows():
            share = REDISTRIBUTE_FRESH if fresh.get(i, True) else REDISTRIBUTE_ONGOING
            vac = r["lam"] * (1 - r["play_prob"]) * share  # his TDs in the games he misses
            if vac <= 0:
                continue
            recv = t[(t.index != i) & (t["pos_group"] == r["pos_group"]) & (t["play_prob"] > 0)]
            if recv.empty:
                recv = t[(t.index != i) & (t["play_prob"] > 0)]
            wts = recv["lam"] * recv["play_prob"]
            if recv.empty or wts.sum() <= 0:
                continue
            p.loc[recv.index, "lam_boost"] += vac * wts / wts.sum()
    return p


def apply_game_lines(tw: pd.DataFrame, game_lines: pd.DataFrame | None, league: dict) -> pd.DataFrame:
    """Fill games that nflverse has no line for.

    ``game_lines``: game_id, home_team, home_margin (+ = home favored), total, source.
    With a total we treat it as a Vegas line; with only a margin (e.g. from the Elo model) we
    use it for game script but keep the no-line team model.
    """
    tw = tw.copy()
    tw["line_source"] = np.where(tw["has_line"], "nflverse", "none")
    if game_lines is None or game_lines.empty:
        return tw
    gl = game_lines.set_index("game_id")
    for i, r in tw[~tw["has_line"]].iterrows():
        if r["game_id"] not in gl.index:
            continue
        g = gl.loc[r["game_id"]]
        m = g.get("home_margin")
        if m is None or pd.isna(m):
            continue
        sign = 1 if r["team"] == g["home_team"] else -1
        tw.at[i, "implied_margin"] = sign * m
        tot = g.get("total")
        if tot is not None and not pd.isna(tot):
            tw.at[i, "implied_pts"] = (tot + sign * m) / 2
            tw.at[i, "has_line"] = True
        else:
            tw.at[i, "implied_pts"] = league["implied_pts"] + sign * m / 2
        tw.at[i, "line_source"] = g.get("source", "external")
    return tw


def week_predictions(fit, frames, schedule, season, week, injuries=None, rosters=None, game_lines=None):
    cfg = fit.cfg
    tx = frames["tx"]
    tw = apply_game_lines(tx[(tx["season"] == season) & (tx["week"] == week)], game_lines, fit.league)
    trx = tdm.team_rates(tw, fit)
    wk = frames["px"]
    rows = wk[(wk["season"] == season) & (wk["week"] == week)]
    week_games = trx[["game_id", "team", "order", "season", "week", "opp", "completed"]]
    rows = _roster_filter(rows, rosters)
    extra = _extra_candidates(rows, frames, rosters, week_games)
    if not extra.empty:
        rows = pd.concat([rows, extra], ignore_index=True)
    if rows.empty:
        return pd.DataFrame(), trx
    p = tdm.player_rates(tdm._with_team_rates(rows, trx), fit)
    p = _cap_team_parts(p.reset_index(drop=True))
    p["lam"] = p[list(tdm.PARTS)].sum(axis=1)
    p = _availability(p, injuries, cfg)
    p = _redistribute(p, _played_last_game(p, schedule))
    lam_play = p["lam"] + p["lam_boost"]
    p["lam_final"] = lam_play
    p["p_if_plays"] = tdm.calibrate(1 - np.exp(-lam_play.values), fit)
    p["p_td"] = p["p_if_plays"] * p["play_prob"]
    p["fair_odds"] = [prob_to_american(x) if 0.001 < x < 0.999 else np.nan for x in p["p_td"]]

    # 2+ TDs and first TD scorer
    p["p_2plus"] = p["play_prob"] * tdm.two_plus(p["p_if_plays"].values, fit.p2_scale)
    game_lam = (trx["lam_off"] + trx["lam_dst"]).groupby(trx["game_id"]).sum()
    trx["game_lam"] = trx["game_id"].map(game_lam)
    trx["p_no_td"] = np.exp(-trx["game_lam"])
    trx["p_first_dst"] = trx["lam_dst"] / trx["game_lam"] * (1 - trx["p_no_td"])
    lam_g = p["game_id"].map(game_lam)
    p["p_first_td"] = p["play_prob"] * tdm.lam_from_p(p["p_if_plays"].values) / lam_g * (1 - np.exp(-lam_g))
    for col, src in (("fair_odds_first", "p_first_td"), ("fair_odds_2plus", "p_2plus")):
        p[col] = [prob_to_american(x) if 0.001 < x < 0.999 else np.nan for x in p[src]]

    # season-to-date production
    use = tdd.load_all(season, season)[0]
    std = use[use["week"] < week].groupby("player_id").agg(season_tds=("tds", "sum"), season_games=("game_id", "nunique"))
    p = p.merge(std, on="player_id", how="left")
    p[["season_tds", "season_games"]] = p[["season_tds", "season_games"]].fillna(0).astype(int)

    sched = schedule[["game_id", "gameday", "gametime", "home_team", "away_team", "completed"]].rename(
        columns={"completed": "game_completed"})
    p = p.merge(sched, on="game_id", how="left")
    p["matchup_str"] = p["away_team"] + " @ " + p["home_team"]
    p = p[p["p_td"] > 0.005].sort_values("p_td", ascending=False).reset_index(drop=True)

    trx = trx.merge(sched, on="game_id", how="left")
    trx["matchup_str"] = trx["away_team"] + " @ " + trx["home_team"]
    trx["fair_odds"] = [prob_to_american(x) for x in trx["p_dst"]]
    trx["fair_odds_first"] = [prob_to_american(x) for x in trx["p_first_dst"]]
    return p, trx


def explain_row(r, fit) -> pd.DataFrame:
    """Factor table for one player (expected TDs contributed by each factor)."""
    rows = []
    for f, w in zip(tdm.RUSH_FEATS, fit.w_rush):
        rows.append((tdm.FEATURE_LABELS[f], "rushing", r[f], w, r["lam_rush"] * r[f] * w * r["matchup"]))
    for f, w in zip(tdm.REC_FEATS, fit.w_rec):
        rows.append((tdm.FEATURE_LABELS[f], "receiving", r[f], w, r["lam_pass"] * r[f] * w * r["matchup"]))
    rows.append((tdm.FEATURE_LABELS["other_td"], "other", r["other_td_rate"], fit.w_other, r["lam_other_part"]))
    rows.append((f"{r['pos_group']} role baseline", "role", np.nan, np.nan, r["lam_pos_part"]))
    if r.get("lam_boost", 0) > 1e-4:
        rows.append(("Teammate out: redistributed opportunity", "injury", np.nan, np.nan, r["lam_boost"]))
    df = pd.DataFrame(rows, columns=["Factor", "Type", "Player value", "Fitted weight", "Expected TDs"])
    return df
