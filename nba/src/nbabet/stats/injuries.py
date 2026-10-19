"""ESPN's public NBA injury report (the same endpoint layout the NFL app reads), for the expected lineups.

Knowing who plays is the single most valuable input to the team model: with tonight's actual lineups its margin
RMSE on 2024-26 is 14.12, with the previous game's lineups 14.37 (win log loss 0.592 vs 0.605). Players listed Out,
Doubtful or suspended are taken out of the expected lineup; Day-To-Day / Questionable players stay in (they mostly
play) but are shown so they can be marked out by hand. If ESPN can't be reached the manual list is all there is.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests

from ..sgo.parse import NICKNAMES

URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"
OUT_STATUSES = {"out", "doubtful", "suspension", "suspended", "out for season", "inactive"}
COLS = ["team", "player", "status", "detail", "source"]
ESPN_ABBR = {"GS": "GSW", "NY": "NYK", "NO": "NOP", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS", "PHO": "PHX",
             "BRK": "BKN", "CHO": "CHA"}  # fmt: skip


def _team(name: str | None, abbr: str | None) -> str | None:
    if name:
        for nick, a in NICKNAMES.items():
            if str(name).endswith(nick):
                return a
    if abbr:
        return ESPN_ABBR.get(abbr, abbr)
    return None


def _get(d: dict, *keys):
    for k in keys:
        d = d.get(k) if isinstance(d, dict) else None
    return d


def parse(data: dict) -> pd.DataFrame:
    rows = []
    for block in data.get("injuries", []) or []:
        team = _team(block.get("displayName"), _get(block, "team", "abbreviation"))
        for inj in block.get("injuries", []) or []:
            ath = inj.get("athlete") or {}
            t = team or _team(_get(ath, "team", "displayName"), _get(ath, "team", "abbreviation"))
            rows.append({
                "team": t, "player": ath.get("displayName") or ath.get("fullName"),
                "status": inj.get("status") or _get(inj, "type", "description"),
                "detail": inj.get("shortComment") or _get(inj, "details", "type"), "source": "ESPN",
            })  # fmt: skip
    return pd.DataFrame(rows, columns=COLS).dropna(subset=["player"])


def fetch(timeout: float = 15.0) -> pd.DataFrame:
    r = requests.get(URL, timeout=timeout)
    r.raise_for_status()
    return parse(r.json())


def is_out(status) -> bool:
    return str(status or "").strip().lower() in OUT_STATUSES


def load(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=COLS)
    return pd.read_csv(path).reindex(columns=COLS)
