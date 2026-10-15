"""Walk-forward backtest at opening prices, with closing-line value as the main yardstick.

Information rules (no leakage):
- Features use only games before tip, and team availability is what was known before the opening line (who sat
  the team's previous game; availability.lag_missing), not who actually took the floor.
- The team model is refit at the start of every test month on games before that month (early stopping and error SDs
  on the last 60 days before it). The props model is trained on seasons before the test season.
- Calibrators (logit model + logit market -> outcome) are refit every month on graded lines from earlier months only;
  until one has enough rows the probability is the market's and nothing is bet.
- Bets are placed at the consensus OPEN price and line; CLV compares that price with the de-vigged consensus CLOSE
  at the same line (moved along a normal / negative binomial curve when the line moved).
"""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from . import pricing
from .models import props_pipeline as pp
from .models import team_pipeline as tp
from .models.props import PropsModel
from .models.team_model import TeamModel
from .models.team_pricing import implied_mu

TEAM_MARKETS = ("moneyline", "spread", "total")


@dataclass
class BetRules:
    min_ev: float = 0.02  # EV per unit at the bet price
    kelly_fraction: float = 0.25
    cap: float = 0.03  # max stake as a share of bankroll
    bankroll: float = 100.0  # units; stakes don't compound so months are comparable


def months(start: str, end: str) -> list[pd.Timestamp]:
    return list(pd.date_range(pd.Timestamp(start).to_period("M").to_timestamp(), end, freq="MS"))


def _date(gk: pd.Series) -> pd.Series:
    return pd.to_datetime(gk.str[:10])


# --- count distributions (prop line moves) -----------------------------------------------------------------------


def nb_over(mean: float, k: float, line: float) -> tuple[float, float, float]:
    """(over, push, under) for a negative binomial count with this mean and dispersion k (variance mean + mean²/k)."""
    p = k / (k + mean)
    under = float(stats.nbinom.cdf(np.ceil(line) - 1, k, p))
    push = float(stats.nbinom.pmf(line, k, p)) if float(line).is_integer() else 0.0
    return 1 - under - push, push, under


def nb_implied_mean(line: float, p_over: float, k: float) -> float:
    """Mean that gives ``p_over`` (pushes excluded) above ``line``."""
    lo, hi = 0.01, 4 * line + 20
    for _ in range(60):
        mid = (lo + hi) / 2
        o, _, u = nb_over(mid, k, line)
        if o / max(o + u, 1e-12) < p_over:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# --- team markets ------------------------------------------------------------------------------------------------


TEAM_LINES = """
SELECT e.event_id, e.game_key, e.home_score, e.away_score, cl.bet_type, cl.side, cl.close_odds, cl.close_line
FROM closing_lines cl JOIN events e USING (event_id)
WHERE cl.bookmaker = 'consensus' AND cl.period = 'game' AND cl.stat_id = 'points'
  AND ((cl.bet_type IN ('ml', 'sp') AND cl.entity IN ('home', 'away')) OR (cl.bet_type = 'ou' AND cl.entity = 'all'))
  AND e.status = 'final'
"""


BOOK_OPENS = """
SELECT event_id, entity, stat_id, bet_type, side, open_odds, open_line FROM closing_lines
WHERE bookmaker = ? AND period = 'game' AND bet_type IN ('ml', 'sp', 'ou') AND open_odds IS NOT NULL
"""


def book_opens(con: duckdb.DuckDBPyConnection, book: str) -> pd.DataFrame:
    """A real book's opening two-way price: event_id, entity ('home' for game sides, 'all' for game totals, the SGO
    player for props), stat_id, bet_type, open_line (home / over view), open_a (home / over), open_b.

    The consensus "open" is not bettable: about 1 prop in 6 opens at a placeholder +100 / +100 and its average vig is
    2.7% against ~6% at real books, so backtests bet at one book's own opening prices."""
    d = con.execute(BOOK_OPENS, [book]).df()
    side_mkt = d["bet_type"].isin(["ml", "sp"])  # both sides of a game ml / spread under one key
    d.loc[side_mkt, "entity"] = d.loc[side_mkt, "entity"].replace({"away": "home"})
    k = ["event_id", "entity", "stat_id", "bet_type"]
    w = d.pivot_table(index=k, columns="side", values=["open_odds", "open_line"], aggfunc="first")
    w.columns = ["_".join(c) for c in w.columns]
    w = w.reset_index()
    out = []
    for a, b in (("home", "away"), ("over", "under")):
        if f"open_odds_{a}" not in w or f"open_odds_{b}" not in w:
            continue
        x = w.dropna(subset=[f"open_odds_{a}", f"open_odds_{b}"])
        if a == "home":  # spread lines are each side's own: home -3.5 pairs with away +3.5
            ok = (x["bet_type"] == "ml") | (x[f"open_line_{a}"] == -x[f"open_line_{b}"])
        else:
            ok = x[f"open_line_{a}"] == x[f"open_line_{b}"]
        x = x[ok]
        out.append(pd.DataFrame({**{c: x[c] for c in k}, "open_line": x[f"open_line_{a}"],
                                 "open_a": x[f"open_odds_{a}"], "open_b": x[f"open_odds_{b}"]}))  # fmt: skip
    return pd.concat(out, ignore_index=True)


