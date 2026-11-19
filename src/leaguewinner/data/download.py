"""Small cached HTTP downloader."""
from __future__ import annotations

import time
from pathlib import Path

import requests

from leaguewinner.config import RAW_DIR


def cached_download(url: str, dest: Path, retries: int = 4, max_age_hours: float | None = None) -> Path:
    """Download ``url`` to ``dest`` unless it is already cached (and, if ``max_age_hours`` is
    given, fresher than that). Returns the path."""
    if dest.exists() and dest.stat().st_size > 0:
        age_h = (time.time() - dest.stat().st_mtime) / 3600
        if max_age_hours is None or age_h < max_age_hours:
            return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, timeout=120)
            resp.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(resp.content)
            tmp.replace(dest)
            return dest
        except requests.RequestException as err:  # pragma: no cover - network
            last_err = err
            time.sleep(2**attempt)
    raise RuntimeError(f"Failed to download {url}: {last_err}")


def raw_path(*parts: str) -> Path:
    return RAW_DIR.joinpath(*parts)
