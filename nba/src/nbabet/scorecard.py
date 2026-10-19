"""Model scorecard: grade the team model on a season's finished games against Vegas.

The model's numbers for a game are the ones locked before tip-off (`pregame`, saved whenever odds are fetched).
Games without a lock are recomputed from pre-game features with availability as known before the game (who sat
the team's previous game), and flagged; if the current model was trained after those games, they flatter it.

Vegas = the consensus closing line (spread, total, moneyline) when SportsGameOdds has a reliable one, else the last
pre-tip line we collected. Grades: straight up (the model's favorite won), against the spread (the model's side of
the Vegas spread), over/under (the model's side of the Vegas total), log loss of the model's win chance vs Vegas's
no-vig chance, and whether the spread moved from the open toward the model's number (closing-line value).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import pricing
from .models import team_pipeline as tp
from .models.team_model import TeamModel

CLOSE_ODDS = {
    "points-home-game-sp-home": ("close_spread", "line"), "points-all-game-ou-over": ("close_total", "line"),
    "points-home-game-ml-home": ("close_home_ml", "odds"), "points-away-game-ml-away": ("close_away_ml", "odds"),
}  # fmt: skip


def _ll(p, y) -> float:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(p) else float("nan")


def _closing(con) -> pd.DataFrame:
    rows = con.execute(
        """SELECT e.game_key, cl.odd_id, cl.open_line, cl.close_line, cl.close_odds FROM closing_lines cl
        JOIN events e USING (event_id) WHERE cl.bookmaker = 'consensus' AND cl.odd_id IN ?""",
        [list(CLOSE_ODDS)],
    ).df()
    out = {}
    for r in rows.itertuples():
        name, kind = CLOSE_ODDS[r.odd_id]
        d = out.setdefault(r.game_key, {"game_key": r.game_key})
        d[name] = r.close_line if kind == "line" else r.close_odds
        if r.odd_id == "points-home-game-sp-home":
            d["open_spread"] = r.open_line
    return pd.DataFrame(list(out.values()))


def game_rows(con, s, season: str) -> pd.DataFrame:
    """One graded row per finished game of ``season`` that has a Vegas line."""
    games = con.execute(
        "SELECT game_key, tip, team AS home, opp AS away, pts AS home_pts, opp_pts AS away_pts FROM team_game_stats "
        "WHERE season = ? AND home",
        [season],
    ).df()
    if games.empty:
        return games
    lock = con.execute("SELECT * FROM pregame").df().drop(columns=["tip", "home", "away", "saved_at"])
    g = games.merge(lock, on="game_key", how="left")
    g["locked"] = g["model_spread"].notna()
    need = g[~g["locked"]]
    path = s.data_dir / "models" / "team.pkl"
    if len(need) and path.exists():  # recompute the rest from pre-game features
        m = TeamModel.load(path)
        f = tp.features(con, lag_availability=True)
        p = m.predict(f[f["game_key"].isin(need["game_key"])]).set_index("game_key")
        idx = g["game_key"].isin(p.index) & ~g["locked"]
        k = g.loc[idx, "game_key"]
        g.loc[idx, "model_spread"] = -p.loc[k, "mu_margin"].to_numpy()
        g.loc[idx, "model_total"] = p.loc[k, "mu_total"].to_numpy()
        g.loc[idx, "model_p_home"] = p.loc[k, "p_home"].to_numpy()
    c = _closing(con)
    if len(c):
        g = g.merge(c, on="game_key", how="left")
    for col in ("close_spread", "close_total", "close_home_ml", "close_away_ml", "open_spread"):
        if col not in g:
            g[col] = np.nan
    # Vegas = consensus close, else the last pre-tip line we saved
    g["v_spread"] = g["close_spread"].fillna(g["vegas_spread"])
    g["v_total"] = g["close_total"].fillna(g["vegas_total"])
    p_close = [
        pricing.devig(h, a)[0] if pd.notna(h) and pd.notna(a) else np.nan
        for h, a in zip(g["close_home_ml"], g["close_away_ml"])
    ]
    g["v_p_home"] = pd.Series(p_close, index=g.index).fillna(g["market_p_home"])
    g = g[g["model_p_home"].notna()].copy()
    return grade(g)


def grade(g: pd.DataFrame) -> pd.DataFrame:
    """Add grades to rows with home_pts, away_pts, model_spread/total/p_home, v_spread/v_total/v_p_home,
    open_spread (home view, betting sign). Results are 1 / 0, NaN for pushes or missing lines."""
    g = g.copy()
    margin = g["home_pts"] - g["away_pts"]
    total = g["home_pts"] + g["away_pts"]
    g["home_win"] = (margin > 0).astype(float)
    g["su_right"] = ((g["model_p_home"] >= 0.5) == (margin > 0)).astype(float)
    g["vegas_su_right"] = np.where(
        g["v_p_home"].notna(), ((g["v_p_home"] >= 0.5) == (margin > 0)).astype(float), np.nan
    )
    # ATS: the model's side of the Vegas spread (home if the model makes home a bigger favorite than Vegas does)
    has_sp = g["v_spread"].notna() & (g["model_spread"] != g["v_spread"])
    side_home = g["model_spread"] < g["v_spread"]
    cover = margin + g["v_spread"]  # > 0: home covered
    g["ats_side"] = np.where(has_sp, np.where(side_home, g["home"], g["away"]), None)
    res = np.where(side_home, cover > 0, cover < 0).astype(float)
    g["ats_result"] = np.where(has_sp & (cover != 0), res, np.nan)
    has_t = g["v_total"].notna() & (g["model_total"] != g["v_total"])
    over = g["model_total"] > g["v_total"]
    g["ou_pick"] = np.where(has_t, np.where(over, "Over", "Under"), None)
    ou = np.where(over, total > g["v_total"], total < g["v_total"]).astype(float)
    g["ou_result"] = np.where(has_t & (total != g["v_total"]), ou, np.nan)
    moved = g["open_spread"].notna() & g["v_spread"].notna() & ((g["v_spread"] - g["open_spread"]).abs() >= 0.25)
    toward = (g["v_spread"] - g["model_spread"]).abs() < (g["open_spread"] - g["model_spread"]).abs()
    g["moved_toward_model"] = np.where(moved, toward.astype(float), np.nan)
    g["game"] = g["away"] + " @ " + g["home"]
    et = pd.to_datetime(g["tip"], utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    g["week"] = et.dt.to_period("W-SUN").dt.start_time
    return g


def rec(x) -> str:
    x = pd.Series(x).dropna()
    return f"{int(x.sum())}-{int(len(x) - x.sum())}" if len(x) else "—"


def rate(x) -> float:
    x = pd.Series(x).dropna()
    return float(x.mean()) if len(x) else float("nan")


def weekly(g: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for wk, d in g.groupby("week"):
        v = d[d["v_p_home"].notna()]
        rows.append({
            "Week of": wk.strftime("%b %d"), "Games": len(d), "Straight up": rec(d["su_right"]),
            "ATS": rec(d["ats_result"]), "O/U": rec(d["ou_result"]),
            "Model log loss": _ll(v["model_p_home"], v["home_win"]) if len(v) else np.nan,
            "Vegas log loss": _ll(v["v_p_home"], v["home_win"]) if len(v) else np.nan,
        })  # fmt: skip
    return pd.DataFrame(rows)


def summary(g: pd.DataFrame) -> dict:
    v = g[g["v_p_home"].notna()]
    return {
        "games": len(g), "locked": int(g["locked"].sum()) if "locked" in g else 0,
        "su": rec(g["su_right"]), "su_rate": rate(g["su_right"]), "vegas_su_rate": rate(g["vegas_su_right"]),
        "ats": rec(g["ats_result"]), "ats_rate": rate(g["ats_result"]),
        "ou": rec(g["ou_result"]), "ou_rate": rate(g["ou_result"]),
        "ll_model": _ll(v["model_p_home"], v["home_win"]), "ll_vegas": _ll(v["v_p_home"], v["home_win"]),
        "moved": rate(g["moved_toward_model"]), "moved_n": int(pd.Series(g["moved_toward_model"]).notna().sum()),
    }  # fmt: skip
