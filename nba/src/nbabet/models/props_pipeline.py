"""Props data flow: box scores + team features -> player frame -> PropsModel; graded prop lines -> calibration;
latest pre-tip prop quotes -> priced bets.

Calibration: the raw model alone over-projects overs and loses to the market, but it carries information the market
misses (assists most of all). Per stat, a logistic regression on logit(P model over) and logit(P market over) fit on
graded closing lines from games *after* the model's validation season gives the probability we bet on.
"""

from __future__ import annotations

import pickle
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from .. import pricing
from ..sgo.parse import norm_name
from . import player_features as pf
from . import props
from . import team_pipeline as tp

SGO_STAT = {
    "points": "pts", "rebounds": "reb", "assists": "ast", "points+rebounds+assists": "pra",
    "points+rebounds": "pr", "points+assists": "pa", "rebounds+assists": "ra",
}  # fmt: skip
PROP_STATS = tuple(SGO_STAT.values())
TRAIN_FROM = "2016-17"
OUT_COLS = ["player", "team"]  # expected-out CSV (data/expected_out.csv); team optional


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


# --- player rows -------------------------------------------------------------------------------------------------


def player_games(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute(
        "SELECT player_ref AS player_key, player_name, season, team, opp, home, game_key, tip, minutes, pts, reb, ast, "
        "starter, position FROM player_game_stats WHERE source IN ('espn', 'sgo_box')"
    ).df()


def sgo_player_keys(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """sgo_player_id -> player_key (the ESPN box-score key): nba_api ID when mapped, else a unique name match."""
    pl = con.execute(
        "SELECT p.sgo_player_id, p.name, p.nba_player_id, t.abbr AS team "
        "FROM players p LEFT JOIN teams t USING (team_id)"
    ).df()
    espn = con.execute(
        "SELECT player_ref, any_value(player_name) AS player_name FROM player_game_stats "
        "WHERE source IN ('espn', 'sgo_box') "
        "GROUP BY 1"
    ).df()
    refs = set(espn["player_ref"])
    by_name = espn.assign(nn=espn["player_name"].map(norm_name)).groupby("nn")["player_ref"].agg(lambda s: sorted(s))
    keys = []
    for n, nm in zip(pl["nba_player_id"], pl["name"]):
        k = str(int(n)) if pd.notna(n) and str(int(n)) in refs else None
        if k is None:
            c = by_name.get(norm_name(nm), [])
            k = c[0] if len(c) == 1 else None
        keys.append(k)
    return pl.assign(player_key=keys)[["sgo_player_id", "name", "team", "player_key"]]


def upcoming_rows(con, games: pd.DataFrame, out: pd.DataFrame | None = None) -> pd.DataFrame:
    """Placeholder player rows for upcoming games (no stats): every player with a prop quote on the event, on the
    team he last played for, minus the expected-out list."""
    if games.empty:
        return pd.DataFrame()
    q = con.execute(
        "SELECT DISTINCT e.game_key, s.entity AS sgo_player_id FROM odds_snapshots s JOIN events e USING (event_id) "
        "WHERE s.snapshot_ts < e.starts_at AND s.entity NOT IN ('home', 'away', 'all')"
    ).df()
    q = q[q["game_key"].isin(games["game_key"])].merge(sgo_player_keys(con), on="sgo_player_id")
    q = q.dropna(subset=["player_key"])
    last = con.execute(
        "SELECT player_ref AS player_key, arg_max(team, tip) AS last_team, arg_max(position, tip) AS position, "
        "arg_max(player_name, tip) AS player_name FROM player_game_stats "
        "WHERE source IN ('espn', 'sgo_box') AND minutes > 0 "
        "GROUP BY 1"
    ).df()
    q = q.merge(last, on="player_key")
    g = games[["game_key", "season", "tip", "home", "away"]]
    q = q.merge(g, on="game_key")
    q = q[(q["last_team"] == q["home"]) | (q["last_team"] == q["away"])]
    q["team"] = q["last_team"]
    q["home"], q["opp"] = q["team"] == q["home"], np.where(q["team"] == q["home"], q["away"], q["home"])
    if out is not None and len(out):
        q = q[~q["player_name"].map(norm_name).isin(out["player"].map(norm_name))]
    rows = q.drop_duplicates(["game_key", "player_key"])
    return rows.assign(minutes=np.nan, pts=np.nan, reb=np.nan, ast=np.nan, starter=np.nan, upcoming=True)[
        ["player_key", "player_name", "season", "team", "opp", "home", "game_key", "tip", "minutes", "pts", "reb",
         "ast", "starter", "position", "sgo_player_id", "upcoming"]
    ]  # fmt: skip


def load_expected_out(path: Path) -> pd.DataFrame:
    """Players expected to sit (one per line, `player,team`); missing file = nobody out."""
    if not path.exists():
        return pd.DataFrame(columns=OUT_COLS)
    d = pd.read_csv(path, comment="#")
    return d.reindex(columns=OUT_COLS)


def expected_missing(pgs: pd.DataFrame, games: pd.DataFrame, out: pd.DataFrame, window: int = 10) -> pd.DataFrame:
    """Team availability rows (availability.team_missing layout) for upcoming games from the expected-out list:
    each player's average minutes / points over his last ``window`` games and whether he usually starts."""
    if out is None or out.empty or games.empty:
        return pd.DataFrame(columns=["game_key", "team", "missing_min", "missing_pts", "missing_n", "missing_starters"])
    played = pgs[pgs["minutes"].fillna(0) > 0].sort_values("tip")
    played = played.assign(nn=played["player_name"].map(norm_name))
    rows = []
    for o in out.itertuples():
        h = played[played["nn"] == norm_name(o.player)]
        if pd.notna(o.team) and str(o.team):
            h = h[h["team"] == o.team]
        if h.empty:
            continue
        team = h["team"].iloc[-1]
        h = h[h["team"] == team].tail(window)
        st = float(h["starter"].fillna(False).astype(float).mean() >= 0.5)
        for gk in games.loc[(games["home"] == team) | (games["away"] == team), "game_key"]:
            rows.append((gk, team, h["minutes"].mean(), h["pts"].mean(), 1, st))
    m = pd.DataFrame(rows, columns=["game_key", "team", "missing_min", "missing_pts", "missing_n", "missing_starters"])
    return m.groupby(["game_key", "team"], as_index=False).sum()


def frame(con: duckdb.DuckDBPyConnection, out: pd.DataFrame | None = None, lag: bool = False) -> pd.DataFrame:
    """Model rows for every finished player-game and every expected player in upcoming SGO games (``lag``: team
    availability as known before the opening line, see availability.lag_missing)."""
    pgs = player_games(con)
    up = tp.upcoming_games(con)
    team_f = tp.features(con, expected_missing(pgs, up, out), lag_availability=lag, out=out)
    rows = upcoming_rows(con, up, out)
    allp = pd.concat([pgs.assign(sgo_player_id=None), rows], ignore_index=True) if len(rows) else pgs
    f = pf.player_frame(allp)
    return props.add_context(f, pf.opponent_allowed(f), team_f)


# --- graded lines + calibration ----------------------------------------------------------------------------------


def graded_lines(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Consensus closing line, consensus and fair odds, and the result of every reliable player prop (pushes and
    void props dropped). One row per game, player, stat."""
    stats = tuple(SGO_STAT)
    cl = con.execute(
        f"""SELECT e.game_key, e.starts_at AS tip, cl.event_id, cl.entity AS sgo_player_id, cl.stat_id, cl.side,
        cl.bookmaker, cl.open_odds, cl.open_line, cl.close_odds, cl.close_line FROM closing_lines cl
        JOIN events e USING (event_id) WHERE cl.period = 'game' AND cl.bet_type = 'ou'
        AND cl.bookmaker IN ('consensus', 'consensus_fair') AND cl.stat_id IN {stats}
        AND cl.entity NOT IN ('home', 'away', 'all')"""
    ).df()
    if cl.empty:
        return cl
    w = cl.pivot_table(
        index=["game_key", "tip", "event_id", "sgo_player_id", "stat_id"],
        columns=["bookmaker", "side"],
        values=["open_odds", "open_line", "close_odds", "close_line"],
        aggfunc="first",
    )
    w.columns = ["_".join(c) for c in w.columns]
    w = w.reset_index()
    ren = {
        "close_line_consensus_over": "line", "close_line_consensus_under": "line_under",
        "close_odds_consensus_over": "odds_over",
        "close_odds_consensus_under": "odds_under", "close_odds_consensus_fair_over": "fair_over",
        "close_odds_consensus_fair_under": "fair_under", "open_line_consensus_over": "open_line",
        "open_line_consensus_under": "open_line_under", "open_odds_consensus_over": "open_over",
        "open_odds_consensus_under": "open_under",
    }  # fmt: skip
    w = w.rename(columns=ren).reindex(
        columns=["game_key", "tip", "event_id", "sgo_player_id", "stat_id", *ren.values()]
    )
    res = con.execute(
        f"""SELECT event_id, entity AS sgo_player_id, stat_id, score, outcome_at_close FROM results
        WHERE side = 'over' AND period = 'game' AND bet_type = 'ou' AND stat_id IN {stats}"""
    ).df()
    w = w.merge(res, on=["event_id", "sgo_player_id", "stat_id"])
    w = w[(w["outcome_at_close"] != "void") & (w["line"] == w["line_under"]) & (w["score"] != w["line"])]
    w = w.dropna(subset=["line", "odds_over", "odds_under", "score"])
    w["stat"] = w["stat_id"].map(SGO_STAT)
    w["y"] = (w["score"] > w["line"]).astype(float)
    # de-vig the consensus over/under at the consensus line (SGO's fair odds are quoted at their own fair line,
    # which differs from the book line about a third of the time)
    w["p_market"] = [pricing.devig(a, b)[0] for a, b in zip(w["odds_over"], w["odds_under"])]
    return w.merge(sgo_player_keys(con)[["sgo_player_id", "player_key"]], on="sgo_player_id").dropna(
        subset=["player_key"]
    )


def model_probs(m: props.PropsModel, means: pd.DataFrame, lines: pd.DataFrame, n: int = 3000) -> pd.DataFrame:
    """P(over), P(push) and projection for each (game_key, player_key, stat, line) row, from joint simulations."""
    mi = means.set_index(["game_key", "player_key"])
    out = []
    for (gk, pk), g in lines.groupby(["game_key", "player_key"], sort=False):
        if (gk, pk) not in mi.index:
            continue
        row = mi.loc[(gk, pk)]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        dr = m.simulate(row, n=n, seed=zlib.crc32(f"{gk}|{pk}".encode()))  # stable across runs
        for r in g.itertuples():
            o, push, u = props.p_over(dr[r.stat], r.line)
            out.append(
                {"idx": r.Index, "p_model": o / max(o + u, 1e-9), "p_push": push, "proj": float(dr[r.stat].mean())}
            )
    p = pd.DataFrame(out).set_index("idx") if out else pd.DataFrame(columns=["p_model", "p_push", "proj"])
    return lines.join(p, how="inner")


@dataclass
class Calibrator:
    """Per-stat logistic regression of the over outcome on logit(model) and logit(market)."""

    coefs: dict = field(default_factory=dict)  # stat -> (intercept, b_model, b_market)
    n: dict = field(default_factory=dict)

    def fit(self, e: pd.DataFrame, min_n: int = 300) -> Calibrator:
        for st, g in e.groupby("stat"):
            if len(g) < min_n:
                continue
            c = LogisticRegression(C=1.0).fit(np.c_[logit(g["p_model"]), logit(g["p_market"])], g["y"])
            self.coefs[st] = (float(c.intercept_[0]), float(c.coef_[0][0]), float(c.coef_[0][1]))
            self.n[st] = len(g)
        return self

    def predict(self, stat, p_model, p_market) -> np.ndarray:
        """Calibrated P(over); stats without a fit fall back to the market."""
        stat, pm, pk = np.asarray(stat), logit(p_model), logit(p_market)
        z = pk.copy()
        for st, (a, b1, b2) in self.coefs.items():
            s = stat == st
            z[s] = a + b1 * pm[s] + b2 * pk[s]
        return 1 / (1 + np.exp(-z))


@dataclass
class PropsBundle:
    model: props.PropsModel
    calibrator: Calibrator
    valid_season: str
    calib_through: str | None = None
    info: dict = field(default_factory=dict)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(pickle.dumps(self))

    @staticmethod
    def load(path: Path) -> PropsBundle:
        return pickle.loads(path.read_bytes())


def fit_model(d: pd.DataFrame, valid_season: str) -> props.PropsModel:
    done = d[d["minutes"].notna() & (d["season"] >= TRAIN_FROM)]
    return props.PropsModel().fit(done[done["season"] < valid_season], done[done["season"] == valid_season])


def calibration_rows(m: props.PropsModel, d: pd.DataFrame, lines: pd.DataFrame, after_season: str) -> pd.DataFrame:
    """Model vs market on graded lines of games after ``after_season`` (out of sample for the model)."""
    later = d[(d["season"] > after_season) & d["minutes"].notna()].dropna(subset=["min_l10"])
    lines = lines[lines["game_key"].isin(later["game_key"])]
    return model_probs(m, m.predict_means(later), lines)


# --- pricing upcoming props --------------------------------------------------------------------------------------


LATEST_PROPS = """
SELECT e.game_key, e.starts_at AS tip, s.* FROM odds_snapshots s JOIN events e USING (event_id)
WHERE s.snapshot_ts < e.starts_at AND s.period = 'game' AND s.bet_type = 'ou'
  AND s.entity NOT IN ('home', 'away', 'all') AND e.status IN ('scheduled', 'live')
QUALIFY row_number() OVER (PARTITION BY s.event_id, s.odd_id, s.bookmaker ORDER BY s.snapshot_ts DESC) = 1
"""


def latest_prop_quotes(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    q = con.execute(LATEST_PROPS).df()
    q = q[q["stat_id"].isin(list(SGO_STAT))]
    return q.assign(stat=q["stat_id"].map(SGO_STAT))


def price_props(b: PropsBundle, d: pd.DataFrame, quotes: pd.DataFrame, keys: pd.DataFrame) -> pd.DataFrame:
    """One row per book price: model, market and calibrated chance of the side at the book's line, and EV.

    The market's chance at a line is the de-vigged consensus over/under at that line when the consensus is there,
    else the book's own two sides at that line; prices without either are skipped."""
    if quotes.empty:
        return pd.DataFrame()
    q = quotes.merge(keys[["sgo_player_id", "player_key", "name"]], left_on="entity", right_on="sgo_player_id")
    q = q[q["odds"].notna() & q["line"].notna()]
    up = d[d["minutes"].isna() & d["game_key"].isin(q["game_key"])].dropna(subset=["min_l10"])
    if up.empty or q.empty:
        return pd.DataFrame()
    means = b.model.predict_means(up)
    k = ["game_key", "player_key", "stat", "line"]
    pairs = q.pivot_table(index=[*k, "bookmaker"], columns="side", values="odds", aggfunc="first").reset_index()
    pairs = pairs.dropna(subset=["over", "under"])
    pairs["p_mkt"] = [pricing.devig(o, u)[0] for o, u in zip(pairs["over"], pairs["under"])]
    cons = pairs[pairs["bookmaker"] == "consensus"].set_index(k)["p_mkt"]
    own = pairs.set_index([*k, "bookmaker"])["p_mkt"]
    books = q[q["bookmaker"] != "consensus"]
    mp = model_probs(b.model, means, books[k].drop_duplicates().reset_index(drop=True)).set_index(k)
    mm = means.set_index(["game_key", "player_key"])["mu_min"]
    rows = []
    for r in books.itertuples():
        kl = (r.game_key, r.player_key, r.stat, r.line)
        if kl not in mp.index:
            continue
        pk_over = cons.get(kl, own.get((*kl, r.bookmaker), np.nan))
        if pd.isna(pk_over):
            continue
        lr = mp.loc[kl]
        if isinstance(lr, pd.DataFrame):
            lr = lr.iloc[0]
        pm_over, push = float(lr["p_model"]), float(lr["p_push"])
        p_cal = float(b.calibrator.predict([r.stat], [pm_over], [pk_over])[0])
        over = r.side == "over"
        side = (lambda x: x) if over else (lambda x: 1 - x)
        win = side(p_cal) * (1 - push)
        rows.append({
            "event_id": r.event_id, "odd_id": r.odd_id, "game_key": r.game_key, "tip": r.tip, "player": r.name,
            "player_key": r.player_key, "stat": r.stat,
            "side": r.side, "line": r.line, "bookmaker": r.bookmaker, "odds": r.odds, "proj": float(lr["proj"]),
            "mu_min": float(mm.get((r.game_key, r.player_key), np.nan)), "p_model": side(pm_over),
            "p_market": side(pk_over), "p": side(p_cal), "p_push": push, "edge": side(p_cal) - side(pk_over),
            "ev": pricing.ev(win, r.odds, push), "kelly": pricing.kelly(win, r.odds, push),
        })  # fmt: skip
    return pd.DataFrame(rows)
