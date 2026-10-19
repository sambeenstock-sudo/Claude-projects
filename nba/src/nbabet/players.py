"""Map SportsGameOdds player IDs (e.g. ``CAMERON_JOHNSON_1_NBA``) to nba_api player IDs.

Order: manual override (config/player_id_overrides.csv) > unique normalized-name match > name match narrowed by the
team he played for in nba_api box scores > unique last name + first initial on that team. Anything else stays
unmatched (nba_player_id NULL, map_method 'unmatched') so it can be added to the overrides file.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .sgo.parse import norm_name


def nba_player_table() -> pd.DataFrame:
    """nba_api's bundled player list (no network)."""
    from nba_api.stats.static import players

    df = pd.DataFrame(players.get_players())
    return pd.DataFrame(
        {
            "nba_player_id": df["id"].astype("int64"),
            "full_name": df["full_name"],
            "norm_name": df["full_name"].map(norm_name),
            "is_active": df["is_active"].astype(bool),
        }
    )


def load_overrides(path: Path) -> dict[str, int]:
    if not path.exists():
        return {}
    df = pd.read_csv(path, comment="#", dtype={"sgo_player_id": str})
    return {r.sgo_player_id: int(r.nba_player_id) for r in df.itertuples() if pd.notna(r.nba_player_id)}


def map_players(
    sgo: pd.DataFrame,
    nba: pd.DataFrame,
    overrides: dict[str, int] | None = None,
    nba_teams: dict[int, set[str]] | None = None,
    sgo_team_abbr: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Return ``sgo`` with nba_player_id and map_method.

    ``sgo``: sgo_player_id, name, team_id. ``nba``: nba_player_id, full_name, norm_name, is_active.
    ``nba_teams``: nba_player_id -> team abbreviations seen in nba_api box scores. ``sgo_team_abbr``: SGO teamID ->
    abbreviation."""
    overrides = overrides or {}
    nba_teams = nba_teams or {}
    sgo_team_abbr = sgo_team_abbr or {}
    by_name = nba.groupby("norm_name")["nba_player_id"].apply(list).to_dict()
    active = set(nba.loc[nba["is_active"], "nba_player_id"])
    nba = nba.assign(last=nba["norm_name"].str.split().str[-1], initial=nba["norm_name"].str[:1])
    out_id, out_how = [], []
    for r in sgo.itertuples():
        team = sgo_team_abbr.get(getattr(r, "team_id", None))
        if r.sgo_player_id in overrides:
            out_id.append(overrides[r.sgo_player_id])
            out_how.append("override")
            continue
        n = norm_name(r.name)
        cands = by_name.get(n, [])
        if len(cands) > 1:  # same name: prefer one who played for this team, then active players
            on_team = [c for c in cands if team and team in nba_teams.get(c, set())]
            cands = on_team or [c for c in cands if c in active] or cands
        if len(cands) == 1:
            out_id.append(int(cands[0]))
            out_how.append("name" if len(by_name.get(n, [])) == 1 else "name+team")
            continue
        parts = n.split()
        if team and len(parts) >= 2:
            pool = nba[(nba["last"] == parts[-1]) & (nba["initial"] == parts[0][:1])]
            pool = [p for p in pool["nba_player_id"] if team in nba_teams.get(p, set())]
            if len(pool) == 1:
                out_id.append(int(pool[0]))
                out_how.append("initial+team")
                continue
        out_id.append(None)
        out_how.append("unmatched")
    return sgo.assign(nba_player_id=pd.array(out_id, dtype="Int64"), map_method=out_how)
