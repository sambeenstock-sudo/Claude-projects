"""Additional pre-season context: depth charts, snap shares, Vegas lines, coaches, combine,
and college production.

Sources: nflverse release files and sportsdataverse/cfbfastR-data (college play-level stats).
Everything is cached as slim parquet under data/raw/.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from leaguewinner.config import NFLVERSE_URL
from leaguewinner.data.download import cached_download, raw_path
from leaguewinner.data.ids import normalize_name
from leaguewinner.data.stats import norm_team

CFB_URL = (
    "https://raw.githubusercontent.com/sportsdataverse/cfbfastR-data/main/"
    "player_stats/parquet/player_stats_{year}.parquet"
)
SKILL = ["QB", "RB", "WR", "TE"]


def _csv_to_parquet(url: str, name: str, transform) -> pd.DataFrame:
    pq = raw_path("nflverse", f"{name}.parquet")
    if not pq.exists():
        csv = raw_path("nflverse", f"{name}.csv")
        cached_download(url, csv)
        df = transform(pd.read_csv(csv, low_memory=False))
        df.to_parquet(pq, index=False)
        csv.unlink()
    return pd.read_parquet(pq)


# --------------------------------------------------------------------------- depth charts
def load_week1_depth(season: int) -> pd.DataFrame | None:
    """Depth-chart rank (1 = starter) at QB/RB/WR/TE entering week 1 of ``season``."""

    def transform(df: pd.DataFrame) -> pd.DataFrame:
        if "depth_team" in df.columns:  # 2001-2024 weekly format
            df = df[(df["game_type"] == "REG") & df["gsis_id"].notna()]
            df = df[df["week"] == df["week"].min()]
            df = df[df["depth_position"].astype(str).str.strip().isin(SKILL)]
            out = df.assign(depth_rank=pd.to_numeric(df["depth_team"], errors="coerce"))
            out = out.rename(columns={"club_code": "team"})
        else:  # 2025+ snapshot format: take the last snapshot before the season starts
            df = df[df["gsis_id"].notna() & df["pos_abb"].isin(SKILL)].copy()
            df["dt"] = pd.to_datetime(df["dt"], utc=True)
            cutoff = pd.Timestamp(f"{season}-09-08", tz="UTC")
            pre = df[df["dt"] <= cutoff]
            df = pre if len(pre) else df
            df = df[df["dt"] == df["dt"].max()]
            out = df.assign(depth_rank=pd.to_numeric(df["pos_rank"], errors="coerce"))
        out = out.sort_values("depth_rank").drop_duplicates("gsis_id")
        return out[["gsis_id", "team", "depth_rank"]].assign(season=season)

    try:
        out = _csv_to_parquet(
            f"{NFLVERSE_URL}/depth_charts/depth_charts_{season}.csv", f"depth_week1_{season}", transform
        )
    except RuntimeError:
        return None
    out["team"] = norm_team(out["team"])
    return out


# --------------------------------------------------------------------------- snap counts
def load_snap_share(season: int, players: pd.DataFrame) -> pd.DataFrame | None:
    """Mean offensive snap share per player over the regular season."""

    def transform(df: pd.DataFrame) -> pd.DataFrame:
        df = df[(df["game_type"] == "REG") & (df["offense_snaps"] > 0)]
        g = df.groupby("pfr_player_id")["offense_pct"].agg(["mean", "count"]).reset_index()
        return g.rename(columns={"mean": "snap_pct", "count": "snap_games"}).assign(season=season)

    try:
        snaps = _csv_to_parquet(
            f"{NFLVERSE_URL}/snap_counts/snap_counts_{season}.csv", f"snaps_{season}", transform
        )
    except RuntimeError:
        return None
    ids = players.dropna(subset=["pfr_id"]).drop_duplicates("pfr_id").set_index("pfr_id")["gsis_id"]
    snaps["gsis_id"] = snaps["pfr_player_id"].map(ids)
    return snaps.dropna(subset=["gsis_id"])[["gsis_id", "season", "snap_pct", "snap_games"]]


# --------------------------------------------------------------------------- schedules
def load_team_seasons() -> pd.DataFrame:
    """Per (season, team): week-1 Vegas implied points and head coach.

    Week-1 lines are posted months before kickoff, so they work as a pre-season
    team-strength signal for every season (unlike win totals, which we lack for 2023+).
    """

    def transform(df: pd.DataFrame) -> pd.DataFrame:
        df = df[df["game_type"] == "REG"]
        home = pd.DataFrame({
            "season": df["season"], "week": df["week"], "team": df["home_team"],
            "coach": df["home_coach"],
            "implied": df["total_line"] / 2 + df["spread_line"] / 2,
        })
        away = pd.DataFrame({
            "season": df["season"], "week": df["week"], "team": df["away_team"],
            "coach": df["away_coach"],
            "implied": df["total_line"] / 2 - df["spread_line"] / 2,
        })
        return pd.concat([home, away], ignore_index=True)

    g = _csv_to_parquet(f"{NFLVERSE_URL}/schedules/games.csv", "games_slim", transform)
    g["team"] = norm_team(g["team"])
    first = g.sort_values("week").drop_duplicates(["season", "team"])
    out = first.rename(columns={"implied": "team_implied_pts_wk1", "coach": "head_coach"})
    return out[["season", "team", "team_implied_pts_wk1", "head_coach"]]


# --------------------------------------------------------------------------- combine
def load_combine(players: pd.DataFrame) -> pd.DataFrame:
    def transform(df: pd.DataFrame) -> pd.DataFrame:
        cols = ["pfr_id", "player_name", "draft_year", "season", "pos", "school", "ht", "wt",
                "forty", "vertical", "broad_jump"]
        return df[cols]

    c = _csv_to_parquet(f"{NFLVERSE_URL}/combine/combine.csv", "combine", transform)
    ft_in = c["ht"].astype(str).str.extract(r"(\d+)-(\d+)").astype(float)
    c["height_in"] = ft_in[0] * 12 + ft_in[1]
    c["speed_score"] = c["wt"] * 200 / c["forty"] ** 4
    ids = players.dropna(subset=["pfr_id"]).drop_duplicates("pfr_id").set_index("pfr_id")["gsis_id"]
    c["gsis_id"] = c["pfr_id"].map(ids)
    keep = ["gsis_id", "wt", "height_in", "forty", "speed_score", "vertical", "broad_jump"]
    return c.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id")[keep].rename(
        columns={"wt": "weight", "vertical": "vertical_jump"}
    )


# --------------------------------------------------------------------------- college
def _college_season(year: int) -> pd.DataFrame | None:
    """Per-player receiving/rushing production and share of team totals for one college season."""
    pq = raw_path("cfb", f"cfb_production_{year}.parquet")
    if not pq.exists():
        src = raw_path("cfb", f"player_stats_{year}.parquet")
        try:
            cached_download(CFB_URL.format(year=year), src)
        except RuntimeError:
            return None
        cols = ["team", "reception_player", "reception_yds", "rush_player", "rush_yds",
                "touchdown_player", "completion_player", "completion_yds"]
        df = pd.read_parquet(src, columns=cols)
        rec = df.dropna(subset=["reception_player"]).groupby(["team", "reception_player"])[
            "reception_yds"].agg(["sum", "count"])
        rec.columns = ["rec_yds", "receptions"]
        rush = df.dropna(subset=["rush_player"]).groupby(["team", "rush_player"])["rush_yds"].agg(
            ["sum", "count"])
        rush.columns = ["rush_yds", "rush_att"]
        td = df.dropna(subset=["touchdown_player"]).groupby(["team", "touchdown_player"]).size()
        pas = df.dropna(subset=["completion_player"]).groupby(["team", "completion_player"])[
            "completion_yds"].sum().rename("pass_yds")
        for s in (rec, rush):
            s.index.names = ["team", "player"]
        td.index.names = ["team", "player"]
        pas.index.names = ["team", "player"]
        p = rec.join(rush, how="outer").join(td.rename("tds"), how="outer").join(pas, how="outer")
        p = p.fillna(0).reset_index()
        team = p.groupby("team")[["rec_yds", "rush_yds", "tds"]].transform("sum")
        p["rec_yds_share"] = p["rec_yds"] / team["rec_yds"].where(team["rec_yds"] > 0)
        p["scrim_yds_share"] = (p["rec_yds"] + p["rush_yds"]) / (
            team["rec_yds"] + team["rush_yds"]).where(lambda s: s > 0)
        p["td_share"] = p["tds"] / team["tds"].where(team["tds"] > 0)
        p["season"] = year
        p.to_parquet(pq, index=False)
        src.unlink()
    return pd.read_parquet(pq)


def load_college_profiles(draft_picks: pd.DataFrame, years: list[int]) -> pd.DataFrame:
    """College production for drafted skill players: final-season dominator and best share.

    Matching is by normalized name within the three seasons before the draft; when a name is
    shared, the row whose school best matches the draft record wins.
    """
    from difflib import SequenceMatcher

    seasons = [s for s in (_college_season(y) for y in years) if s is not None]
    if not seasons:
        return pd.DataFrame(columns=["gsis_id"])
    col = pd.concat(seasons, ignore_index=True)
    col["key"] = col["player"].map(normalize_name)
    by_key = {k: g for k, g in col.groupby("key")}
    dp = draft_picks[draft_picks["position"].isin(["QB", "RB", "WR", "TE", "FB"])
                     & draft_picks["gsis_id"].notna() & (draft_picks["season"] >= min(years) + 1)]
    rows = []
    for r in dp.itertuples(index=False):
        cand = by_key.get(normalize_name(r.pfr_player_name))
        if cand is None:
            continue
        cand = cand[cand["season"].between(r.season - 4, r.season - 1)]
        if cand.empty:
            continue
        school = str(r.college).lower()
        sim = cand["team"].str.lower().map(lambda t: SequenceMatcher(None, t, school).ratio())
        best_team = cand.loc[sim.idxmax(), "team"]
        mine = cand[cand["team"] == best_team].sort_values("season")
        final = mine.iloc[-1]
        if r.position in ("WR", "TE"):
            dom = (final["rec_yds_share"] + final["td_share"]) / 2
            best = ((mine["rec_yds_share"] + mine["td_share"]) / 2).max()
        else:
            dom = (final["scrim_yds_share"] + final["td_share"]) / 2
            best = ((mine["scrim_yds_share"] + mine["td_share"]) / 2).max()
        rows.append({
            "gsis_id": r.gsis_id,
            "college_final_dominator": dom,
            "college_best_dominator": best,
            "college_final_rec_share": final["rec_yds_share"],
            "college_final_season": final["season"],
        })
    return pd.DataFrame(rows).drop_duplicates("gsis_id")


def load_draft_picks() -> pd.DataFrame:
    def transform(df):
        return df[["season", "round", "pick", "gsis_id", "pfr_player_name", "position", "college"]]

    return _csv_to_parquet(f"{NFLVERSE_URL}/draft_picks/draft_picks.csv", "draft_picks", transform)


# --------------------------------------------------------------------------- helpers
def games_missed(totals: pd.DataFrame) -> pd.Series:
    """Games missed per player-season, relative to the season's schedule length."""
    sched = np.where(totals["season"] >= 2021, 17, 16)
    return pd.Series(sched - totals["games"], index=totals.index).clip(lower=0)
