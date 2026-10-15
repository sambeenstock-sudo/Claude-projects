"""Build the model, predict a week, and compare with Vegas."""
from __future__ import annotations

import copy
import math

import numpy as np
import pandas as pd

from ..config import ELO_PER_POINT, ModelConfig
from ..odds import american_payout, devig, elo_prob, kelly_fraction, margin_to_prob
from .elo import EloModel
from .injuries import injury_penalties, norm_name


def build_model(cfg: ModelConfig, schedule: pd.DataFrame, qb_games: pd.DataFrame | None,
                efficiency: pd.DataFrame | None = None, injuries: pd.DataFrame | None = None) -> EloModel:
    return EloModel(cfg, qb_games, efficiency, injuries).run(schedule)


def current_week(schedule: pd.DataFrame, season: int) -> int:
    s = schedule[schedule["season"] == season]
    pending = s[~s["completed"]]
    return int(pending["week"].min()) if not pending.empty else int(s["week"].max())


def _qb_injury_penalty(model: EloModel, team: str, qb_id, qb_name, injuries: pd.DataFrame | None) -> tuple[float, str | None]:
    """If the listed starting QB is on the injury report, charge his value vs. a backup."""
    if injuries is None or injuries.empty or not qb_name:
        return 0.0, None
    t = injuries[(injuries["team"] == team) & (injuries["name_key"] == norm_name(qb_name))]
    if t.empty:
        return 0.0, None
    status = t.iloc[0]["status"]
    mult = model.cfg.status_mult(status)
    if mult <= 0:
        return 0.0, None
    gap = model.cfg.qb_scale * (model.qb.value(qb_id if isinstance(qb_id, str) else None) - model.qb.replacement)
    return mult * max(gap, model.cfg.qb_injury_min_penalty), f"{qb_name} ({status})"


def predict_games(model: EloModel, games: pd.DataFrame, injuries: pd.DataFrame | None = None,
                  keys: pd.DataFrame | None = None) -> pd.DataFrame:
    """Predict schedule rows. Completed games use the pre-game snapshot from the model run."""
    hist = model.history_frame()
    hist = hist.set_index("game_id") if not hist.empty else hist
    non_qb, _ = injury_penalties(injuries, keys, model.cfg) if injuries is not None and keys is not None else ({}, None)

    # Rolling into a new season mutates team state; never touch the caller's (cached) model.
    if (~games["completed"]).any() and (games.loc[~games["completed"], "season"] != model.season).any():
        model = copy.deepcopy(model)

    rows = []
    for g in games.itertuples(index=False):
        if g.completed and not hist.empty and g.game_id in hist.index:
            r = hist.loc[g.game_id].to_dict()
            r.update({"game_id": g.game_id, "adj_injuries": r.get("adj_injuries", 0.0), "qb_injury_note": None})
            if pd.isna(r["adj_injuries"]):
                r["adj_injuries"] = 0.0
        else:
            if model.season != g.season:
                model.start_season(int(g.season))
            r = model.matchup(g, report_injuries=False)  # live report applied below
            qb_h, note_h = _qb_injury_penalty(model, g.home_team, g.home_qb_id, g.home_qb_name, injuries)
            qb_a, note_a = _qb_injury_penalty(model, g.away_team, g.away_qb_id, g.away_qb_name, injuries)
            inj = -(non_qb.get(g.home_team, 0.0) + qb_h) + (non_qb.get(g.away_team, 0.0) + qb_a)
            r["adj_injuries"] = inj
            r["qb_injury_note"] = "; ".join(n for n in (note_h, note_a) if n) or None
            r["elo_diff"] += inj
            r["p_home"] = elo_prob(r["elo_diff"])
            r.update({"game_id": g.game_id, "home_score": np.nan, "away_score": np.nan})
        r.update({
            "season": g.season, "week": g.week, "gameday": g.gameday, "gametime": g.gametime,
            "home_team": g.home_team, "away_team": g.away_team, "neutral": g.neutral,
            "home_qb": g.home_qb_name, "away_qb": g.away_qb_name, "completed": g.completed,
            "home_score": g.home_score, "away_score": g.away_score,
        })
        r["model_margin"] = r["elo_diff"] / ELO_PER_POINT  # home points
        rows.append(r)
    return pd.DataFrame(rows)


def vegas_lines(games: pd.DataFrame, espn: pd.DataFrame | None, api: pd.DataFrame | None = None) -> pd.DataFrame:
    """Lines per game (home-perspective).

    Priority: The Odds API consensus fetched in the last day > ESPN > an older Odds API fetch > nflverse.
    """
    out = games[["game_id", "home_team", "away_team"]].copy()
    out["home_ml"] = games["home_moneyline"].values
    out["away_ml"] = games["away_moneyline"].values
    out["home_spread"] = -games["spread_line"].values  # nflverse: + = home favored
    for c in ("home_spread_odds", "away_spread_odds", "over_odds", "under_odds"):
        out[c] = games[c].values if c in games else np.nan
    out["total"] = games["total_line"].values
    out["line_source"] = np.where(games["home_moneyline"].notna() | games["spread_line"].notna(), "nflverse", None)
    cols = ("home_ml", "away_ml", "home_spread", "home_spread_odds", "away_spread_odds", "total", "over_odds",
            "under_odds")

    def overlay(src: pd.DataFrame, label) -> None:
        src = src.dropna(subset=["home_team", "away_team"]).drop_duplicates(["home_team", "away_team"])
        src = src.set_index(["home_team", "away_team"])
        for i, row in out.iterrows():
            key = (row["home_team"], row["away_team"])
            if key not in src.index:
                continue
            er = src.loc[key]
            got = False
            for col in cols:
                v = er.get(col)
                if v is not None and not (isinstance(v, float) and math.isnan(v)):
                    out.at[i, col] = v
                    got = True
            if got:
                out.at[i, "line_source"] = label(er)

    def api_label(r):
        src = r.get("source") if isinstance(r.get("source"), str) else "The Odds API"
        return f"{src} ({int(r.get('n_books') or 0)} books, {str(r.get('fetched_at'))[5:16].replace('T', ' ')})"

    have_api = api is not None and not api.empty
    if have_api:
        overlay(api[~api["fresh"]], api_label)
    if espn is not None and not espn.empty:
        overlay(espn, lambda r: f"ESPN ({r.get('provider') or 'book'})")
    if have_api:
        overlay(api[api["fresh"]], api_label)
    return out


