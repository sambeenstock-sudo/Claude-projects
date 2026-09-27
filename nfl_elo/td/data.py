"""Reduce nflverse play-by-play to the per-game tables the TD model needs.

Everything here is cached to data/cache/ as small parquet files, so the (large) play-by-play is
only downloaded once per season (the current season refreshes every few hours).
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from ..data.cache import cached_frame
from ..data.nflverse import FRANCHISE

POSITIONS = ("QB", "RB", "FB", "WR", "TE")
FIRST_SEASON = 2016

PBP_COLS = [
    "game_id", "season", "week", "season_type", "posteam", "defteam", "play_type", "yardline_100",
    "rush_attempt", "pass_attempt", "qb_dropback", "sack", "air_yards", "two_point_attempt",
    "rusher_player_id", "receiver_player_id", "touchdown", "td_team", "td_player_id",
    "return_touchdown", "return_team", "interception", "fumble_lost",
]


def current_season() -> int:
    t = date.today()
    return t.year if t.month >= 8 else t.year - 1


def _ttl(season: int) -> float:
    return 3.0 if season >= current_season() else 24 * 365


def _norm(s: pd.Series) -> pd.Series:
    return s.replace(FRANCHISE)


def _load_pbp(season: int) -> pd.DataFrame:
    import nflreadpy as nfl

    df = nfl.load_pbp([season]).select(PBP_COLS).to_pandas()
    for c in ("posteam", "defteam", "td_team", "return_team"):
        df[c] = _norm(df[c])
    return df


def _usage_from_pbp(p: pd.DataFrame) -> pd.DataFrame:
    """Per player-game opportunity + TD counts (offense), keyed on gsis player id."""
    plays = p[p["play_type"].isin(["run", "pass"]) & (p["two_point_attempt"].fillna(0) == 0)]
    yl = plays["yardline_100"]

    rush = plays[plays["rush_attempt"] == 1].assign(
        carries=1, carries_rz=(yl <= 20).astype(int), carries_i10=(yl <= 10).astype(int),
        carries_i5=(yl <= 5).astype(int),
    ).rename(columns={"rusher_player_id": "player_id"})
    rush = rush.groupby(["game_id", "season", "week", "posteam", "player_id"], as_index=False)[
        ["carries", "carries_rz", "carries_i10", "carries_i5"]].sum()

    tg = plays[(plays["pass_attempt"] == 1) & plays["receiver_player_id"].notna()]
    tgl = tg["yardline_100"]
    tg = tg.assign(
        targets=1, targets_rz=(tgl <= 20).astype(int),
        targets_ez=(tg["air_yards"].fillna(-99) >= tgl).astype(int),
    ).rename(columns={"receiver_player_id": "player_id"})
    tg = tg.groupby(["game_id", "season", "week", "posteam", "player_id"], as_index=False)[
        ["targets", "targets_rz", "targets_ez"]].sum()

    # Every TD credited to a player on his own team (rush, receiving, returns, recoveries).
    td = p[(p["touchdown"] == 1) & p["td_player_id"].notna() & (p["two_point_attempt"].fillna(0) == 0)].copy()
    td["rush_td"] = ((td["play_type"] == "run") & (td["td_team"] == td["posteam"])).astype(int)
    td["rec_td"] = ((td["play_type"] == "pass") & (td["td_team"] == td["posteam"])).astype(int)
    td["other_td"] = 1 - td["rush_td"] - td["rec_td"]
    td = td.rename(columns={"td_player_id": "player_id", "td_team": "team"})
    td = td.groupby(["game_id", "season", "week", "team", "player_id"], as_index=False)[
        ["rush_td", "rec_td", "other_td"]].sum()

    use = rush.merge(tg, on=["game_id", "season", "week", "posteam", "player_id"], how="outer")
    use = use.rename(columns={"posteam": "team"})
    use = use.merge(td, on=["game_id", "season", "week", "team", "player_id"], how="outer")
    num = ["carries", "carries_rz", "carries_i10", "carries_i5", "targets", "targets_rz", "targets_ez",
           "rush_td", "rec_td", "other_td"]
    use[num] = use[num].fillna(0).astype(int)
    use["tds"] = use["rush_td"] + use["rec_td"] + use["other_td"]
    return use


def _team_from_pbp(p: pd.DataFrame) -> pd.DataFrame:
    """Per team-game offensive totals, giveaways and defense/special-teams TDs."""
    plays = p[p["play_type"].isin(["run", "pass"]) & (p["two_point_attempt"].fillna(0) == 0)]
    yl = plays["yardline_100"]
    off = plays.assign(
        carries=plays["rush_attempt"], carries_rz=plays["rush_attempt"] * (yl <= 20),
        carries_i10=plays["rush_attempt"] * (yl <= 10), carries_i5=plays["rush_attempt"] * (yl <= 5),
        targets=(plays["pass_attempt"] == 1) & plays["receiver_player_id"].notna(),
        dropbacks=plays["qb_dropback"].fillna(0),
        giveaways=plays["interception"].fillna(0) + plays["fumble_lost"].fillna(0),
        sacks=plays["sack"].fillna(0),
    )
    off["targets_rz"] = off["targets"] & (yl <= 20)
    off["targets_ez"] = off["targets"] & (plays["air_yards"].fillna(-99) >= yl)
    off["rush_td"] = (off["play_type"] == "run") & (off["touchdown"] == 1) & (off["td_team"] == off["posteam"])
    off["pass_td"] = (off["play_type"] == "pass") & (off["touchdown"] == 1) & (off["td_team"] == off["posteam"])
    cols = ["carries", "carries_rz", "carries_i10", "carries_i5", "targets", "targets_rz", "targets_ez",
            "dropbacks", "giveaways", "sacks", "rush_td", "pass_td"]
    team = off.groupby(["game_id", "season", "week", "posteam", "defteam"], as_index=False)[cols].sum()
    team = team.rename(columns={"posteam": "team", "defteam": "opp"})
    team[cols] = team[cols].astype(float)

    t = p[(p["touchdown"] == 1) & p["td_team"].notna()]
    dst = t[(t["td_team"] == t["defteam"]) | ((t["return_touchdown"] == 1) & (t["td_team"] == t["return_team"])
                                              & (t["play_type"] == "kickoff"))]
    dst = dst.groupby(["game_id", "td_team"]).size().rename("dst_td").reset_index().rename(columns={"td_team": "team"})
    team = team.merge(dst, on=["game_id", "team"], how="left")
    team["dst_td"] = team["dst_td"].fillna(0)
    team["off_td"] = team["rush_td"] + team["pass_td"]
    return team


def _first_td_from_pbp(p: pd.DataFrame) -> pd.DataFrame:
    """Who scored each game's first touchdown (player id; D/ST flagged by team)."""
    t = p[(p["touchdown"] == 1) & p["td_team"].notna() & (p["two_point_attempt"].fillna(0) == 0)]
    first = t.groupby("game_id", sort=False).head(1).copy()
    first["dst"] = (first["td_team"] == first["defteam"]) | (
        (first["return_touchdown"] == 1) & (first["play_type"] == "kickoff") & (first["td_team"] == first["return_team"]))
    out = first[["game_id", "td_player_id", "td_team", "dst"]].rename(
        columns={"td_player_id": "first_td_player", "td_team": "first_td_team"})
    games = pd.DataFrame({"game_id": p["game_id"].unique()})
    return games.merge(out, on="game_id", how="left")


