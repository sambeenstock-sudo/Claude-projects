"""Every bet the models can price this week, in one table: sides, totals, team totals, TD and stat props.

Used by the Best bets page. Each candidate carries the model probability, the book's no-vig probability, the best
price, edge, EV and a ready-made parlay leg. ``alerts`` remembers which +EV bets were already on the board at the
previous odds refresh, so the page can say what is new.
"""
from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pandas as pd

from . import bets, parlay
from . import ui
from .odds import american_to_prob, devig, expected_value, kelly_fraction
from .td.odds import DATA_DIR

SEEN = DATA_DIR / "best_bets_seen.json"
YARDAGE = ("Rushing yards", "Receiving yards", "Passing yards", "Rush + rec yards")
TABS = ("ML / Spread", "Over / Under", "Top TD bets", "Player yardage", "Other props")
GROUPS = {"Moneyline": "Game", "Spread": "Game", "Total": "Game", "Team total": "Game", "Anytime TD": "TD",
          "First TD": "TD", "2+ TDs": "TD"}


def _fair(odds, other):
    """No-vig probability of a side from its price and the other side's (or just the implied prob)."""
    if odds is None or pd.isna(odds):
        return np.nan
    if other is not None and pd.notna(other):
        d = devig(odds, other)
        if d:
            return d[0]
    return american_to_prob(odds) or np.nan


def roles(p: pd.DataFrame) -> pd.DataFrame:
    """Depth role per player this week from projected opportunities (after injured players' shares are handed out),
    and whether he is starting caliber. Columns: player_id, role (e.g. 'RB1', 'WR3'), starter (bool).

    Ranked within team and position by expected touches (carries + catches; pass attempts for QBs):
      QB1; RB1, plus RB2 when he gets ≥ 60% of RB1's touches (a real committee); WR1-3 with ≥ 2 expected catches;
      TE1, plus TE2 with ≥ 3 expected catches; anyone else with ≥ 8 expected touches. Fullbacks never count.
    A backup becomes a starter automatically when the injury report rules the starter out."""
    if p is None or p.empty:
        return pd.DataFrame(columns=["player_id", "role", "starter"])
    d = p[["player_id", "team", "position", "pos_group"]].copy()
    d["touches"] = p.get("exp_ratt", 0).fillna(0) + p.get("exp_recs", 0).fillna(0)
    d["volume"] = np.where(d["pos_group"] == "QB", p.get("exp_patt", 0).fillna(0), d["touches"])
    d = d.sort_values("volume", ascending=False)
    d["rank"] = d.groupby(["team", "pos_group"]).cumcount() + 1
    top = d[d["rank"] == 1].set_index(["team", "pos_group"])["volume"]
    lead = [top.get((t, g), np.nan) for t, g in zip(d["team"], d["pos_group"])]
    recs = p.set_index("player_id")["exp_recs"].reindex(d["player_id"]).fillna(0).values
    g, r = d["pos_group"].values, d["rank"].values
    starter = (
        ((g == "QB") & (r == 1))
        | ((g == "RB") & ((r == 1) | ((r == 2) & (d["volume"].values >= 0.6 * np.asarray(lead, float)))))
        | ((g == "WR") & (r <= 3) & (recs >= 2.0))
        | ((g == "TE") & ((r == 1) | ((r == 2) & (recs >= 3.0))))
        | (d["touches"].values >= 8.0)
    ) & (d["position"].values != "FB")
    d["role"] = d["pos_group"] + d["rank"].astype(str)
    d["starter"] = starter
    return d[["player_id", "role", "starter"]].drop_duplicates("player_id")


