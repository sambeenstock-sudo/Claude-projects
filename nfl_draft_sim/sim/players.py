"""Roster building and heuristic player ratings / trade values.

No free source has player grades, so ratings (40-99) are a heuristic built from:
depth-chart role, draft capital, experience, and an age curve by position.
Contracts: rookie deals are derived from draft year/round; veterans are
assumed under contract through 2027 unless listed in expiring_contracts_2026.csv.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data_sources import DRAFT_YEAR, SEASON
from .trade_value import pick_value

POS_GROUPS = ["QB", "RB", "WR", "TE", "OT", "IOL", "EDGE", "IDL", "LB", "CB", "S", "K", "P"]

# depth-chart slot -> group, by defensive front
_OFF = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE", "LT": "OT", "RT": "OT",
        "LG": "IOL", "RG": "IOL", "C": "IOL", "PK": "K", "P": "P"}
_DEF_43 = {"LDE": "EDGE", "RDE": "EDGE", "LDT": "IDL", "RDT": "IDL", "NT": "IDL", "DT": "IDL",
           "WLB": "LB", "MLB": "LB", "SLB": "LB", "LILB": "LB", "RILB": "LB"}
_DEF_34 = {"LDE": "IDL", "RDE": "IDL", "NT": "IDL", "DT": "IDL", "WLB": "EDGE", "SLB": "EDGE",
           "LOLB": "EDGE", "ROLB": "EDGE", "LILB": "LB", "RILB": "LB", "MLB": "LB"}
_DB = {"LCB": "CB", "RCB": "CB", "NB": "CB", "CB": "CB", "SS": "S", "FS": "S"}
_ROSTER_POS = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE", "T": "OT", "OT": "OT",
               "G": "IOL", "C": "IOL", "OL": "IOL", "DE": "EDGE", "OLB": "EDGE", "DT": "IDL",
               "NT": "IDL", "DL": "IDL", "LB": "LB", "ILB": "LB", "MLB": "LB", "CB": "CB", "DB": "CB",
               "S": "S", "SS": "S", "FS": "S", "SAF": "S", "K": "K", "P": "P", "LS": "LS"}
PEAK_AGE = {"QB": 31, "RB": 25, "WR": 27, "TE": 27, "OT": 28, "IOL": 28, "EDGE": 27, "IDL": 27,
            "LB": 26, "CB": 26, "S": 27, "K": 32, "P": 32, "LS": 30}
# How many starters each group fields; drives needs.
STARTERS = {"QB": 1, "RB": 1, "WR": 3, "TE": 1, "OT": 2, "IOL": 3, "EDGE": 2, "IDL": 2,
            "LB": 2, "CB": 3, "S": 2}


def _depth_map(depth: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, d in depth.iterrows():
        abb, grp = str(d["pos_abb"]), str(d["pos_grp"])
        if abb in _OFF:
            g = _OFF[abb]
        elif abb in _DB:
            g = _DB[abb]
        elif "3-4" in grp:
            g = _DEF_34.get(abb)
        else:
            g = _DEF_43.get(abb)
        if g:
            rows.append({"gsis_id": d["gsis_id"], "group": g, "depth": int(d["pos_rank"])})
    m = pd.DataFrame(rows)
    if m.empty:
        return pd.DataFrame(columns=["gsis_id", "group", "depth"])
    return m.sort_values("depth").drop_duplicates("gsis_id")


def rookie_contract_end(draft_number, rookie_year) -> int | None:
    if pd.isna(draft_number) or pd.isna(rookie_year):
        return None
    end = int(rookie_year) + 3
    if draft_number <= 32:
        end += 1  # assume fifth-year option for first-rounders
    return end


def snap_shares(snaps: pd.DataFrame | None) -> pd.DataFrame:
    """Average snap share per player over games played, weighting the current season 1.5x."""
    if snaps is None or snaps.empty:
        return pd.DataFrame(columns=["pfr_id", "snap_share", "snap_games"])
    s = snaps.copy()
    s["share"] = s[["offense_pct", "defense_pct"]].max(axis=1)
    s = s[s["share"] > 0]
    s["w"] = np.where(s["season"] == SEASON, 1.5, 1.0)
    s["ws"] = s["share"] * s["w"]
    g = s.groupby("pfr_player_id").agg(ws=("ws", "sum"), w=("w", "sum"), snap_games=("share", "size"))
    g["snap_share"] = g["ws"] / g["w"]
    return g.reset_index().rename(columns={"pfr_player_id": "pfr_id"})[["pfr_id", "snap_share", "snap_games"]]


def qb_efficiency(stats: pd.DataFrame | None) -> pd.DataFrame:
    """EPA per play for QBs (pass + rush) across the last two seasons, min 150 plays."""
    if stats is None or stats.empty:
        return pd.DataFrame(columns=["gsis_id", "qb_epa"])
    s = stats.fillna(0).groupby("player_id")[["attempts", "carries", "sacks_suffered", "passing_epa",
                                               "rushing_epa"]].sum()
    plays = s["attempts"] + s["carries"] + s["sacks_suffered"]
    s = s[plays >= 150]
    out = ((s["passing_epa"] + s["rushing_epa"]) / plays[plays >= 150]).rename("qb_epa")
    return out.reset_index().rename(columns={"player_id": "gsis_id"})


def build_rosters(roster: pd.DataFrame, depth: pd.DataFrame, expiring: pd.DataFrame,
                  snaps: pd.DataFrame | None = None, qb_stats: pd.DataFrame | None = None,
                  overrides: pd.DataFrame | None = None) -> pd.DataFrame:
    r = roster[roster["status"].isin(["ACT", "RES", "INA"])].copy()
    r = r.drop_duplicates("gsis_id")
    dm = _depth_map(depth)
    r = r.merge(dm, on="gsis_id", how="left")
    if "pfr_id" in r.columns:
        r = r.merge(snap_shares(snaps), on="pfr_id", how="left")
    else:
        r["snap_share"], r["snap_games"] = np.nan, np.nan
    r = r.merge(qb_efficiency(qb_stats), on="gsis_id", how="left")
    r["group"] = r["group"].fillna(r["position"].map(_ROSTER_POS))
    r = r[r["group"].notna() & (r["group"] != "LS")]
    bd = pd.to_datetime(r["birth_date"], errors="coerce")
    r["age"] = ((pd.Timestamp(f"{DRAFT_YEAR}-04-24") - bd).dt.days / 365.25).round(1)
    r["age"] = r["age"].fillna(22 + r["years_exp"].fillna(0) + 1)
    r["years_exp"] = r["years_exp"].fillna(0).astype(int)

    # contract status at draft time
    r["rookie_end"] = [rookie_contract_end(dn, ry) for dn, ry in zip(r["draft_number"], r["rookie_year"])]
    from .data_sources import board_key
    keys = r["full_name"].map(board_key)
    exp_names = set(expiring["player"].map(board_key))
    r["expiring"] = keys.isin(exp_names) | (r["rookie_end"] == SEASON)
    r["rookie_deal"] = r["rookie_end"].fillna(0) >= DRAFT_YEAR
    r["rating"] = [rate(row) for row in r.itertuples()]
    if overrides is not None and len(overrides):
        ov = dict(zip(overrides["player"].map(board_key), overrides["rating"].astype(float)))
        hit = keys.map(ov)
        # a name shared by several players applies only to the best-rated of them
        dup = hit.notna() & keys.duplicated(keep=False)
        if dup.any():
            best = r[dup].assign(_k=keys[dup]).sort_values("rating", ascending=False).drop_duplicates("_k").index
            hit[dup & ~r.index.isin(best)] = float("nan")
        r["rating"] = hit.fillna(r["rating"])
        r["rated_by"] = hit.notna().map({True: "override", False: "model"})
    else:
        r["rated_by"] = "model"
    out = r.rename(columns={"full_name": "name"})[
        ["gsis_id", "name", "team", "group", "depth", "age", "years_exp", "college", "draft_number",
         "rookie_deal", "expiring", "rating", "rated_by", "headshot_url"]].copy()
    out["pid"] = "N" + out["gsis_id"].astype(str)
    out["drafted_2027"] = False
    return out.reset_index(drop=True)


def rate(p) -> float:
    depth = p.depth if not pd.isna(p.depth) else 9
    base = {1: 70.0, 2: 61.0, 3: 56.0}.get(int(depth), 52.0)
    share = getattr(p, "snap_share", np.nan)
    games = getattr(p, "snap_games", 0)
    if not pd.isna(share) and games >= 4:
        # role from real usage; robust to injured starters sliding down the depth chart
        snap_base = 50 + 24 * float(share)
        base = max(base, snap_base) if depth == 1 else snap_base
        if share >= 0.7:
            depth = 1
    dn = p.draft_number
    if pd.isna(dn):
        cap = 0.0
    else:
        cap = float(np.interp(dn, [1, 10, 32, 64, 100, 160, 260], [10, 8, 6, 4, 2, 1, 0]))
    yx = p.years_exp or 0
    if depth == 1:
        # proven starters: experience counts, draft capital matters less over time
        score = base + min(yx, 7) * 1.4 + cap * max(0.3, 1 - yx / 8)
    else:
        # backups: young high picks keep upside; older backups don't
        score = base + cap * max(0.0, 1 - yx / 5) + min(yx, 3) * 0.5
    peak = PEAK_AGE.get(p.group, 27)
    over = p.age - (peak + 2)
    if over > 0:
        score -= over * (2.5 if p.group in ("RB",) else 1.6)
    epa = getattr(p, "qb_epa", np.nan)
    if p.group == "QB" and not pd.isna(epa):
        # ~ -0.15 EPA/play is poor, +0.20 is elite
        score += float(np.interp(epa, [-0.2, -0.05, 0.05, 0.12, 0.22], [-8, -3, 1, 5, 10]))
    return float(np.clip(score, 40, 97))


def rating_to_pick(rating: float) -> float:
    """Map a rating to the draft slot whose chart value represents that player."""
    return float(np.interp(-rating, [-97, -92, -88, -84, -80, -76, -72, -68, -62, -55, -40],
                           [2, 6, 14, 26, 42, 64, 95, 130, 180, 240, 400]))


def player_trade_value(p, pos_value: dict[str, float], chart: str = "analytics") -> float:
    """Trade value of a rostered player, in pick-chart points."""
    v = pick_value(rating_to_pick(p["rating"]), chart)
    v *= pos_value.get(p["group"], 1.0)
    peak = PEAK_AGE.get(p["group"], 27)
    age = p["age"]
    if age > peak + 1:
        v *= max(0.25, 1 - 0.12 * (age - peak - 1))
    elif age < peak - 2:
        v *= 1.05
    if p.get("rookie_deal"):
        v *= 1.15  # cheap control
    return float(v)


def prospect_rating(rank: int) -> float:
    """Expected rookie rating from consensus big-board rank."""
    return float(np.interp(rank, [1, 5, 15, 32, 64, 100, 150, 250], [80, 77, 74, 71, 66, 62, 58, 52]))
