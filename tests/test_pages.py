"""Every page renders without an exception (Streamlit AppTest, headless).

These need the local data cache (they read nflverse data, fitted models and stored odds from data/), so they run
only when it exists: after the app has been opened once, or with ``RUN_PAGE_TESTS=1``. Run just these with
``pytest -m pages``; plain ``pytest`` includes them when the cache is there.
"""
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HAVE_CACHE = any((ROOT / "data" / "cache").glob("schedules*")) or os.environ.get("RUN_PAGE_TESTS") == "1"
PAGES = sorted(str(p.relative_to(ROOT / "views")) for p in [*(ROOT / "views").glob("*.py"), *(ROOT / "views" / "cfb").glob("*.py")])

pytestmark = [pytest.mark.pages,
              pytest.mark.skipif(not HAVE_CACHE, reason="needs the local data cache (open the app once first)")]


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=600)
    at.switch_page(f"views/{page}")
    at.run()
    assert not at.exception, f"{page}: {[e.message for e in at.exception]}"