def _row(market, label, game, gid, team, p, odds, fair, leg, book=None, line=None, extra="", raw=None):
    ev = expected_value(p, odds) if p is not None and pd.notna(p) and odds is not None and pd.notna(odds) else np.nan
    if leg is not None and book:
        leg = {**leg, "book": book}
    return {"group": GROUPS.get(market, "Stat prop"), "market": market, "bet": label, "game": game, "game_id": gid,
            "team": team, "model_p": p, "book_p": fair, "odds": odds, "book": book, "line": line,
            "edge": (p - fair) if p is not None and pd.notna(p) and pd.notna(fair) else np.nan, "ev": ev,
            "kelly": kelly_fraction(p, odds) if pd.notna(ev) else np.nan, "note": extra, "leg": leg,
            "raw_p": p if raw is None else raw, "player_id": (leg or {}).get("player_id"),
            "side": (leg or {}).get("side"), "team_line": np.nan}


def game_bets(cfg, season: int, week: int) -> list[dict]:
    from .totals import ui as tot_ui

    wk, _ = ui.week_table(cfg, season, week, use_injuries=True)
    wk = wk[~wk["locked"]]
    try:
        tdf, teams, _ = tot_ui.totals_week(cfg, season, week, tot_ui.TotalsConfig())
    except Exception:
        tdf, teams = pd.DataFrame(), pd.DataFrame()
    tmap = tdf.set_index("game_id") if len(tdf) else None
    store = ui.oddsapi.load_store()
    out = []
    for _, w in wk.iterrows():
        w = w.copy()
        w["season"], w["week"] = season, week
        t = tmap.loc[w["game_id"]] if tmap is not None and w["game_id"] in tmap.index else None
        legs = parlay.game_legs(w, t, bets.spread_model_prob)
        game = f"{w['away_team']} @ {w['home_team']}"
        s = store.get(w["game_id"]) or {}
        for name, leg in legs.items():
            m = leg["market"]
            n0 = len(out)
            if m == "Moneyline":
                home = leg["team"] == w["home_team"]
                fair = w["vegas_p_home"] if home else (1 - w["vegas_p_home"] if pd.notna(w["vegas_p_home"]) else np.nan)
                side = "home" if home else "away"
                best, book = s.get(f"best_{side}_ml"), s.get(f"best_{side}_ml_book")
                odds = best if best is not None else leg["vegas_odds"]
                out.append(_row(m, name, game, w["game_id"], leg["team"], leg["model_prob"], odds, fair,
                                dict(leg, vegas_odds=odds), book))
            elif m == "Spread":
                home = leg["team"] == w["home_team"]
                o, other = (w.get("home_spread_odds"), w.get("away_spread_odds"))
                if not home:
                    o, other = other, o
                out.append(_row(m, name, game, w["game_id"], leg["team"], leg["model_prob"], leg["vegas_odds"],
                                _fair(o if pd.notna(o) else -110, other if pd.notna(other) else -110), leg,
                                line=leg["line"]))
            elif m == "Total" and t is not None:
                over = leg["side"] == "Over"
                o, other = (t.get("over_odds"), t.get("under_odds")) if over else (t.get("under_odds"), t.get("over_odds"))
                out.append(_row(m, f"{game} {name}", game, w["game_id"], None, leg["model_prob"], leg["vegas_odds"],
                                _fair(o if pd.notna(o) else -110, other if pd.notna(other) else -110), leg,
                                line=leg["line"]))
            if len(out) > n0 and leg.get("team") and pd.notna(w["home_spread"]):
                # the team's own Vegas spread (+7 = a 7-point underdog), for the ML / spread tab's underdog cut
                out[-1]["team_line"] = float(w["home_spread"]) if leg["team"] == w["home_team"] else -float(w["home_spread"])
    for _, r in teams.iterrows() if len(teams) else []:
        if r.get("locked") or pd.isna(r.get("tt_line")) or not isinstance(r.get("tt_pick"), str):
            continue
        over = r["tt_pick"] == "Over"
        o = r.get("tt_over_odds") if over else r.get("tt_under_odds")
        other = r.get("tt_under_odds") if over else r.get("tt_over_odds")
        p = r.get("tt_p_over") if over else (1 - r["tt_p_over"] if pd.notna(r.get("tt_p_over")) else np.nan)
        label = f"{r['team']} team total {r['tt_pick']} {r['tt_line']:g}"
        leg = parlay._base(season, week, r["game_id"], "Team total", label, o, p, selection=f"{r['team']} {r['tt_pick']}",
                           team=r["team"], side=r["tt_pick"], line=float(r["tt_line"]),
                           ctx={"home_team": r["team"] if r.get("home") else r["opp"],
                                "away_team": r["opp"] if r.get("home") else r["team"]})
        out.append(_row("Team total", label, f"{r['team']} vs {r['opp']}", r["game_id"], r["team"], p, o,
                        _fair(o, other), leg, r.get("tt_book"), float(r["tt_line"])))
    return out