def team_lines(con: duckdb.DuckDBPyConnection, opens: pd.DataFrame) -> pd.DataFrame:
    """One row per game and market: ``opens`` (book_opens) price and the consensus close pair (first side = home or
    over)."""
    d = con.execute(TEAM_LINES).df()
    rows = []
    for (ev, gk, bt), g in d.groupby(["event_id", "game_key", "bet_type"]):
        a, b = ("home", "away") if bt in ("ml", "sp") else ("over", "under")
        s = g.set_index("side")
        if a not in s.index or b not in s.index:
            continue
        x, y = s.loc[a], s.loc[b]
        rows.append({
            "event_id": ev, "game_key": gk, "bet_type": bt, "market": {"ml": "moneyline", "sp": "spread",
            "ou": "total"}[bt], "margin": x["home_score"] - x["away_score"],
            "total": x["home_score"] + x["away_score"], "close_line": x["close_line"], "close_a": x["close_odds"],
            "close_b": y["close_odds"],
        })  # fmt: skip
    t = pd.DataFrame(rows).dropna(subset=["close_a", "close_b"])
    o = opens[(opens["stat_id"] == "points") & (opens["entity"] == np.where(opens["bet_type"] == "ou", "all", "home"))]
    t = t.merge(o.drop(columns=["entity", "stat_id"]), on=["event_id", "bet_type"])
    sp = t["market"] != "moneyline"
    return t[~sp | (t["open_line"].notna() & t["close_line"].notna())].reset_index(drop=True)


def walk_forward_team(f: pd.DataFrame, test_start: str, test_end: str, valid_days: int = 60) -> pd.DataFrame:
    """Out-of-sample team predictions: refit at the start of each month on everything before it."""
    done = f[f["margin"].notna() & (f["season"] >= tp.TRAIN_FROM)].copy()
    done["d"] = _date(done["game_key"])
    out = []
    for m0 in months(test_start, test_end):
        m1 = m0 + pd.offsets.MonthBegin(1)
        test = done[(done["d"] >= max(m0, pd.Timestamp(test_start))) & (done["d"] < m1)]
        if test.empty:
            continue
        before = done[done["d"] < m0]
        cut = m0 - pd.Timedelta(days=valid_days)
        m = TeamModel().fit(before[before["d"] < cut], before[before["d"] >= cut])
        p = m.predict(test)
        out.append(p.assign(sigma_margin=m.sigma_margin, sigma_total=m.sigma_total, month=f"{m0:%Y-%m}"))
    return pd.concat(out, ignore_index=True)


def team_rows(pred: pd.DataFrame, lines: pd.DataFrame) -> pd.DataFrame:
    """Per game and market, the first side's (home / over) chances at the OPEN line: model, open market, close market
    (moved to the open line), and the outcome (1 / 0, push = NaN)."""
    d = lines.merge(pred, on="game_key")
    rows = []
    for r in d.itertuples():
        po = pricing.devig(r.open_a, r.open_b)[0]
        pc = pricing.devig(r.close_a, r.close_b)[0]
        if r.market == "moneyline":
            pm, push, y = r.p_home, 0.0, float(r.margin > 0)
        else:
            if r.market == "spread":  # home covers: margin > -line
                mu, sd, thr, out = r.mu_margin, r.sigma_margin, -r.open_line, r.margin
                cmu = implied_mu(-r.close_line, pc, sd)
            else:
                mu, sd, thr, out = r.mu_total, r.sigma_total, r.open_line, r.total
                cmu = implied_mu(r.close_line, pc, sd)
            a, push, _ = (float(x) for x in pricing.over_line(mu, sd, thr))
            pm = a / max(1 - push, 1e-9)
            ca, cpush, _ = (float(x) for x in pricing.over_line(cmu, sd, thr))
            pc = ca / max(1 - cpush, 1e-9)
            y = np.nan if out == thr else float(out > thr)
        rows.append({
            "game_key": r.game_key, "month": r.month, "stat": r.market, "line": r.open_line, "p_model": pm,
            "p_market": po, "p_close": pc, "p_push": push, "y": y, "odds_a": r.open_a, "odds_b": r.open_b,
        })  # fmt: skip
    return pd.DataFrame(rows)


