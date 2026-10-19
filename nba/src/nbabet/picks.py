"""Daily workflow: rank today's bets (team markets and props, every book, best price per selection) and keep a bet
log graded against results and closing lines (ROI and CLV).

Probabilities that are bet on are the calibrated model+market blends (props: train-props; team markets: the
calibrator `nbabet backtest` fits on its walk-forward rows, data/models/team_calibrator.pkl; without it team markets
show the model but are never bet)."""

from __future__ import annotations

import pickle
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from . import backtest as bt
from . import pricing
from .models import props_pipeline as pp
from .models import team_pipeline as tp
from .models.team_model import TeamModel
from .models.team_pricing import implied_mu, latest_quotes, price_game
from .sgo import parse

LOG_COLS = [
    "placed_at", "event_id", "game_key", "tip", "market", "player", "side", "line", "bookmaker", "odds", "p",
    "p_market", "ev", "stake", "odd_id", "status", "result", "score", "profit", "close_line", "p_close", "clv",
    "clv_ev",
]  # fmt: skip
FIRST = {"home", "over"}


def _first(side: str, p):
    return p if side in FIRST else 1 - p


def expected_out(s) -> pd.DataFrame:
    """Players expected to sit: the manual list (data/expected_out.csv) plus ESPN's injury report entries marked
    Out / Doubtful / suspended (data/injuries.csv, refreshed by Update everything)."""
    from .stats import injuries

    manual = pp.load_expected_out(s.data_dir / "expected_out.csv").assign(source="manual")
    inj = injuries.load(s.data_dir / "injuries.csv")
    out = inj["status"].map(injuries.is_out).astype(bool).to_numpy() if len(inj) else []
    inj = inj.loc[out, ["player", "team"]].assign(source="ESPN") if len(inj) else inj[["player", "team"]]
    return pd.concat([manual, inj], ignore_index=True).drop_duplicates("player")


