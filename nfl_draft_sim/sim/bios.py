"""Prospect bios: listed height/weight, class year and injury notes.

Two layers, merged per player:

1. ``data/prospect_bios.csv`` — hand-maintained (injury notes with severity, plus
   any measurements gathered from draft coverage). Always wins for injuries.
2. ESPN college rosters (public JSON, no key) for every school on the board, fetched
   live and cached to ``data/cache/espn_bios.csv``. Fills listed height/weight/class
   and any injury ESPN reports. Unreachable from some networks; then the cache or
   the CSV alone is used.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from .data_sources import CACHE, DATA

ESPN_ROSTER = "https://site.api.espn.com/apis/site/v2/sports/football/college-football/teams/{id}/roster"
SEVERITY_ORDER = {"": 0, "minor": 1, "moderate": 2, "major": 3}
BIO_COLS = ["height", "weight", "class_year", "injury_severity", "injury_note"]


def name_key(n: str) -> str:
    n = str(n).lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", n)
    return re.sub(r"[^a-z0-9]", "", n)


def fmt_height(inches) -> str:
    try:
        inches = int(round(float(inches)))
    except (TypeError, ValueError):
        return ""
    return f"{inches // 12}-{inches % 12}" if inches > 0 else ""


def _items(payload: dict) -> list[dict]:
    """ESPN rosters come either grouped ({athletes: [{position, items: [...]}]}) or flat."""
    out = []
    for a in payload.get("athletes", []) or []:
        if isinstance(a, dict) and "items" in a:
            out.extend(a["items"] or [])
        elif isinstance(a, dict):
            out.append(a)
    return out


def parse_espn_roster(payload: dict, school: str) -> list[dict]:
    rows = []
    for p in _items(payload):
        name = p.get("fullName") or p.get("displayName")
        if not name:
            continue
        height = fmt_height(p.get("height")) or str(p.get("displayHeight", "")).replace("' ", "-").replace('"', "")
        weight = p.get("weight")
        injury, sev = "", ""
        for inj in p.get("injuries") or []:
            status = inj.get("status") or (inj.get("type") or {}).get("description") or ""
            detail = (inj.get("details") or {}).get("type") or inj.get("shortComment") or ""
            injury = ", ".join(x for x in (status, detail) if x)
            sev = "major" if "out" in status.lower() and "season" in str(inj).lower() else "moderate"
            break
        rows.append({"school": school, "name": name, "key": name_key(name), "height": height,
                     "weight": int(weight) if isinstance(weight, (int, float)) and weight else None,
                     "class_year": (p.get("experience") or {}).get("displayValue", ""),
                     "injury_severity": sev, "injury_note": injury})
    return rows


def fetch_espn_bios(school_ids: dict[str, int], timeout: float = 6.0, workers: int = 12) -> pd.DataFrame:
    def one(item):
        school, tid = item
        try:
            r = requests.get(ESPN_ROSTER.format(id=tid), timeout=timeout)
            r.raise_for_status()
            return parse_espn_roster(r.json(), school)
        except Exception:  # noqa: BLE001 - blocked/offline/schema change: skip this school
            return []
    with ThreadPoolExecutor(workers) as ex:
        rows = [row for chunk in ex.map(one, school_ids.items()) for row in chunk]
    return pd.DataFrame(rows)


def load_bios(board: pd.DataFrame, refresh: bool = True) -> tuple[pd.DataFrame, str]:
    """Return board-aligned bios (index = board pid) and a status string."""
    seeded = pd.read_csv(DATA / "prospect_bios.csv", dtype=str).fillna("")
    seeded["key"] = seeded["name"].map(name_key)
    logos = pd.read_csv(DATA / "school_logos.csv")
    ids = dict(zip(logos["school"], logos["team_id"]))
    schools = {s: ids[s] for s in board["school"].unique() if s in ids}

    path = CACHE / "espn_bios.csv"
    espn, status = pd.DataFrame(), "seeded only"
    if refresh:
        espn = fetch_espn_bios(schools)
        if len(espn):
            espn.to_csv(path, index=False)
            status = "live"
    if espn.empty and path.exists():
        espn, status = pd.read_csv(path, dtype=str).fillna(""), "cache"

    out = pd.DataFrame(index=board["pid"], columns=BIO_COLS).fillna("")
    keys = board.set_index("pid")[["name", "school"]].copy()
    keys["key"] = keys["name"].map(name_key)
    if len(espn):
        espn = espn.fillna("")
        by_school = {(r.key, r.school): r for r in espn.itertuples()}
        by_key: dict[str, list] = {}
        for r in espn.itertuples():
            by_key.setdefault(r.key, []).append(r)
        for pid, k in keys.iterrows():
            r = by_school.get((k["key"], k["school"]))
            if r is None and len(by_key.get(k["key"], [])) == 1:  # transferred: unique name elsewhere
                r = by_key[k["key"]][0]
            if r is not None:
                for c in BIO_COLS:
                    out.at[pid, c] = str(getattr(r, c, "") or "").replace(".0", "")
    # Heights/weights carried by imported boards fill whatever is still missing.
    for f in sorted((DATA / "boards").glob("*.csv")):
        b = pd.read_csv(f, dtype=str).fillna("")
        if not {"height", "weight"} & set(b.columns):
            continue
        hw = {name_key(r["name"]): r for _, r in b.iterrows()}
        for pid, k in keys.iterrows():
            r = hw.get(k["key"])
            if r is None:
                continue
            for c in ("height", "weight"):
                if c in b.columns and r[c] and not out.at[pid, c]:
                    out.at[pid, c] = r[c]
    seed = seeded.set_index("key")
    for pid, k in keys.iterrows():
        if k["key"] in seed.index:
            s = seed.loc[k["key"]]
            for c in ("height", "weight", "class_year"):
                if s[c] and not out.at[pid, c]:
                    out.at[pid, c] = s[c]
            if s["injury_note"]:  # curated injury notes win
                out.at[pid, "injury_note"] = s["injury_note"]
                out.at[pid, "injury_severity"] = s["injury_severity"] or "moderate"
    return out, status
