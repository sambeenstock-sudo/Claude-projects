"""Shared pieces of the web app: settings, the database connection, cached model outputs, formatting."""

from __future__ import annotations

import os
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from .. import ops
from ..config import PROJECT_DIR, Settings, settings
from ..sgo.parse import ET

MODEL_BLUE, MARKET_ORANGE = "#2a78d6", "#eb6834"
GOOD, BAD = "#1a9e5c", "#d64545"
MARKET_NAMES = {
    "ast": "Assists", "reb": "Rebounds", "ra": "Reb + Ast", "pts": "Points", "pra": "Pts + Reb + Ast",
    "pr": "Pts + Reb", "pa": "Pts + Ast", "moneyline": "Moneyline", "spread": "Spread", "total": "Total",
}  # fmt: skip
BOOKS = {
    "draftkings": "DraftKings",
    "fanduel": "FanDuel",
    "betmgm": "BetMGM",
    "caesars": "Caesars",
    "espnbet": "ESPN BET",
    "bovada": "Bovada",
    "betrivers": "BetRivers",
    "fanatics": "Fanatics",
}


def book(names: pd.Series) -> pd.Series:
    return names.astype(str).map(lambda b: BOOKS.get(b, b.title()))


DEFAULT_MARKETS = ["ast", "reb", "ra"]  # positive closing value in the backtest (see Backtest page)
ENV_PATH = PROJECT_DIR / ".env"


def cfg() -> Settings:
    return settings()


@st.cache_resource
def _base_connection(path: str):
    return ops.connect(cfg())


def con():
    """A cursor on the app's one DuckDB connection (cursors are safe to use from Streamlit's session threads)."""
    s = cfg()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    return _base_connection(str(s.db_path)).cursor()


def expected_out_path() -> Path:
    return cfg().data_dir / "expected_out.csv"


def stamp() -> tuple:
    """Changes whenever an input to the picks changes: odds, box scores, models, the expected-out list."""
    c = con()
    snap = c.execute("SELECT max(snapshot_ts), count(*) FROM odds_snapshots").fetchone()
    box = c.execute("SELECT count(*), max(tip) FROM player_game_stats").fetchone()
    files = [ops.models_dir(cfg()) / f for f in ("team.pkl", "props.pkl", "team_calibrator.pkl")]
    files.append(expected_out_path())
    mt = tuple(f.stat().st_mtime if f.exists() else 0 for f in files)
    return (str(snap[0]), snap[1], box[0], str(box[1]), mt)


@st.cache_data(show_spinner="Running the models on the latest odds (about a minute)…", max_entries=8)
def prices(date: str | None, _stamp: tuple) -> pd.DataFrame:
    from .. import picks as pk
    from ..models import props_pipeline as pp

    s = cfg()
    return pk.all_prices(con(), s, date, pp.load_expected_out(expected_out_path()))


@st.cache_data(ttl=600, show_spinner=False)
def api_usage(key_hint: str) -> dict | None:
    """Objects used / left this month (a free call), refreshed every 10 minutes."""
    try:
        return ops.usage(cfg())
    except Exception:
        return None


def clear_caches() -> None:
    prices.clear()
    api_usage.clear()


def today_et() -> str:
    return datetime.now(ET).date().isoformat()


def default_day() -> date:
    """Today (Eastern) if it has games with odds, else the next day that does, else today."""
    today = datetime.now(ET).date()
    row = (
        con()
        .execute(
            "SELECT min(substr(e.game_key, 1, 10)) FROM events e JOIN odds_snapshots s USING (event_id) "
            "WHERE substr(e.game_key, 1, 10) >= ?",
            [today.isoformat()],
        )
        .fetchone()
    )
    return date.fromisoformat(row[0]) if row and row[0] else today


def day_picker() -> str:
    return st.date_input("Games on", value=default_day(), format="MM/DD/YYYY").isoformat()


def ago(ts) -> str:
    if ts is None or pd.isna(ts):
        return "never"
    mins = (datetime.now(UTC) - pd.Timestamp(ts).tz_convert(UTC)).total_seconds() / 60
    if mins < 60:
        return f"{mins:.0f} min ago"
    if mins < 48 * 60:
        return f"{mins / 60:.1f} h ago"
    return f"{mins / 1440:.0f} days ago"


def tip_et(ts) -> pd.Series:
    t = pd.to_datetime(ts, utc=True).dt.tz_convert(ET)
    return t.dt.strftime("%a ") + t.dt.hour.mod(12).replace(0, 12).astype(str) + t.dt.strftime(":%M %p")  # Windows-safe


def american(x) -> str:
    return "" if pd.isna(x) else f"{x:+.0f}"


def setup_banner() -> bool:
    """Shows a pointer to the Setup page when the database is empty; returns True if setup is still needed."""
    if ops.needs_setup(con()):
        st.warning("First run: the database is empty. Open **Setup & data** and press **Set up** (about 5 minutes, "
                   "no API objects).", icon=":material/info:")  # fmt: skip
        try:
            st.page_link("views/setup.py", label="Go to Setup & data", icon=":material/settings:")
        except st.errors.StreamlitAPIException:  # page run on its own (tests)
            pass
        return True
    return False


def has_key() -> bool:
    return bool(os.environ.get("SPORTSGAMEODDS_API_KEY"))


def save_key(key: str) -> None:
    """Write the key to nba/.env (gitignored) and use it right away."""
    lines = ENV_PATH.read_text().splitlines() if ENV_PATH.exists() else []
    lines = [x for x in lines if not x.startswith("SPORTSGAMEODDS_API_KEY=")]
    lines.append(f"SPORTSGAMEODDS_API_KEY={key.strip()}")
    ENV_PATH.write_text("\n".join(lines) + "\n")
    os.environ["SPORTSGAMEODDS_API_KEY"] = key.strip()


@st.cache_data(show_spinner="Running the team model…", max_entries=8)
def games(date: str | None, _stamp: tuple) -> pd.DataFrame:
    from .. import picks as pk

    return pk.game_board(con(), cfg(), date)


def bet_label(side: str, line, market: str) -> str:
    if market == "moneyline":
        return f"{side.title()} ML"
    if market == "spread":
        return f"{side.title()} {line:+g}"
    return f"{side.title()} {line:g}"
