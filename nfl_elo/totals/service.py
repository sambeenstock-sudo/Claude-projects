"""Weekly game-total and team-total projections compared with the market."""
from __future__ import annotations

import copy
import json
import statistics
from datetime import datetime

import numpy as np
import pandas as pd
import requests

from ..data.espn import TEAM_NAMES
from ..odds import american_payout, devig
from ..snapshots import ET, kickoff_times
from ..td.odds import API, DATA_DIR
from .model import TotalsModel, lean_probs

TEAM_TOTALS_STORE = DATA_DIR / "team_totals_odds.json"


def ev_with_push(p_win: float, p_loss: float, odds) -> float:
    if odds is None or pd.isna(odds) or pd.isna(p_win):
        return np.nan
    return p_win * american_payout(odds) - p_loss * 100


def _side_values(p_over, p_under, vegas_over, over_odds, under_odds):
    """Pick the side the model likes; edge is on a no-push basis."""
    if pd.isna(p_over):
        return None, np.nan, np.nan, np.nan
    over = p_over >= p_under
    cond = (p_over if over else p_under) / max(p_over + p_under, 1e-9)
    vegas = vegas_over if over else (1 - vegas_over if pd.notna(vegas_over) else np.nan)
    ev = ev_with_push(p_over if over else p_under, p_under if over else p_over, over_odds if over else under_odds)
    return ("Over" if over else "Under"), cond, cond - vegas if pd.notna(vegas) else np.nan, ev


