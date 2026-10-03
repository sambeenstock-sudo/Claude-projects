"""CollegeFootballData.com (CFBD) client: FBS games, betting lines, talent, returning production, game efficiency.

The free tier allows 1,000 calls a month, so everything is cached on disk: past seasons for a year (they don't
change), the current season for CURRENT_TTL hours. A full history download (2005-2025) costs about 70 calls once;
each refresh of the current season costs 3 (games, lines, efficiency). The remaining-calls counter from the last
response is saved to data/cfbd_usage.json and shown in the app.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime

import numpy as np
import pandas as pd
import requests

from ..data.cache import CACHE_DIR, cached_frame
from ..snapshots import ET

API = "https://api.collegefootballdata.com"
# The owner's key (private repo). Set CFBD_API_KEY to use a different one.
DEFAULT_API_KEY = "WmDXLKLm/305RXITXAm92uQOia0mwxQBDemJg9Z/E85YDdUM3q/hrEt5KLhKiPvC"
FIRST_SEASON = 2005          # Elo burn-in starts here
FIRST_LINES = 2013           # betting lines
FIRST_FEATURES = 2014        # efficiency (PPA) and returning production; talent from 2015
CURRENT_TTL = 6.0            # hours between automatic refreshes of the current season
USAGE = CACHE_DIR.parent / "cfbd_usage.json"
BOOK_PRIORITY = ("consensus", "DraftKings", "ESPN Bet", "Bovada", "William Hill (New Jersey)", "teamrankings",
                 "numberfire", "Caesars Sportsbook (Colorado)", "SugarHouse")


class CFBDError(RuntimeError):
    pass


def api_key() -> str:
    return (os.environ.get("CFBD_API_KEY") or DEFAULT_API_KEY).strip()


def current_season(today: date | None = None) -> int:
    t = today or date.today()
    return t.year if t.month >= 8 else t.year - 1


def get(path: str, **params) -> list | dict:
    r = requests.get(f"{API}/{path}", params=params, timeout=120,
                     headers={"Authorization": f"Bearer {api_key()}", "Accept": "application/json"})
    left = r.headers.get("x-calllimit-remaining")
    if left is not None:
        try:
            USAGE.parent.mkdir(parents=True, exist_ok=True)
            USAGE.write_text(json.dumps({"remaining": int(left), "at": datetime.now(ET).isoformat(timespec="minutes")}))
        except (OSError, ValueError):
            pass
    if r.status_code != 200:
        raise CFBDError(f"CollegeFootballData HTTP {r.status_code}: {r.text[:200]}")
    return r.json()


def usage() -> dict:
    try:
        return json.loads(USAGE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _ttl(season: int) -> float:
    return CURRENT_TTL if season >= current_season() else 24 * 365


# ----------------------------------------------------------------------------- games
def _games(season: int) -> pd.DataFrame:
    raw = get("games", year=season, seasonType="both")
    rows = []
    for g in raw:
        if g.get("homeClassification") != "fbs" or g.get("awayClassification") != "fbs":
            continue  # FBS vs FBS only
        rows.append({
            "game_id": int(g["id"]), "season": int(g["season"]), "week": int(g["week"]),
            "season_type": g.get("seasonType"), "start": g.get("startDate"), "tbd": bool(g.get("startTimeTBD")),
            "completed": bool(g.get("completed")), "neutral": bool(g.get("neutralSite")),
            "conference_game": bool(g.get("conferenceGame")), "venue_id": g.get("venueId"), "venue": g.get("venue"),
            "home_team": g["homeTeam"], "away_team": g["awayTeam"], "home_conf": g.get("homeConference"),
            "away_conf": g.get("awayConference"), "home_score": g.get("homePoints"), "away_score": g.get("awayPoints"),
            "home_h1": _half(g.get("homeLineScores")), "away_h1": _half(g.get("awayLineScores")),
            "notes": g.get("notes"),
        })
    return pd.DataFrame(rows)


def _half(ls):
    return float(sum(ls[:2])) if isinstance(ls, list) and len(ls) >= 2 and all(x is not None for x in ls[:2]) else np.nan


def games(season: int) -> pd.DataFrame:
    return cached_frame(f"cfb_games_{season}", _ttl(season), lambda: _games(season))


def schedule(first: int = FIRST_SEASON, last: int | None = None) -> pd.DataFrame:
    """Every FBS-vs-FBS game, with kickoff time (ET), a 'week_key' that orders regular season then postseason, and
    'completed' (scores present)."""
    last = last or current_season()
    out = []
    for s in range(first, last + 1):
        try:
            out.append(games(s))
        except Exception:
            if s != last:
                raise
    df = pd.concat(out, ignore_index=True)
    df["kickoff"] = pd.to_datetime(df["start"], utc=True, errors="coerce").dt.tz_convert(ET)
    df["gameday"] = df["kickoff"].dt.tz_localize(None).dt.normalize()
    df["completed"] = df["completed"] & df["home_score"].notna() & df["away_score"].notna()
    # postseason games come after the last regular-season week
    post = df["season_type"] == "postseason"
    last_reg = df[~post].groupby("season")["week"].max()
    df["week_key"] = np.where(post, df["season"].map(last_reg).fillna(15) + df["week"], df["week"])
    return df.sort_values(["kickoff", "game_id"]).reset_index(drop=True)


# ----------------------------------------------------------------------------- lines
def _lines(season: int) -> pd.DataFrame:
    raw = get("lines", year=season, seasonType="both")
    rows = []
    for g in raw:
        for ln in g.get("lines") or []:
            rows.append({"game_id": int(g["id"]), "provider": ln.get("provider"), "spread": ln.get("spread"),
                         "spread_open": ln.get("spreadOpen"), "total": ln.get("overUnder"),
                         "total_open": ln.get("overUnderOpen"), "home_ml": ln.get("homeMoneyline"),
                         "away_ml": ln.get("awayMoneyline")})
    df = pd.DataFrame(rows, columns=["game_id", "provider", "spread", "spread_open", "total", "total_open", "home_ml",
                                     "away_ml"])
    for c in df.columns[2:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def lines(season: int) -> pd.DataFrame:
    return cached_frame(f"cfb_lines_{season}", _ttl(season), lambda: _lines(season))


def consensus_lines(seasons) -> pd.DataFrame:
    """One line per game: median across books of the spread (home, betting convention), total and moneylines, plus
    the opening spread/total where any book reported one."""
    out = []
    for s in seasons:
        if s < FIRST_LINES:
            continue
        try:
            out.append(lines(s))
        except Exception:
            continue
    if not out:
        return pd.DataFrame(columns=["game_id"])
    d = pd.concat(out, ignore_index=True)
    # drop moneylines that can't be right: both sides favored/underdogs, absurd prices, or disagreeing with that
    # book's own spread on who is favored
    hm, am = d["home_ml"], d["away_ml"]
    bad = (hm.abs() > 5000) | (am.abs() > 5000) | (hm.abs() < 100) | (am.abs() < 100) | (np.sign(hm) == np.sign(am)) \
        | (d["spread"].notna() & (d["spread"].abs() >= 3) & (np.sign(d["spread"]) != np.sign(hm)))
    d.loc[bad.fillna(False), ["home_ml", "away_ml"]] = np.nan
    g = d.groupby("game_id")
    res = pd.DataFrame({
        "home_spread": g["spread"].median(), "total": g["total"].median(),
        "home_ml": g["home_ml"].median(), "away_ml": g["away_ml"].median(),
        "open_spread": g["spread_open"].median(), "open_total": g["total_open"].median(),
        "n_books": g["provider"].nunique(),
    }).reset_index()
    # snap medians to the half point books actually use
    for c in ("home_spread", "total", "open_spread", "open_total"):
        res[c] = (res[c] * 2).round() / 2
    return res


# ----------------------------------------------------------------------------- team inputs
def talent(season: int) -> pd.DataFrame:
    def load():
        return pd.DataFrame(get("talent", year=season)).rename(columns={"year": "season"})
    return cached_frame(f"cfb_talent_{season}", _ttl(season), load)


def returning(season: int) -> pd.DataFrame:
    def load():
        d = pd.DataFrame(get("player/returning", year=season))
        return d[["season", "team", "percentPPA", "percentPassingPPA", "usage"]]
    return cached_frame(f"cfb_returning_{season}", 24 * 365 if season < current_season() else 24 * 7, load)


def team_inputs(first: int, last: int) -> pd.DataFrame:
    """Per team-season: talent composite and share of last year's production returning (NaN when not available)."""
    rows = []
    for s in range(first, last + 1):
        t = r = None
        if s >= 2015:
            try:
                t = talent(s)[["season", "team", "talent"]]
            except Exception:
                t = None
        if s >= FIRST_FEATURES:
            try:
                r = returning(s)
            except Exception:
                r = None
        if t is not None and r is not None:
            rows.append(t.merge(r, on=["season", "team"], how="outer"))
        elif t is not None:
            rows.append(t)
        elif r is not None:
            rows.append(r)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=["season", "team"])


