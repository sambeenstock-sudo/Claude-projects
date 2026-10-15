"""nbabet command line. Every command that calls SportsGameOdds logs the objects it used (data/usage_log.jsonl),
takes --dry-run (prints what it would request, spends nothing) and --max-objects (hard cap for that run)."""

from __future__ import annotations

import json
import logging
from datetime import UTC, date, datetime, timedelta

import typer

from . import db
from .config import CLOSE_RELIABLE_SINCE, LEAGUE, settings
from .ingest import ingest_events, refresh_player_map
from .sgo.client import Budget, SGOClient, log_usage, remaining_objects

app = typer.Typer(add_completion=False, help="NBA betting model on SportsGameOdds + nba_api.")
GAMES_PER_DAY = 7.5  # regular-season average, for object estimates


def _setup(verbose: bool = False):
    logging.basicConfig(level=logging.INFO if verbose else logging.WARNING, format="%(levelname)s %(message)s")
    s = settings()
    return s, db.connect(s.db_path)


def _iso(d: datetime) -> str:
    return d.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _report(command: str, s, budget: Budget, dry: bool, extra: dict) -> None:
    row = log_usage(s, command, budget, dry, extra)
    typer.echo(json.dumps(row, default=str))


def estimate_objects(start: date, end: date, con=None) -> int:
    """NBA games between two dates (inclusive): counted from the loaded box scores when they cover the range, else
    a rough calendar estimate (regular season ~7.5/day Oct 20 - Apr 15, playoffs ~1.2/day)."""
    if con is not None:
        n_games = con.execute(
            "SELECT count(DISTINCT game_key) FROM team_game_stats WHERE tip::DATE BETWEEN ? AND ?", [start, end]
        ).fetchone()[0]
        latest = con.execute("SELECT max(tip)::DATE, min(tip)::DATE FROM team_game_stats").fetchone()
        # trust the count only if the loaded box scores cover the whole range (or up to a few days ago)
        if latest[0] is not None and latest[1] <= start and latest[0] >= min(end, date.today() - timedelta(days=3)):
            return int(n_games)
        if latest[0] is not None and latest[1] <= start and n_games and end > latest[0]:
            return int(n_games + estimate_objects(latest[0] + timedelta(days=1), end))
    n = 0.0
    d = start
    while d <= end:
        md = (d.month, d.day)
        if md >= (10, 20) or md <= (4, 15):
            n += GAMES_PER_DAY
        elif md <= (6, 20):
            n += 1.2
        d += timedelta(days=1)
    return int(round(n))


