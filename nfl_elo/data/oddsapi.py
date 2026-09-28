"""Game lines (moneyline, spread, total) from The Odds API, consensus across US books.

One call to the ``/odds`` endpoint returns every upcoming NFL game, so a refresh of all game lines
costs ``markets × regions`` = 3 credits no matter how many games there are (player props are priced
per game instead; see td/odds.py). Prices are stored in data/game_odds.json. Games that have kicked
off are never overwritten, so their pre-game prices stay as they were.

Consensus = median across books (moneylines, spread and total points, and the prices at the median
spread/total), which is closer to "the market" than any single book.
"""
from __future__ import annotations

import json
import statistics
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from ..odds import american_to_prob, prob_to_american
from ..snapshots import ET, kickoff_times
from ..td.odds import API, DATA_DIR, OddsAPIError, api_error, http_get, note_usage
from .espn import TEAM_NAMES

STORE = DATA_DIR / "game_odds.json"
HISTORY = DATA_DIR / "line_history.json"  # every fetched consensus line, for line-movement charts
MARKETS = ("h2h", "spreads", "totals")
FRESH_HOURS = 24  # older than this, live ESPN lines are preferred when available
COLS = ["home_team", "away_team", "home_ml", "away_ml", "home_spread", "home_spread_odds", "away_spread_odds",
        "total", "over_odds", "under_odds", "n_books", "fetched_at", "source"]


def _median(xs):
    xs = [x for x in xs if x is not None]
    return float(statistics.median(xs)) if xs else np.nan


def _median_price(prices):
    """Median American price, taken in implied-probability space.

    Averaging raw American odds breaks around even money (the midpoint of −102 and +100 is −1).
    """
    ps = [american_to_prob(x) for x in prices if x is not None]
    ps = [p for p in ps if p is not None]
    if not ps:
        return np.nan
    p = statistics.median(ps)
    return round(prob_to_american(p)) if 0 < p < 1 else np.nan


def _at_point(rows: list[tuple], point: float):
    """Median price of the rows quoted at ``point`` (rows: (point, price))."""
    return _median_price([pr for pt, pr in rows if pt == point])


def _consensus(ev: dict, sfx: str = "") -> dict:
    """Median line for one period's h2h / spreads / totals markets (``sfx`` '' = full game, '_h1', '_q1')."""
    hml, aml, hsp, asp, ov, un = [], [], [], [], [], []
    books = set()
    for bk in ev.get("bookmakers", []):
        for mk in bk.get("markets", []):
            key = mk.get("key")
            if key not in ("h2h" + sfx, "spreads" + sfx, "totals" + sfx):
                continue
            for o in mk.get("outcomes", []):
                name, price, pt = o.get("name"), o.get("price"), o.get("point")
                if price is None:
                    continue
                books.add(bk.get("key") or bk.get("title"))
                is_home = name == ev.get("home_team")
                if key == "h2h" + sfx:
                    (hml if is_home else aml).append(float(price))
                elif key == "spreads" + sfx and pt is not None:
                    (hsp if is_home else asp).append((float(pt), float(price)))
                elif key == "totals" + sfx and pt is not None:
                    (ov if name == "Over" else un).append((float(pt), float(price)))
    spread = _median([pt for pt, _ in hsp])
    if hsp and spread not in {pt for pt, _ in hsp}:  # median fell between two lines: use the most common one
        spread = statistics.mode([pt for pt, _ in hsp])
    total = _median([pt for pt, _ in ov])
    if ov and total not in {pt for pt, _ in ov}:
        total = statistics.mode([pt for pt, _ in ov])
    return {"home_ml": _median_price(hml), "away_ml": _median_price(aml),
            "home_spread": spread, "home_spread_odds": _at_point(hsp, spread) if hsp else np.nan,
            "away_spread_odds": _at_point(asp, -spread) if asp else np.nan,
            "total": total, "over_odds": _at_point(ov, total) if ov else np.nan,
            "under_odds": _at_point(un, total) if un else np.nan, "n_books": len(books)}


def book_lines(ev: dict) -> list[dict]:
    """Full-game line at every book: [{book, home_ml, away_ml, home_spread, home_spread_odds, away_spread,
    away_spread_odds, total, over_odds, under_odds, links}] (used for best price, middles and arbitrage)."""
    out = []
    for bk in ev.get("bookmakers", []):
        r = {"book": bk.get("title") or bk.get("key"), "links": {}}
        for mk in bk.get("markets", []):
            for o in mk.get("outcomes", []):
                name, price, pt = o.get("name"), o.get("price"), o.get("point")
                if price is None:
                    continue
                is_home = name == ev.get("home_team")
                side = None
                if mk.get("key") == "h2h":
                    side = "home_ml" if is_home else "away_ml"
                    r[side] = float(price)
                elif mk.get("key") == "spreads" and pt is not None:
                    side = "home_spread" if is_home else "away_spread"
                    r[side], r[side + "_odds"] = float(pt), float(price)
                elif mk.get("key") == "totals" and pt is not None:
                    side = "over" if name == "Over" else "under"
                    r["total_" + side], r[side + "_odds"] = float(pt), float(price)
                if side and o.get("link"):
                    r["links"][side] = o["link"]
        if len(r) > 2:
            out.append(r)
    return out