def _advanced(season: int) -> pd.DataFrame:
    raw = get("stats/game/advanced", year=season, seasonType="both")
    rows = []
    for x in raw:
        o, d = x.get("offense") or {}, x.get("defense") or {}
        rows.append({"game_id": int(x["gameId"]), "team": x["team"], "opponent": x["opponent"],
                     "off_plays": o.get("plays"), "off_ppa": o.get("ppa"), "off_success": o.get("successRate"),
                     "def_plays": d.get("plays"), "def_ppa": d.get("ppa"), "def_success": d.get("successRate"),
                     "off_drives": o.get("drives")})
    return pd.DataFrame(rows)


def advanced(season: int) -> pd.DataFrame:
    """Per team-game efficiency (PPA = expected points added per play) and plays (pace)."""
    return cached_frame(f"cfb_adv_{season}", _ttl(season), lambda: _advanced(season))


def advanced_all(first: int, last: int) -> pd.DataFrame:
    out = []
    for s in range(max(first, FIRST_FEATURES), last + 1):
        try:
            out.append(advanced(s).assign(season=s))
        except Exception:
            if s != last:
                raise
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def venues() -> pd.DataFrame:
    def load():
        rows = []
        for v in get("venues"):
            loc = v.get("location") or {}
            rows.append({"venue_id": v.get("id"), "venue": v.get("name"), "lat": loc.get("x"), "lon": loc.get("y"),
                         "elevation": pd.to_numeric(v.get("elevation"), errors="coerce"), "dome": bool(v.get("dome")),
                         "timezone": v.get("timezone"), "capacity": v.get("capacity")})
        return pd.DataFrame(rows)
    return cached_frame("cfb_venues", 24 * 90, load)


def refresh_current() -> dict:
    """Re-download the current season's games, lines and efficiency now (3 API calls)."""
    s = current_season()
    out = {}
    for name, fn in (("games", _games), ("lines", _lines), ("efficiency", _advanced)):
        prefix = {"games": "cfb_games", "lines": "cfb_lines", "efficiency": "cfb_adv"}[name]
        try:
            df = fn(s)
            df.to_parquet(CACHE_DIR / f"{prefix}_{s}.parquet", index=False)
            out[name] = len(df)
        except Exception as e:
            out[name] = f"failed: {e}"
    return out


def teams() -> pd.DataFrame:
    """FBS teams: name, conference, primary color and logo URL (1 API call, cached for 90 days)."""
    def load():
        rows = []
        for t in get("teams/fbs"):
            logos = t.get("logos") or []
            color = t.get("color")
            rows.append({"team": t.get("school"), "conference": t.get("conference"), "abbr": t.get("abbreviation"),
                         "mascot": t.get("mascot"), "color": f"#{color.lstrip('#')}" if color else None,
                         "logo": logos[0] if logos else None})
        return pd.DataFrame(rows)
    return cached_frame("cfb_teams", 24 * 90, load)
