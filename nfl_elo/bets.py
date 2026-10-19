"""Bet tracker: log bets, attach closing prices, grade results, measure closing-line value (CLV).

CLV is the best early test of whether edges are real: results take hundreds of bets to separate
skill from luck, but consistently getting a better price than the closing line (the market's
final, most-informed number) shows up much sooner.

For each bet we compute ``clv_ev`` = p_close × decimal_odds − 1: the expected return of your bet
if the no-vig closing probability is the truth. When the line itself moved (you took −3, it closed
−4.5), the points of line value are converted to probability with a normal model of the margin
(spread SD 13.5, total SD 13.4, team total SD 9.6).
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from .odds import american_payout, american_to_prob, devig, normal_cdf

BETS_PATH = Path(__file__).resolve().parents[1] / "data" / "bets.json"
MARKETS = ["Moneyline", "Spread", "Total", "Team total", "Anytime TD", "First TD", "2+ TDs",
           "Rushing yards", "Receiving yards", "Passing yards", "Receptions", "Interceptions", "Rush attempts",
           "Pass attempts", "Completions", "Passing TDs", "Rush + rec yards", "Longest reception", "Longest rush",
           "Parlay", "Other"]
SD = {"Spread": 13.5, "Total": 13.4, "Team total": 9.6, "Rushing yards": 30.0, "Receiving yards": 30.0,
      "Passing yards": 65.0, "Receptions": 2.2, "Interceptions": 0.8, "Rush attempts": 5.0, "Pass attempts": 7.0,
      "Completions": 5.0, "Passing TDs": 1.0, "Rush + rec yards": 35.0, "Longest reception": 11.0,
      "Longest rush": 8.0}
YARD_MARKETS = {"Rushing yards": ("rush", "rushing_yards"), "Receiving yards": ("rec", "receiving_yards"),
                "Passing yards": ("pass", "passing_yards"), "Receptions": ("recs", "receptions"),
                "Interceptions": ("ints", "passing_interceptions"), "Rush attempts": ("ratt", "carries"),
                "Pass attempts": ("patt", "attempts"), "Completions": ("comp", "completions"),
                "Passing TDs": ("ptd", "passing_tds"), "Rush + rec yards": ("rr", "rush_rec_yards"),
                "Longest reception": ("lrec", "long_rec"), "Longest rush": ("lrush", "long_rush")}


BANKROLL_PATH = BETS_PATH.parent / "bankroll.json"


def load_bankroll(path: Path = BANKROLL_PATH) -> dict:
    """Starting bankroll, unit size and Kelly fraction for stake suggestions."""
    d = {"start": 1000.0, "unit": 10.0, "kelly": 0.25}
    try:
        d.update(json.loads(path.read_text()))
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return d


def save_bankroll(d: dict, path: Path = BANKROLL_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d))


def kelly_stake(p, odds, bankroll: float, fraction: float, cap: float = 0.05):
    """Suggested stake: ``fraction`` × full Kelly × bankroll, at most ``cap`` of the bankroll (None if unpriced)."""
    from .odds import kelly_fraction
    if p is None or odds is None or pd.isna(p) or pd.isna(odds) or bankroll <= 0:
        return None
    k = kelly_fraction(p, odds)
    if k is None:
        return None
    return round(max(0.0, min(k * fraction, cap)) * bankroll, 2)


# ----------------------------------------------------------------------------- storage
def load_bets(path: Path = BETS_PATH) -> list[dict]:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_bets(bets: list[dict], path: Path = BETS_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(bets, indent=1, default=str))
    tmp.replace(path)


def add_bet(bet: dict, path: Path = BETS_PATH) -> dict:
    bet = {"id": uuid.uuid4().hex[:10], "placed_at": datetime.now().isoformat(timespec="minutes"),
           "result": "pending", **bet}
    bets = load_bets(path)
    bets.append(bet)
    save_bets(bets, path)
    return bet


def update_bet(bet_id: str, changes: dict, path: Path = BETS_PATH) -> None:
    bets = load_bets(path)
    for b in bets:
        if b["id"] == bet_id:
            b.update(changes)
    save_bets(bets, path)


def delete_bet(bet_id: str, path: Path = BETS_PATH) -> None:
    save_bets([b for b in load_bets(path) if b["id"] != bet_id], path)


# ----------------------------------------------------------------------------- maths
def decimal(odds: float) -> float:
    return 1 + american_payout(odds) / 100


def _inv_norm(p: float) -> float:
    lo, hi = -8.0, 8.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if normal_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def shift_prob(p_at_close: float, points_better: float, sd: float) -> float:
    """Probability at your line given the no-vig probability at the closing line."""
    if pd.isna(p_at_close):
        return np.nan
    p = min(max(p_at_close, 1e-6), 1 - 1e-6)
    return normal_cdf(_inv_norm(p) + points_better / sd)


def spread_prob_at(p_close: float, close: float, line: float, home: bool) -> float:
    """No-push win probability of a spread bet at ``line`` given the no-vig probability at the closing
    ``close`` (both in the bet team's betting convention), using the key-number margin model, so
    getting +3.5 instead of +3 is worth more than +4.5 instead of +4."""
    from .model.margins import default

    mm = default()
    hs_close, hs_line = (close, line) if home else (-close, -line)
    p_home_close = p_close if home else 1 - p_close
    mu = mm.mu_for_cover(p_home_close, hs_close)
    c, _, a = mm.cover(mu, hs_line)
    ph = c / max(c + a, 1e-12)
    return ph if home else 1 - ph


def spread_model_prob(model_margin: float, line: float, home: bool) -> float:
    """Model no-push probability that the bet team covers ``line`` (its own betting convention)."""
    from .model.margins import default

    c, _, a = default().cover(model_margin, line if home else -line)
    ph = c / max(c + a, 1e-12)
    return ph if home else 1 - ph


def profit(result: str, odds: float, stake: float) -> float:
    if result == "win":
        return stake * american_payout(odds) / 100
    if result == "loss":
        return -stake
    return 0.0


# ----------------------------------------------------------------------------- closing lines
def _pair_prob(a, b):
    d = devig(a, b) if pd.notna(a) and pd.notna(b) else None
    return d[0] if d else np.nan


def closing_for(bet: dict, game: pd.Series | None, td_close: dict | None = None) -> dict:
    """Closing line / price and the no-vig probability of *your* bet at the close.

    ``game``: nflverse schedule row (its lines are closing lines once the game has started).
    ``td_close``: {"odds": price, "fair": fair prob} for player props, if known.
    """
    m, sel, line = bet.get("market"), bet.get("selection"), bet.get("line")
    out = {"close_line": np.nan, "close_odds": np.nan, "p_close": np.nan}
    if m in ("Anytime TD", "First TD", "2+ TDs") and td_close:
        out["close_odds"] = td_close.get("odds", np.nan)
        out["p_close"] = td_close.get("fair", np.nan)
        return out
    if game is None or m not in ("Moneyline", "Spread", "Total", "Team total"):
        return out
    home = sel == game["home_team"] or bet.get("team") == game["home_team"]
    if m == "Moneyline":
        a, b = (game["home_moneyline"], game["away_moneyline"]) if home else (game["away_moneyline"], game["home_moneyline"])
        out["close_odds"], out["p_close"] = a, _pair_prob(a, b)
    elif m == "Spread":
        if pd.isna(game["spread_line"]):
            return out
        close = -game["spread_line"] if home else game["spread_line"]  # team's own line, betting convention
        a, b = ((game.get("home_spread_odds"), game.get("away_spread_odds")) if home
                else (game.get("away_spread_odds"), game.get("home_spread_odds")))
        p = _pair_prob(a, b)
        p = 0.5 if pd.isna(p) else p
        out.update(close_line=close, close_odds=a,
                   p_close=spread_prob_at(p, close, line if line is not None else close, home))
    elif m == "Total":
        if pd.isna(game["total_line"]):
            return out
        close = game["total_line"]
        over = str(sel).lower().startswith("o")
        a, b = (game["over_odds"], game["under_odds"]) if over else (game["under_odds"], game["over_odds"])
        p = _pair_prob(a, b)
        p = 0.5 if pd.isna(p) else p
        better = (close - line) if over else (line - close)
        out.update(close_line=close, close_odds=a, p_close=shift_prob(p, better if line is not None else 0, SD[m]))
    elif m == "Team total":
        if pd.isna(game["total_line"]) or pd.isna(game["spread_line"]):
            return out
        sign = 1 if home else -1
        close = (game["total_line"] + sign * game["spread_line"]) / 2
        over = str(bet.get("side", sel)).lower().startswith("o")
        better = (close - line) if over else (line - close)
        out.update(close_line=close, p_close=shift_prob(0.5, better if line is not None else 0, SD[m]))
    return out


# ----------------------------------------------------------------------------- grading
def grade(bet: dict, game: pd.Series | None, player_tds: int | None = None, played: bool | None = None,
          player_yards: float | None = None) -> str:
    """'win' / 'loss' / 'push' / 'void' / 'pending'. Manual results are kept."""
    if bet.get("result_manual"):
        return bet.get("result", "pending")
    m, sel, line = bet.get("market"), bet.get("selection"), bet.get("line")
    if m in YARD_MARKETS:
        if played is False:
            return "void"
        if player_yards is None or line is None:
            return "pending"
        v = (player_yards - line) * (1 if str(bet.get("side", "Over")).lower().startswith("o") else -1)
        return "win" if v > 0 else "loss" if v < 0 else "push"
    if m == "Anytime TD":
        if played is False:
            return "void"
        if player_tds is None:
            return "pending"
        return "win" if player_tds > 0 else "loss"
    if m == "First TD":  # player_tds carries 1 if he scored the game's first TD
        if played is False:
            return "void"
        if player_tds is None:
            return "pending"
        return "win" if player_tds > 0 else "loss"
    if m == "2+ TDs":
        if played is False:
            return "void"
        if player_tds is None:
            return "pending"
        return "win" if player_tds >= 2 else "loss"
    if game is None or pd.isna(game.get("home_score")) or m not in ("Moneyline", "Spread", "Total", "Team total"):
        return bet.get("result", "pending")
    hs, as_ = game["home_score"], game["away_score"]
    home = sel == game["home_team"] or bet.get("team") == game["home_team"]
    mine, theirs = (hs, as_) if home else (as_, hs)
    if m == "Moneyline":
        return "win" if mine > theirs else "loss" if mine < theirs else "push"
    if m == "Spread":
        v = mine + line - theirs
    elif m == "Total":
        v = (hs + as_ - line) * (1 if str(sel).lower().startswith("o") else -1)
    else:  # team total
        v = (mine - line) * (1 if str(bet.get("side", "")).lower().startswith("o") else -1)
    return "win" if v > 0 else "loss" if v < 0 else "push"


# ----------------------------------------------------------------------------- frame + summary
def _grade_single(b: dict, games: pd.DataFrame, kicked: dict, td_lookup, yard_lookup) -> tuple[str, dict]:
    """(result, closing-line dict) for one non-parlay bet or parlay leg."""
    g = games.loc[b["game_id"]] if b.get("game_id") in games.index else None
    started = bool(g is not None and (g["completed"] or kicked.get(b.get("game_id"), False)))
    td_close, tds, played = (td_lookup(b) if td_lookup and b.get("market") in ("Anytime TD", "First TD", "2+ TDs")
                             else (None, None, None))
    yards = None
    if b.get("market") in YARD_MARKETS and yard_lookup:
        yc, yards, played = yard_lookup(b)
        c = {"close_line": np.nan, "close_odds": np.nan, "p_close": np.nan}
        if yc and b.get("line") is not None:
            better = (yc["line"] - b["line"]) * (1 if str(b.get("side", "Over")).lower().startswith("o") else -1)
            c = {"close_line": yc["line"], "close_odds": yc["odds"],
                 "p_close": shift_prob(yc["p_side"], better, SD[b["market"]])}
    else:
        c = closing_for(b, g, td_close) if (started or td_close) else {"close_line": np.nan, "close_odds": np.nan,
                                                                       "p_close": np.nan}
    return grade(b, g, tds, played, yards), c


def vegas_odds_of(b: dict):
    """Book price of a bet (older bets stored it as 'odds')."""
    v = b.get("vegas_odds", b.get("odds"))
    return float(v) if v not in (None, "") and pd.notna(v) and abs(float(v)) >= 100 else np.nan


def model_prob_of(b: dict):
    v = b.get("model_prob")
    return float(v) if v not in (None, "") and pd.notna(v) and 0 < float(v) < 1 else np.nan


def multipliers(b: dict) -> tuple[float, float]:
    """(Vegas multiplier, model multiplier): total paid back per $1 staked if the bet wins."""
    vo, mp = vegas_odds_of(b), model_prob_of(b)
    return (decimal(vo) if pd.notna(vo) else np.nan), (1 / mp if pd.notna(mp) else np.nan)


def payout(result: str, stake: float, mult: float) -> float:
    """Amount returned to you: stake × multiplier on a win, the stake back on a push/void, 0 on a loss."""
    if result == "win":
        return stake * mult if pd.notna(mult) else np.nan
    if result in ("push", "void"):
        return stake
    if result == "loss":
        return 0.0
    return np.nan  # pending


def _parlay(b: dict, games, kicked, td_lookup, yard_lookup) -> dict:
    """Grade each leg. Any loss -> loss; any pending -> pending; pushed/void legs drop out and the
    multipliers are recomputed from the remaining legs (how books settle parlays)."""
    legs = b.get("legs") or []
    if not legs:
        return {"result": b.get("result", "pending") if b.get("result_manual") else "pending",
                "vegas_mult": multipliers(b)[0], "model_mult": multipliers(b)[1], "leg_results": []}
    res = [_grade_single({**l, "season": l.get("season", b.get("season")), "week": l.get("week", b.get("week"))},
                         games, kicked, td_lookup, yard_lookup)[0] for l in legs]
    live = [l for l, r in zip(legs, res) if r not in ("push", "void")]
    if any(r == "loss" for r in res):
        result = "loss"
    elif any(r == "pending" for r in res):
        result = "pending"
    elif not live:
        result = "push"
    else:
        result = "win"
    if b.get("result_manual"):
        result = b.get("result", result)
    all_live = len(live) == len(legs)
    # Vegas: the book's parlay price if one was entered and no leg dropped out, else product of leg prices
    vm = decimal(vegas_odds_of(b)) if pd.notna(vegas_odds_of(b)) and all_live else np.prod(
        [decimal(vegas_odds_of(l)) for l in live]) if live and all(pd.notna(vegas_odds_of(l)) for l in live) else np.nan
    tp = b.get("teaser_prices")
    if tp and not all_live:  # a pushed teaser leg drops the teaser to the price for the remaining number of teams
        price = tp.get(str(len(live)))
        vm = decimal(float(price)) if price is not None else 1.0
    # Model: the correlated joint probability if one was given (SGP builder) and no leg dropped out,
    # otherwise the product of leg probabilities
    mm = (1 / model_prob_of(b)) if pd.notna(model_prob_of(b)) and all_live else (
        1 / np.prod([model_prob_of(l) for l in live]) if live and all(pd.notna(model_prob_of(l)) for l in live)
        else np.nan)
    return {"result": result, "vegas_mult": vm, "model_mult": mm, "leg_results": res}


def bet_teams(b: dict, games: pd.DataFrame | None = None) -> list[str]:
    """Teams a bet is 'on' (for filtering): the team picked, both teams for a game total, the
    player's team for props, every leg's teams for parlays."""
    if b.get("legs"):
        out = []
        for l in b["legs"]:
            out += [t for t in bet_teams(l, games) if t not in out]
        return out
    if b.get("teams"):
        return list(b["teams"])
    if b.get("team"):
        return [b["team"]]
    if b.get("market") == "Total" and games is not None and b.get("game_id") in games.index:
        g = games.loc[b["game_id"]]
        return [g["away_team"], g["home_team"]]
    return []


def enrich(bets: list[dict], schedule: pd.DataFrame, td_lookup=None, yard_lookup=None) -> pd.DataFrame:
    """Grade every bet, attach both payouts (Vegas and model multipliers) and closing-line value.

    ``td_lookup(bet) -> (td_close dict|None, tds|None, played|None)`` and
    ``yard_lookup(bet) -> (close dict|None, yards|None, played|None)``.
    """
    if not bets:
        return pd.DataFrame()
    from .snapshots import ET, kickoff_times

    games = schedule.set_index("game_id")
    now = datetime.now(ET)
    kicked = dict(zip(schedule["game_id"], (kickoff_times(schedule) <= now).fillna(False)))
    rows = []
    for b in bets:
        stake = float(b.get("stake") or 0)
        blank = {"close_line": np.nan, "close_odds": np.nan, "p_close": np.nan}
        if b.get("market") == "Parlay":
            pr = _parlay(b, games, kicked, td_lookup, yard_lookup)
            res, c, vm, mm = pr["result"], blank, pr["vegas_mult"], pr["model_mult"]
        else:
            res, c = _grade_single(b, games, kicked, td_lookup, yard_lookup)
            vm, mm = multipliers(b)
        if b.get("close_odds_manual") not in (None, "") and pd.notna(b.get("close_odds_manual")):
            c["close_odds"] = float(b["close_odds_manual"])
            if pd.isna(c["p_close"]):
                c["p_close"] = american_to_prob(c["close_odds"])
        r = {**b, **c, "result": res, "vegas_odds": vegas_odds_of(b), "model_prob": model_prob_of(b),
             "vegas_mult": vm, "model_mult": mm,
             "model_odds": prob_to_american_safe(1 / mm) if pd.notna(mm) else np.nan,
             "won_vegas": payout(res, stake, vm), "won_model": payout(res, stake, mm),
             "teams_list": bet_teams(b, games)}
        r["net_vegas"] = r["won_vegas"] - stake if pd.notna(r["won_vegas"]) else np.nan
        r["net_model"] = r["won_model"] - stake if pd.notna(r["won_model"]) else np.nan
        r["profit"] = r["net_vegas"] if pd.notna(r["net_vegas"]) else 0.0
        r["decimal"] = vm
        r["clv_ev"] = c["p_close"] * vm - 1 if pd.notna(c["p_close"]) and pd.notna(vm) else np.nan
        r["beat_close"] = (r["clv_ev"] > 0) if pd.notna(r["clv_ev"]) else None
        r["expected_profit_close"] = stake * r["clv_ev"] if pd.notna(r["clv_ev"]) and res != "void" else np.nan
        g = games.loc[b["game_id"]] if b.get("game_id") in games.index else None
        if g is not None:
            r["matchup"] = f"{g['away_team']} @ {g['home_team']}"
            r["gameday"] = g["gameday"]
        elif b.get("legs"):
            gids = {l.get("game_id") for l in b["legs"]}
            r["matchup"] = "multiple games" if len(gids) > 1 else next(
                (f"{games.loc[x, 'away_team']} @ {games.loc[x, 'home_team']}" for x in gids if x in games.index), None)
            days = [games.loc[x, "gameday"] for x in gids if x in games.index]
            r["gameday"] = max(days) if days else None
        rows.append(r)
    return pd.DataFrame(rows)


def prob_to_american_safe(p: float) -> float:
    if p is None or pd.isna(p) or not 0 < p < 1:
        return np.nan
    return -100 * p / (1 - p) if p >= 0.5 else 100 * (1 - p) / p


def paper_summary(df: pd.DataFrame) -> dict:
    """Headline totals for the fake-money tracker (both payout versions)."""
    if df.empty:
        return {"total_bet": 0.0, "pending_bet": 0.0, "settled_bet": 0.0, "won_vegas": 0.0, "won_model": 0.0,
                "net_vegas": 0.0, "net_model": 0.0, "wins": 0, "losses": 0, "pushes": 0, "pending": 0, "bets": 0}
    stake = df["stake"].astype(float)
    settled = df["result"].isin(["win", "loss", "push", "void"])
    sv = df.loc[settled & df["won_vegas"].notna()]
    sm = df.loc[settled & df["won_model"].notna()]
    return {
        "bets": len(df), "total_bet": float(stake.sum()), "pending_bet": float(stake[df["result"] == "pending"].sum()),
        "settled_bet": float(stake[settled].sum()),
        "won_vegas": float(sv["won_vegas"].sum()), "won_model": float(sm["won_model"].sum()),
        "net_vegas": float(sv["won_vegas"].sum() - sv["stake"].astype(float).sum()),
        "net_model": float(sm["won_model"].sum() - sm["stake"].astype(float).sum()),
        "settled_vegas_bet": float(sv["stake"].astype(float).sum()), "settled_model_bet": float(sm["stake"].astype(float).sum()),
        "wins": int((df["result"] == "win").sum()), "losses": int((df["result"] == "loss").sum()),
        "pushes": int(df["result"].isin(["push", "void"]).sum()), "pending": int((df["result"] == "pending").sum()),
    }


def summary(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}
    settled = df[df["result"].isin(["win", "loss", "push"])]
    staked = settled["stake"].astype(float).sum()
    clv = df["clv_ev"].dropna()
    return {
        "bets": len(df), "settled": len(settled), "pending": int((df["result"] == "pending").sum()),
        "wins": int((settled["result"] == "win").sum()), "losses": int((settled["result"] == "loss").sum()),
        "pushes": int((settled["result"] == "push").sum()),
        "profit": float(settled["profit"].sum()), "staked": float(staked),
        "roi": float(settled["profit"].sum() / staked) if staked else np.nan,
        "avg_clv": float(clv.mean()) if len(clv) else np.nan,
        "beat_close_rate": float((clv > 0).mean()) if len(clv) else np.nan,
        "clv_bets": int(len(clv)),
        "expected_profit_close": float(settled["expected_profit_close"].sum(skipna=True)),
        # luck is only meaningful where we know the close
        "luck": float((settled["profit"] - settled["expected_profit_close"]).dropna().sum()),
    }


EDGE_BUCKETS = [(-np.inf, 0.0, "Model against (EV < 0)"), (0.0, 0.05, "Model EV 0-5%"), (0.05, 0.10, "Model EV 5-10%"),
                (0.10, np.inf, "Model EV 10%+")]


def model_ev_at_bet(df: pd.DataFrame) -> pd.Series:
    """Expected return per $1 by the model's own probability at the price you took (model % × Vegas × − 1)."""
    p = pd.to_numeric(df.get("model_prob"), errors="coerce")
    return p * pd.to_numeric(df["vegas_mult"], errors="coerce") - 1


def edge_bucket(ev: pd.Series) -> pd.Series:
    out = pd.Series("No model price", index=ev.index)
    for lo, hi, label in EDGE_BUCKETS:
        out[(ev >= lo) & (ev < hi)] = label
    return out


def analytics(df: pd.DataFrame, by: pd.Series) -> pd.DataFrame:
    """Per group: bets, record, amount bet, net and ROI at Vegas odds, average closing-line value, how often the
    bet beat the close, and the model's average EV when you placed it."""
    rows = []
    for name, d in df.groupby(by, sort=False):
        settled = d[d["result"].isin(["win", "loss", "push", "void"])]
        staked = settled["stake"].astype(float).sum()
        net = settled["net_vegas"].fillna(0).sum()
        clv = d["clv_ev"].dropna() if "clv_ev" in d else pd.Series(dtype=float)
        mev = model_ev_at_bet(d).dropna()
        rows.append({"Group": name, "Bets": len(d), "Record": f"{int((settled['result'] == 'win').sum())}-"
                     f"{int((settled['result'] == 'loss').sum())}-{int((settled['result'] == 'push').sum())}",
                     "Bet $": float(d["stake"].astype(float).sum()), "Net $": float(net),
                     "ROI": net / staked if staked else np.nan, "Avg CLV": float(clv.mean()) if len(clv) else np.nan,
                     "Beat close": float((clv > 0).mean()) if len(clv) else np.nan,
                     "Model EV at bet": float(mev.mean()) if len(mev) else np.nan})
    return pd.DataFrame(rows)


def make_td_lookup(default_margin: float = 0.12):
    """Closing price + grading info for TD props.

    Closing price = the last sportsbook price stored before kickoff (fetches never overwrite a
    started game), same book as the bet when possible, else the best price; fair prob = de-vigged
    consensus. Grading uses play-by-play TD counts; a player with no offensive snap is 'void'.
    """
    from .model.injuries import norm_name
    from .td import data as tdd
    from .td import odds as tdo

    store = tdo.load_store()
    manual = tdo.load_manual()
    cache: dict = {}

    def season_data(season):
        if season not in cache:
            try:
                use, _ = tdd.season_tables(season)
            except Exception:
                use = pd.DataFrame(columns=["game_id", "player_id", "tds"])
            try:
                played = tdd.load_played(season, season)
            except Exception:
                played = pd.DataFrame(columns=["game_id", "player_id"])
            cache[season] = (use, played)
        return cache[season]

    def lookup(bet):
        gid, name = bet.get("game_id"), bet.get("selection")
        mkt = {"Anytime TD": "anytime", "First TD": "first", "2+ TDs": "2plus"}.get(bet.get("market"))
        rows = [dict(r, game_id=gid) for r in store.get(gid, {}).get("rows", []) if r.get("market", "anytime") == mkt]
        rows += [{"game_id": gid, "book": m.get("book") or "Manual", "player": m["player"], "side": "Yes",
                  "price": float(m["yes_odds"])} for m in manual
                 if m.get("game_id") == gid and m.get("yes_odds") and (m.get("market") or "anytime") == mkt]
        td_close = None
        if rows and mkt:
            df = pd.DataFrame(rows)
            dv_all = tdo.devig_first_td(df, default_margin) if mkt == "first" else None
            df = df[df["player"].map(norm_name) == norm_name(name)]
            if not df.empty:
                dv = (dv_all[dv_all["player"].map(norm_name) == norm_name(name)] if mkt == "first"
                      else tdo.devig_rows(df, default_margin))
                same = dv[dv["book"] == bet.get("book")]
                pick = same.iloc[0] if not same.empty else dv.loc[dv["yes"].idxmax()]
                td_close = {"odds": pick["yes"], "fair": float(dv["fair"].median())}
        tds = played_flag = None
        season = int(bet.get("season") or 0)
        pid = bet.get("player_id")
        if season and pid:
            use, played = season_data(season)
            if gid in set(use["game_id"]):
                r = use[(use["game_id"] == gid) & (use["player_id"] == pid)]
                tds = int(r["tds"].sum()) if not r.empty else 0
                if mkt == "first":
                    try:
                        ft = tdd.first_td_table(season).set_index("game_id")["first_td_player"]
                        tds = int(ft.get(gid) == pid)
                    except Exception:
                        tds = None
                if gid in set(played["game_id"]):
                    played_flag = bool(((played["game_id"] == gid) & (played["player_id"] == pid)).any()) or (tds or 0) > 0
        return td_close, tds, played_flag

    return lookup


def make_yard_lookup():
    """Closing yardage line (last pre-kickoff fetch) and the player's actual yards."""
    from .model.injuries import norm_name
    from .td import data as tdd
    from .yards import model as ym
    from .yards import service as ys

    cache: dict = {}

    def stats(season):
        if season not in cache:
            try:
                cache[season] = ym.load_stats(season, season)
            except Exception:
                cache[season] = pd.DataFrame()
        return cache[season]

    def lookup(bet):
        stat, col = YARD_MARKETS[bet["market"]]
        gid, season, pid = bet.get("game_id"), int(bet.get("season") or 0), bet.get("player_id")
        games = pd.DataFrame({"game_id": [gid]})
        cl = ys.consensus_lines(games, season, int(bet.get("week") or 0), stat)
        close = None
        if not cl.empty:
            r = cl[cl["player"].map(norm_name) == norm_name(bet.get("selection"))]
            if not r.empty:
                r = r.iloc[0]
                over = str(bet.get("side", "Over")).lower().startswith("o")
                pb = r["book_p_over"] if pd.notna(r["book_p_over"]) else 0.5
                close = {"line": r["line"], "odds": r["best_over"] if over else r["best_under"],
                         "p_side": pb if over else 1 - pb}
        yards = played = None
        st = stats(season)
        if not st.empty and gid in set(st["game_id"]):
            row = st[(st["game_id"] == gid) & (st["player_id"] == pid)]
            if col == "rush_rec_yards":
                yards = float(row["rushing_yards"].sum() + row["receiving_yards"].sum()) if not row.empty else 0.0
            elif col in ("long_rec", "long_rush"):
                try:
                    gn = tdd.gains_table(season)
                    gn = gn[(gn["game_id"] == gid) & (gn["player_id"] == pid) & (gn["kind"] == col[5:])]
                    yards = float(gn["yards"].clip(lower=0).max()) if len(gn) else 0.0
                except Exception:
                    yards = None
            else:
                yards = float(row[col].sum()) if not row.empty else 0.0
            try:
                pl = tdd.load_played(season, season)
                if gid in set(pl["game_id"]):
                    played = bool(((pl["game_id"] == gid) & (pl["player_id"] == pid)).any()) or not row.empty
            except Exception:
                pass
        return close, yards, played

    return lookup