# --- props -------------------------------------------------------------------------------------------------------


def props_rows(m: PropsModel, d: pd.DataFrame, lines: pd.DataFrame, opens: pd.DataFrame, test_start: str):
    """Per graded prop, the over's chances at the book's OPEN line: model, open market (the book's own pair),
    close market (consensus, moved to the open line along a negative binomial), and the outcome at the open line."""
    lines = lines[_date(lines["game_key"]) >= pd.Timestamp(test_start)].drop(
        columns=["open_line", "open_over", "open_under", "open_line_under"]
    )
    o = opens[opens["bet_type"] == "ou"].rename(columns={"entity": "sgo_player_id", "open_a": "open_over",
                                                          "open_b": "open_under"})  # fmt: skip
    lines = lines.merge(o.drop(columns="bet_type"), on=["event_id", "sgo_player_id", "stat_id"])
    played = d[d["minutes"].notna() & d["game_key"].isin(lines["game_key"])].dropna(subset=["min_l10"])
    means = m.predict_means(played)
    q = lines.assign(line=lines["open_line"])[["game_key", "player_key", "stat", "line"]].reset_index(drop=True)
    mp = pp.model_probs(m, means, q)
    e = lines.reset_index(drop=True).join(mp[["p_model", "p_push", "proj"]], how="inner")
    k = {**m.nb_k, "pra": m.nb_k["pts"], "pr": m.nb_k["pts"], "pa": m.nb_k["pts"], "ra": m.nb_k["reb"]}
    rows = []
    for r in e.itertuples():
        po = pricing.devig(r.open_over, r.open_under)[0]
        pc = r.p_market  # de-vigged consensus close at the close line
        if r.line != r.open_line:
            mu = nb_implied_mean(r.line, pc, k[r.stat])
            o, _, u = nb_over(mu, k[r.stat], r.open_line)
            pc = o / max(o + u, 1e-12)
        y = np.nan if r.score == r.open_line else float(r.score > r.open_line)
        rows.append({
            "game_key": r.game_key, "month": r.game_key[:7], "stat": r.stat, "player_key": r.player_key,
            "line": r.open_line, "p_model": r.p_model, "p_market": po, "p_close": pc, "p_push": r.p_push, "y": y,
            "odds_a": r.open_over, "odds_b": r.open_under, "proj": r.proj,
        })  # fmt: skip
    return pd.DataFrame(rows)


# --- calibration and bets ----------------------------------------------------------------------------------------


def calibrate_walk_forward(rows: pd.DataFrame, min_n: int) -> pd.DataFrame:
    """p_cal for every row from a calibrator fit on earlier months only (market when too few rows)."""
    rows = rows.copy()
    rows["p_cal"] = rows["p_market"]
    for mo in sorted(rows["month"].unique()):
        hist = rows[(rows["month"] < mo) & rows["y"].notna()]
        if hist.empty:
            continue
        c = pp.Calibrator().fit(hist, min_n=min_n)
        cur = rows["month"] == mo
        rows.loc[cur, "p_cal"] = c.predict(rows.loc[cur, "stat"], rows.loc[cur, "p_model"], rows.loc[cur, "p_market"])
        rows.loc[cur, "calibrated"] = rows.loc[cur, "stat"].isin(list(c.coefs))
    rows["calibrated"] = rows["calibrated"].fillna(False).astype(bool)
    return rows


