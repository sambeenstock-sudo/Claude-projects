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


def _code_stamp() -> str:
    """Changes whenever any source file in the package changes (e.g. after a git pull)."""
    pkg = Path(__file__).resolve().parents[1]
    return str(max(f.stat().st_mtime_ns for f in pkg.rglob("*.py")))


def cached_pickle(name: str, key: object, loader: Callable[[], object]) -> object:
    """Keep ``loader()``'s result on disk while ``key`` and the code are unchanged.

    Used for fitted models, so restarting the app doesn't refit them until new results arrive.
    """
    tag = hashlib.sha1(repr((key, _code_stamp())).encode()).hexdigest()[:12]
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