def compare_to_vegas(preds: pd.DataFrame, lines: pd.DataFrame, cfg: ModelConfig) -> pd.DataFrame:
    df = preds.merge(lines.drop(columns=["home_team", "away_team"]), on="game_id", how="left")
    vp, overround = [], []
    for r in df.itertuples():
        d = devig(r.home_ml, r.away_ml)
        if d:
            vp.append(d[0])
            overround.append(d[2])
        elif r.home_spread is not None and not pd.isna(r.home_spread):
            vp.append(margin_to_prob(-r.home_spread, cfg.spread_sd))
            overround.append(np.nan)
        else:
            vp.append(np.nan)
            overround.append(np.nan)
    df["vegas_p_home"] = vp
    df["vig"] = overround
    df["vegas_margin"] = -df["home_spread"]
    df["edge_home"] = df["p_home"] - df["vegas_p_home"]  # raw model vs Vegas
    df["spread_diff"] = df["model_margin"] - df["vegas_margin"]

    # Model vs market (see market.py): blended win chance for edges/EV, value = blended EV ≥ 2% and not a 7+ point
    # underdog; spread cover chances from the record of games with the same kind of gap, not the model's own spread.
    from .. import market as mk
    week = df["week"] if "week" in df else pd.Series(1, index=df.index)
    df["model_weight"] = mk.model_weight(week)
    df["p_blend"] = mk.blend(df["p_home"], df["vegas_p_home"], week)

    cols = {k: [] for k in ("value_side", "edge", "model_edge", "ev_per_100", "kelly", "value_side_p", "value",
                            "value_odds", "value_team_line")}
    for r in df.itertuples():
        if pd.isna(r.edge_home):
            for k, v in cols.items():
                v.append(False if k == "value" else (None if k == "value_side" else np.nan))
            continue
        home = r.edge_home >= 0
        p = r.p_blend if home else 1 - r.p_blend
        odds = r.home_ml if home else r.away_ml
        odds = None if pd.isna(odds) else odds
        line = (r.home_spread if home else -r.home_spread) if pd.notna(r.home_spread) else np.nan
        ev, is_value = mk.ml_value(p, odds, line)
        cols["value_side"].append(r.home_team if home else r.away_team)
        cols["edge"].append(abs(r.p_blend - r.vegas_p_home))
        cols["model_edge"].append(abs(r.edge_home))
        cols["ev_per_100"].append(ev * 100 if pd.notna(ev) else np.nan)
        cols["kelly"].append(kelly_fraction(p, odds))
        cols["value_side_p"].append(p)
        cols["value"].append(is_value)
        cols["value_odds"].append(odds if odds is not None else np.nan)
        cols["value_team_line"].append(line)
    for k, v in cols.items():
        df[k] = v
    df["kelly"] = pd.to_numeric(df["kelly"], errors="coerce")

    # Against the spread: the side the model's margin favors; cover % (no push) from the historical record for this
    # gap and week; push % from the key-number margin distribution centered on the Vegas line.
    from .margins import default as margin_model
    mm = margin_model()
    df["ats_signal"] = mk.ats_signal(df["spread_diff"].fillna(0), week) & df["home_spread"].notna()
    df["ats_home_p"] = np.where(df["home_spread"].notna(), mk.home_cover_prob(df["spread_diff"].fillna(0), week), np.nan)
    side, cov, push, ev, odds_l = [], [], [], [], []
    for r in df.itertuples():
        if pd.isna(r.home_spread) or pd.isna(r.model_margin):
            side.append(None); cov.append(np.nan); push.append(np.nan); ev.append(np.nan); odds_l.append(np.nan)
            continue
        _, pu, _ = mm.cover(-r.home_spread, r.home_spread)
        home = r.spread_diff >= 0
        cp = r.ats_home_p if home else 1 - r.ats_home_p
        o = r.home_spread_odds if home else r.away_spread_odds
        o = -110.0 if o is None or pd.isna(o) else float(o)
        side.append(f"{r.home_team} {r.home_spread:+g}" if home else f"{r.away_team} {-r.home_spread:+g}")
        cov.append(cp)
        push.append(pu)
        ev.append(cp * (1 - pu) * american_payout(o) - (1 - cp) * (1 - pu) * 100)  # per $100, pushes refund
        odds_l.append(o)
    df["ats_side"], df["ats_cover_p"], df["ats_push_p"], df["ats_ev"], df["ats_odds"] = side, cov, push, ev, odds_l
    return df
