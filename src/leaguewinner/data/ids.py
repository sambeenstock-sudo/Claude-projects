"""Match ADP player names to nflverse gsis_ids."""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

SUFFIX_RE = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b")
SKILL_POSITIONS = {"QB", "RB", "WR", "TE", "FB"}


def normalize_name(name: str | None) -> str:
    if not isinstance(name, str):
        return ""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = s.replace(".", "").replace("'", "").replace("-", " ")
    s = SUFFIX_RE.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def initial_last(norm: str) -> str:
    parts = norm.split()
    if len(parts) < 2:
        return norm
    return parts[0][0] + " " + " ".join(parts[1:])


def _name_variants(row: pd.Series) -> set[str]:
    last = row.get("last_name")
    variants = {normalize_name(row.get("display_name"))}
    for first_col in ["first_name", "football_name", "common_first_name"]:
        first = row.get(first_col)
        if isinstance(first, str) and isinstance(last, str):
            variants.add(normalize_name(f"{first} {last}"))
    return {v for v in variants if v}


def _insertions(name: str, letter: str) -> list[str]:
    """Insert ``letter`` at the start of each word (and before a leading '.')."""
    out = []
    starts = [0] + [i + 1 for i, ch in enumerate(name) if ch == " "]
    for i in starts:
        out.append(name[:i] + letter + name[i:])
    return out


def build_name_index(players: pd.DataFrame) -> pd.DataFrame:
    """Long table of (name variant, gsis_id, position, active window) for skill players."""
    p = players[players["position"].isin(SKILL_POSITIONS) & players["gsis_id"].notna()].copy()
    recs = []
    for _, row in p.iterrows():
        first = row["rookie_season"] if pd.notna(row["rookie_season"]) else row["draft_year"]
        for v in _name_variants(row):
            recs.append(
                {
                    "key": v,
                    "key_initial": initial_last(v),
                    "gsis_id": row["gsis_id"],
                    "nfl_pos": "RB" if row["position"] == "FB" else row["position"],
                    "first_season": first,
                    "last_season": row["last_season"],
                }
            )
    return pd.DataFrame(recs).drop_duplicates(["key", "gsis_id"])


def match_adp_to_ids(
    adp: pd.DataFrame, players: pd.DataFrame, played: set[tuple[str, int]] | None = None
) -> pd.DataFrame:
    """Add a ``gsis_id`` column to ``adp`` (NaN when no confident match).

    Matching order: exact normalized name, then first-initial + last name. Candidates must have
    been active around the ADP season; ties prefer the listed position, then players who
    actually recorded stats in that season or the one before (``played``).
    """
    idx = build_name_index(players)
    played = played or set()
    by_key = {k: g for k, g in idx.groupby("key")}
    by_initial = {k: g for k, g in idx.groupby("key_initial")}

    def match_one(name: str, pos: str, season: int):
        norm = normalize_name(name)
        for lookup, key, m in [(by_key, norm, "exact"), (by_initial, initial_last(norm), "initial")]:
            cand = lookup.get(key)
            if cand is None:
                continue
            active = cand[
                (cand["first_season"].isna() | (cand["first_season"] <= season))
                & (cand["last_season"].isna() | (cand["last_season"] >= season - 1))
            ]
            if active.empty:
                continue
            active = active.assign(
                pos_ok=(active["nfl_pos"] == pos).astype(int),
                played=[
                    int((g, season) in played or (g, season - 1) in played)
                    for g in active["gsis_id"]
                ],
            ).sort_values(["pos_ok", "played"], ascending=False)
            top = active.iloc[0]
            # initial-based matches must be unambiguous and position-consistent
            if m == "initial" and (top["pos_ok"] == 0 or active["gsis_id"].nunique() > 1):
                continue
            return top["gsis_id"], m
        return None, None

    out = adp.copy()
    if "stray" not in out:
        out["stray"] = ""
    ids, methods = [], []
    for r in out.itertuples(index=False):
        gid, method = None, None
        if r.pos in {"QB", "RB", "WR", "TE"}:
            gid, method = match_one(r.adp_name, r.pos, r.season)
            # repair names whose capital letter was moved into another column
            for letter in (r.stray or "") if gid is None else "":
                for variant in _insertions(r.adp_name, letter):
                    gid, method = match_one(variant, r.pos, r.season)
                    if gid is not None:
                        method = "repaired"
                        break
                if gid is not None:
                    break
        ids.append(gid)
        methods.append(method)
    out["gsis_id"] = ids
    out["match_method"] = methods
    # A loose name variant can collide with a real player (e.g. a deep "John Conner" listing
    # matching James Conner). Keep only the earliest-ADP row per (season, player).
    dup = out["gsis_id"].notna() & out.sort_values("overall_rank").duplicated(
        ["season", "gsis_id"]
    ).reindex(out.index)
    out.loc[dup, ["gsis_id", "match_method"]] = None
    return out