def bets(rows: pd.DataFrame, rules: BetRules, prob: str = "p_cal") -> pd.DataFrame:
    """Every side with EV >= min_ev at the open price; ¼ Kelly stake capped; profit and CLV per bet."""
    out = []
    for r in rows.itertuples():
        p_first = getattr(r, prob)
        if prob == "p_cal" and not r.calibrated:
            continue
        for first, odds in ((True, r.odds_a), (False, r.odds_b)):
            p = p_first if first else 1 - p_first
            win = p * (1 - r.p_push)
            ev = pricing.ev(win, odds, r.p_push)
            if ev < rules.min_ev:
                continue
            stake = rules.bankroll * min(pricing.kelly(win, odds, r.p_push, rules.kelly_fraction, rules.cap), rules.cap)
            if stake <= 0:
                continue
            dec = pricing.american_to_decimal(odds)
            if np.isnan(r.y):
                profit = 0.0
            else:
                won = r.y == 1 if first else r.y == 0
                profit = stake * (dec - 1) if won else -stake
            pc = r.p_close if first else 1 - r.p_close
            out.append({
                "game_key": r.game_key, "month": r.month, "stat": r.stat, "side": _side(r.stat, first),
                "player_key": getattr(r, "player_key", None), "line": r.line, "odds": odds, "p": p, "ev": ev,
                "stake": stake, "profit": profit, "push": bool(np.isnan(r.y)),
                "won": None if np.isnan(r.y) else bool(profit > 0),
                "p_open_fair": r.p_market if first else 1 - r.p_market, "p_close_fair": pc,
                "clv": pc - (r.p_market if first else 1 - r.p_market),  # fair-to-fair move toward the bet
                "clv_ev": pc * dec - 1,  # EV of the bet price at the closing fair chance
            })  # fmt: skip
    return pd.DataFrame(out)


def _side(stat: str, first: bool) -> str:
    if stat in ("moneyline", "spread"):
        return "home" if first else "away"
    return "over" if first else "under"


# --- metrics -----------------------------------------------------------------------------------------------------


def log_loss(p, y) -> float:
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(p, y) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def prob_metrics(rows: pd.DataFrame) -> pd.DataFrame:
    """Per market: log loss and Brier of the open market, model, calibrated blend and close (scored rows only)."""
    out = []
    for st, g in rows[rows["y"].notna()].groupby("stat"):
        c = g[g["calibrated"]]
        r = {"market": st, "n": len(g), "n_calibrated": len(c)}
        for name, col in (("open", "p_market"), ("model", "p_model"), ("close", "p_close")):
            r[f"ll_{name}"], r[f"brier_{name}"] = log_loss(g[col], g["y"]), brier(g[col], g["y"])
        if len(c):  # on the calibrated rows, blend vs open market head to head
            r["ll_blend"], r["ll_open_same_rows"] = log_loss(c["p_cal"], c["y"]), log_loss(c["p_market"], c["y"])
            r["brier_blend"] = brier(c["p_cal"], c["y"])
        out.append(r)
    return pd.DataFrame(out)


def calibration_table(rows: pd.DataFrame, col: str = "p_cal", bins: int = 10) -> pd.DataFrame:
    g = rows[rows["y"].notna() & rows["calibrated"]].copy()
    g["bin"] = pd.cut(g[col], np.linspace(0, 1, bins + 1), include_lowest=True)
    t = g.groupby(["stat", "bin"], observed=True).agg(n=("y", "size"), predicted=(col, "mean"), actual=("y", "mean"))
    return t.reset_index().assign(bin=lambda x: x["bin"].astype(str))


def bet_summary(b: pd.DataFrame, by: str = "stat") -> pd.DataFrame:
    if b.empty:
        return pd.DataFrame()

    def agg(g):
        dec = g[~g["push"]]
        return pd.Series({
            "bets": len(g), "hit_rate": dec["won"].mean() if len(dec) else np.nan, "staked": g["stake"].sum(),
            "profit": g["profit"].sum(), "roi": g["profit"].sum() / g["stake"].sum(), "avg_odds": g["odds"].median(),
            "avg_ev": g["ev"].mean(), "clv": g["clv"].mean(), "beat_close": (g["clv"] > 0).mean(),
            "clv_roi": np.average(g["clv_ev"], weights=g["stake"]),
        })  # fmt: skip

    t = b.groupby(by).apply(agg, include_groups=False).reset_index()
    total = agg(b).to_frame().T.assign(**{by: "ALL"})
    return pd.concat([t, total], ignore_index=True)


