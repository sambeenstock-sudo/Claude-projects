import json
from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"


def load(name: str) -> list[dict]:
    return json.loads((FIX / f"{name}.json").read_text())["data"]


@pytest.fixture
def upcoming():
    return load("sgo_upcoming")[0]


@pytest.fixture
def final_2026():
    return load("sgo_final_2026")[0]


@pytest.fixture
def final_2025():
    return load("sgo_final_2025")[0]


@pytest.fixture
def tmp_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("NBABET_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SPORTSGAMEODDS_API_KEY", "test-key")
    monkeypatch.setenv("NBABET_MIN_INTERVAL", "0")
    from nbabet.config import settings

    return settings()
