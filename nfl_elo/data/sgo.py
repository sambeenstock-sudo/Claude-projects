"""SportsGameOdds (sportsgameodds.com): game lines and player props for every upcoming NFL game in one call.

Billing is per *event* ("entity") returned, not per market: one refresh of a 16-game week costs ~16 of the
free plan's 2,500 monthly entities, whichever markets are included. The request asks only for the markets the
app uses (``ODD_IDS``; ``PLAYER_ID`` is SportsGameOdds' wildcard for every player).

Each event is converted into The Odds API's event shape (bookmakers → markets → outcomes) and passed to the
existing parsers, so consensus, de-vig, player matching and storage are shared with the Odds API path.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta

import pandas as pd

from ..snapshots import ET, kickoff_times
from ..td.odds import DATA_DIR, OddsAPIError, http_get
from .espn import TEAM_NAMES

API = os.environ.get("SGO_API_BASE", "https://api.sportsgameodds.com/v2")
# The owner's key (private repo). Set SGO_API_KEY to use a different one.
DEFAULT_API_KEY = "d466e2b900b3691a8fb3de8a6b481718"
FREE_MONTHLY_ENTITIES = 2500
ODD_IDS = [
    "points-home-game-ml-home", "points-home-game-sp-home", "points-all-game-ou-over",
    "points-home-game-ou-over", "points-away-game-ou-over",
    # first half / first quarter sides and totals (same event, so no extra cost)
    "points-home-1h-sp-home", "points-all-1h-ou-over", "points-home-1h-ml-home",
    "points-home-1q-sp-home", "points-all-1q-ou-over", "points-home-1q-ml-home",
    "touchdowns-PLAYER_ID-game-yn-yes", "touchdowns-PLAYER_ID-game-ou-over",
    "firstTouchdown-PLAYER_ID-game-yn-yes",
    "rushing_yards-PLAYER_ID-game-ou-over", "receiving_yards-PLAYER_ID-game-ou-over",
    "passing_yards-PLAYER_ID-game-ou-over", "receiving_receptions-PLAYER_ID-game-ou-over",
    "passing_interceptions-PLAYER_ID-game-ou-over",
    "rushing_attempts-PLAYER_ID-game-ou-over", "passing_completions-PLAYER_ID-game-ou-over",
    "passing_attempts-PLAYER_ID-game-ou-over", "passing_touchdowns-PLAYER_ID-game-ou-over",
    "rushing+receiving_yards-PLAYER_ID-game-ou-over", "receiving_longestReception-PLAYER_ID-game-ou-over",
    "rushing_longestRush-PLAYER_ID-game-ou-over",
]
PERIOD_SUFFIX = {"game": "", "1h": "_h1", "1q": "_q1"}  # The Odds API's market-key suffixes
YARD_STATS = {"rushing_yards": "player_rush_yds", "receiving_yards": "player_reception_yds",
              "passing_yards": "player_pass_yds", "receiving_receptions": "player_receptions",
              "passing_interceptions": "player_pass_interceptions", "rushing_attempts": "player_rush_attempts",
              "passing_completions": "player_pass_completions", "passing_attempts": "player_pass_attempts",
              "passing_touchdowns": "player_pass_tds", "rushing+receiving_yards": "player_rush_reception_yds",
              "receiving_longestReception": "player_reception_longest", "rushing_longestRush": "player_rush_longest"}
BOOK_TITLES = {"consensus": "Consensus", "consensus_est": "Consensus line (−110 assumed)", "draftkings": "DraftKings", "fanduel": "FanDuel", "betmgm": "BetMGM", "caesars": "Caesars",
               "espnbet": "ESPN BET", "bovada": "Bovada", "pointsbet": "PointsBet", "williamhill": "William Hill",
               "unibet": "Unibet", "betrivers": "BetRivers", "fanatics": "Fanatics", "hardrockbet": "Hard Rock"}
ABBR_TO_NAME = {v: k for k, v in TEAM_NAMES.items()}


def get_api_key() -> str:
    return (os.environ.get("SGO_API_KEY") or DEFAULT_API_KEY).strip()


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def to_oddsapi_event(ev: dict) -> dict:
    """SportsGameOdds event → The Odds API event (team names are full names, e.g. 'Chicago Bears')."""
    home_long = ev["teams"]["home"]["names"]["long"]
    away_long = ev["teams"]["away"]["names"]["long"]
    team_long = {"home": home_long, "away": away_long}
    players = {pid: p.get("name") for pid, p in (ev.get("players") or {}).items()}
    books: dict[str, dict[str, list]] = {}

    def add(book, market, outcome):
        books.setdefault(book, {}).setdefault(market, []).append(outcome)

    opening = {}
    for odd in (ev.get("odds") or {}).values():
        stat, ent, bet, side = odd.get("statID"), odd.get("statEntityID"), odd.get("betTypeID"), odd.get("sideID")
        period = odd.get("periodID")
        if period not in PERIOD_SUFFIX:
            continue
        sfx = PERIOD_SUFFIX[period]
        if stat == "points" and period == "game":  # opening consensus line, for line movement
            if bet == "ml" and ent in team_long:
                opening[f"{ent}_ml"] = _num(odd.get("openBookOdds"))
            elif bet == "sp" and ent == "home":
                opening["home_spread"] = _num(odd.get("openBookSpread"))
            elif bet == "ou" and ent == "all" and side == "over":
                opening["total"] = _num(odd.get("openBookOverUnder"))
        if period != "game" and stat != "points":
            continue
        entries = [(bk, b) for bk, b in (odd.get("byBookmaker") or {}).items() if b.get("available") is not False]
        if not entries and odd.get("bookOdds") is not None:
            # Free plan: many markets come without per-book prices, only SportsGameOdds' consensus price. Over/unders
            # then often come back as a placeholder +100 on both sides (no vig at all): keep the line, price it at a
            # standard −110 and label it as assumed.
            odds, book = odd["bookOdds"], "consensus"
            if bet == "ou" and _num(odds) == 100:
                odds, book = "-110", "consensus_est"
            entries = [(book, {"odds": odds, "spread": odd.get("bookSpread"), "overUnder": odd.get("bookOverUnder")})]
        for book, b in entries:
            price = _num(b.get("odds"))
            if price is None:
                continue
            link = {"link": b["deeplink"]} if b.get("deeplink") else {}
            if stat == "points" and bet == "ml" and ent in team_long:
                add(book, "h2h" + sfx, {"name": team_long[ent], "price": price, **link})
            elif stat == "points" and bet == "sp" and ent in team_long and _num(b.get("spread")) is not None:
                add(book, "spreads" + sfx, {"name": team_long[ent], "price": price, "point": _num(b["spread"]), **link})
            elif stat == "points" and bet == "ou" and ent == "all" and _num(b.get("overUnder")) is not None:
                add(book, "totals" + sfx, {"name": side.title(), "price": price, "point": _num(b["overUnder"]), **link})
            elif period != "game":
                continue
            elif stat == "points" and bet == "ou" and ent in team_long and _num(b.get("overUnder")) is not None:
                add(book, "team_totals", {"name": side.title(), "description": team_long[ent], "price": price,
                                          "point": _num(b["overUnder"])})
            elif ent in players and players[ent]:
                name = players[ent]
                if stat == "touchdowns" and bet == "yn":
                    add(book, "player_anytime_td", {"name": side.title(), "description": name, "price": price})
                elif stat == "touchdowns" and bet == "ou":
                    line = _num(b.get("overUnder"))
                    if line == 0.5:  # over 0.5 TDs = anytime TD
                        add(book, "player_anytime_td",
                            {"name": "Yes" if side == "over" else "No", "description": name, "price": price})
                    elif line == 1.5:  # over 1.5 = 2+ TDs
                        add(book, "player_tds_over",
                            {"name": side.title(), "description": name, "price": price, "point": 1.5})
                elif stat == "firstTouchdown" and bet == "yn" and side == "yes":
                    add(book, "player_1st_td", {"name": "Yes", "description": name, "price": price})
                elif stat in YARD_STATS and bet == "ou" and _num(b.get("overUnder")) is not None:
                    add(book, YARD_STATS[stat], {"name": side.title(), "description": name, "price": price,
                                                 "point": _num(b["overUnder"])})
    return {"id": ev.get("eventID"), "home_team": home_long, "away_team": away_long,
            "commence_time": (ev.get("status") or {}).get("startsAt"),
            "opening": {k: v for k, v in opening.items() if v is not None},
            "bookmakers": [{"key": bk, "title": BOOK_TITLES.get(bk, bk.title()),
                            "markets": [{"key": mk, "outcomes": outs} for mk, outs in mks.items()]}
                           for bk, mks in books.items()]}


def fetch_events(games: pd.DataFrame, api_key: str | None = None, now: datetime | None = None) -> tuple[list, dict]:
    """Upcoming (not started) events covering ``games``, converted to Odds API shape. Returns (events, info)."""
    api_key = api_key or get_api_key()
    now = now or datetime.now(ET)
    ko = kickoff_times(games).dropna()
    first = (ko.min() if len(ko) else pd.Timestamp(now)) - timedelta(hours=12)
    until = (ko.max() if len(ko) else pd.Timestamp(now)) + timedelta(hours=12)
    utc = "%Y-%m-%dT%H:%M:%SZ"
    params = {"leagueID": "NFL", "started": "false", "startsAfter": first.tz_convert("UTC").strftime(utc),
              "startsBefore": until.tz_convert("UTC").strftime(utc),
              "oddID": ",".join(ODD_IDS), "includeOpposingOdds": "true", "limit": 50, "apiKey": api_key}
    events, cursor, notice = [], None, None
    for _ in range(5):  # pages
        if cursor:
            params["cursor"] = cursor
        r = http_get(f"{API}/events", params=params, timeout=60)
        if r.status_code != 200:
            try:
                msg = r.json().get("error") or r.json().get("message")
            except Exception:
                msg = r.text[:200]
            raise OddsAPIError(f"SportsGameOdds HTTP {r.status_code}: {msg}")
        body = r.json()
        notice = body.get("notice") or notice
        events += [to_oddsapi_event(e) for e in body.get("data", [])]
        cursor = body.get("nextCursor")
        if not cursor or not body.get("data"):
            break
    return events, {"entities_used": len(events), "notice": notice}


def usage(api_key: str | None = None) -> dict:
    """Entities used this month (free), remaining out of the plan's monthly cap."""
    r = http_get(f"{API}/account/usage", params={"apiKey": api_key or get_api_key()}, timeout=20)
    if r.status_code != 200:
        raise OddsAPIError(f"SportsGameOdds HTTP {r.status_code}: {r.text[:200]}")
    m = r.json()["data"]["rateLimits"]["per-month"]
    cap = m.get("max-entities")
    used = int(m.get("current-entities") or 0)
    cap = int(cap) if str(cap).isdigit() else FREE_MONTHLY_ENTITIES
    out = {"used": used, "cap": cap, "remaining": cap - used, "tier": r.json()["data"].get("tier"),
           "at": datetime.now(ET).isoformat(timespec="minutes")}
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "sgo_usage.json").write_text(json.dumps(out))
    return out