def parse_event(ev: dict) -> dict | None:
    """One Odds API event -> consensus line (home perspective, betting convention for the spread), plus the
    best moneyline at any book, first-half / first-quarter consensus lines and the opening line when known."""
    home, away = TEAM_NAMES.get(ev.get("home_team")), TEAM_NAMES.get(ev.get("away_team"))
    if not home or not away:
        return None
    out = {"home_team": home, "away_team": away, **_consensus(ev)}
    for sfx, tag in (("_h1", "h1"), ("_q1", "q1")):
        c = _consensus(ev, sfx)
        if c["n_books"]:
            out.update({f"{tag}_{k}": v for k, v in c.items() if k != "n_books"})
    books = book_lines(ev)
    out["books"] = books
    for side in ("home_ml", "away_ml"):
        quotes = [(b[side], b["book"]) for b in books if b.get(side) is not None]
        if quotes:
            best = max(quotes, key=lambda q: q[0] / 100 if q[0] > 0 else 100 / -q[0])
            out[f"best_{side}"], out[f"best_{side}_book"] = best
    op = ev.get("opening") or {}
    for k in ("home_ml", "away_ml", "home_spread", "total"):
        if op.get(k) is not None:
            out[f"open_{k}"] = op[k]
    return out


def load_history() -> dict:
    try:
        return json.loads(HISTORY.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def record_history(entries: dict, stamp: str) -> None:
    """Append {game_id: line} consensus snapshots (spread, total, moneylines) taken at ``stamp``."""
    hist = load_history()
    for gid, line in entries.items():
        snap = {k: line.get(k) for k in ("home_spread", "total", "home_ml", "away_ml")}
        if all(v is None or (isinstance(v, float) and np.isnan(v)) for v in snap.values()):
            continue
        rows = hist.setdefault(gid, [])
        if rows and all(rows[-1].get(k) == v for k, v in snap.items()):
            continue  # unchanged since the last fetch
        rows.append({"t": stamp, **{k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in snap.items()}})
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY.write_text(json.dumps(hist))


def load_store() -> dict:
    try:
        return json.loads(STORE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def fetch_game_lines(api_key: str, games: pd.DataFrame, now: datetime | None = None) -> dict:
    """Refresh stored lines for every game in ``games`` that hasn't kicked off (3 credits per call)."""
    now = now or datetime.now(ET)
    r = http_get(f"{API}/odds", timeout=20, params={
        "apiKey": api_key, "regions": "us", "markets": ",".join(MARKETS), "oddsFormat": "american"})
    if r.status_code != 200:
        raise OddsAPIError(api_error(r))
    note_usage(r.headers)
    by_teams = {}
    for ev in r.json():
        line = parse_event(ev)
        if line:
            by_teams[(line["home_team"], line["away_team"])] = line
    started = dict(zip(games["game_id"], (kickoff_times(games) <= now).fillna(True)))
    store = load_store()
    info = {"fetched": 0, "with_props": 0, "skipped_started": 0, "not_listed": 0, "errors": [],
            "credits_used": _int(r.headers.get("x-requests-last")),
            "credits_remaining": r.headers.get("x-requests-remaining"), "fetched_at": now.isoformat(timespec="minutes")}
    for g in games.itertuples():
        if started.get(g.game_id, True):
            info["skipped_started"] += 1
            continue
        line = by_teams.get((g.home_team, g.away_team))
        if not line:
            info["not_listed"] += 1
            continue
        store[g.game_id] = {**{k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in line.items()},
                            "fetched_at": info["fetched_at"]}
        info["fetched"] += 1
        info["with_props"] += bool(line["n_books"])
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(store))
    record_history({g: store[g] for g in games["game_id"] if g in store and store[g].get("fetched_at") == info["fetched_at"]},
                   info["fetched_at"])
    return info


def _int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def stored_lines(games: pd.DataFrame, now: datetime | None = None) -> pd.DataFrame:
    """Stored Odds API lines for ``games`` with a ``fresh`` flag (fetched within FRESH_HOURS)."""
    now = now or datetime.now(ET)
    store = load_store()
    rows = [{"game_id": gid, **store[gid]} for gid in games["game_id"] if gid in store]
    df = pd.DataFrame(rows, columns=["game_id"] + COLS)
    if df.empty:
        return df.assign(fresh=pd.Series(dtype=bool))
    ts = pd.to_datetime(df["fetched_at"], errors="coerce", utc=True).dt.tz_convert(ET)
    df["fresh"] = (pd.Timestamp(now) - ts) <= timedelta(hours=FRESH_HOURS)
    return df