def td_bets(cfg, season: int, week: int) -> list[dict]:
    from .td import ui as tui

    s = {"use_injuries": True, "questionable": 0.85, "doubtful": 0.25, "margin": 0.12}
    players, _, _ = tui.td_week(season, week, cfg, s)
    if players.empty:
        return []
    out = []
    for mkt, (pcol, _, suf), label in (("Anytime TD", tui.MARKETS["anytime"], "Anytime TD"),
                                        ("First TD", tui.MARKETS["first"], "First TD"),
                                        ("2+ TDs", tui.MARKETS["2plus"], "2+ TDs")):
        d = players[~players["locked"] & players[f"best_odds{suf}"].notna()]
        for _, r in d.iterrows():
            out.append(_row(mkt, f"{r['player']} {label}", r["matchup_str"], r["game_id"], r["team"], r[f"p_used{suf}"],
                            r[f"best_odds{suf}"], r[f"book_fair{suf}"], parlay.td_leg(r, mkt), r[f"best_book{suf}"],
                            extra=r.get("status") if isinstance(r.get("status"), str) else "", raw=r[pcol]))
    return out


def stat_bets(cfg, season: int, week: int) -> list[dict]:
    from .yards import model as ym
    from .yards import service as ys
    from .yards import ui as yui

    sched = ui.get_schedule()
    games = sched[(sched["season"] == season) & (sched["week"] == week)]
    fit, _ = yui.get_model()
    p, _ = yui.week_projections(cfg, season, week, True)
    if p.empty:
        return []
    out = []
    for stat, v in ym.STATS.items():
        lines = ys.consensus_lines(games, season, week, stat)
        if lines.empty:
            continue
        d = ys.attach_lines(p[p[f"exp_{stat}"] > 0], lines, fit, stat)
        d = d[d["line"].notna() & d["lean"].notna()]
        started = ui.snapshots.kickoff_times(games).set_axis(games["game_id"]) <= pd.Timestamp.now(tz=ui.snapshots.ET)
        d = d[~d["game_id"].map(started).fillna(True)]
        for _, r in d.iterrows():
            side = r["lean"]
            book_p = r["book_p_over"] if side == "Over" else (1 - r["book_p_over"] if pd.notna(r["book_p_over"]) else np.nan)
            price = r["lean_price"]
            leg = parlay.yard_leg(r, v["label"], side, float(r["line"]), float(r["p_over"]),
                                  price if pd.notna(price) else None)
            out.append(_row(v["label"], f"{r['player']} {side} {r['line']:g} {v['label'].lower()}", r["matchup_str"],
                            r["game_id"], r["team"], r["lean_p"], price, book_p, leg,
                            r["over_book"] if side == "Over" else r["under_book"], float(r["line"]),
                            raw=r["p_over"] if side == "Over" else 1 - r["p_over"]))
    return out