def team_prices(
    con, model: TeamModel, cal: pp.Calibrator | None, date: str | None, out: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Every book price for moneyline / spread / total of upcoming games (on ``date``, Eastern), calibrated."""
    f = tp.features(con, out=out)
    up = f[f["margin"].isna()]
    if date:
        up = up[up["game_key"].str[:10] == date]
    if up.empty:
        return pd.DataFrame()
    ev = con.execute("SELECT event_id, game_key FROM events").df()
    q = latest_quotes(con).merge(ev, on="event_id")
    out = []
    for r in model.predict(up).itertuples():
        g = price_game(r._asdict(), q[q["game_key"] == r.game_key], model.sigma_margin, model.sigma_total)
        if g.empty:
            continue
        out.append(g.assign(game_key=r.game_key, tip=r.tip, player=f"{r.away} @ {r.home}"))
    if not out:
        return pd.DataFrame()
    p = pd.concat(out, ignore_index=True).merge(ev, on="game_key")
    p["p"] = np.nan
    if cal is not None:
        ok = p["p_market"].notna()
        pf = cal.predict(p.loc[ok, "market"], _first_arr(p[ok], "p_model"), _first_arr(p[ok], "p_market"))
        p.loc[ok, "p"] = np.where(p.loc[ok, "side"].isin(FIRST), pf, 1 - pf)
        known = p["market"].isin(list(cal.coefs))
        p.loc[~known, "p"] = np.nan
    win = p["p"] * (1 - p["p_push"])
    p["ev"] = [pricing.ev(w, o, pu) if pd.notna(w) else np.nan for w, o, pu in zip(win, p["odds"], p["p_push"])]
    p["kelly"] = [pricing.kelly(w, o, pu) if pd.notna(w) else 0.0 for w, o, pu in zip(win, p["odds"], p["p_push"])]
    p["edge"] = p["p"] - p["p_market"]
    return p


def _first_arr(d: pd.DataFrame, col: str) -> np.ndarray:
    return np.where(d["side"].isin(FIRST), d[col], 1 - d[col])


def prop_prices(con, bundle: pp.PropsBundle, date: str | None, out: pd.DataFrame | None) -> pd.DataFrame:
    d = pp.frame(con, out)
    q = pp.latest_prop_quotes(con)
    if date:
        q = q[q["game_key"].str[:10] == date]
    p = pp.price_props(bundle, d, q, pp.sgo_player_keys(con))
    if p.empty:
        return p
    return p.assign(market=p["stat"])


def select(prices: pd.DataFrame, rules: bt.BetRules) -> pd.DataFrame:
    """Best-EV book per selection (game, market, player, side), then the betting rules; ranked by EV."""
    if prices.empty:
        return prices
    p = prices.dropna(subset=["ev"])
    p = p.sort_values("ev", ascending=False).drop_duplicates(["game_key", "market", "player", "side"])
    p = p[p["ev"] >= rules.min_ev].copy()
    p["stake"] = [rules.bankroll * min(k, rules.cap) for k in p["kelly"]]
    return p[p["stake"] > 0].reset_index(drop=True)


def picks(con, s, date: str | None, rules: bt.BetRules, out: pd.DataFrame | None = None) -> pd.DataFrame:
    return select(all_prices(con, s, date, out), rules)


def all_prices(con, s, date: str | None, out: pd.DataFrame | None = None) -> pd.DataFrame:
    """Every priced book quote (team markets and props) for a date, before any betting rules."""
    models = s.data_dir / "models"
    frames = []
    if (models / "team.pkl").exists():
        cal = _load(models / "team_calibrator.pkl")
        frames.append(team_prices(con, TeamModel.load(models / "team.pkl"), cal, date, out))
    if (models / "props.pkl").exists():
        frames.append(prop_prices(con, pp.PropsBundle.load(models / "props.pkl"), date, out))
    frames = [f for f in frames if len(f)]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _load(path: Path):
    return pickle.loads(path.read_bytes()) if path.exists() else None


# --- bet log -----------------------------------------------------------------------------------------------------


def read_log(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=LOG_COLS)
    return pd.read_csv(path, dtype={"result": "object", "status": "object"})


def log_bets(path: Path, picked: pd.DataFrame) -> int:
    """Append picks to the bet log (skipping a selection already logged at the same book and line)."""
    log = read_log(path)
    new = picked.assign(placed_at=datetime.now(UTC).isoformat(timespec="seconds"), status="open")
    new = new.reindex(columns=LOG_COLS)
    if len(log):
        key = ["odd_id", "bookmaker", "line"]
        seen = set(map(tuple, log[key].astype(str).to_numpy()))
        new = new[[tuple(x) not in seen for x in new[key].astype(str).to_numpy()]]
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.concat([log, new], ignore_index=True).to_csv(path, index=False)
    return len(new)


def opposite(odd_id: str) -> str:
    """The other side of a two-way market: over <-> under, home <-> away (entity and side)."""
    parts = odd_id.split("-")
    swap = {"over": "under", "under": "over", "home": "away", "away": "home"}
    if parts[-2] in ("ml", "sp"):
        parts[1] = swap.get(parts[1], parts[1])
    parts[-1] = swap.get(parts[-1], parts[-1])
    return "-".join(parts)


def grade_log(con: duckdb.DuckDBPyConnection, log: pd.DataFrame, sigma=(14.0, 18.0), nb_k: float = 20.0):
    """Grade open bets of finished games: result at the bet's own line, profit, and CLV vs the consensus close."""
    log = log.copy()
    for c in ("result", "status", "close_line"):
        log[c] = log[c].astype(object)
    for i, b in log[log["status"] == "open"].iterrows():
        e = con.execute("SELECT status, home_score, away_score FROM events WHERE event_id = ?", [b.event_id]).fetchone()
        if not e or e[0] != "final":
            continue
        meta = parse.parse_odd_id(b.odd_id)
        res = con.execute(
            "SELECT score, outcome_at_close FROM results WHERE event_id = ? AND odd_id = ?", [b.event_id, b.odd_id]
        ).fetchone()
        if res is None:
            continue
        if res[1] == "void":
            result = "void"
        else:
            line = b.line if meta["bet_type"] != "ml" else None
            result = parse.grade(meta["bet_type"], meta["side"], meta["entity"], res[0], line, e[1], e[2])
        if result is None:
            continue
        dec = pricing.american_to_decimal(b.odds)
        log.loc[i, ["status", "result", "score"]] = ["graded", result, res[0]]
        log.loc[i, "profit"] = {"win": b.stake * (dec - 1), "loss": -b.stake}.get(result, 0.0)
        pc, cl = close_prob(con, b, meta, sigma, nb_k)
        if pc is not None:
            log.loc[i, ["close_line", "p_close", "clv", "clv_ev"]] = [cl, pc, pc - b.p_market, pc * dec - 1]
    return log


def close_prob(con, b, meta, sigma, nb_k):
    """De-vigged consensus closing chance of the bet's side at the bet's line (moved along a normal for team
    spreads / totals, a negative binomial for props, when the closing line differs)."""
    q = "SELECT close_odds, close_line FROM closing_lines WHERE event_id = ? AND odd_id = ? AND bookmaker = 'consensus'"
    a = con.execute(q, [b.event_id, b.odd_id]).fetchone()
    o = con.execute(q, [b.event_id, opposite(b.odd_id)]).fetchone()
    if not a or not o or a[0] is None or o[0] is None:
        return None, None
    p, cl = pricing.devig(a[0], o[0])[0], a[1]
    if meta["bet_type"] == "ml" or cl is None or cl == b.line:
        return p, cl
    over = meta["side"] == "over"
    if meta["bet_type"] == "ou" and meta["entity"] not in ("home", "away", "all"):
        mu = bt.nb_implied_mean(cl, p if over else 1 - p, nb_k)
        x, _, y = bt.nb_over(mu, nb_k, b.line)
        po = x / max(x + y, 1e-12)
        return (po if over else 1 - po), cl
    sd = sigma[0] if meta["bet_type"] == "sp" else sigma[1]
    if meta["bet_type"] == "sp":  # side's own margin must beat -line
        mu = implied_mu(-cl, p, sd)
        x, push, _ = (float(v) for v in pricing.over_line(mu, sd, -b.line))
        return x / max(1 - push, 1e-9), cl
    mu = implied_mu(cl, p if over else 1 - p, sd)
    x, push, y = (float(v) for v in pricing.over_line(mu, sd, b.line))
    po = x / max(1 - push, 1e-9)
    return (po if over else 1 - po), cl


def summary(log: pd.DataFrame) -> dict:
    g = log[(log["status"] == "graded") & (log["result"] != "void")]
    if g.empty:
        return {"graded": 0, "open": int((log["status"] == "open").sum())}
    return {
        "graded": len(g), "open": int((log["status"] == "open").sum()),
        "record": f"{(g['result'] == 'win').sum()}-{(g['result'] == 'loss').sum()}-{(g['result'] == 'push').sum()}",
        "staked": round(float(g["stake"].sum()), 2), "profit": round(float(g["profit"].sum()), 2),
        "roi": round(float(g["profit"].sum() / g["stake"].sum()), 4),
        "clv": round(float(g["clv"].mean()), 4) if g["clv"].notna().any() else None,
        "beat_close": round(float((g["clv"] > 0).mean()), 3) if g["clv"].notna().any() else None,
    }  # fmt: skip


def game_board(con, s, date: str | None, out: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per upcoming game: model vs market spread (home, betting sign), total and home win chance. ``out``:
    players expected to sit (default: expected_out(s))."""
    from .models.team_pricing import market_means

    path = s.data_dir / "models" / "team.pkl"
    if not path.exists():
        return pd.DataFrame()
    m = TeamModel.load(path)
    f = tp.features(con, out=expected_out(s) if out is None else out)
    up = f[f["margin"].isna()]
    if date:
        up = up[up["game_key"].str[:10] == date]
    if up.empty:
        return pd.DataFrame()
    q = latest_quotes(con).merge(con.execute("SELECT event_id, game_key FROM events").df(), on="event_id")
    rows = []
    for r in m.predict(up).itertuples():
        g = q[q["game_key"] == r.game_key]
        mk = market_means(g, m.sigma_margin, m.sigma_total)
        posted = _posted(g)
        if pd.isna(mk["mkt_p_home"]) and pd.notna(posted["home_ml"]) and pd.notna(posted["away_ml"]):
            mk["mkt_p_home"] = pricing.devig(posted["home_ml"], posted["away_ml"])[0]
        p_cover = p_over = np.nan
        if pd.notna(posted["vegas_spread"]):  # home covers when its margin beats -line (pushes excluded)
            a, push, _ = (float(x) for x in pricing.over_line(r.mu_margin, m.sigma_margin, -posted["vegas_spread"]))
            p_cover = a / max(1 - push, 1e-9)
        if pd.notna(posted["vegas_total"]):
            a, push, _ = (float(x) for x in pricing.over_line(r.mu_total, m.sigma_total, posted["vegas_total"]))
            p_over = a / max(1 - push, 1e-9)
        rows.append({
            "game_key": r.game_key, "tip": r.tip, "away": r.away, "home": r.home,
            "model_spread": -r.mu_margin, "market_spread": -mk["mkt_margin"], "model_total": r.mu_total,
            "market_total": mk["mkt_total"], "model_p_home": r.p_home, "market_p_home": mk["mkt_p_home"],
            **posted, "p_home_cover": p_cover, "p_over": p_over,
        })  # fmt: skip
    return pd.DataFrame(rows)


def _posted(g: pd.DataFrame) -> dict:
    """The consensus book's posted home spread, total and both moneylines for one game's latest quotes (the median
    across books when SportsGameOdds sends no consensus price for a market)."""
    c = g[g["bookmaker"] == "consensus"].drop_duplicates("odd_id").set_index("odd_id")
    books = g[g["bookmaker"] != "consensus"]

    def val(odd_id, col):
        if odd_id in c.index and pd.notna(c.at[odd_id, col]):
            return float(c.at[odd_id, col])
        x = books.loc[books["odd_id"] == odd_id, col].dropna()
        return float(x.median()) if len(x) else np.nan

    return {
        "vegas_spread": val("points-home-game-sp-home", "line"),
        "vegas_total": val("points-all-game-ou-over", "line"),
        "home_ml": val("points-home-game-ml-home", "odds"),
        "away_ml": val("points-away-game-ml-away", "odds"),
    }