def first_td_table(season: int) -> pd.DataFrame:
    cache: dict = {}

    def pbp():
        if "p" not in cache:
            cache["p"] = _load_pbp(season)
        return cache["p"]

    return cached_frame(f"td_first_{season}", _ttl(season), lambda: _first_td_from_pbp(pbp()))


RAIN_WORDS = ("rain", "shower", "drizzle", "thunder", "storm")
SNOW_WORDS = ("snow", "flurr", "sleet", "wintry", "blizzard")


def label_weather(text) -> tuple[bool, bool]:
    """(rain, snow) from a game-day weather description ("Rain Temp: 45° F, ...")."""
    t = str(text or "").lower()
    if "chance" in t or "dome" in t or "indoor" in t:
        t = t.split("chance")[0]
    return any(w in t for w in RAIN_WORDS), any(w in t for w in SNOW_WORDS)


def weather_table(season: int) -> pd.DataFrame:
    """Per-game recorded weather text and rain/snow flags (from play-by-play)."""
    def _load():
        import nflreadpy as nfl
        w = nfl.load_pbp([season]).select(["game_id", "weather"]).to_pandas().drop_duplicates("game_id")
        flags = w["weather"].map(label_weather)
        w["rain"] = [f[0] for f in flags]
        w["snow"] = [f[1] for f in flags]
        return w

    return cached_frame(f"weather_{season}", _ttl(season), _load)


