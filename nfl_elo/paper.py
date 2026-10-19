"""Paper record: every bet the board flags is saved automatically (the first time it is seen, at that price) and
graded like a $1 tracker bet: win/loss and closing-line value (CLV = your price vs the closing line, the earliest
sign of whether the flags are real). Stored in data/paper_bets.json; you never have to place or log anything.
"""
from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pandas as pd

from . import bets
from .snapshots import ET
from .td.odds import DATA_DIR

PATH = DATA_DIR / "paper_bets.json"


def load() -> list[dict]:
    try:
        return json.loads(PATH.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _key(b: dict) -> str:
    return f"{b['game_id']}|{b['kind']}|{b['market']}|{b.get('team') or b.get('selection')}"


def record(board: pd.DataFrame, now: datetime | None = None) -> int:
    """Save board rows not seen before (one per game, kind, market and side). Returns how many were added."""
    if board is None or board.empty:
        return 0
    now = now or datetime.now(ET)
    rows = load()
    seen = {_key(b) for b in rows}
    added = 0
    for r in board.itertuples():
        leg = r.leg or {}
        b = {**{k: v for k, v in leg.items() if k != "ctx"}, "kind": r.kind, "book": r.book, "odds": float(r.price),
             "vegas_odds": float(r.price), "model_prob": float(r.p), "stake": 1.0, "ev_at_bet": float(r.ev),
             "seen_at": now.isoformat(timespec="minutes"), "game_id": r.game_id, "market": r.market, "team": r.team}
        if pd.notna(r.line):
            b["line"] = float(r.line)
        if _key(b) in seen:
            continue
        b["id"] = f"paper_{len(rows) + 1}"
        rows.append(b)
        seen.add(_key(b))
        added += 1
    if added:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        PATH.write_text(json.dumps(rows))
    return added


def graded(schedule: pd.DataFrame) -> pd.DataFrame:
    """Every paper bet with result, profit ($1 stakes) and CLV."""
    rows = load()
    if not rows:
        return pd.DataFrame()
    return bets.enrich(rows, schedule)


def summary(g: pd.DataFrame) -> pd.DataFrame:
    """Per kind: bets, record, units won, ROI, average CLV and how often the bet beat the close."""
    if g is None or g.empty:
        return pd.DataFrame()
    out = []
    for kind, d in g.groupby("kind"):
        done = d[d["result"].isin(["win", "loss", "push"])]
        clv = d["clv_ev"].dropna()
        w, l, p = ((done["result"] == x).sum() for x in ("win", "loss", "push"))
        units = float(done["profit"].sum())
        out.append({"Signal": kind, "Flagged": len(d), "Graded": len(done),
                    "Record": f"{w}-{l}" + (f"-{p}" if p else ""), "Units": units,
                    "ROI": units / len(done) if len(done) else np.nan,
                    "Avg CLV": float(clv.mean()) if len(clv) else np.nan,
                    "Beat close": float((clv > 0).mean()) if len(clv) else np.nan})
    return pd.DataFrame(out)