def collect(cfg, season: int, week: int) -> tuple[pd.DataFrame, list[str]]:
    """All priced bets for the week (with each player's depth role) and a list of any parts that failed to load."""
    rows, errors = [], []
    for name, fn in (("game lines", game_bets), ("TD props", td_bets), ("stat props", stat_bets)):
        try:
            rows += fn(cfg, season, week)
        except Exception as e:  # one market failing shouldn't blank the page
            errors.append(f"{name}: {type(e).__name__}: {e}")
    df = pd.DataFrame(rows)
    if df.empty:
        return df, errors
    df = df[df["odds"].notna() & df["model_p"].notna()]
    try:
        from .yards import ui as yui
        rl = roles(yui.week_projections(cfg, season, week, True)[0])
    except Exception as e:
        rl = roles(None)
        errors.append(f"depth roles: {type(e).__name__}: {e}")
    df = df.merge(rl, on="player_id", how="left")
    df["starter"] = df["starter"].astype("boolean").fillna(False).astype(bool)
    return df.sort_values("ev", ascending=False).reset_index(drop=True), errors


def tab_of(market: str) -> str:
    if market in ("Moneyline", "Spread"):
        return "ML / Spread"
    if market in ("Total", "Team total"):
        return "Over / Under"
    if market in ("Anytime TD", "First TD", "2+ TDs"):
        return "Top TD bets"
    return "Player yardage" if market in YARDAGE else "Other props"


def categorize(df: pd.DataFrame, dog_limit: float = 7.0, low_total: float = 40.5, low_team_total: float = 17.5) -> dict:
    """Bets per Best-bets tab, with that tab's exclusions applied:

    * ML / Spread: not on a team that is a ``dog_limit``+ point underdog (by its Vegas spread).
    * Over / Under: no unders on low lines (game total ≤ ``low_total``, team total ≤ ``low_team_total``).
    * Top TD bets, Player yardage, Other props: starting-caliber players only (see ``roles``).
    Sorted by EV, except TD bets: by model probability (most likely first)."""
    if df.empty:
        return {t: df for t in TABS}
    tab = df["market"].map(tab_of)
    out = {}
    ml = df[tab == "ML / Spread"]
    out["ML / Spread"] = ml[~(ml["team_line"] >= dog_limit)]
    ou = df[tab == "Over / Under"]
    low = np.where(ou["market"] == "Team total", low_team_total, low_total)
    out["Over / Under"] = ou[~((ou["side"] == "Under") & (ou["line"] <= low))]
    for t in ("Top TD bets", "Player yardage", "Other props"):
        out[t] = df[(tab == t) & df["starter"]]
    out["Top TD bets"] = out["Top TD bets"].sort_values("model_p", ascending=False)
    return out


# ----------------------------------------------------------------------------- alerts
def _key(r) -> str:
    return f"{r['game_id']}|{r['bet']}"


def latest_fetch(game_ids) -> str | None:
    from .td import odds as tdo
    from .yards import service as ys
    stamps = []
    for store in (ui.oddsapi.load_store(), tdo.load_store(), ys.load_store()):
        stamps += [v.get("fetched_at") for g, v in store.items() if g in set(game_ids) and v.get("fetched_at")]
    return max(stamps) if stamps else None


def alerts(df: pd.DataFrame, min_ev: float = 5.0) -> dict:
    """{'new': [...bets over min_ev EV that weren't on the board at the previous refresh], 'since': stamp}.

    The board is remembered per odds refresh: when a newer refresh arrives, what's +EV now is compared with what was
    +EV after the previous one."""
    if df.empty:
        return {"new": [], "since": None}
    fetched = latest_fetch(df["game_id"].unique())
    try:
        seen = json.loads(SEEN.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        seen = {}
    good = df[df["ev"] >= min_ev]
    keys = [_key(r) for _, r in good.iterrows()]
    if fetched and fetched != seen.get("fetched_at"):
        prev = set(seen.get("keys", []))
        new = [k for k in keys if k not in prev] if seen.get("fetched_at") else []
        seen = {"fetched_at": fetched, "prev_fetched_at": seen.get("fetched_at"), "keys": keys, "new": new,
                "checked": datetime.now().isoformat(timespec="minutes")}
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        SEEN.write_text(json.dumps(seen))
    new = [k for k in seen.get("new", []) if k in set(keys)]
    return {"new": new, "since": seen.get("prev_fetched_at"), "fetched_at": fetched}
