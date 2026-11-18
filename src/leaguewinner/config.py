"""Project-wide constants and paths."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
REPORTS_DIR = ROOT / "reports"

POSITIONS = ["QB", "RB", "WR", "TE"]

# A "league winner" finishes inside the top TOP_N at its position (season-total PPR)...
TOP_N = 12
# ...after being drafted at positional ADP rank MIN_POS_ADP_RANK or later.
MIN_POS_ADP_RANK = 24
# Upper bound of the evaluated universe (players drafted later than this are rarely
# rostered in 12-team leagues and FantasyPros ADP lists get sparse).
MAX_POS_ADP_RANK = 60

# The model trains on a wider band so it sees more positive examples; positional ADP rank
# is itself a feature, so it can learn that later picks hit less often.
TRAIN_MIN_POS_ADP_RANK = 13
TRAIN_MAX_POS_ADP_RANK = 72

import os

# ADP source: "fantasypros" (default; consensus overall ADP 2015-2024 mirrored on GitHub,
# pinned to a commit so the backtest is reproducible) or "ffc" (Fantasy Football Calculator
# PPR ADP 2010+, needs network access to fantasyfootballcalculator.com).
ADP_SOURCE = os.environ.get("ADP_SOURCE", "fantasypros")
ADP_YEARS = list(range(2015, 2025)) if ADP_SOURCE == "fantasypros" else list(range(2010, 2026))
ADP_URL = (
    "https://raw.githubusercontent.com/jughkoop/fantasy-football-adps/"
    "62009bf51773d37427da4e07c99d90339ff6e152/FantasyPros_{year}_Overall_ADP_Rankings.csv"
)

NFLVERSE_URL = "https://github.com/nflverse/nflverse-data/releases/download"

# First season with stats we pull (two years before the first ADP season, for lag features).
FIRST_STATS_SEASON = min(ADP_YEARS) - 2
