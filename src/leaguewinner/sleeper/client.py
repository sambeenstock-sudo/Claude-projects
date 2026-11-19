"""Read-only client for Sleeper's public API (https://docs.sleeper.com). No login needed.

Responses are cached under data/raw/sleeper/. League data refreshes after ``ttl_hours``; the
~5 MB players database refreshes daily. ``offline_dir`` serves recorded JSON instead of the
network (tests and demos).
"""
from __future__ import annotations

import json
from pathlib import Path

from leaguewinner.data.download import cached_download, raw_path

BASE = "https://api.sleeper.app/v1"


def _fname(path: str) -> str:
    return path.strip("/").replace("/", "__").replace("?", "_").replace("&", "_").replace("=", "-") + ".json"


class SleeperClient:
    def __init__(self, ttl_hours: float = 1.0, offline_dir: Path | None = None):
        self.ttl_hours = ttl_hours
        self.offline_dir = Path(offline_dir) if offline_dir else None

    def get(self, path: str, ttl_hours: float | None = None):
        if self.offline_dir is not None:
            f = self.offline_dir / _fname(path)
            return json.loads(f.read_text()) if f.exists() else None
        dest = raw_path("sleeper", _fname(path))
        cached_download(BASE + path, dest, max_age_hours=ttl_hours or self.ttl_hours)
        return json.loads(dest.read_text())

    # convenience endpoints
    def user(self, username: str):
        return self.get(f"/user/{username}")

    def leagues(self, user_id: str, season: int):
        return self.get(f"/user/{user_id}/leagues/nfl/{season}") or []

    def league(self, league_id: str):
        return self.get(f"/league/{league_id}")

    def rosters(self, league_id: str):
        return self.get(f"/league/{league_id}/rosters") or []

    def users(self, league_id: str):
        return self.get(f"/league/{league_id}/users") or []

    def traded_picks(self, league_id: str):
        return self.get(f"/league/{league_id}/traded_picks") or []

    def state(self):
        return self.get("/state/nfl")

    def players(self):
        return self.get("/players/nfl", ttl_hours=24) or {}

    def trending_adds(self, hours: int = 48, limit: int = 50):
        return self.get(f"/players/nfl/trending/add?lookback_hours={hours}&limit={limit}") or []
