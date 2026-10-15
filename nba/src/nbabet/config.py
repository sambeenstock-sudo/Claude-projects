"""Settings, read from environment variables (a `.env` file next to pyproject.toml is loaded first).

SPORTSGAMEODDS_API_KEY   required for API calls (never commit it)
NBABET_DATA_DIR          where the DuckDB file, raw API cache and usage log live (default: <project>/data)
NBABET_MIN_INTERVAL      seconds between API requests (default 6.5: the free plan allows 10 per minute)
NBABET_MONTHLY_OBJECTS   monthly object allowance used for budget checks (default 2500, the free plan)
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_DIR / ".env")

API_BASE = "https://api.sportsgameodds.com/v2"
LEAGUE = "NBA"
# SportsGameOdds started saving true pre-tip open/close prices per bookmaker in January 2026. Before that, the
# open*/close* fields on finished events repeat the last in-game price, so they must never be used as closing lines.
CLOSE_RELIABLE_SINCE = "2026-01-01"


@dataclass(frozen=True)
class Settings:
    api_key: str | None = field(default_factory=lambda: os.environ.get("SPORTSGAMEODDS_API_KEY") or None)
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("NBABET_DATA_DIR", PROJECT_DIR / "data")))
    min_interval: float = field(default_factory=lambda: float(os.environ.get("NBABET_MIN_INTERVAL", "6.5")))
    monthly_objects: int = field(default_factory=lambda: int(os.environ.get("NBABET_MONTHLY_OBJECTS", "2500")))

    @property
    def db_path(self) -> Path:
        return self.data_dir / "nbabet.duckdb"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def usage_log(self) -> Path:
        return self.data_dir / "usage_log.jsonl"

    @property
    def overrides_path(self) -> Path:
        return PROJECT_DIR / "config" / "player_id_overrides.csv"

    @property
    def reports_dir(self) -> Path:
        return PROJECT_DIR / "reports"


def settings() -> Settings:
    return Settings()
