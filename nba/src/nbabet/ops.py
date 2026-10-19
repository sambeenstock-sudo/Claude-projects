"""Operations shared by the command line and the web app: each one does a unit of work and returns a summary dict
(nothing prints). Anything that spends SportsGameOdds objects takes a ``max_objects`` cap and logs its usage."""

from __future__ import annotations

import pickle
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from . import db
from .config import LEAGUE, PROJECT_DIR, Settings
from .ingest import ingest_events, refresh_player_map
from .sgo.client import Budget, SGOClient, log_usage, remaining_objects
from .sgo.parse import ET

SEED_DIR = PROJECT_DIR / "seed"
SEED_TABLES = ("events", "teams", "players", "nba_players", "player_game_stats", "team_game_stats", "closing_lines",
               "results")  # fmt: skip
# the markets the models use; everything else in closing_lines / results stays out of the seed
SEED_MARKETS = """period = 'game' AND bet_type IN ('ml', 'sp', 'ou') AND stat_id IN ('points', 'assists', 'rebounds',
    'points+rebounds+assists', 'points+rebounds', 'points+assists', 'rebounds+assists')
    AND (entity NOT IN ('home', 'away') OR bet_type <> 'ou')"""
SEED_BOOKS = "('consensus', 'consensus_fair', 'draftkings', 'fanduel', 'betmgm', 'caesars', 'espnbet', 'bovada')"


def _iso(d: datetime) -> str:
    return d.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def models_dir(s: Settings) -> Path:
    return s.data_dir / "models"


def current_season(d: date | None = None) -> str:
    """NBA season containing ``d`` (a season starts in October): 2026-10-20 -> '2026-27'."""
    d = d or datetime.now(ET).date()
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{(y + 1) % 100:02d}"


# --- SportsGameOdds ----------------------------------------------------------------------------------------------


def collect(s: Settings, con, hours: float = 48.0, max_objects: int = 40) -> dict:
    """Pre-tip odds snapshot of games starting in the next ``hours`` (1 object per game)."""
    now = datetime.now(UTC)
    params = {"leagueID": LEAGUE, "startsAfter": _iso(now), "startsBefore": _iso(now + timedelta(hours=hours)),
              "limit": 50}  # fmt: skip
    budget = Budget(max_objects)
    events = list(SGOClient(s).paginate("/events", params, budget=budget))
    n = ingest_events(con, events, snapshot_ts=now)
    n["players_mapped"] = refresh_player_map(con, s)
    return log_usage(s, "collect", budget, False, n)


def day_window(day: date, now: datetime | None = None) -> tuple[datetime, datetime]:
    """Tip-off window for one Eastern calendar day's slate (late West Coast tips run past midnight UTC), starting no
    earlier than now: odds are only collected for games that haven't tipped."""
    now = now or datetime.now(UTC)
    start = datetime(day.year, day.month, day.day, tzinfo=ET)
    end = start + timedelta(days=1, hours=6)
    return max(start.astimezone(UTC), now), end.astimezone(UTC)


def collect_day(s: Settings, con, day: date, max_objects: int = 40) -> dict:
    """Pre-tip odds snapshot of one day's games (1 object per game)."""
    now = datetime.now(UTC)
    start, end = day_window(day, now)
    if end <= start:
        return {"objects": 0, "events": 0, "note": f"every game on {day} has tipped"}
    params = {"leagueID": LEAGUE, "startsAfter": _iso(start), "startsBefore": _iso(end), "limit": 50}
    budget = Budget(max_objects)
    events = list(SGOClient(s).paginate("/events", params, budget=budget))
    n = ingest_events(con, events, snapshot_ts=now)
    n["players_mapped"] = refresh_player_map(con, s)
    return log_usage(s, "collect", budget, False, {"day": str(day), **n})


