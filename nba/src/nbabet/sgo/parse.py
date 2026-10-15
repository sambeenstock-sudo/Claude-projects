"""SportsGameOdds event JSON -> tidy rows for the DuckDB tables.

Verified against real responses (tests/fixtures):

* ``odds`` is keyed by oddID = ``{statID}-{statEntityID}-{periodID}-{betTypeID}-{sideID}``; player entities look like
  ``AJ_GREEN_1_NBA``; statIDs include combos such as ``points+rebounds+assists``.
* Prices and lines are strings (``"+154"``, ``"-9.5"``). Consensus fields: ``fairOdds``/``bookOdds`` and
  ``fairSpread``/``bookSpread``/``fairOverUnder``/``bookOverUnder``; per book under ``byBookmaker.<book>`` as
  ``odds`` + ``spread``/``overUnder``.
* **Leakage trap**: once a game has started, those price fields keep updating live and end at the final in-game
  price (e.g. a moneyline of -100000). Only snapshots taken before tip-off are kept (``snapshot_rows``).
* ``open*``/``close*`` fields (event level, and per book with includeOpenCloseOdds=true) are true pre-tip values
  only when books report their own open/close (from mid-January 2026); otherwise they repeat the last live price
  (``close_reliable`` checks both; ``closing_rows`` and result grading skip unreliable games).
* ``results.game.<entity>`` holds the box score: team totals under home/away and, per player, minutesPlayed,
  secondsPlayed, points, rebounds (offensive/defensive), assists, FG/3P/FT made-attempted, turnovers, steals, blocks,
  fouls and plus-minus (with expandResults=true). ``odds.<oddID>.score`` is the settled value of that market.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from ..config import CLOSE_RELIABLE_SINCE

ET = ZoneInfo("America/New_York")
TEAM_ENTITIES = ("home", "away", "all")

# SportsGameOdds team long names -> standard NBA abbreviations (nba_api). Matched on the nickname so city wording
# ("LA Clippers" vs "Los Angeles Clippers") doesn't matter.
NICKNAMES = {
    "Hawks": "ATL",
    "Celtics": "BOS",
    "Nets": "BKN",
    "Hornets": "CHA",
    "Bulls": "CHI",
    "Cavaliers": "CLE",
    "Mavericks": "DAL",
    "Nuggets": "DEN",
    "Pistons": "DET",
    "Warriors": "GSW",
    "Rockets": "HOU",
    "Pacers": "IND",
    "Clippers": "LAC",
    "Lakers": "LAL",
    "Grizzlies": "MEM",
    "Heat": "MIA",
    "Bucks": "MIL",
    "Timberwolves": "MIN",
    "Pelicans": "NOP",
    "Knicks": "NYK",
    "Thunder": "OKC",
    "Magic": "ORL",
    "76ers": "PHI",
    "Suns": "PHX",
    "Trail Blazers": "POR",
    "Kings": "SAC",
    "Spurs": "SAS",
    "Raptors": "TOR",
    "Jazz": "UTA",
    "Wizards": "WAS",
}


# ----------------------------------------------------------------------------- small helpers
def num(x) -> float | None:
    if x is None or x == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse_odd_id(odd_id: str) -> dict:
    """'points+rebounds+assists-AJ_GREEN_1_NBA-game-ou-over' -> stat_id, entity, period, bet_type, side."""
    parts = odd_id.split("-")
    if len(parts) < 5:
        raise ValueError(f"not an oddID: {odd_id!r}")
    return {
        "stat_id": parts[0],
        "entity": "-".join(parts[1:-3]),
        "period": parts[-3],
        "bet_type": parts[-2],
        "side": parts[-1],
    }


def is_player(entity: str) -> bool:
    return entity not in TEAM_ENTITIES


def team_abbr(long_name: str | None) -> str | None:
    if not long_name:
        return None
    for nick, abbr in NICKNAMES.items():
        if long_name.endswith(nick):
            return abbr
    return None


def starts_at(ev: dict) -> datetime:
    return datetime.fromisoformat(ev["status"]["startsAt"].replace("Z", "+00:00"))


def season_of(ts: datetime) -> str:
    """'2025-26' for a game in that season (seasons start in October)."""
    d = ts.astimezone(ET)
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def game_key(ts: datetime, away: str, home: str) -> str:
    """Source-independent game key: Eastern-time date + away + home (also built from nba_api game logs)."""
    return f"{ts.astimezone(ET):%Y-%m-%d}_{away}_{home}"


def norm_name(name: str | None) -> str:
    """Lower-case ASCII name without punctuation or suffixes, for matching players across sources."""
    if not name:
        return ""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[.'’`-]", " ", s.lower())
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ----------------------------------------------------------------------------- per-event rows
def _status(ev: dict) -> str:
    s = ev.get("status") or {}
    if s.get("cancelled"):
        return "cancelled"
    if s.get("finalized") or s.get("completed"):
        return "final"
    if s.get("started") or s.get("live"):
        return "live"
    return "scheduled"


def event_row(ev: dict) -> dict:
    ts = starts_at(ev)
    home, away = ev["teams"]["home"], ev["teams"]["away"]
    ha, aa = team_abbr(home["names"].get("long")), team_abbr(away["names"].get("long"))
    res = (ev.get("results") or {}).get("game") or {}
    return {
        "event_id": ev["eventID"],
        "season": season_of(ts),
        "starts_at": ts,
        "game_key": game_key(ts, aa, ha),
        "home_team_id": home["teamID"],
        "away_team_id": away["teamID"],
        "home_abbr": ha,
        "away_abbr": aa,
        "status": _status(ev),
        "finalized": bool(ev["status"].get("finalized")),
        "home_score": num((res.get("home") or {}).get("points")),
        "away_score": num((res.get("away") or {}).get("points")),
    }


def team_rows(ev: dict) -> list[dict]:
    out = []
    for side in ("home", "away"):
        t = ev["teams"][side]
        out.append(
            {
                "team_id": t["teamID"],
                "abbr": team_abbr(t["names"].get("long")),
                "name": t["names"].get("long"),
                "short_name": t["names"].get("short"),
            }
        )
    return out


def player_rows(ev: dict) -> list[dict]:
    return [
        {
            "sgo_player_id": pid,
            "name": p.get("name"),
            "first_name": p.get("firstName"),
            "last_name": p.get("lastName"),
            "team_id": p.get("teamID"),
            "norm_name": norm_name(p.get("name")),
        }
        for pid, p in (ev.get("players") or {}).items()
    ]


def _line(o: dict, prefix: str = "book") -> float | None:
    """The line for this odd from consensus fields: prefix 'book', 'fair', 'openBook', 'closeFair', ..."""
    for k in ("Spread", "OverUnder"):
        key = prefix + k if prefix else k[0].lower() + k[1:]
        if key in o:
            return num(o[key])
    return None


def _book_line(b: dict, prefix: str = "") -> float | None:
    for k in ("spread", "overUnder"):
        key = prefix + k[0].upper() + k[1:] if prefix else k
        if key in b:
            return num(b[key])
    return None


def snapshot_rows(ev: dict, snapshot_ts: datetime) -> list[dict]:
    """Odds as offered at ``snapshot_ts``: a 'consensus' row (bookOdds/bookLine + fair) plus one row per book.

    Nothing is returned for games that have tipped (or whose start time is not after the snapshot): their price
    fields are live in-game values, which would leak the result into any model or backtest."""
    if snapshot_ts.tzinfo is None:
        raise ValueError("snapshot_ts must be timezone-aware")
    if starts_at(ev) <= snapshot_ts or (ev.get("status") or {}).get("started"):
        return []
    rows = []
    for odd_id, o in (ev.get("odds") or {}).items():
        if o.get("started") or o.get("ended") or o.get("cancelled"):
            continue
        meta = parse_odd_id(odd_id)
        fair_odds, fair_line = num(o.get("fairOdds")), _line(o, "fair")
        base = {
            "event_id": ev["eventID"],
            "odd_id": odd_id,
            **meta,
            "fair_odds": fair_odds,
            "fair_line": fair_line,
            "snapshot_ts": snapshot_ts,
        }
        if num(o.get("bookOdds")) is not None:
            rows.append({**base, "bookmaker": "consensus", "odds": num(o.get("bookOdds")), "line": _line(o, "book")})
        for book, b in (o.get("byBookmaker") or {}).items():
            if b.get("available") is False or num(b.get("odds")) is None:
                continue
            rows.append({**base, "bookmaker": book, "odds": num(b.get("odds")), "line": _book_line(b)})
    return rows


def close_reliable(ev: dict) -> bool:
    """True when the event's open/close fields are real pre-tip prices: it is on or after CLOSE_RELIABLE_SINCE and
    at least one book reports its own openOdds/closeOdds. (In the first half of January 2026 games came back with
    consensus "close" fields but no per-book open/close, and those consensus values were the final in-game line.)"""
    if starts_at(ev) < datetime.fromisoformat(CLOSE_RELIABLE_SINCE).replace(tzinfo=UTC):
        return False
    books = (b for o in (ev.get("odds") or {}).values() for b in (o.get("byBookmaker") or {}).values())
    return any("closeOdds" in b or "openOdds" in b for b in books)


def closing_rows(ev: dict) -> list[dict]:
    """Open/close per book (needs includeOpenCloseOdds=true) and consensus ('consensus' = with vig,
    'consensus_fair' = vig removed). Empty for games before CLOSE_RELIABLE_SINCE (see module docstring)."""
    if not close_reliable(ev):
        return []
    rows = []
    for odd_id, o in (ev.get("odds") or {}).items():
        meta = parse_odd_id(odd_id)
        base = {"event_id": ev["eventID"], "odd_id": odd_id, **meta}
        for book, pre in (("consensus", "Book"), ("consensus_fair", "Fair")):
            oo, co = num(o.get(f"open{pre}Odds")), num(o.get(f"close{pre}Odds"))
            if oo is None and co is None:
                continue
            rows.append(
                {
                    **base,
                    "bookmaker": book,
                    "open_odds": oo,
                    "open_line": _line(o, f"open{pre}"),
                    "close_odds": co,
                    "close_line": _line(o, f"close{pre}"),
                }
            )
        for book, b in (o.get("byBookmaker") or {}).items():
            oo, co = num(b.get("openOdds")), num(b.get("closeOdds"))
            if oo is None and co is None:
                continue
            rows.append(
                {
                    **base,
                    "bookmaker": book,
                    "open_odds": oo,
                    "open_line": _book_line(b, "open"),
                    "close_odds": co,
                    "close_line": _book_line(b, "close"),
                }
            )
    return rows


STAT_MAP = {  # results field -> player_game_stats column
    "points": "pts",
    "rebounds": "reb",
    "offensiveRebounds": "oreb",
    "defensiveRebounds": "dreb",
    "assists": "ast",
    "fieldGoalsMade": "fgm",
    "fieldGoalsAttempted": "fga",
    "threePointersMade": "fg3m",
    "threePointersAttempted": "fg3a",
    "freeThrowsMade": "ftm",
    "freeThrowsAttempted": "fta",
    "turnovers": "tov",
    "steals": "stl",
    "blocks": "blk",
    "fouls": "pf",
    "plusMinus": "plus_minus",
}


def player_stat_rows(ev: dict) -> list[dict]:
    """Box-score rows (one per player who has stats) from results.game, keyed like the nba_api rows."""
    res = (ev.get("results") or {}).get("game") or {}
    if not res:
        return []
    e = event_row(ev)
    teams = {
        ev["teams"]["home"]["teamID"]: ("home", e["home_abbr"], e["away_abbr"]),
        ev["teams"]["away"]["teamID"]: ("away", e["away_abbr"], e["home_abbr"]),
    }
    players = ev.get("players") or {}
    rows = []
    for pid, st in res.items():
        if not is_player(pid):
            continue
        side, team, opp = teams.get((players.get(pid) or {}).get("teamID"), (None, None, None))
        mins = num(st.get("minutesPlayed"))
        if mins is None and num(st.get("secondsPlayed")) is not None:
            mins = num(st["secondsPlayed"]) / 60
        row = {
            "source": "sgo",
            "game_key": e["game_key"],
            "event_id": e["event_id"],
            "season": e["season"],
            "game_date": e["starts_at"].astimezone(ET).date(),
            "sgo_player_id": pid,
            "nba_player_id": None,
            "player_name": (players.get(pid) or {}).get("name"),
            "team": team,
            "opp": opp,
            "home": side == "home" if side else None,
            "minutes": mins,
        }
        row.update({col: num(st.get(k)) for k, col in STAT_MAP.items()})
        rows.append(row)
    return rows


def grade(
    bet_type: str,
    side: str,
    entity: str,
    score: float | None,
    line: float | None,
    home_pts: float | None = None,
    away_pts: float | None = None,
) -> str | None:
    """'win' / 'loss' / 'push' for one side of a market, or None if it can't be graded.

    ou: score vs line. yn: yes wins if score > 0. ml / sp: ``score`` is the team's points; the opponent's come
    from the home/away totals (sp line is from the bet side's view, e.g. +3.5)."""
    if score is None:
        return None
    if bet_type == "ou":
        if line is None:
            return None
        d = score - line if side == "over" else line - score
    elif bet_type == "yn":
        d = (score > 0) - 0.5 if side == "yes" else 0.5 - (score > 0)
    elif bet_type in ("ml", "sp"):
        if home_pts is None or away_pts is None or side not in ("home", "away"):
            return None
        mine, theirs = (home_pts, away_pts) if side == "home" else (away_pts, home_pts)
        d = mine - theirs + ((line or 0.0) if bet_type == "sp" else 0.0)
    else:
        return None
    return "win" if d > 0 else "loss" if d < 0 else "push"


def played(stats: dict | None) -> bool:
    """Did the player take the floor (box-score minutes or seconds above zero)?"""
    if not stats:
        return False
    m = num(stats.get("minutesPlayed"))
    if m is None and num(stats.get("secondsPlayed")) is not None:
        m = num(stats["secondsPlayed"]) / 60
    return bool(m and m > 0)


def result_rows(ev: dict) -> list[dict]:
    """Settled score of every scored market, graded at the consensus closing line when that line is reliable.
    Player props on players who didn't play are 'void' (SGO scores them 0; books refund them)."""
    if not (ev.get("status") or {}).get("finalized"):
        return []
    e = event_row(ev)
    reliable = close_reliable(ev)
    box = (ev.get("results") or {}).get("game") or {}
    rows = []
    for odd_id, o in (ev.get("odds") or {}).items():
        score = num(o.get("score"))
        if score is None:
            continue
        meta = parse_odd_id(odd_id)
        close_line = _line(o, "closeBook") if reliable else None
        if is_player(meta["entity"]) and not played(box.get(meta["entity"])):
            rows.append({"event_id": ev["eventID"], "odd_id": odd_id, **meta, "score": score,
                         "close_line": close_line, "outcome_at_close": "void"})  # fmt: skip
            continue
        rows.append(
            {
                "event_id": ev["eventID"],
                "odd_id": odd_id,
                **meta,
                "score": score,
                "close_line": close_line,
                "outcome_at_close": grade(
                    meta["bet_type"], meta["side"], meta["entity"], score, close_line, e["home_score"], e["away_score"]
                )
                if reliable or meta["bet_type"] in ("ml", "yn")
                else None,
            }
        )
    return rows
