"""Reduce nflverse play-by-play to the per-game tables the TD model (and the Elo efficiency ratings) need.

Everything here is cached to data/cache/ as small parquet files. Each season's play-by-play (~20 MB) is
downloaded once: when any table for a season is missing, every table for that season is built from the
same download (see ``pbp_table``). The current season refreshes every few hours.
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from ..data.cache import _fresh, _path, cached_frame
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


EXTRA_COLS = ["weather", "epa", "wp",  # weather table and Elo efficiency ratings
              # longest-play props, quarter scores (1st half / 1st quarter lines) and team stats
              "yards_gained", "complete_pass", "qtr", "total_home_score", "total_away_score", "home_team", "away_team",
              "down", "third_down_converted", "third_down_failed", "fourth_down_converted", "fourth_down_failed",
              "success", "drive", "fixed_drive_result", "game_seconds_remaining", "shotgun", "no_huddle"]


PBP_URL = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet"


def _load_pbp(season: int) -> pd.DataFrame:
    """One season of play-by-play, only the columns we use (~30 of ~370: faster and far less memory)."""
    want = PBP_COLS + EXTRA_COLS
    try:
        import io

        import pyarrow.parquet as pq
        import requests

        r = requests.get(PBP_URL.format(season=season), timeout=120)
        r.raise_for_status()
        f = pq.ParquetFile(io.BytesIO(r.content))
        df = f.read(columns=[c for c in want if c in f.schema_arrow.names]).to_pandas()
    except Exception:  # fall back to nflreadpy (reads every column)
        import nflreadpy as nfl

        raw = nfl.load_pbp([season])
        df = raw.select([c for c in want if c in raw.columns]).to_pandas()
    for c in ("posteam", "defteam", "td_team", "return_team", "home_team", "away_team"):
        if c in df:
            df[c] = _norm(df[c])
    return df


def _builders() -> dict:
    from ..model.efficiency import efficiency_from_pbp
    return {"td_usage": _usage_from_pbp, "td_team": _team_from_pbp, "td_first": _first_td_from_pbp,
            "weather": _weather_from_pbp, "eff": efficiency_from_pbp, "gains": _gains_from_pbp,
            "quarters": _quarters_from_pbp, "teamstats": _teamstats_from_pbp}


def pbp_table(kind: str, season: int) -> pd.DataFrame:
    """A per-season table derived from play-by-play, cached on disk.

    On a miss, the season's play-by-play is downloaded once and *every* stale table for that season is
    rebuilt from it, so later requests for the other tables don't download it again.
    """
    ttl = _ttl(season)

    def build():
        p = _load_pbp(season)
        out = None
        for k, fn in _builders().items():
            if k == kind:
                out = fn(p)
            elif season >= FIRST_SEASON and not _fresh(_path(f"{k}_{season}", "parquet"), ttl):
                try:
                    fn(p).to_parquet(_path(f"{k}_{season}", "parquet"), index=False)
                except Exception:
                    pass  # that table will be built on its own request
        return out

    return cached_frame(f"{kind}_{season}", ttl, build)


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
    return pbp_table("td_first", season)


RAIN_WORDS = ("rain", "shower", "drizzle", "thunder", "storm")
SNOW_WORDS = ("snow", "flurr", "sleet", "wintry", "blizzard")


def label_weather(text) -> tuple[bool, bool]:
    """(rain, snow) from a game-day weather description ("Rain Temp: 45° F, ...")."""
    t = str(text or "").lower()
    if "chance" in t or "dome" in t or "indoor" in t:
        t = t.split("chance")[0]
    return any(w in t for w in RAIN_WORDS), any(w in t for w in SNOW_WORDS)


def _weather_from_pbp(p: pd.DataFrame) -> pd.DataFrame:
    w = p[["game_id", "weather"]].drop_duplicates("game_id").copy()
    flags = w["weather"].map(label_weather)
    w["rain"] = [f[0] for f in flags]
    w["snow"] = [f[1] for f in flags]
    return w.reset_index(drop=True)


def weather_table(season: int) -> pd.DataFrame:
    """Per-game recorded weather text and rain/snow flags (from play-by-play)."""
    return pbp_table("weather", season)


def season_tables(season: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(player usage, team totals) for one season, cached."""
    return pbp_table("td_usage", season), pbp_table("td_team", season)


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