def close(s: Settings, con, start: datetime, end: datetime, max_objects: int = 60, command: str = "close") -> dict:
    """Closing lines, results and box scores of games finished between ``start`` and ``end``."""
    params = {"leagueID": LEAGUE, "finalized": "true", "startsAfter": _iso(start), "startsBefore": _iso(end),
              "expandResults": "true", "includeOpenCloseOdds": "true", "limit": 50}  # fmt: skip
    budget = Budget(max_objects)
    events = list(SGOClient(s).paginate("/events", params, budget=budget, use_cache=True))
    n = ingest_events(con, events)
    n["players_mapped"] = refresh_player_map(con, s)
    return log_usage(s, command, budget, False, n)


def usage(s: Settings) -> dict:
    """Objects used / left this month (free call)."""
    u = SGOClient(s).usage()
    m = u["rateLimits"]["per-month"]
    return {"tier": u.get("tier"), "month_used": m.get("current-entities"), "month_cap": m.get("max-entities"),
            "left": remaining_objects(u)}  # fmt: skip


def pending_games(con) -> pd.DataFrame:
    """Games of the last 4 days that should have finished (tip 3+ hours ago) but have no final result yet
    (cancelled games, such as unplayed playoff if-necessary games, don't count)."""
    now = datetime.now(UTC)
    window = [now - timedelta(days=4), now - timedelta(hours=3)]
    return con.execute(
        """SELECT game_key, min(starts_at) AS starts_at FROM (
            SELECT game_key, starts_at FROM events WHERE starts_at BETWEEN ? AND ?
              AND status NOT IN ('final', 'cancelled')
            UNION ALL
            SELECT game_key, tip AS starts_at FROM schedule WHERE tip BETWEEN ? AND ?
              AND game_key NOT IN (SELECT game_key FROM events WHERE status IN ('final', 'cancelled'))
        ) GROUP BY game_key ORDER BY starts_at""",
        window + window,
    ).df()