def season_tables(season: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(player usage, team totals) for one season, cached."""
    cache: dict = {}

    def pbp():
        if "p" not in cache:
            cache["p"] = _load_pbp(season)
        return cache["p"]

    use = cached_frame(f"td_usage_{season}", _ttl(season), lambda: _usage_from_pbp(pbp()))
    team = cached_frame(f"td_team_{season}", _ttl(season), lambda: _team_from_pbp(pbp()))
    return use, team


def load_all(first: int = FIRST_SEASON, last: int | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    last = last or current_season()
    uses, teams = [], []
    for s in range(first, last + 1):
        try:
            u, t = season_tables(s)
        except Exception:
            if s == last:  # current season may not be published yet
                continue
            raise
        uses.append(u)
        teams.append(t)
    return pd.concat(uses, ignore_index=True), pd.concat(teams, ignore_index=True)


def load_players(ttl_hours: float = 24.0) -> pd.DataFrame:
    def _load():
        import nflreadpy as nfl
        pl = nfl.load_players().to_pandas()
        return pl[["gsis_id", "pfr_id", "display_name", "position", "latest_team", "headshot"]]

    return cached_frame("players", ttl_hours, _load)


def load_played(first: int = FIRST_SEASON, last: int | None = None) -> pd.DataFrame:
    """(game_id, player_id) pairs for players who took at least one offensive snap."""
    last = last or current_season()

    def _load(s):
        import nflreadpy as nfl
        sc = nfl.load_snap_counts([s]).to_pandas()
        sc = sc[sc["offense_snaps"].fillna(0) > 0]
        return sc[["game_id", "pfr_player_id", "offense_pct", "team"]]

    frames = []
    for s in range(first, last + 1):
        try:
            frames.append(cached_frame(f"td_snaps_{s}", _ttl(s), lambda s=s: _load(s)))
        except Exception:
            if s != last:
                raise
    sc = pd.concat(frames, ignore_index=True)
    ids = load_players()[["gsis_id", "pfr_id"]].dropna().drop_duplicates("pfr_id")
    sc = sc.merge(ids, left_on="pfr_player_id", right_on="pfr_id", how="inner")
    return sc.rename(columns={"gsis_id": "player_id"})[["game_id", "player_id", "offense_pct"]]


def load_current_rosters(season: int, ttl_hours: float = 3.0) -> pd.DataFrame:
    """Latest weekly roster rows (team, position, status) for skill players."""
    def _load():
        import nflreadpy as nfl
        r = nfl.load_rosters_weekly([season]).to_pandas()
        r = r[r["week"] == r["week"].max()]
        return r[["team", "position", "status", "full_name", "gsis_id", "headshot_url", "week"]]

    r = cached_frame(f"rosters_{season}", ttl_hours, _load).copy()
    r["team"] = _norm(r["team"])
    return r[r["position"].isin(POSITIONS)]


def add_shares(use: pd.DataFrame, team: pd.DataFrame) -> pd.DataFrame:
    """Player share of team opportunities in each game."""
    t = team[["game_id", "team", "carries", "carries_rz", "carries_i10", "carries_i5", "targets",
              "targets_rz", "targets_ez", "rush_td", "pass_td"]].rename(
        columns=lambda c: c if c in ("game_id", "team") else f"team_{c}")
    df = use.merge(t, on=["game_id", "team"], how="left")
    for c in ("carries", "carries_rz", "carries_i10", "carries_i5", "targets", "targets_rz", "targets_ez"):
        df[f"{c}_sh"] = np.where(df[f"team_{c}"] > 0, df[c] / df[f"team_{c}"].replace(0, np.nan), np.nan)
    df["rush_td_sh"] = np.where(df["team_rush_td"] > 0, df["rush_td"] / df["team_rush_td"].replace(0, np.nan), np.nan)
    df["rec_td_sh"] = np.where(df["team_pass_td"] > 0, df["rec_td"] / df["team_pass_td"].replace(0, np.nan), np.nan)
    return df
