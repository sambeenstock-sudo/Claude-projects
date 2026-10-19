"""The web app's pages render on an empty install (no data, no key) without errors or network calls."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["today", "props", "games", "bets", "scorecard", "power_ratings", "season_odds", "backtest", "setup"]


@pytest.fixture
def empty_install(tmp_path, monkeypatch):
    monkeypatch.setenv("NBABET_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("SPORTSGAMEODDS_API_KEY", "")  # no key: nothing may call the API
    monkeypatch.chdir(ROOT)
    return tmp_path


@pytest.mark.parametrize("page", PAGES)
def test_pages_render_on_an_empty_install(empty_install, page):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    at.switch_page(f"views/{page}.py").run()
    assert not at.exception, at.exception
    text = " ".join(x.value for x in at.markdown) + " ".join(x.value for x in at.warning)
    if page in ("today", "props", "games", "bets", "scorecard", "power_ratings", "season_odds"):
        assert "First run" in text  # points to Setup instead of failing
    if page == "setup":
        assert any(b.label == "Set up" for b in at.button)


def test_app_navigation_loads(empty_install):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception, at.exception