def todays_window_hours(now: datetime | None = None) -> float:
    """Hours until 9 am Eastern tomorrow: one day's slate."""
    now = now or datetime.now(UTC)
    et = now.astimezone(ET)
    end = (et + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    return (end - et).total_seconds() / 3600


def games_on(con, day: date) -> int:
    """Games on one Eastern day: from the schedule, else from collected events."""
    n = con.execute("SELECT count(*) FROM schedule WHERE game_key LIKE ?", [f"{day}%"]).fetchone()[0]
    if not n:
        n = con.execute("SELECT count(*) FROM events WHERE game_key LIKE ?", [f"{day}%"]).fetchone()[0]
    return int(n)


def plan_update(con, day: date | None = None) -> dict:
    """What `update` would fetch for ``day`` (default today) and roughly how many objects it costs."""
    day = day or datetime.now(ET).date()
    pend = pending_games(con)
    start, end = day_window(day)
    left = con.execute("SELECT count(*) FROM schedule WHERE game_key LIKE ? AND tip > ?", [f"{day}%", start]).fetchone()
    n_day = int(left[0]) if games_on(con, day) else 8  # unknown schedule: assume a typical night
    return {"day": str(day), "pending_results": len(pend), "games": n_day, "estimate": len(pend) + n_day}


# --- box scores --------------------------------------------------------------------------------------------------


def map_espn_players(s: Settings, con, players: pd.DataFrame) -> pd.DataFrame:
    """Attach nba_api IDs to ESPN box-score rows (name + team, same matcher and overrides as SGO players)."""
    from .players import load_overrides, map_players, nba_player_table

    if con.execute("SELECT count(*) FROM nba_players").fetchone()[0] == 0:
        db.upsert(con, "nba_players", nba_player_table())
    nba = con.execute("SELECT * FROM nba_players").df()
    u = (
        players.sort_values("game_date")
        .groupby("espn_player_id")
        .tail(1)
        .assign(sgo_player_id=lambda d: "espn:" + d["espn_player_id"].astype(str))[
            ["sgo_player_id", "espn_player_id", "player_name", "team"]
        ]
        .rename(columns={"player_name": "name", "team": "team_id"})
    )
    m = map_players(u, nba, load_overrides(s.overrides_path), sgo_team_abbr={t: t for t in u["team_id"]})
    ids = dict(zip(m["espn_player_id"], m["nba_player_id"]))
    return players.assign(nba_player_id=pd.array([ids.get(x) for x in players["espn_player_id"]], dtype="Int64"))


def sync_stats(s: Settings, con, seasons: list[str], source: str = "auto", refresh: bool = False,
               note: Callable[[str], None] = lambda m: None) -> dict:  # fmt: skip
    """Box scores: nba_api first (``auto``), else ESPN box scores from the sportsdataverse GitHub releases."""
    out: dict = {}
    for season in seasons:
        used = source
        if source in ("auto", "nba_api"):
            try:
                from .stats.nba import season_gamelogs

                df = season_gamelogs(season, s.raw_dir)
                out[season] = {"source": "nba_api", "player_games": db.write_player_stats(con, df)}
                continue
            except Exception as e:  # stats.nba.com unreachable / rate-limited
                if source == "nba_api":
                    raise
                note(f"{season}: nba_api unavailable ({type(e).__name__}); using ESPN box scores")
                used = "espn"
        if used == "espn":
            from .stats.espn import season_box

            players, teams = season_box(season, s.raw_dir, refresh)
            players = map_espn_players(s, con, players)
            out[season] = {
                "source": "espn",
                "player_games": db.write_player_stats(con, players),
                "team_games": db.upsert(con, "team_game_stats", teams),
                "unmapped_players": int(players.loc[players["nba_player_id"].isna(), "espn_player_id"].nunique()),
            }
    out["sgo_players_mapped"] = refresh_player_map(con, s)
    return out


# --- models ------------------------------------------------------------------------------------------------------


def train_team(s: Settings, con, valid_season: str | None = None) -> dict:
    from .models import team_pipeline as tp

    f = tp.features(con)
    done = f[f["margin"].notna()]
    vs = valid_season or sorted(done["season"].unique())[-1]
    m = tp.fit(f, vs)
    m.save(models_dir(s) / "team.pkl")
    v = done[done["season"] == vs]
    p = m.predict(v).merge(v[["game_key", "margin", "total"]], on="game_key")
    y = (p["margin"] > 0).astype(float)
    pp_ = p["p_home"].clip(1e-6, 1 - 1e-6)
    return {
        "trained_through": m.trained_through, "valid_season": vs, "games": len(v),
        "sigma_margin": round(m.sigma_margin, 2), "sigma_total": round(m.sigma_total, 2),
        "margin_rmse": round(float(np.sqrt(np.mean((p["margin"] - p["mu_margin"]) ** 2))), 2),
        "total_rmse": round(float(np.sqrt(np.mean((p["total"] - p["mu_total"]) ** 2))), 2),
        "win_logloss": round(float(-np.mean(y * np.log(pp_) + (1 - y) * np.log(1 - pp_))), 4),
    }  # fmt: skip


def train_props(s: Settings, con, valid_season: str | None = None) -> dict:
    from .backtest import log_loss
    from .models import props_pipeline as pp

    d = pp.frame(con)
    seasons = sorted(d.loc[d["minutes"].notna(), "season"].unique())
    vs = valid_season or seasons[-2]
    m = pp.fit_model(d, vs)
    e = pp.calibration_rows(m, d, pp.graded_lines(con), vs)
    cal = pp.Calibrator().fit(e)
    b = pp.PropsBundle(m, cal, vs, str(e["game_key"].max())[:10] if len(e) else None, {"calib_rows": len(e)})
    b.save(models_dir(s) / "props.pkl")
    per = {st: {"n": len(g), "market_ll": round(log_loss(g["p_market"], g["y"]), 4),
                "model_ll": round(log_loss(g["p_model"], g["y"]), 4)} for st, g in e.groupby("stat")}  # fmt: skip
    return {"valid_season": vs, **m.info, "calibration_rows": len(e), **per}


def run_backtest(
    s: Settings, con, start: str = "2026-01-16", end: str = "2026-06-30", props_valid: str = "2024-25",
    book: str = "draftkings", min_ev: float = 0.02, kelly: float = 0.25, cap: float = 0.03,
) -> dict:  # fmt: skip
    from . import backtest as bt

    res = bt.run(con, start, end, props_valid, bt.BetRules(min_ev=min_ev, kelly_fraction=kelly, cap=cap), book)
    bt.write_report(res, s.reports_dir)
    path = models_dir(s) / "team_calibrator.pkl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps(res["team_calibrator"]))
    return res


def models_ready(s: Settings) -> dict:
    d = models_dir(s)
    return {n: (d / f"{n}.pkl").exists() for n in ("team", "props", "team_calibrator")}


# --- bets --------------------------------------------------------------------------------------------------------


def bet_log_path(s: Settings) -> Path:
    return s.data_dir / "bets.csv"


def grade(s: Settings, con) -> dict:
    from . import picks as pk
    from .models.team_model import TeamModel

    path = bet_log_path(s)
    log = pk.read_log(path)
    if log.empty:
        return {"newly_graded": 0, "graded": 0, "open": 0}
    sigma = (14.0, 18.0)
    if (models_dir(s) / "team.pkl").exists():
        m = TeamModel.load(models_dir(s) / "team.pkl")
        sigma = (m.sigma_margin, m.sigma_total)
    before = int((log["status"] == "graded").sum())
    log = pk.grade_log(con, log, sigma)
    log.to_csv(path, index=False)
    return {"newly_graded": int((log["status"] == "graded").sum()) - before, **pk.summary(log)}


# --- one-button update -------------------------------------------------------------------------------------------


def update(
    s: Settings, con, max_objects: int = 60, note: Callable[[str], None] = lambda m: None, day: date | None = None
) -> dict:
    """Everything a day needs, in order: the season schedule, results and closing lines of finished games, this
    season's box scores, grading of logged bets, then a fresh odds snapshot of ``day``'s games (default today) and
    the model's pre-game numbers locked for the scorecard. Spends at most ``max_objects``."""
    out: dict = {}
    day = day or datetime.now(ET).date()
    note("Refreshing the schedule…")
    try:
        out["schedule"] = sync_schedule(s, con, refresh=True)
    except Exception as e:  # GitHub unreachable: carry on with what's stored
        out["schedule"] = {"error": f"{type(e).__name__}: {e}"}
    pend = pending_games(con)
    used = 0
    if len(pend):
        start = max(pd.Timestamp(pend["starts_at"].min()).to_pydatetime() - timedelta(hours=1),
                    datetime.now(UTC) - timedelta(days=4))  # fmt: skip
        note(f"Fetching results for {len(pend)} finished game(s)…")
        r = close(s, con, start, datetime.now(UTC), max_objects=max(1, max_objects // 2), command="update-close")
        used += r["objects"]
        out["results"] = r
    note("Refreshing this season's box scores…")
    try:
        out["box_scores"] = sync_stats(s, con, [current_season()], source="espn", refresh=True, note=note)
    except Exception as e:  # the season's file may not exist before opening night
        out["box_scores"] = {"error": f"{type(e).__name__}: {e}"}
    out["box_scores"]["filled_from_sgo"] = db.fill_box_from_sgo(con)
    note("Checking the injury report…")
    out["injuries"] = sync_injuries(s)
    note("Grading logged bets…")
    out["grade"] = grade(s, con)
    note(f"Fetching odds for {day:%a %b %d}…")
    r = collect_day(s, con, day, max_objects=max(1, max_objects - used))
    used += r["objects"]
    out["odds"] = r
    out["locked"] = lock_pregame(s, con)
    out["objects_used"] = used
    return out


def fetch_odds(s: Settings, con, day: date, max_objects: int = 25) -> dict:
    """Just the odds for one day (and the pre-game lock), for the Model vs Vegas page."""
    r = collect_day(s, con, day, max_objects)
    r["locked"] = lock_pregame(s, con)
    return r


def sync_injuries(s: Settings) -> dict:
    """ESPN's injury report -> data/injuries.csv (kept as is when ESPN can't be reached)."""
    from .stats import injuries

    try:
        d = injuries.fetch()
    except Exception as e:  # blocked network, ESPN changes: keep the last report
        return {"error": f"{type(e).__name__}: {e}"}
    s.data_dir.mkdir(parents=True, exist_ok=True)
    d.to_csv(s.data_dir / "injuries.csv", index=False)
    return {"players": len(d), "out": int(d["status"].map(injuries.is_out).sum())}


# --- schedule and pre-game lock --------------------------------------------------------------------------------


def sync_schedule(s: Settings, con, season: str | None = None, refresh: bool = False) -> dict:
    """This season's full schedule (ESPN via the sportsdataverse releases on GitHub; free)."""
    from .stats.espn import season_schedule

    season = season or current_season()
    sch = season_schedule(season, s.raw_dir, refresh)
    return {"season": season, "games": db.upsert(con, "schedule", sch)}


def lock_pregame(s: Settings, con) -> int:
    """Save the model's and the market's numbers for every game with odds that hasn't tipped, overwriting earlier
    saves, so after tip-off the scorecard grades the pre-game numbers (like the NFL app's kickoff lock)."""
    from . import picks as pk

    if not (models_dir(s) / "team.pkl").exists():
        return 0
    now = datetime.now(UTC)
    keys = con.execute(
        "SELECT DISTINCT e.game_key FROM events e JOIN odds_snapshots o USING (event_id) WHERE e.starts_at > ?", [now]
    ).df()["game_key"]
    if keys.empty:
        return 0
    b = pk.game_board(con, s, None)
    b = b[b["game_key"].isin(keys) & (pd.to_datetime(b["tip"], utc=True) > now)]
    if b.empty:
        return 0
    cols = ["game_key", "tip", "home", "away", "model_spread", "model_total", "model_p_home", "vegas_spread",
            "vegas_total", "market_p_home", "home_ml", "away_ml"]  # fmt: skip
    return db.upsert(con, "pregame", b[cols].assign(saved_at=now))


# --- seed data (lets a new machine start without re-downloading the 2026 history) ------------------------------


def export_seed(con, out_dir: Path = SEED_DIR) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for t in SEED_TABLES:
        q = f"SELECT * FROM {t}"
        if t == "closing_lines":
            q += f" WHERE {SEED_MARKETS} AND bookmaker IN {SEED_BOOKS}"
        elif t == "results":
            q += f" WHERE {SEED_MARKETS}"
        p = out_dir / f"{t}.parquet"
        con.execute(f"COPY ({q}) TO '{p.as_posix()}' (FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 19)")
        sizes[t] = round(p.stat().st_size / 1e6, 2)
    return sizes


def import_seed(con, seed_dir: Path = SEED_DIR) -> dict:
    """Load the seed tables (rows already in the database are kept). Returns, per table, the rows added this time
    and the rows now in the table; 'missing' when the seed file isn't there."""
    n = {}
    for t in SEED_TABLES:
        p = seed_dir / f"{t}.parquet"
        if not p.exists():
            n[t] = "missing seed file"
            continue
        before = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        con.execute(f"INSERT OR IGNORE INTO {t} BY NAME SELECT * FROM read_parquet('{p.as_posix()}')")
        total = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        n[t] = {"added": total - before, "total": total}
    return n


def import_seed_models(s: Settings, seed_dir: Path = SEED_DIR) -> None:
    """The team-market calibrator from the committed backtest (re-made by `backtest`)."""
    src, dst = seed_dir / "team_calibrator.pkl", models_dir(s) / "team_calibrator.pkl"
    if src.exists() and not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())


def needs_setup(con) -> bool:
    return con.execute("SELECT count(*) FROM team_game_stats").fetchone()[0] == 0


def connect(s: Settings) -> duckdb.DuckDBPyConnection:
    return db.connect(s.db_path)