# --------------------------------------------------------------------------- longest plays, quarters, team stats
def _gains_from_pbp(p: pd.DataFrame) -> pd.DataFrame:
    """Every rush and completed catch: (game_id, player_id, kind 'rush'/'rec', yards)."""
    ok = p["play_type"].isin(["run", "pass"]) & (p["two_point_attempt"].fillna(0) == 0) & p["yards_gained"].notna()
    r = p[ok & (p["rush_attempt"] == 1) & p["rusher_player_id"].notna()]
    c = p[ok & (p["complete_pass"] == 1) & p["receiver_player_id"].notna()]
    out = pd.concat([
        pd.DataFrame({"game_id": r["game_id"], "player_id": r["rusher_player_id"], "kind": "rush",
                      "yards": r["yards_gained"]}),
        pd.DataFrame({"game_id": c["game_id"], "player_id": c["receiver_player_id"], "kind": "rec",
                      "yards": c["yards_gained"]}),
    ], ignore_index=True)
    out["yards"] = out["yards"].astype(float)
    return out


def gains_table(season: int) -> pd.DataFrame:
    return pbp_table("gains", season)


def _quarters_from_pbp(p: pd.DataFrame) -> pd.DataFrame:
    """Score at the end of the 1st quarter and at halftime for every game (home and away)."""
    s = p[p["qtr"].notna() & p["total_home_score"].notna()]
    rows = []
    for gid, g in s.groupby("game_id", sort=False):
        q1, h1 = g[g["qtr"] <= 1], g[g["qtr"] <= 2]
        rows.append({"game_id": gid,
                     "home_q1": float(q1["total_home_score"].max()) if len(q1) else np.nan,
                     "away_q1": float(q1["total_away_score"].max()) if len(q1) else np.nan,
                     "home_h1": float(h1["total_home_score"].max()) if len(h1) else np.nan,
                     "away_h1": float(h1["total_away_score"].max()) if len(h1) else np.nan})
    return pd.DataFrame(rows, columns=["game_id", "home_q1", "away_q1", "home_h1", "away_h1"])


def quarters_table(season: int) -> pd.DataFrame:
    return pbp_table("quarters", season)


def _teamstats_from_pbp(p: pd.DataFrame) -> pd.DataFrame:
    """Per team-game offense: plays, EPA, success, pass rate, 3rd/4th downs, red-zone trips and TDs, pace."""
    pl = p[p["play_type"].isin(["run", "pass"]) & (p["two_point_attempt"].fillna(0) == 0) & p["posteam"].notna()].copy()
    pl["is_pass"] = (pl["play_type"] == "pass").astype(float)
    pl["neutral"] = pl["wp"].between(0.2, 0.8) if "wp" in pl else True
    g = pl.groupby(["game_id", "season", "week", "posteam", "defteam"])
    out = g.agg(plays=("play_type", "size"), epa=("epa", "sum"), success=("success", "sum"),
                pass_plays=("is_pass", "sum"), yards=("yards_gained", "sum"),
                third_conv=("third_down_converted", "sum"), third_fail=("third_down_failed", "sum"),
                fourth_conv=("fourth_down_converted", "sum"), fourth_fail=("fourth_down_failed", "sum")).reset_index()
    # pass rate and seconds per play in neutral game states (win probability 20-80%)
    nt = pl[pl["neutral"]].sort_values(["game_id", "game_seconds_remaining"], ascending=[True, False])
    nt["gap"] = -nt.groupby(["game_id", "drive"])["game_seconds_remaining"].diff()
    ng = nt.groupby(["game_id", "posteam"]).agg(neutral_plays=("is_pass", "size"), neutral_pass=("is_pass", "sum"),
                                                sec_sum=("gap", lambda x: x[(x > 0) & (x < 60)].sum()),
                                                sec_n=("gap", lambda x: ((x > 0) & (x < 60)).sum())).reset_index()
    out = out.merge(ng, on=["game_id", "posteam"], how="left")
    # red zone: drives that reached the opponent's 20, and how many ended in a touchdown
    d = pl.groupby(["game_id", "posteam", "drive"]).agg(min_yl=("yardline_100", "min"),
                                                         result=("fixed_drive_result", "last")).reset_index()
    d["rz"] = d["min_yl"] <= 20
    d["rz_td"] = d["rz"] & (d["result"] == "Touchdown")
    rz = d.groupby(["game_id", "posteam"]).agg(rz_trips=("rz", "sum"), rz_tds=("rz_td", "sum"),
                                               drives=("drive", "size")).reset_index()
    out = out.merge(rz, on=["game_id", "posteam"], how="left")
    return out.rename(columns={"posteam": "team", "defteam": "opp"})


def teamstats_table(season: int) -> pd.DataFrame:
    return pbp_table("teamstats", season)