@app.command()
def collect(
    days: float = typer.Option(2.0, help="look this many days ahead"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    max_objects: int = typer.Option(40),
    verbose: bool = typer.Option(False, "-v"),
):
    """Snapshot pre-tip odds for upcoming games (append-only, so line movement is kept). Schedule it, e.g.
    `0 10,15,18 * * * cd /path/to/nba && uv run nbabet collect >> data/collect.log 2>&1`."""
    s, con = _setup(verbose)
    now = datetime.now(UTC)
    params = {
        "leagueID": LEAGUE,
        "startsAfter": _iso(now),
        "startsBefore": _iso(now + timedelta(days=days)),
        "limit": 50,
    }
    budget = Budget(max_objects)
    if dry_run:
        est = max(1, round(days * GAMES_PER_DAY))
        typer.echo(f"would GET /events {params} (about {est} objects, 1 per game)")
        return _report("collect", s, budget, True, {"estimated_objects": est})
    events = list(SGOClient(s).paginate("/events", params, budget=budget))
    n = ingest_events(con, events, snapshot_ts=now)
    n["players_mapped"] = refresh_player_map(con, s)
    _report("collect", s, budget, False, n)


@app.command()
def close(
    days: float = typer.Option(3.0, help="finished games from this many days back"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    max_objects: int = typer.Option(60),
    verbose: bool = typer.Option(False, "-v"),
):
    """Closing lines, settled results and box scores for finished games."""
    s, con = _setup(verbose)
    now = datetime.now(UTC)
    _finished(s, con, now - timedelta(days=days), now, dry_run, max_objects, "close")


def _finished(s, con, start: datetime, end: datetime, dry_run: bool, max_objects: int | None, command: str):
    params = {
        "leagueID": LEAGUE,
        "finalized": "true",
        "startsAfter": _iso(start),
        "startsBefore": _iso(end),
        "expandResults": "true",
        "includeOpenCloseOdds": "true",
        "limit": 50,
    }
    budget = Budget(max_objects)
    est = estimate_objects(start.date(), end.date())
    if dry_run:
        typer.echo(f"would GET /events {params} (about {est} objects)")
        return _report(command, s, budget, True, {"estimated_objects": est})
    events = list(SGOClient(s).paginate("/events", params, budget=budget, use_cache=True))
    n = ingest_events(con, events)
    n["players_mapped"] = refresh_player_map(con, s)
    _report(command, s, budget, False, n)


@app.command()
def backfill(
    start: str = typer.Option(..., help="YYYY-MM-DD"),
    end: str = typer.Option(..., help="YYYY-MM-DD"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    max_objects: int = typer.Option(None, help="hard cap; required when the estimate is large"),
    yes: bool = typer.Option(False, "--yes", help="skip the confirmation for large pulls"),
    verbose: bool = typer.Option(False, "-v"),
):
    """Load finished games (results, box scores, closing lines) for a date range, if the plan allows it.

    Checks first, using one 1-object probe, that the API returns finished games for the range; stops with a message
    if not. Closing lines before 2026-01-01 aren't real pre-tip prices on SportsGameOdds, so older games load
    results and box scores only."""
    s, con = _setup(verbose)
    a = datetime.fromisoformat(start).replace(tzinfo=UTC)
    b = datetime.fromisoformat(end).replace(tzinfo=UTC) + timedelta(days=1)
    est = estimate_objects(a.date(), (b - timedelta(days=1)).date(), con)
    client = SGOClient(s)
    if start < CLOSE_RELIABLE_SINCE:
        typer.echo(
            f"note: games before {CLOSE_RELIABLE_SINCE} have no reliable pre-tip lines on SportsGameOdds; "
            "they load results and box scores only"
        )
    if dry_run:
        typer.echo(f"backfill {start}..{end}: about {est} objects")
        return _report("backfill", s, Budget(), True, {"estimated_objects": est})
    left = remaining_objects(client.usage())
    if left is not None and est > left:
        raise typer.Exit(_fail(f"about {est} objects needed, only {left} left this month"))
    if est > 100 and not yes and max_objects is None:
        typer.confirm(f"This pulls about {est} objects ({left} left this month). Continue?", abort=True)
    probe = client.get(
        "/events",
        {"leagueID": LEAGUE, "finalized": "true", "startsAfter": _iso(a), "startsBefore": _iso(b), "limit": 1},
        budget=Budget(),
    )
    if not probe.get("data"):
        raise typer.Exit(
            _fail(
                "the API returned no finished games for this range on your plan "
                f"(notice: {probe.get('notice') or 'none'}). Historical data needs Pro or a range "
                "that has games."
            )
        )
    if probe.get("notice"):
        typer.echo(f"API notice: {probe['notice']}")
    _finished(s, con, a, b, False, max_objects or est + 20, "backfill")


def _fail(msg: str) -> int:
    typer.echo(f"error: {msg}", err=True)
    return 1


@app.command("sync-stats")
def sync_stats(
    seasons: list[str] = typer.Argument(..., help="e.g. 2024-25 2025-26"),
    source: str = typer.Option("auto", help="auto (nba_api, then ESPN if unreachable), nba_api or espn"),
    refresh: bool = typer.Option(False, help="re-download cached files (the current season updates daily)"),
    verbose: bool = typer.Option(False, "-v"),
):
    """Pull box scores (no SportsGameOdds objects). nba_api: one request per season and season type. ESPN
    (sportsdataverse releases on GitHub): one file per season, with starters, DNPs, positions and tip times, plus
    team box scores for the team model."""
    s, con = _setup(verbose)
    out = {}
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
                    raise typer.Exit(_fail(f"nba_api {season}: {e}")) from e
                typer.echo(f"{season}: nba_api unavailable ({type(e).__name__}); using ESPN box scores")
                used = "espn"
        if used == "espn":
            from .stats.espn import season_box

            players, teams = season_box(season, s.raw_dir, refresh)
            players = map_espn_players(con, players)
            out[season] = {
                "source": "espn",
                "player_games": db.write_player_stats(con, players),
                "team_games": db.upsert(con, "team_game_stats", teams),
                "unmapped_players": int(players.loc[players["nba_player_id"].isna(), "espn_player_id"].nunique()),
            }
    out["sgo_players_mapped"] = refresh_player_map(con, s)
    typer.echo(json.dumps(out))


def map_espn_players(con, players):
    """Attach nba_api IDs to ESPN box-score rows (name + team, same matcher and overrides as SGO players)."""
    import pandas as pd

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
    m = map_players(u, nba, load_overrides(settings().overrides_path), sgo_team_abbr={t: t for t in u["team_id"]})
    ids = dict(zip(m["espn_player_id"], m["nba_player_id"]))
    return players.assign(nba_player_id=pd.array([ids.get(x) for x in players["espn_player_id"]], dtype="Int64"))


def _model_path(s):
    return s.data_dir / "models" / "team.pkl"


@app.command("train-team")
def train_team(
    valid_season: str = typer.Option(None, help="season for early stopping and error SDs (default: latest)"),
    verbose: bool = typer.Option(False, "-v"),
):
    """Fit the team model (margin and total) on box scores and save it to data/models/team.pkl."""
    import numpy as np

    from .models import team_pipeline as tp

    s, con = _setup(verbose)
    f = tp.features(con)
    done = f[f["margin"].notna()]
    vs = valid_season or sorted(done["season"].unique())[-1]
    m = tp.fit(f, vs)
    m.save(_model_path(s))
    v = done[done["season"] == vs]
    p = m.predict(v).merge(v[["game_key", "margin", "total"]], on="game_key")
    y = (p["margin"] > 0).astype(float)
    pp = p["p_home"].clip(1e-6, 1 - 1e-6)
    out = {
        "trained_through": m.trained_through,
        "valid_season": vs,
        "games": len(v),
        "sigma_margin": round(m.sigma_margin, 2),
        "sigma_total": round(m.sigma_total, 2),
        "margin_rmse": round(float(np.sqrt(np.mean((p["margin"] - p["mu_margin"]) ** 2))), 2),
        "total_rmse": round(float(np.sqrt(np.mean((p["total"] - p["mu_total"]) ** 2))), 2),
        "win_logloss": round(float(-np.mean(y * np.log(pp) + (1 - y) * np.log(1 - pp))), 4),
    }
    typer.echo(json.dumps(out))


@app.command()
def games(verbose: bool = typer.Option(False, "-v")):
    """Model vs market for every upcoming game with odds snapshots (run `collect` first)."""
    import pandas as pd

    from .models import team_pipeline as tp
    from .models.team_model import TeamModel
    from .models.team_pricing import latest_quotes, market_means

    s, con = _setup(verbose)
    m = TeamModel.load(_model_path(s))
    f = tp.features(con)
    up = f[f["margin"].isna()]
    q = latest_quotes(con).merge(con.execute("SELECT event_id, game_key FROM events").df(), on="event_id")
    rows = []
    for r in m.predict(up).itertuples():
        mk = market_means(q[q["game_key"] == r.game_key], m.sigma_margin, m.sigma_total)
        rows.append(
            {
                "game": f"{r.away} @ {r.home}",
                "tip": str(r.tip)[:16],
                "model_spread": round(-r.mu_margin, 1),
                "market_spread": round(-mk["mkt_margin"], 1),
                "model_total": round(r.mu_total, 1),
                "market_total": round(mk["mkt_total"], 1),
                "model_p_home": round(r.p_home, 3),
                "market_p_home": round(mk["mkt_p_home"], 3),
            }
        )
    typer.echo(pd.DataFrame(rows).to_string(index=False) if rows else "no upcoming games with odds")


def _expected_out(s, names: str | None):
    """Expected-out players: data/expected_out.csv (player,team) plus names given with --out."""
    import pandas as pd

    from .models import props_pipeline as pp

    out = pp.load_expected_out(s.data_dir / "expected_out.csv")
    if names:
        extra = pd.DataFrame({"player": [n.strip() for n in names.split(",") if n.strip()], "team": None})
        out = pd.concat([out, extra], ignore_index=True)
    return out


@app.command("train-props")
def train_props(
    valid_season: str = typer.Option(None, help="season for early stopping / dispersion (default: second latest)"),
    verbose: bool = typer.Option(False, "-v"),
):
    """Fit the props model (minutes x rate) and its model+market calibration on graded prop lines from the seasons
    after the validation season. Saves data/models/props.pkl."""
    import numpy as np

    from .models import props_pipeline as pp

    s, con = _setup(verbose)
    d = pp.frame(con)
    seasons = sorted(d.loc[d["minutes"].notna(), "season"].unique())
    vs = valid_season or seasons[-2]
    m = pp.fit_model(d, vs)
    e = pp.calibration_rows(m, d, pp.graded_lines(con), vs)
    cal = pp.Calibrator().fit(e)
    b = pp.PropsBundle(m, cal, vs, str(e["game_key"].max())[:10] if len(e) else None, {"calib_rows": len(e)})
    b.save(s.data_dir / "models" / "props.pkl")

    def ll(p, y):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return round(float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), 4)

    per = {}
    for st, g in e.groupby("stat"):  # in-sample for the calibrator; see `nbabet backtest` for out-of-sample
        per[st] = {"n": len(g), "market_ll": ll(g["p_market"], g["y"]), "model_ll": ll(g["p_model"], g["y"]),
                   "coefs": [round(x, 3) for x in cal.coefs.get(st, ())]}  # fmt: skip
    typer.echo(json.dumps({"valid_season": vs, **m.info, "nb_k": {k: round(v, 1) for k, v in m.nb_k.items()}, **per}))


@app.command("props")
def props_cmd(
    out: str = typer.Option(None, help="comma-separated players expected to sit (adds to data/expected_out.csv)"),
    min_ev: float = typer.Option(0.0, help="only show prices with at least this EV per unit"),
    top: int = typer.Option(40, help="rows to print"),
    verbose: bool = typer.Option(False, "-v"),
):
    """Price every player prop (pts, reb, ast and combos) of upcoming games at every book (run `collect` first)."""
    import pandas as pd

    from .models import props_pipeline as pp

    s, con = _setup(verbose)
    b = pp.PropsBundle.load(s.data_dir / "models" / "props.pkl")
    d = pp.frame(con, _expected_out(s, out))
    p = pp.price_props(b, d, pp.latest_prop_quotes(con), pp.sgo_player_keys(con))
    if p.empty:
        typer.echo("no upcoming props with odds (run `nbabet collect` first)")
        return
    p = p[p["ev"] >= min_ev].sort_values("ev", ascending=False)
    cols = ["game_key", "player", "stat", "side", "line", "bookmaker", "odds", "proj", "mu_min", "p", "p_market", "ev"]
    with pd.option_context("display.width", 200):
        typer.echo(p[cols].head(top).round(3).to_string(index=False))


@app.command()
def backtest(
    start: str = typer.Option("2026-01-16", help="first test date (reliable opens/closes start 2026-01-16)"),
    end: str = typer.Option("2026-06-30", help="last test date"),
    props_valid: str = typer.Option("2024-25", help="props model validation season (trained on earlier ones)"),
    min_ev: float = typer.Option(0.02, help="minimum EV per unit to bet"),
    book: str = typer.Option("draftkings", help="book whose opening prices are bet"),
    kelly: float = typer.Option(0.25, help="Kelly fraction"),
    cap: float = typer.Option(0.03, help="max stake as a share of bankroll"),
    verbose: bool = typer.Option(False, "-v"),
):
    """Walk-forward backtest at opening prices (team markets and props); writes reports/backtest.md and CSVs."""
    import pickle
    from pathlib import Path

    from . import backtest as bt

    s, con = _setup(verbose)
    res = bt.run(con, start, end, props_valid, bt.BetRules(min_ev=min_ev, kelly_fraction=kelly, cap=cap), book)
    files = bt.write_report(res, Path(__file__).resolve().parents[2] / "reports")
    path = s.data_dir / "models" / "team_calibrator.pkl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps(res["team_calibrator"]))
    typer.echo(res["by_stat"].round(4).to_string(index=False))
    typer.echo("wrote " + ", ".join(str(f.name) for f in files))


@app.command("picks")
def picks_cmd(
    date: str = typer.Option("today", help="game date (Eastern), YYYY-MM-DD or 'today'; 'all' = every upcoming game"),
    out: str = typer.Option(None, help="comma-separated players expected to sit (adds to data/expected_out.csv)"),
    markets: str = typer.Option(
        "ast,reb,ra", help="markets to bet: comma list of moneyline,spread,total,pts,reb,ast,pra,pr,pa,ra, or 'all'"
    ),
    min_ev: float = typer.Option(0.04, help="minimum EV per unit"),
    kelly: float = typer.Option(0.25, help="Kelly fraction"),
    cap: float = typer.Option(0.03, help="max stake as a share of bankroll"),
    bankroll: float = typer.Option(100.0, help="bankroll in units (stakes are printed in these units)"),
    log: bool = typer.Option(False, "--log", help="append the picks to the bet log (data/bets.csv)"),
    top: int = typer.Option(30, help="rows to print"),
    verbose: bool = typer.Option(False, "-v"),
):
    """Ranked bets for a date from the latest pre-tip odds (run `collect` first): best book per selection, EV at
    least --min-ev, fractional Kelly stakes. Writes reports/picks_<date>.csv."""
    from pathlib import Path

    import pandas as pd

    from . import backtest as bt
    from . import picks as pk
    from .sgo.parse import ET

    s, con = _setup(verbose)
    day = None if date == "all" else (datetime.now(ET).date().isoformat() if date == "today" else date)
    rules = bt.BetRules(min_ev=min_ev, kelly_fraction=kelly, cap=cap, bankroll=bankroll)
    p = pk.picks(con, s, day, rules, _expected_out(s, out))
    if markets != "all" and not p.empty:
        p = p[p["market"].isin([m.strip() for m in markets.split(",")])]
    if p.empty:
        typer.echo(f"no bets for {day or 'upcoming games'} (no odds collected, or nothing clears the rules)")
        return
    cols = ["tip", "player", "market", "side", "line", "bookmaker", "odds", "p", "p_market", "ev", "stake"]
    rep = Path(__file__).resolve().parents[2] / "reports" / f"picks_{day or 'all'}.csv"
    rep.parent.mkdir(parents=True, exist_ok=True)
    p.to_csv(rep, index=False)
    with pd.option_context("display.width", 220):
        tip = pd.to_datetime(p["tip"], utc=True).dt.tz_convert(ET).dt.strftime("%m-%d %H:%M ET")
        typer.echo(p[cols].head(top).assign(tip=tip).round(3).to_string(index=False))
    typer.echo(f"{len(p)} bets, {p['stake'].sum():.1f} units staked; wrote {rep.name}")
    if log:
        typer.echo(f"logged {pk.log_bets(s.data_dir / 'bets.csv', p)} new bets to data/bets.csv")


@app.command()
def grade(verbose: bool = typer.Option(False, "-v")):
    """Grade the bet log (data/bets.csv) against results (run `close` first): result at the bet's own line, profit,
    CLV vs the consensus close; prints running ROI and CLV."""
    from . import picks as pk
    from .models.team_model import TeamModel

    s, con = _setup(verbose)
    path = s.data_dir / "bets.csv"
    log = pk.read_log(path)
    if log.empty:
        typer.echo("bet log is empty (use `nbabet picks --log`)")
        return
    team = s.data_dir / "models" / "team.pkl"
    sigma = (14.0, 18.0)
    if team.exists():
        m = TeamModel.load(team)
        sigma = (m.sigma_margin, m.sigma_total)
    before = int((log["status"] == "graded").sum())
    log = pk.grade_log(con, log, sigma)
    log.to_csv(path, index=False)
    typer.echo(json.dumps({"newly_graded": int((log["status"] == "graded").sum()) - before, **pk.summary(log)}))


@app.command()
def reingest(verbose: bool = typer.Option(False, "-v")):
    """Rebuild the derived tables (events, closing lines, results, box scores) from the cached raw API responses
    after a parser change. Uses no API objects. Odds snapshots are the append-only record of what `collect` saw and
    are left alone."""
    s, con = _setup(verbose)
    con.execute("DELETE FROM closing_lines")
    con.execute("DELETE FROM results")
    files = sorted((s.raw_dir / "events").glob("*.json"))
    totals: dict = {}
    for f in files:
        raw = json.loads(f.read_text())
        n = ingest_events(con, raw["response"].get("data") or [])
        for k, v in n.items():
            totals[k] = totals.get(k, 0) + v
    totals["players_mapped"] = refresh_player_map(con, s)
    typer.echo(json.dumps({"files": len(files), **totals}))


@app.command()
def usage():
    """Objects used this month (from the API, free) and by this project (from the usage log)."""
    s = settings()
    u = SGOClient(s).usage()
    m = u["rateLimits"]["per-month"]
    typer.echo(
        json.dumps(
            {
                "tier": u.get("tier"),
                "month_used": m.get("current-entities"),
                "month_cap": m.get("max-entities"),
                "left": remaining_objects(u),
                "per_minute_requests": u["rateLimits"]["per-minute"].get("max-requests"),
            }
        )
    )


@app.command()
def status():
    """Row counts per table."""
    s, con = _setup()
    typer.echo(json.dumps(db.counts(con)))


if __name__ == "__main__":
    app()
