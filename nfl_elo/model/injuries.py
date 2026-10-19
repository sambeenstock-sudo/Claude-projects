"""Missing key players -> Elo penalties.

Key players are identified from recent snap shares; each missing player costs a
position-dependent number of Elo points scaled by snap share and injury status. Totals are
capped per position unit (so five injured corners don't sink a team) and overall.
QB injuries are handled separately in the engine, using QB value ratings.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from ..config import UNIT_OF_POSITION, ModelConfig

OVERRIDES_PATH = Path(__file__).resolve().parents[2] / "data" / "overrides.json"
_SUFFIX = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b")


def norm_name(name: str | None) -> str:
    s = (name or "").lower().replace(".", "").replace("'", "").replace("-", " ")
    s = _SUFFIX.sub("", s)
    return " ".join(s.split())


def key_players(snaps: pd.DataFrame, season: int, before_week: int | None = None,
                window: int = 4) -> pd.DataFrame:
    """Recent snap share per player for each team.

    Uses the team's last ``window`` games this season (before ``before_week``); if the team
    has none yet, falls back to the end of last season. A player must have appeared in at
    least half the window so that long-term absences (which Elo already reflects) fade out.
    Vectorized over teams: the injury history calls this for every week since 2016.
    """
    s = snaps[snaps["game_type"] == "REG"] if "game_type" in snaps else snaps
    cur = s[s["season"] == season]
    if before_week is not None:
        cur = cur[cur["week"] < before_week]
    prev = s[(s["season"] == season - 1) & ~s["team"].isin(set(cur["team"]))]
    t = pd.concat([cur, prev])
    if t.empty:
        return pd.DataFrame(columns=["player", "position", "share", "games", "team", "name_key"])
    tw = t[["team", "season", "week"]].drop_duplicates()
    tw = tw[tw.groupby("team")["week"].rank(method="first", ascending=False) <= window]
    n_weeks = tw.groupby("team").size()
    t = t.merge(tw, on=["team", "season", "week"])
    t = t.assign(share=t[["offense_pct", "defense_pct"]].max(axis=1))
    g = t.groupby(["team", "player", "position"], as_index=False).agg(share=("share", "mean"),
                                                                       games=("week", "nunique"))
    g = g[g["games"] >= (g["team"].map(n_weeks) // 2).clip(lower=1)]
    g = g[["player", "position", "share", "games", "team"]].reset_index(drop=True)
    names = g["player"].unique()
    g["name_key"] = g["player"].map(dict(zip(names, map(norm_name, names))))
    return g


def load_overrides(path: Path = OVERRIDES_PATH) -> list[dict]:
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return []


def save_overrides(overrides: list[dict], path: Path = OVERRIDES_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(overrides, indent=2))


def apply_overrides(auto: pd.DataFrame, overrides: list[dict]) -> pd.DataFrame:
    """Manual entries replace auto entries for the same player; status 'Active' removes them."""
    cols = ["team", "player", "position", "status", "detail", "source"]
    df = auto.reindex(columns=cols).copy()
    df["name_key"] = df["player"].map(norm_name)
    for o in overrides:
        k = norm_name(o.get("player"))
        df = df[~((df["team"] == o.get("team")) & (df["name_key"] == k))]
        if (o.get("status") or "").lower() != "active":
            df = pd.concat([df, pd.DataFrame([{
                "team": o.get("team"), "player": o.get("player"), "position": o.get("position"),
                "status": o.get("status"), "detail": o.get("detail", "manual"),
                "source": "Manual", "name_key": k,
            }])], ignore_index=True)
    return df.reset_index(drop=True)


def injury_penalties(injuries: pd.DataFrame, keys: pd.DataFrame, cfg: ModelConfig,
                     exclude_qb: bool = True) -> tuple[dict[str, float], pd.DataFrame]:
    """Per-team non-QB injury penalty (positive number = Elo lost) and per-player detail."""
    if injuries is None or injuries.empty:
        return {}, pd.DataFrame()
    inj = injuries.copy()
    if "name_key" not in inj:
        inj["name_key"] = inj["player"].map(norm_name)
    inj["mult"] = inj["status"].map(cfg.status_mult)
    inj = inj[inj["mult"] > 0]
    k = keys[["team", "name_key", "share", "position"]].rename(columns={"position": "snap_pos"})
    inj = inj.merge(k, on=["team", "name_key"], how="left")

    manual = inj["source"].eq("Manual")
    inj["pos"] = inj["snap_pos"].fillna(inj["position"]).fillna("").str.upper()
    inj.loc[manual & inj["share"].isna(), "share"] = 0.85  # user says he matters
    inj["share"] = inj["share"].fillna(0.0)
    inj = inj[(inj["share"] >= cfg.key_snap_share) | manual]
    if exclude_qb:
        inj = inj[inj["pos"] != "QB"]

    inj["weight"] = inj["pos"].map(cfg.position_weights).fillna(2.0)
    inj["raw"] = inj["weight"] * (inj["share"] / 0.85).clip(upper=1.0) * inj["mult"]
    inj["unit"] = inj["pos"].map(UNIT_OF_POSITION).fillna("OTHER")

    # Same order as the backtest (injury_history.py): cap each unit's raw penalty, then apply the
    # fitted unit multipliers and overall scale, then the team cap.
    totals: dict[str, float] = {}
    for team, t in inj.groupby("team"):
        total = 0.0
        for unit, u in t.groupby("unit"):
            total += min(u["raw"].sum(), cfg.unit_caps.get(unit, 10.0)) * cfg.injury_unit_mult.get(unit, 1.0)
        totals[team] = min(total * cfg.injury_scale, cfg.non_qb_injury_cap)
    inj["raw"] = inj["raw"] * cfg.injury_scale  # per-player detail shown in Elo points
    detail = inj[["team", "player", "pos", "status", "share", "mult", "raw", "unit", "source"]]
    return totals, detail.rename(columns={"raw": "elo_penalty"}).sort_values(
        ["team", "elo_penalty"], ascending=[True, False])
