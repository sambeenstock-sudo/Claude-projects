"""Lock each game's pre-game numbers at kickoff.

Every time a week is viewed before a game kicks off, its model prediction and Vegas line are
saved to ``data/snapshots.json`` (overwriting the previous pre-game save). From kickoff on, the
saved numbers are shown and never recomputed, so in-game line moves or later model updates can't
change them.

If the app was never opened before kickoff there is no snapshot. The model then falls back to
its pre-game number (it never uses in-game scores), and the line falls back to nflverse's closing
line, never ESPN's live odds.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

SNAPSHOT_PATH = Path(__file__).resolve().parents[1] / "data" / "snapshots.json"
ET = ZoneInfo("America/New_York")

MODEL_COLS = ["home_elo", "away_elo", "home_prior_w", "away_prior_w", "adj_hfa", "adj_travel",
              "adj_rest_bye", "adj_rest_days", "adj_qb", "adj_injuries", "qb_injury_note",
              "elo_diff", "p_home", "model_margin"]
LINE_COLS = ["home_ml", "away_ml", "home_spread", "total", "line_source"]


def kickoff_times(games: pd.DataFrame) -> pd.Series:
    """Kickoff as a tz-aware ET timestamp (nflverse lists every game time in ET)."""
    t = pd.to_datetime(games["gameday"].dt.strftime("%Y-%m-%d") + " " + games["gametime"].fillna("13:00"))
    return t.dt.tz_localize(ET, ambiguous="NaT", nonexistent="shift_forward")


def settings_key(cfg_key: tuple, use_injuries: bool) -> str:
    return hashlib.sha1(repr((cfg_key, use_injuries)).encode()).hexdigest()[:12]


def load(path: Path = SNAPSHOT_PATH) -> dict:
    try:
        data = json.loads(path.read_text())
        return {"model": data.get("model", {}), "lines": data.get("lines", {})}
    except (FileNotFoundError, json.JSONDecodeError):
        return {"model": {}, "lines": {}}


def save(store: dict, path: Path = SNAPSHOT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(store, indent=1, default=str))
    tmp.replace(path)


def _clean(v):
    if isinstance(v, (np.floating, np.integer)):
        v = v.item()
    if isinstance(v, float) and np.isnan(v):
        return None
    return v


def freeze(games: pd.DataFrame, preds: pd.DataFrame, lines: pd.DataFrame, closing: pd.DataFrame,
           settings: str, now: datetime | None = None, path: Path = SNAPSHOT_PATH
           ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Save pre-kickoff numbers; replace post-kickoff numbers with the saved ones.

    ``closing`` holds nflverse-only lines, used for started games that were never snapshotted.
    Adds ``locked`` (bool) and ``locked_at`` (when the numbers were saved) to the predictions.
    """
    now = now or datetime.now(ET)
    store = load(path)
    started = dict(zip(games["game_id"], (kickoff_times(games) <= now).fillna(True)))
    preds, lines = preds.copy(), lines.copy()
    preds["locked"], preds["locked_at"] = False, None
    stamp = now.isoformat(timespec="minutes")
    changed = False

    for i, gid in preds["game_id"].items():
        mkey = f"{gid}|{settings}"
        if not started.get(gid, True):
            store["model"][mkey] = {c: _clean(preds.at[i, c]) for c in MODEL_COLS if c in preds}
            store["model"][mkey]["saved_at"] = stamp
            changed = True
            continue
        snap = store["model"].get(mkey)
        if snap:
            for c in MODEL_COLS:
                if c in snap and c in preds:
                    preds.at[i, c] = np.nan if snap[c] is None and c != "qb_injury_note" else snap[c]
            preds.at[i, "locked_at"] = snap.get("saved_at")
        preds.at[i, "locked"] = True

    close = closing.set_index("game_id")
    for i, gid in lines["game_id"].items():
        if not started.get(gid, True):
            store["lines"][gid] = {c: _clean(lines.at[i, c]) for c in LINE_COLS}
            store["lines"][gid]["saved_at"] = stamp
            changed = True
            continue
        snap = store["lines"].get(gid)
        src = snap if snap else (close.loc[gid].to_dict() if gid in close.index else {})
        for c in LINE_COLS:
            if c in src:
                lines.at[i, c] = src[c]
        if not snap and gid in close.index:
            lines.at[i, "line_source"] = "nflverse closing line"

    if changed:
        save(store, path)
    return preds, lines