# --- full run + report -------------------------------------------------------------------------------------------


def run(con: duckdb.DuckDBPyConnection, test_start: str, test_end: str, props_valid: str, rules: BetRules,
        book: str = "draftkings", team_min_n: int = 200, props_min_n: int = 300) -> dict:  # fmt: skip
    """Team and props backtests from ``test_start`` to ``test_end`` (both need reliable open/close lines), betting at
    ``book``'s opening prices."""
    opens = book_opens(con, book)
    f = tp.features(con, lag_availability=True)
    pred = walk_forward_team(f, test_start, test_end)
    team = calibrate_walk_forward(team_rows(pred, team_lines(con, opens)), team_min_n)
    d = pp.frame(con, lag=True)
    m = pp.fit_model(d, props_valid)
    prop = props_rows(m, d, pp.graded_lines(con), opens, test_start)
    prop = calibrate_walk_forward(prop[_date(prop["game_key"]) <= pd.Timestamp(test_end)], props_min_n)
    rows = pd.concat([team, prop], ignore_index=True)
    team_cal = pp.Calibrator().fit(team[team["y"].notna()], min_n=team_min_n)  # for live team picks
    b = bets(rows, rules)
    raw = bets(rows.assign(calibrated=True), rules, prob="p_model")  # the uncalibrated model, for contrast
    return {"rows": rows, "bets": b, "raw_bets": raw, "metrics": prob_metrics(rows),
            "calibration": calibration_table(rows), "by_stat": bet_summary(b, "stat"),
            "by_month": bet_summary(b, "month"), "raw_by_stat": bet_summary(raw, "stat"), "rules": rules,
            "window": (test_start, test_end), "props_valid": props_valid,
            "book": book, "team_calibrator": team_cal}  # fmt: skip


def _md(df: pd.DataFrame) -> str:
    if df.empty:
        return "_none_"
    d = df.copy()
    for c in d.columns:
        if d[c].dtype.kind == "f":
            d[c] = d[c].map(lambda x: "" if pd.isna(x) else f"{x:.4f}" if abs(x) < 1 else f"{x:.1f}")
    head = "| " + " | ".join(map(str, d.columns)) + " |\n|" + "---|" * len(d.columns) + "\n"
    return head + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in d.itertuples(index=False))


def write_report(res: dict, out_dir) -> list:
    """reports/backtest.md plus CSVs (bets, calibration, metrics)."""
    from pathlib import Path

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    r = res["rules"]
    files = {"backtest_bets.csv": res["bets"], "backtest_calibration.csv": res["calibration"],
             "backtest_metrics.csv": res["metrics"], "backtest_by_stat.csv": res["by_stat"]}  # fmt: skip
    for name, df in files.items():
        df.to_csv(out / name, index=False)
    md = f"""# Walk-forward backtest, {res["window"][0]} to {res["window"][1]}

Bets at **{res["book"]}'s opening** price (its own de-vigged pair is the opening market); CLV against the de-vigged
consensus **close** at the bet's line.
Team model refit monthly on earlier games; props model trained on seasons before {res["props_valid"]} (validation
{res["props_valid"]}); calibrators (model + market) refit monthly on earlier months only. Team availability = who sat
the team's previous game (known before the open). Rules: EV >= {r.min_ev:.0%}, {r.kelly_fraction:g} Kelly, cap
{r.cap:.0%} of a {r.bankroll:g}-unit bankroll (no compounding).

`clv` = closing fair chance of the side minus its opening fair chance (positive = the market moved our way);
`beat_close` = share of bets with positive CLV; `clv_roi` = stake-weighted EV of our price at the closing fair chance
(what a sharp close says the bets were worth). ROI over a few months is noisy; CLV is the better guide.

## Probability quality (rows with a result)

`ll_open` / `ll_close` = the market at open / close, `ll_model` = raw model, `ll_blend` = calibrated model+market on
the calibrated rows (compare with `ll_open_same_rows`).

{_md(res["metrics"])}

## Bets by market (calibrated blend)

{_md(res["by_stat"])}

## Bets by month

{_md(res["by_month"])}

## For contrast: betting the raw model (no market blend)

{_md(res["raw_by_stat"])}
"""
    (out / "backtest.md").write_text(md)
    return [out / "backtest.md", *(out / n for n in files)]