def week_totals(model: TotalsModel, schedule: pd.DataFrame, season: int, week: int,
                lines: pd.DataFrame | None, forecasts: dict | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Game-level and team-level projections for a week.

    ``lines``: game_id, total, over_odds, under_odds, home_spread, line_source (from week_table).
    """
    cfg = model.cfg
    games = schedule[(schedule["season"] == season) & (schedule["week"] == week)]
    hist = model.history_frame()
    hist = hist.set_index("game_id") if not hist.empty else hist
    m = model
    if (~games["completed"]).any() and model.season != season:
        m = copy.deepcopy(model)
        m.start_season(season)
    fc = forecasts or {}

    rows = []
    for g in games.itertuples(index=False):
        if g.completed and not hist.empty and g.game_id in hist.index:
            r = hist.loc[g.game_id].to_dict()
            r["wx_source"] = "recorded" if pd.notna(g.wind) or pd.notna(g.temp) else None
        else:
            f = fc.get(g.game_id)
            r = m.project(g, weather=f)
            r["wx_source"] = f.get("source") if f else None
            r["precip_prob"] = f.get("precip_prob") if f else None
            r["gusts"] = f.get("gusts") if f else None
        r.update({"game_id": g.game_id, "season": g.season, "week": g.week, "gameday": g.gameday,
                  "gametime": g.gametime, "home_team": g.home_team, "away_team": g.away_team,
                  "roof": g.roof, "neutral": g.neutral, "completed": g.completed,
                  "home_score": g.home_score, "away_score": g.away_score})
        rows.append(r)
    df = pd.DataFrame(rows)
    if df.empty:
        return df, df
    df["matchup"] = df["away_team"] + " @ " + df["home_team"]

    ln = (lines if lines is not None else pd.DataFrame(columns=["game_id"]))
    ln = ln.reindex(columns=["game_id", "total", "over_odds", "under_odds", "home_spread", "line_source"])
    df = df.merge(ln.rename(columns={"total": "total_line"}), on="game_id", how="left")

    probs = [lean_probs(L, t, cfg.sd_lean_total, cfg.sd_total) for L, t in zip(df["total_line"], df["total"])]
    df["p_over"], df["p_under"], df["p_push"] = zip(*probs)
    df["vegas_over"] = [(devig(o, u) or (np.nan,))[0] if pd.notna(o) and pd.notna(u) else
                        (0.5 if pd.notna(L) else np.nan)
                        for o, u, L in zip(df["over_odds"], df["under_odds"], df["total_line"])]
    sv = [_side_values(a, b, v, o, u) for a, b, v, o, u in
          zip(df["p_over"], df["p_under"], df["vegas_over"], df["over_odds"], df["under_odds"])]
    df["pick"], df["pick_p"], df["edge"], df["ev_per_100"] = zip(*sv)
    df["diff"] = df["total"] - df["total_line"]

    # team totals: model points vs Vegas implied team total (from spread + total)
    trs = []
    for r in df.itertuples():
        for side, sign in (("home", 1), ("away", -1)):
            team = getattr(r, f"{side}_team")
            opp = r.away_team if side == "home" else r.home_team
            implied = (r.total_line - sign * r.home_spread) / 2 if pd.notna(r.total_line) and pd.notna(r.home_spread) else np.nan
            trs.append({"game_id": r.game_id, "matchup": r.matchup, "team": team, "opp": opp, "home": side == "home",
                        "proj": getattr(r, f"{side}_pts"), "implied": implied, "completed": r.completed,
                        "actual": getattr(r, f"{side}_score"), "gameday": r.gameday, "gametime": r.gametime})
    teams = pd.DataFrame(trs)
    probs = [lean_probs(L, p, cfg.sd_lean_team, cfg.sd_team) for L, p in zip(teams["implied"], teams["proj"])]
    teams["p_over_implied"] = [p[0] / max(p[0] + p[1], 1e-9) if pd.notna(p[0]) else np.nan for p in probs]
    teams["diff"] = teams["proj"] - teams["implied"]
    return df, teams


def attach_team_total_odds(teams: pd.DataFrame, season: int, week: int, cfg) -> pd.DataFrame:
    """Merge stored (Odds API / manual) team-total lines & prices and value them."""
    store = load_team_store()
    rows = []
    for gid in teams["game_id"].unique():
        rows += [dict(r, game_id=gid) for r in store.get(gid, {}).get("rows", [])]
    rows += [r for r in load_team_manual() if int(r.get("season", 0)) == season and int(r.get("week", 0)) == week]
    t = teams.copy()
    for c in ("tt_line", "tt_over_odds", "tt_under_odds", "tt_book", "tt_p_over", "tt_fair_over", "tt_pick",
              "tt_edge", "tt_ev"):
        t[c] = np.nan if c not in ("tt_book", "tt_pick") else None
    if not rows:
        return t
    o = pd.DataFrame(rows)
    for i, r in t.iterrows():
        d = o[(o["game_id"] == r["game_id"]) & (o["team"] == r["team"])]
        if d.empty:
            continue
        line = statistics.median(d["point"].dropna()) if d["point"].notna().any() else np.nan
        at = d[d["point"] == line] if pd.notna(line) else d
        over = at[at["side"] == "Over"]["price"].max() if (at["side"] == "Over").any() else np.nan
        under = at[at["side"] == "Under"]["price"].max() if (at["side"] == "Under").any() else np.nan
        po, pu, _ = lean_probs(line, r["proj"], cfg.sd_lean_team, cfg.sd_team)
        fair = (devig(over, under) or (np.nan,))[0] if pd.notna(over) and pd.notna(under) else np.nan
        side_over = po >= pu
        cond = (po if side_over else pu) / max(po + pu, 1e-9)
        t.at[i, "tt_line"], t.at[i, "tt_over_odds"], t.at[i, "tt_under_odds"] = line, over, under
        t.at[i, "tt_book"] = ", ".join(sorted(set(at["book"].dropna()))) or None
        t.at[i, "tt_p_over"] = po / max(po + pu, 1e-9)
        t.at[i, "tt_fair_over"] = fair
        t.at[i, "tt_pick"] = "Over" if side_over else "Under"
        t.at[i, "tt_edge"] = cond - (fair if side_over else 1 - fair) if pd.notna(fair) else np.nan
        t.at[i, "tt_ev"] = ev_with_push(po if side_over else pu, pu if side_over else po, over if side_over else under)
    return t


# ----------------------------------------------------------------- team-total odds storage
def parse_team_totals(event: dict) -> list[dict]:
    rows = []
    for bk in event.get("bookmakers", []):
        for mk in bk.get("markets", []):
            if mk.get("key") != "team_totals":
                continue
            for o in mk.get("outcomes", []):
                team = TEAM_NAMES.get(o.get("description")) or TEAM_NAMES.get(o.get("name"))
                side = o.get("name") if o.get("name") in ("Over", "Under") else o.get("description")
                if team and side in ("Over", "Under") and o.get("price") is not None:
                    rows.append({"book": bk.get("title"), "team": team, "side": side,
                                 "price": float(o["price"]), "point": o.get("point")})
    return rows


def load_team_store() -> dict:
    try:
        return json.loads(TEAM_TOTALS_STORE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def fetch_team_totals(api_key: str, games: pd.DataFrame, now: datetime | None = None) -> dict:
    now = now or datetime.now(ET)
    started = dict(zip(games["game_id"], (kickoff_times(games) <= now).fillna(True)))
    r = requests.get(f"{API}/events", params={"apiKey": api_key}, timeout=15)
    r.raise_for_status()
    evs = {(TEAM_NAMES.get(e.get("home_team")), TEAM_NAMES.get(e.get("away_team"))): e for e in r.json()}
    store, n, remaining = load_team_store(), 0, r.headers.get("x-requests-remaining")
    for g in games.itertuples():
        ev = evs.get((g.home_team, g.away_team))
        if started.get(g.game_id, True) or not ev:
            continue
        resp = requests.get(f"{API}/events/{ev['id']}/odds", timeout=20, params={
            "apiKey": api_key, "regions": "us", "markets": "team_totals", "oddsFormat": "american"})
        if resp.status_code != 200:
            continue
        remaining = resp.headers.get("x-requests-remaining", remaining)
        store[g.game_id] = {"fetched_at": now.isoformat(timespec="minutes"), "rows": parse_team_totals(resp.json())}
        n += 1
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    TEAM_TOTALS_STORE.write_text(json.dumps(store))
    return {"fetched": n, "credits_remaining": remaining}


TEAM_MANUAL = DATA_DIR / "team_totals_manual.json"


def load_team_manual() -> list[dict]:
    try:
        return json.loads(TEAM_MANUAL.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_team_manual(rows: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    TEAM_MANUAL.write_text(json.dumps(rows, indent=1, default=str))