def last_usage() -> dict:
    try:
        return json.loads((DATA_DIR / "sgo_usage.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def refresh_week(games: pd.DataFrame, api_key: str | None = None, now: datetime | None = None) -> dict:
    """One call → game lines, team totals, TD props and yardage props for every game in ``games`` not started.

    Writes the same stores as the Odds API fetches. Returns {market label: fetch-report info}.
    """
    from ..totals import service as tot
    from ..yards import service as ys
    from . import oddsapi
    from ..td import odds as tdo

    now = now or datetime.now(ET)
    events, meta = fetch_events(games, api_key, now)
    by_teams = {(TEAM_NAMES.get(e["home_team"]), TEAM_NAMES.get(e["away_team"])): e for e in events}
    started = dict(zip(games["game_id"], (kickoff_times(games) <= now).fillna(True)))
    stamp = now.isoformat(timespec="minutes")
    base = {"skipped_started": 0, "not_listed": 0, "errors": [], "fetched_at": stamp,
            "credits_remaining": None, "credits_used": None}
    reports = {k: dict(base, fetched=0, with_props=0) for k in ("Game lines", "Team totals", "TD props", "Yardage props")}

    lines, tds, yds, tts = oddsapi.load_store(), tdo.load_store(), ys.load_store(), tot.load_team_store()
    for g in games.itertuples():
        if started.get(g.game_id, True):
            for r in reports.values():
                r["skipped_started"] += 1
            continue
        ev = by_teams.get((g.home_team, g.away_team))
        if ev is None:
            for r in reports.values():
                r["not_listed"] += 1
            continue
        for r in reports.values():
            r["fetched"] += 1
        line = oddsapi.parse_event(ev)
        if line and line["n_books"]:
            lines[g.game_id] = {**{k: (None if isinstance(v, float) and pd.isna(v) else v) for k, v in line.items()},
                                "fetched_at": stamp, "source": "SportsGameOdds"}
            reports["Game lines"]["with_props"] += 1
        tt = tot.parse_team_totals(ev)
        tts[g.game_id] = {"fetched_at": stamp, "rows": tt}
        reports["Team totals"]["with_props"] += bool(tt)
        td = tdo.parse_event_props(ev)
        tds[g.game_id] = {"fetched_at": stamp, "rows": td}
        reports["TD props"]["with_props"] += bool(td)
        yd = ys.parse_yard_props(ev)
        yds[g.game_id] = {"fetched_at": stamp, "rows": yd}
        reports["Yardage props"]["with_props"] += bool(yd)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    oddsapi.STORE.write_text(json.dumps(lines))
    oddsapi.record_history({g: lines[g] for g in games["game_id"] if g in lines and lines[g].get("fetched_at") == stamp},
                           stamp)
    tdo.save_store(tds)
    ys.ODDS_STORE.write_text(json.dumps(yds))
    tot.TEAM_TOTALS_STORE.write_text(json.dumps(tts))
    try:
        u = usage(api_key)
        left = f"{u['remaining']} of {u['cap']}"
    except Exception:
        left = None
    for r in reports.values():
        r["credits_remaining"] = left
    reports["_meta"] = {**meta, "remaining": left}
    return reports
