"""Historical ADP loading.

Source files are FantasyPros "Overall ADP Rankings" exports. Some rows are malformed: names
containing an apostrophe (Le'Veon Bell, D'Onta Foreman) or a suffix (Todd Gurley II) were split
across several columns, shifting everything to the right. We therefore parse each row
positionally: the positional token (e.g. ``RB42``) anchors the row, the player's name is
reassembled from the cells before it, and the consensus ADP is always the last cell.

The Team/Bye columns reflect the date the files were scraped, not the draft season, so they are
ignored; a player's team comes from nflverse rosters instead.
"""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path

import numpy as np
import pandas as pd

from leaguewinner.config import ADP_URL, ADP_YEARS
from leaguewinner.data.download import cached_download, raw_path

POS_RE = re.compile(r"^(QB|RB|WR|TE|K|DST)(\d+)$")
NAME_SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "v"}


STRAY_RE = re.compile(r"^(?:\d+\s+)?([A-Z])$")


def _assemble_name(cells: list[str]) -> tuple[str, str]:
    """Rebuild a player name from the cells before the position token.

    Returns ``(name, stray_letters)``. In some files the scraper moved one capital letter of the
    name into the Team/Bye column (``"dell Beckham Jr.","O"`` or bye ``"10 S"``); those letters
    are returned so the ID matcher can try re-inserting them.
    """
    name = cells[0].strip()
    stray = ""
    for cell in cells[1:]:
        c = cell.strip()
        if not c:
            continue
        if c.startswith("'"):
            name += c  # "Le" + "'Veon Bell"
        elif c.lower() in NAME_SUFFIXES:
            name += " " + c
        elif STRAY_RE.match(c):
            stray += STRAY_RE.match(c).group(1)
        elif any(ch.islower() for ch in c):
            name += " " + c  # "Will","Tye"
        # anything else is a (stale) team abbreviation or bye week: ignore
    return name, stray


def parse_adp_text(text: str, season: int) -> pd.DataFrame:
    """Parse one FantasyPros overall-ADP CSV into a tidy frame."""
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    if header[0].strip().lower() != "rank":
        raise ValueError("Unexpected ADP header: %r" % header)
    rows = []
    for cells in reader:
        if len(cells) < 4:
            continue
        pos_idx = next(
            (i for i in range(1, len(cells)) if POS_RE.match(cells[i].strip())), None
        )
        if pos_idx is None:
            continue
        pos, pos_rank = POS_RE.match(cells[pos_idx].strip()).groups()
        try:
            adp = float(cells[-1])
        except ValueError:
            continue
        sources = []
        for c in cells[pos_idx + 1 : -1]:
            try:
                sources.append(float(c))
            except ValueError:
                pass
        name, stray = _assemble_name(cells[1:pos_idx])
        rows.append(
            {
                "season": season,
                "adp_name": name,
                "stray": stray,
                "pos": pos,
                "pos_adp_rank": int(pos_rank),
                "overall_rank": int(cells[0]),
                "adp": adp,
                "adp_std": float(np.std(sources)) if len(sources) >= 2 else np.nan,
                "adp_n_sources": len(sources),
            }
        )
    return pd.DataFrame(rows)


FFC_URL = "https://fantasyfootballcalculator.com/api/v1/adp/{fmt}?teams=12&year={year}&position=all"
FFC_POS = {"QB": "QB", "RB": "RB", "WR": "WR", "TE": "TE", "PK": "K", "DEF": "DST"}


def parse_ffc_json(payload: dict, season: int) -> pd.DataFrame:
    """Convert a Fantasy Football Calculator ADP response into the same schema as
    :func:`parse_adp_text`. (Written against FFC's documented response format; not exercised
    against the live API from this environment, where the host is blocked.)"""
    players = pd.DataFrame(payload["players"])
    df = pd.DataFrame({
        "season": season,
        "adp_name": players["name"],
        "stray": "",
        "pos": players["position"].map(FFC_POS),
        "adp": players["adp"].astype(float),
        "adp_std": players.get("stdev", pd.Series(np.nan, index=players.index)).astype(float),
        "adp_n_sources": 1,
    }).dropna(subset=["pos"])
    df = df.sort_values("adp").reset_index(drop=True)
    df["overall_rank"] = np.arange(1, len(df) + 1)
    df["pos_adp_rank"] = df.groupby("pos")["adp"].rank(method="first").astype(int)
    return df[["season", "adp_name", "stray", "pos", "pos_adp_rank", "overall_rank", "adp",
               "adp_std", "adp_n_sources"]]


def load_ffc_season(season: int, fmt: str = "ppr") -> pd.DataFrame:
    """PPR-specific ADP from Fantasy Football Calculator (2010+). Needs network access to
    fantasyfootballcalculator.com. Enable with ``ADP_SOURCE=ffc``."""
    import json

    path = raw_path("adp_ffc", f"ffc_{fmt}_{season}.json")
    cached_download(FFC_URL.format(fmt=fmt, year=season), path)
    return parse_ffc_json(json.loads(path.read_text()), season)


def adp_csv_path(season: int) -> Path:
    return raw_path("adp", f"FantasyPros_{season}_Overall_ADP_Rankings.csv")


def load_adp_season(season: int, path: Path | None = None) -> pd.DataFrame:
    """Load one season's ADP. Uses ``path`` if given, else a cached copy or downloads it."""
    if path is None:
        path = adp_csv_path(season)
        if not path.exists():
            cached_download(ADP_URL.format(year=season), path)
    return parse_adp_text(Path(path).read_text(encoding="utf-8-sig"), season)


def load_adp(seasons: list[int] | None = None) -> pd.DataFrame:
    seasons = seasons or ADP_YEARS
    return pd.concat([load_adp_season(s) for s in seasons], ignore_index=True)
