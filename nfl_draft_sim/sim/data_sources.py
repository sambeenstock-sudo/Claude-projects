"""Data loading: live nflverse fetch with an on-disk cache fallback, plus seeded CSVs.

Everything here is pure pandas (no Streamlit) so it can be tested and reused.
The Streamlit layer wraps these loaders in ``st.cache_data``.
"""
from __future__ import annotations

import io
import json
import re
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


def load_qb_overrides() -> pd.DataFrame:
    """Manual QB-situation overrides (team,status,note); status: franchise|young|bridge|open."""
    path = DATA / "qb_situations.csv"
    return pd.read_csv(path, dtype=str).fillna("") if path.exists() else pd.DataFrame(columns=["team", "status", "note"])


def load_expiring() -> pd.DataFrame:
    return pd.read_csv(DATA / "expiring_contracts_2026.csv")


POSITIONS = {"QB", "RB", "WR", "TE", "OT", "IOL", "EDGE", "IDL", "LB", "CB", "S", "K", "P",
             "T", "OL", "G", "C", "DE", "DL", "DT", "NT", "ILB", "OLB", "MLB", "DB", "FS", "SS", "SAF", "HB", "FB", "ATH"}
POS_MAP = {"DL": "IDL", "DT": "IDL", "NT": "IDL", "OL": "IOL", "G": "IOL", "C": "IOL", "T": "OT", "DE": "EDGE",
           "OLB": "EDGE", "ILB": "LB", "MLB": "LB", "DB": "CB", "FS": "S", "SS": "S", "SAF": "S", "HB": "RB",
           "FB": "RB", "ATH": "WR"}


def board_key(n: str) -> str:
    n = str(n).lower()
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", n)
    return re.sub(r"[^a-z0-9]", "", n)


def load_board_weights() -> dict[str, float]:
    path = BOARDS / "weights.json"
    return json.loads(path.read_text()) if path.exists() else {}


def combine_boards(boards: dict[str, pd.DataFrame], missing_penalty: int = 1,
                   weights: dict[str, float] | None = None) -> pd.DataFrame:
    """Weighted average of several big boards into one consensus board.

    Each board needs ``rank,name,pos,school``. Players are matched on a normalized
    name. A player missing from a board is treated as ranked just past that board's
    end (``len + missing_penalty``), but never better than his average elsewhere, so
    a partial top-25 list neither buries the players it left off nor pulls up players
    it simply didn't cover. Each
    board's weight comes from ``weights`` (default 1). The output includes each
    player's best/worst rank across boards and the spread, which the CPU uses for
    team-to-team disagreement.
    """
    weights = weights or {}
    info: dict[str, dict] = {}
    ranks: dict[str, dict[str, float]] = {}
    for src, b in boards.items():
        b = b.dropna(subset=["name"])
        for _, r in b.iterrows():
            k = board_key(r["name"])
            if k not in info or (str(info[k].get("source")) == "filler" and r.get("source") != "filler"):
                info[k] = {"name": r["name"], "pos": r["pos"], "school": r["school"],
                           "source": r.get("source", src)}
            ranks.setdefault(k, {})[src] = float(r["rank"])
    sizes = {src: len(b) for src, b in boards.items()}
    rows = []
    for k, per in ranks.items():
        listed_avg = sum(per.values()) / len(per)
        num = den = 0.0
        for src in boards:
            w = float(weights.get(src, 1.0))
            v = per.get(src, max(sizes[src] + missing_penalty, listed_avg))
            num += w * v
            den += w
        vals = list(per.values())
        rows.append({**info[k], "avg_rank": num / den, "n_boards": len(per), "best": min(vals), "worst": max(vals),
                     "spread": float(pd.Series(vals).std()) if len(vals) > 1 else float("nan"),
                     **{f"rank_{src}": per.get(src) for src in boards}})
    out = pd.DataFrame(rows).sort_values(["avg_rank", "n_boards"], ascending=[True, False])
    out.insert(0, "rank", range(1, len(out) + 1))
    return out.reset_index(drop=True)


_RANK_RE = re.compile(r"^\s*#?(\d{1,3})[.):\-\s]+")


def parse_board_text(text: str) -> pd.DataFrame:
    """Parse a big board pasted from almost any site.

    Handles lines like ``1. Jeremiah Smith, WR, Ohio State``, ``1 Jeremiah Smith WR Ohio State``,
    ``Jeremiah Smith | WR | Ohio State`` or tab-separated table rows. Lines without a
    recognizable position are skipped. Ranks come from leading numbers or line order.
    """
    rows = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _RANK_RE.match(line)
        rank = int(m.group(1)) if m else None
        if m:
            line = line[m.end():]
        parts = [p.strip() for p in re.split(r"\s*[,|\t]\s*|\s+-\s+|\s+[–—]\s+", line) if p.strip()]
        tokens = parts
        pos_i = next((i for i, t in enumerate(tokens) if t.upper().strip(".") in POSITIONS), None)
        if pos_i is not None and pos_i > 0:
            name, pos, school = " ".join(tokens[:pos_i]), tokens[pos_i], " ".join(tokens[pos_i + 1:])
        else:
            words = line.replace(",", " ").split()
            wi = next((i for i, t in enumerate(words) if t.upper().strip(".") in POSITIONS and i > 0), None)
            if wi is None:
                continue
            name, pos, school = " ".join(words[:wi]), words[wi], " ".join(words[wi + 1:])
        pos = pos.upper().strip(".")
        rows.append({"rank": rank, "name": name.strip(), "pos": POS_MAP.get(pos, pos),
                     "school": SCHOOL_ALIASES.get(school.strip(), school.strip()) or "Unknown"})
    df = pd.DataFrame(rows, columns=["rank", "name", "pos", "school"])
    if len(df):
        if df["rank"].isna().any() or df["rank"].duplicated().any():
            df["rank"] = range(1, len(df) + 1)
        df = df.sort_values("rank").reset_index(drop=True)
        df["rank"] = df["rank"].astype(int)
    return df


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
    board = combine_boards(boards, weights=load_board_weights())
    board["pos"] = board["pos"].str.upper().replace(POS_MAP)
    board["filler"] = board["source"].astype(str).eq("filler")
    board["pid"] = board["rank"].map(lambda r: f"P{r:03d}")
    logos = load_school_logos()
    board["logo"] = board["school"].map(logos)
    return board
