"""Data loading: live nflverse fetch with an on-disk cache fallback, plus seeded CSVs.

Everything here is pure pandas (no Streamlit) so it can be tested and reused.
The Streamlit layer wraps these loaders in ``st.cache_data``.
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import pandas as pd
import requests

SEASON = 2026          # season whose standings drive the order
DRAFT_YEAR = 2027      # draft being simulated
FUTURE_YEARS = (2028, 2029)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = DATA / "cache"
BOARDS = DATA / "boards"

NFLVERSE = "https://github.com/nflverse/nflverse-data/releases/download"
URLS = {
    "games": f"{NFLVERSE}/schedules/games.csv",
    "roster": f"{NFLVERSE}/rosters/roster_{SEASON}.csv",
    "depth": f"{NFLVERSE}/depth_charts/depth_charts_{SEASON}.csv",
    "snaps": [f"{NFLVERSE}/snap_counts/snap_counts_{y}.csv" for y in (SEASON - 1, SEASON)],
    "stats": [f"{NFLVERSE}/stats_player/stats_player_reg_{y}.csv" for y in (SEASON - 1, SEASON)],
}

# Older/alternate abbreviations -> the nflverse ones used throughout the app.
TEAM_ALIASES = {"LAR": "LA", "OAK": "LV", "SD": "LAC", "STL": "LA", "WSH": "WAS", "JAC": "JAX"}


def norm_team(t: str) -> str:
    return TEAM_ALIASES.get(t, t)


def _fetch(url: str, timeout: int = 60) -> bytes:
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    return resp.content


def _load(name: str, slim, refresh: bool = True) -> tuple[pd.DataFrame, str]:
    """Fetch ``name`` live, slim it down, cache it. Fall back to the cache on failure.

    Returns (frame, status) where status is "live" or "cache".
    """
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{name}.csv"
    if refresh:
        try:
            urls = URLS[name] if isinstance(URLS[name], list) else [URLS[name]]
            raw = pd.concat([pd.read_csv(io.BytesIO(_fetch(u)), low_memory=False) for u in urls],
                            ignore_index=True)
            df = slim(raw)
            df.to_csv(path, index=False)
            return df, "live"
        except Exception:  # network down, schema drift, etc. -> cached copy
            pass
    if path.exists():
        return pd.read_csv(path, low_memory=False), "cache"
    raise RuntimeError(f"No live data and no cache for {name}")


def _slim_games(df: pd.DataFrame) -> pd.DataFrame:
    df = df[(df["season"] == SEASON) & (df["game_type"] == "REG")]
    cols = ["game_id", "season", "week", "gameday", "away_team", "away_score", "home_team", "home_score"]
    return df[cols].reset_index(drop=True)


def _slim_roster(df: pd.DataFrame) -> pd.DataFrame:
    # each player's most recent weekly row (teams on bye are missing from the latest week)
    df = df.sort_values("week").drop_duplicates("gsis_id", keep="last")
    cols = ["team", "position", "depth_chart_position", "status", "full_name", "birth_date",
            "college", "gsis_id", "pfr_id", "years_exp", "entry_year", "rookie_year", "draft_club",
            "draft_number", "headshot_url"]
    return df[[c for c in cols if c in df.columns]].reset_index(drop=True)


def _slim_depth(df: pd.DataFrame) -> pd.DataFrame:
    # Keep only each team's latest snapshot.
    latest = df.groupby("team")["dt"].transform("max")
    df = df[df["dt"] == latest]
    cols = ["dt", "team", "player_name", "gsis_id", "pos_grp", "pos_abb", "pos_slot", "pos_rank"]
    return df[cols].reset_index(drop=True)


def _slim_snaps(df: pd.DataFrame) -> pd.DataFrame:
    df = df[df["game_type"] == "REG"]
    cols = ["season", "week", "pfr_player_id", "team", "offense_pct", "defense_pct"]
    return df[cols].reset_index(drop=True)


def _slim_stats(df: pd.DataFrame) -> pd.DataFrame:
    df = df[df["position"] == "QB"]
    cols = ["player_id", "season", "games", "attempts", "carries", "sacks_suffered", "passing_epa", "rushing_epa"]
    return df[cols].reset_index(drop=True)


def load_snaps(refresh: bool = True):
    return _load("snaps", _slim_snaps, refresh)


def load_qb_stats(refresh: bool = True):
    return _load("stats", _slim_stats, refresh)


def load_games(refresh: bool = True):
    df, status = _load("games", _slim_games, refresh)
    for c in ("away_team", "home_team"):
        df[c] = df[c].map(norm_team)
    return df, status


def load_roster(refresh: bool = True):
    df, status = _load("roster", _slim_roster, refresh)
    df["team"] = df["team"].map(norm_team)
    return df, status


def load_depth(refresh: bool = True):
    df, status = _load("depth", _slim_depth, refresh)
    df["team"] = df["team"].map(norm_team)
    return df, status


# ----------------------------------------------------------------------------- seeded CSVs

def load_team_meta() -> pd.DataFrame:
    return pd.read_csv(DATA / "team_meta.csv")


def load_positional_value() -> dict[str, float]:
    return json.loads((DATA / "positional_value.json").read_text())


def load_pick_trades() -> pd.DataFrame:
    df = pd.read_csv(DATA / "pick_trades.csv", dtype=str).fillna("")
    df["year"] = df["year"].astype(int)
    df["round"] = df["round"].astype(int)
    return df


def load_comp_picks() -> pd.DataFrame:
    return pd.read_csv(DATA / "comp_picks_2027.csv")


def load_expiring() -> pd.DataFrame:
    return pd.read_csv(DATA / "expiring_contracts_2026.csv")


def combine_boards(boards: dict[str, pd.DataFrame], missing_penalty: int = 25) -> pd.DataFrame:
    """Average several big boards into one consensus board.

    Each board needs ``rank,name,pos,school``. A player missing from a board is
    assigned that board's length + ``missing_penalty``. Players are matched on a
    normalized name. Ties break on how many boards list the player.
    """
    def key(n: str) -> str:
        return "".join(ch for ch in str(n).lower() if ch.isalnum()).replace("jr", "").replace("iii", "").replace("ii", "")

    info: dict[str, dict] = {}
    ranks: dict[str, dict[str, float]] = {}
    for src, b in boards.items():
        b = b.dropna(subset=["name"])
        for _, r in b.iterrows():
            k = key(r["name"])
            info.setdefault(k, {"name": r["name"], "pos": r["pos"], "school": r["school"]})
            ranks.setdefault(k, {})[src] = float(r["rank"])
    sizes = {src: len(b) for src, b in boards.items()}
    rows = []
    for k, per in ranks.items():
        vals = [per.get(src, sizes[src] + missing_penalty) for src in boards]
        rows.append({**info[k], "avg_rank": sum(vals) / len(vals), "n_boards": len(per),
                     **{f"rank_{src}": per.get(src) for src in boards}})
    out = pd.DataFrame(rows).sort_values(["avg_rank", "n_boards"], ascending=[True, False])
    out.insert(0, "rank", range(1, len(out) + 1))
    return out.reset_index(drop=True)


# Board school names that differ from the CFBD-style names in school_logos.csv
SCHOOL_ALIASES = {"Miami (FL)": "Miami", "Miami FL": "Miami", "Mississippi": "Ole Miss", "Pitt": "Pittsburgh",
                  "USF": "South Florida", "Southern California": "USC", "Louisiana State": "LSU",
                  "Texas Christian": "TCU", "Southern Methodist": "SMU", "UCF": "UCF", "Central Florida": "UCF",
                  "NC State": "NC State", "North Carolina State": "NC State", "Miami (OH)": "Miami (OH)"}


def load_school_logos() -> dict[str, str]:
    """School name -> ESPN logo URL (all FBS programs)."""
    df = pd.read_csv(DATA / "school_logos.csv")
    logos = dict(zip(df["school"], df["logo"]))
    for alias, canon in SCHOOL_ALIASES.items():
        if canon in logos:
            logos.setdefault(alias, logos[canon])
    return logos


def load_big_board() -> pd.DataFrame:
    """Combine every CSV in data/boards/ into the consensus board used by the sim."""
    boards = {p.stem: pd.read_csv(p) for p in sorted(BOARDS.glob("*.csv"))}
    if not boards:
        raise RuntimeError("No big boards found in data/boards/")
    board = combine_boards(boards)
    board["pos"] = board["pos"].str.upper().replace({"DL": "IDL", "DT": "IDL", "OL": "IOL", "G": "IOL",
                                                     "C": "IOL", "T": "OT", "DE": "EDGE", "OLB": "EDGE",
                                                     "ILB": "LB", "DB": "CB", "FS": "S", "SS": "S"})
    board["pid"] = board["rank"].map(lambda r: f"P{r:03d}")
    logos = load_school_logos()
    board["logo"] = board["school"].map(logos)
    return board
