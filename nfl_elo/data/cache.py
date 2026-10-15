"""Tiny on-disk cache so nflverse / ESPN aren't hit on every app rerun."""
from __future__ import annotations

import hashlib
import json
import pickle
import time
from pathlib import Path
from typing import Callable

import pandas as pd

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache"


def _path(name: str, suffix: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    safe = hashlib.sha1(name.encode()).hexdigest()[:16] if len(name) > 60 else name
    return CACHE_DIR / f"{safe}.{suffix}"


def _fresh(p: Path, ttl_hours: float) -> bool:
    return p.exists() and (time.time() - p.stat().st_mtime) < ttl_hours * 3600


def cached_frame(name: str, ttl_hours: float, loader: Callable[[], pd.DataFrame]) -> pd.DataFrame:
    """Return a cached DataFrame, reloading it when older than ``ttl_hours``.

    If the loader fails and a stale copy exists, the stale copy is returned.
    """
    p = _path(name, "parquet")
    if _fresh(p, ttl_hours):
        return pd.read_parquet(p)
    try:
        df = loader()
    except Exception:
        if p.exists():
            return pd.read_parquet(p)
        raise
    df.to_parquet(p, index=False)
    return df


def cached_json(name: str, ttl_hours: float, loader: Callable[[], object]) -> object:
    p = _path(name, "json")
    if _fresh(p, ttl_hours):
        return json.loads(p.read_text())
    try:
        data = loader()
    except Exception:
        if p.exists():
            return json.loads(p.read_text())
        raise
    p.write_text(json.dumps(data))
    return data


def _code_stamp(code: tuple[str, ...] | None = None) -> str:
    """Changes when a relevant source file changes (e.g. after a git pull). ``code``: files or folders inside the
    nfl_elo package that the cached object depends on; None = the whole package. Uses file contents, not
    modification times, so a checkout that only touches timestamps doesn't force a refit."""
    pkg = Path(__file__).resolve().parents[1]
    paths = [pkg / c for c in code] if code else [pkg]
    files = sorted(f for p in paths for f in ([p] if p.suffix == ".py" else p.rglob("*.py")) if f.exists())
    h = hashlib.sha1()
    for f in files:
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


def cached_pickle(name: str, key: object, loader: Callable[[], object], code: tuple[str, ...] | None = None) -> object:
    """Keep ``loader()``'s result on disk while ``key`` and the relevant code (see _code_stamp) are unchanged.

    Used for fitted models, so restarting the app doesn't refit them until new results arrive.
    """
    tag = hashlib.sha1(repr((key, _code_stamp(code))).encode()).hexdigest()[:12]
    p = _path(f"{name}_{tag}", "pkl")
    if p.exists():
        try:
            return pickle.loads(p.read_bytes())
        except Exception:
            pass
    obj = loader()
    for old in CACHE_DIR.glob(f"{name}_*.pkl"):  # keep one copy per name
        old.unlink(missing_ok=True)
    p.write_bytes(pickle.dumps(obj))
    return obj


OBSOLETE = ("pstats_", "pstats2_",  # caches replaced by newer versions (pstats3_ has the extra stat columns)
            "cfb_")  # the college football feature was removed
OBSOLETE_DATA = ("cfb_snapshots.json", "cfbd_usage.json")  # data/ stores of removed features


def cleanup_obsolete() -> int:
    """Delete cache files no current code reads. Returns how many were removed."""
    n = 0
    if CACHE_DIR.exists():
        for f in CACHE_DIR.iterdir():
            if f.name.startswith(OBSOLETE):
                f.unlink(missing_ok=True)
                n += 1
    for name in OBSOLETE_DATA:
        f = CACHE_DIR.parent / name
        if f.exists():
            f.unlink()
            n += 1
    return n
