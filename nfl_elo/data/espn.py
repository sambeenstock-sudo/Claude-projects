"""ESPN public (unofficial) endpoints: Vegas lines and injury reports.

These endpoints are undocumented and occasionally change shape, so every parser here is
defensive and returns partial data rather than raising. Callers fall back to nflverse when
ESPN is unreachable.
"""
from __future__ import annotations

import statistics
from typing import Any

import pandas as pd
import requests

from .cache import cached_json
from .nflverse import FRANCHISE

SITE = "https://site.api.espn.com/apis/site/v2/sports/football/nfl"
CORE = "https://sports.core.api.espn.com/v2/sports/football/leagues/nfl"
TIMEOUT = 10

TEAM_NAMES = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LA", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}


def norm_abbr(abbr: str | None) -> str | None:
    if not abbr:
        return None
    abbr = abbr.upper()
    return FRANCHISE.get(abbr, abbr)


def _get(url: str, params: dict | None = None) -> dict:
    r = requests.get(url, params=params, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def _num(x: Any) -> float | None:
    """Parse ESPN numbers which arrive as 150, "150", "+150", "-3.5", "EVEN" or "o47.5"."""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().lower().lstrip("ou")
    if s in ("even", "ev", "pk", "pick"):
        return 100.0 if s.startswith("ev") else 0.0
    try:
        return float(s.replace("+", ""))
    except ValueError:
        return None


def _nested(d: dict, *path) -> Any:
    for p in path:
        if not isinstance(d, dict):
            return None
        d = d.get(p)
    return d


def parse_odds_item(item: dict) -> dict:
    """Normalize one ESPN odds object (old or new format) to home-perspective numbers.

    Returns keys: provider, home_ml, away_ml, home_spread (negative = home favored), total.
    """
    home_ml = _num(_nested(item, "homeTeamOdds", "moneyLine"))
    away_ml = _num(_nested(item, "awayTeamOdds", "moneyLine"))
    if home_ml is None:
        home_ml = _num(_nested(item, "moneyline", "home", "close", "odds"))
    if away_ml is None:
        away_ml = _num(_nested(item, "moneyline", "away", "close", "odds"))

    spread = _num(item.get("spread"))
    if spread is None:
        spread = _num(_nested(item, "pointSpread", "home", "close", "line"))
    # Make the sign home-perspective using the favorite flags when ESPN provides them.
    if spread is not None and spread != 0:
        if _nested(item, "homeTeamOdds", "favorite") is True:
            spread = -abs(spread)
        elif _nested(item, "awayTeamOdds", "favorite") is True:
            spread = abs(spread)
    total = _num(item.get("overUnder"))
    if total is None:
        total = _num(_nested(item, "total", "over", "close", "line"))

    over = _num(item.get("overOdds"))
    if over is None:
        over = _num(_nested(item, "total", "over", "close", "odds"))
    under = _num(item.get("underOdds"))
    if under is None:
        under = _num(_nested(item, "total", "under", "close", "odds"))
    return {
        "over_odds": over,
        "under_odds": under,
        "provider": _nested(item, "provider", "name"),
        "home_ml": home_ml,
        "away_ml": away_ml,
        "home_spread": spread,
        "total": total,
        "details": item.get("details"),
    }


def spread_from_details(details: str | None, home: str | None, away: str | None) -> float | None:
    """'KC -3.5' -> home-perspective spread (negative when home is favored)."""
    if not details:
        return None
    parts = details.strip().split()
    if len(parts) == 1 and parts[0].upper() in ("EVEN", "PK", "PICK"):
        return 0.0
    if len(parts) != 2:
        return None
    fav, line = norm_abbr(parts[0]), _num(parts[1])
    if line is None:
        return None
    if fav == home:
        return -abs(line)
    if fav == away:
        return abs(line)
    return None


def parse_scoreboard(data: dict) -> list[dict]:
    games = []
    for ev in data.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        teams = {c.get("homeAway"): norm_abbr(_nested(c, "team", "abbreviation"))
                 for c in comp.get("competitors", [])}
        odds_items = comp.get("odds") or []
        odds = parse_odds_item(odds_items[0]) if odds_items else {}
        from_details = spread_from_details(odds.get("details"), teams.get("home"), teams.get("away"))
        if from_details is not None:
            odds["home_spread"] = from_details
        games.append({
            "espn_id": str(ev.get("id")),
            "competition_id": str(comp.get("id", ev.get("id"))),
            "date": ev.get("date"),
            "home_team": teams.get("home"),
            "away_team": teams.get("away"),
            "status": _nested(comp, "status", "type", "name"),
            **odds,
        })
    return games


def consensus(items: list[dict]) -> dict:
    """Median across books of each odds field."""
    out = {}
    for k in ("home_ml", "away_ml", "home_spread", "total", "over_odds", "under_odds"):
        vals = [i[k] for i in items if i.get(k) is not None]
        out[k] = statistics.median(vals) if vals else None
    out["provider"] = f"consensus of {len(items)} books" if len(items) > 1 else (
        items[0].get("provider") if items else None)
    out["n_books"] = len(items)
    return out


def fetch_event_odds(event_id: str, competition_id: str | None = None) -> dict:
    """All books ESPN lists for one game, reduced to a consensus line."""
    cid = competition_id or event_id
    data = _get(f"{CORE}/events/{event_id}/competitions/{cid}/odds", {"limit": 50})
    items = [parse_odds_item(i) for i in data.get("items", [])]
    items = [i for i in items if i["home_ml"] is not None or i["home_spread"] is not None]
    return consensus(items)


def fetch_week_lines(season: int, week: int, seasontype: int = 2, ttl_hours: float = 0.5) -> pd.DataFrame:
    """Vegas lines for a week: scoreboard first, then per-event odds for missing moneylines."""
    def _load():
        data = _get(f"{SITE}/scoreboard", {"dates": season, "week": week, "seasontype": seasontype})
        games = parse_scoreboard(data)
        for g in games:
            try:
                ev = fetch_event_odds(g["espn_id"], g["competition_id"])
                if ev.get("n_books"):
                    # Keep the scoreboard spread (sign verified from "details") if present.
                    if g.get("home_spread") is not None:
                        ev.pop("home_spread", None)
                    g.update({k: v for k, v in ev.items() if v is not None})
            except Exception:
                pass
        return games

    games = cached_json(f"espn_lines_{season}_{seasontype}_{week}", ttl_hours, _load)
    return pd.DataFrame(games)


def parse_injuries(data: dict) -> pd.DataFrame:
    rows = []
    for team_block in data.get("injuries", []):
        team = TEAM_NAMES.get(team_block.get("displayName")) or norm_abbr(
            _nested(team_block, "team", "abbreviation"))
        for inj in team_block.get("injuries", []):
            ath = inj.get("athlete") or {}
            t = team or norm_abbr(_nested(ath, "team", "abbreviation"))
            rows.append({
                "team": t,
                "player": ath.get("displayName") or ath.get("fullName"),
                "position": _nested(ath, "position", "abbreviation"),
                "status": inj.get("status") or _nested(inj, "type", "description"),
                "detail": inj.get("shortComment") or _nested(inj, "details", "type"),
                "source": "ESPN",
            })
    return pd.DataFrame(rows, columns=["team", "player", "position", "status", "detail", "source"])


def fetch_injuries(ttl_hours: float = 1.0) -> pd.DataFrame:
    data = cached_json("espn_injuries", ttl_hours, lambda: _get(f"{SITE}/injuries"))
    return parse_injuries(data)
