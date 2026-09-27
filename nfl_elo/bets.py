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
           "Rushing yards", "Receiving yards", "Passing yards", "Parlay", "Other"]
SD = {"Spread": 13.5, "Total": 13.4, "Team total": 9.6, "Rushing yards": 30.0, "Receiving yards": 30.0,
      "Passing yards": 65.0}
YARD_MARKETS = {"Rushing yards": ("rush", "rushing_yards"), "Receiving yards": ("rec", "receiving_yards"),
                "Passing yards": ("pass", "passing_yards")}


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
        out.update(close_line=close, close_odds=a, p_close=shift_prob(p, (line - close) if line is not None else 0, SD[m]))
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
def enrich(bets: list[dict], schedule: pd.DataFrame, td_lookup=None, yard_lookup=None) -> pd.DataFrame:
    """Attach closing info, grades and CLV. ``td_lookup(bet) -> (td_close dict|None, tds|None, played|None)``."""
    if not bets:
        return pd.DataFrame()
    from .snapshots import ET, kickoff_times

    games = schedule.set_index("game_id")
    now = datetime.now(ET)
    kicked = dict(zip(schedule["game_id"], (kickoff_times(schedule) <= now).fillna(False)))
    rows = []
    for b in bets:
        g = games.loc[b["game_id"]] if b.get("game_id") in games.index else None
        started = bool(g is not None and (g["completed"] or kicked.get(b["game_id"], False)))
        td_close, tds, played = (td_lookup(b) if td_lookup and b.get("market") in ("Anytime TD", "First TD", "2+ TDs")
                                 else (None, None, None))
        yards = None
        if b.get("market") in YARD_MARKETS and yard_lookup:
            yc, yards, played = yard_lookup(b)
            c = {"close_line": np.nan, "close_odds": np.nan, "p_close": np.nan}
            if yc:
                better = (yc["line"] - b["line"]) * (1 if str(b.get("side", "Over")).lower().startswith("o") else -1)
                c = {"close_line": yc["line"], "close_odds": yc["odds"],
                     "p_close": shift_prob(yc["p_side"], better, SD[b["market"]])}
        else:
            c = closing_for(b, g, td_close) if (started or td_close) else {"close_line": np.nan, "close_odds": np.nan,
                                                                           "p_close": np.nan}
        if b.get("close_odds_manual") not in (None, ""):
            c["close_odds"] = float(b["close_odds_manual"])
            if pd.isna(c["p_close"]):
                c["p_close"] = american_to_prob(c["close_odds"])
        res = grade(b, g, tds, played, yards)
        odds, stake = float(b["odds"]), float(b.get("stake") or 0)
        dec = decimal(odds)
        r = {**b, **c, "result": res, "decimal": dec, "implied": american_to_prob(odds),
             "profit": profit(res, odds, stake),
             "clv_ev": c["p_close"] * dec - 1 if pd.notna(c["p_close"]) else np.nan,
             "model_ev": (b["model_prob"] * dec - 1) if b.get("model_prob") not in (None, "") and
             pd.notna(b.get("model_prob")) else np.nan}
        r["beat_close"] = (r["clv_ev"] > 0) if pd.notna(r["clv_ev"]) else None
        r["expected_profit_close"] = stake * r["clv_ev"] if pd.notna(r["clv_ev"]) and res != "void" else np.nan
        if g is not None:
            r["matchup"] = f"{g['away_team']} @ {g['home_team']}"
            r["gameday"] = g["gameday"]
        rows.append(r)
    return pd.DataFrame(rows)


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
            yards = float(row[col].sum()) if not row.empty else 0.0
            try:
                pl = tdd.load_played(season, season)
                if gid in set(pl["game_id"]):
                    played = bool(((pl["game_id"] == gid) & (pl["player_id"] == pid)).any()) or not row.empty
            except Exception:
                pass
        return close, yards, played

    return lookup
