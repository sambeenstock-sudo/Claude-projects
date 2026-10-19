"""Weekly yardage projections, availability handling, and sportsbook yardage lines."""
from __future__ import annotations

import json
import statistics
from datetime import datetime

import numpy as np
import pandas as pd

from ..model.injuries import norm_name
from ..odds import devig, expected_value
from ..td.odds import DATA_DIR, fetch_props, link_names
from ..td.service import _roster_filter, apply_game_lines
from . import model as ym

ODDS_STORE = DATA_DIR / "yardage_odds.json"
MANUAL = DATA_DIR / "yardage_manual.json"
API_MARKETS = {"rush": "player_rush_yds", "rec": "player_reception_yds", "pass": "player_pass_yds",
               "recs": "player_receptions", "ints": "player_pass_interceptions", "ratt": "player_rush_attempts",
               "patt": "player_pass_attempts", "comp": "player_pass_completions", "ptd": "player_pass_tds",
               "rr": "player_rush_reception_yds", "lrec": "player_reception_longest", "lrush": "player_rush_longest"}
KEY_TO_STAT = {v: k for k, v in API_MARKETS.items()}
OUT_WORDS = ("out", "ir", "injured", "pup", "suspend", "nfi", "reserve")


def _redistribute_share(p: pd.DataFrame, col: str, same_pos_only: bool) -> pd.DataFrame:
    """Move an unavailable player's share of volume to his teammates (same position if possible)."""
    p[col + "_adj"] = p[col].fillna(0.0)
    for (_, team), t in p.groupby(["game_id", "team"]):
        for i, r in t[t["out"]].iterrows():
            recv = t[(~t["out"]) & (t.index != i)]
            if same_pos_only and (recv["pos_group"] == r["pos_group"]).any():
                recv = recv[recv["pos_group"] == r["pos_group"]]
            w = recv[col].fillna(0)
            if w.sum() > 0:
                p.loc[recv.index, col + "_adj"] += r[col] * w / w.sum()
        p.loc[t[t["out"]].index, col + "_adj"] = 0.0
    # Cap only what redistribution *added*: a team can't hand out more than the room left under 100% (a backup
    # who already started last week plus the injured starter's share would otherwise double count).
    # Players' own shares are never scaled down. They are each player's average over the games he played, so
    # summing them across everyone who touched the ball lately (e.g. a backup QB's garbage-time series)
    # routinely tops 100% with no injuries at all; rescaling that cut Mahomes from 98.5% to 62.5% of KC's passes.
    own = p[col].fillna(0.0).where(~p["out"], 0.0)
    added = (p[col + "_adj"] - p[col].fillna(0.0)).clip(lower=0.0).where(~p["out"], 0.0)
    keys = [p["game_id"], p["team"]]
    room = (1.0 - own.groupby(keys).transform("sum")).clip(lower=0.0)
    given = added.groupby(keys).transform("sum")
    scale = np.where(given > room, room / given.replace(0, np.nan), 1.0)
    p[col + "_adj"] = np.where(p["out"], 0.0, own + added * np.nan_to_num(scale, nan=0.0))
    p[col + "_adj"] = p[col + "_adj"].clip(upper=1.0)
    return p


def week_yards(fit, frames, schedule, season, week, injuries=None, rosters=None, game_lines=None,
               forecasts: dict | None = None) -> pd.DataFrame:
    tx = frames["tx"]
    tw = apply_game_lines(tx[(tx["season"] == season) & (tx["week"] == week)], game_lines,
                          {"implied_pts": 22.0})
    tw["rain_p"], tw["snow_p"] = 0.0, 0.0
    for gid, f in (forecasts or {}).items():
        m = tw["game_id"] == gid
        if f.get("wind") is not None:
            tw.loc[m, "wind"] = f["wind"]
        tw.loc[m, "rain_p"] = f.get("rain_p", 0.0) or 0.0
        tw.loc[m, "snow_p"] = f.get("snow_p", 0.0) or 0.0
    tv = ym.team_volume(tw, fit)
    px = frames["px"]
    rows = px[(px["season"] == season) & (px["week"] == week)]
    rows = _roster_filter(rows, rosters)
    if rows.empty:
        return rows
    p = rows.merge(tv[["game_id", "team", "vol_carries", "vol_targets", "vol_attempts", "implied_margin", "roof", "wind",
                       "rain_p", "snow_p"]
                      + [f"opp_eff_{k}" for k in ym.BASE]], on=["game_id", "team"], how="left").reset_index(drop=True)

    # availability
    p["status"] = None
    if injuries is not None and not injuries.empty:
        inj = injuries.copy()
        inj["name_key"] = inj["player"].map(norm_name)
        st = inj.drop_duplicates(["team", "name_key"], keep="last").set_index(["team", "name_key"])["status"]
        p["status"] = [st.get((t, norm_name(n))) for t, n in zip(p["team"], p["player"])]
    p["out"] = p["status"].fillna("").str.lower().str.startswith(OUT_WORDS)
    # once per volume type (receptions reuse targets, interceptions reuse pass attempts)
    for vol, same_pos in (("carries", True), ("targets", False), ("attempts", True)):
        col = f"{vol}_sh"
        p = _redistribute_share(p, col, same_pos_only=same_pos)
        p[col] = p[col + "_adj"]
    p = p[~p["out"]].copy()
    for k in ym.STATS:
        p[f"exp_{k}"] = ym.expected_yards(p, fit, k)
        p[f"med_{k}"] = ym.quantile(0.5, p[f"exp_{k}"].values, fit, k)
        p[f"p10_{k}"] = ym.quantile(0.1, p[f"exp_{k}"].values, fit, k)
        p[f"p90_{k}"] = ym.quantile(0.9, p[f"exp_{k}"].values, fit, k)
    p.loc[p["pos_group"] != "QB", [f"{c}_{k}" for k in ym.QB_ONLY for c in ("exp", "med", "p10", "p90")]] = 0.0
    sched = schedule[["game_id", "gameday", "gametime", "home_team", "away_team"]]
    p = p.merge(sched, on="game_id", how="left")
    p["matchup_str"] = p["away_team"] + " @ " + p["home_team"]
    return p


def explain(r: pd.Series, fit, stat: str) -> pd.DataFrame:
    v = ym.STATS[stat]
    if "parts" in v:
        a, b = v["parts"]
        return pd.DataFrame([
            (ym.STATS[a]["label"], f"{r[f'exp_{a}']:.1f}", "expected, from its own model"),
            (ym.STATS[b]["label"], f"{r[f'exp_{b}']:.1f}", "expected, from its own model"),
            ("Expected total", f"{r[f'exp_{stat}']:.1f}", f"median {r[f'med_{stat}']:.0f}, 80% range "
                                                        f"{r[f'p10_{stat}']:.0f}–{r[f'p90_{stat}']:.0f}; spread measured "
                                                        "on past games"),
        ], columns=["Factor", "Value", "Notes"])
    if "longest" in v:
        count, yds = ym.LONG_BASE[v["longest"]]
        n, y = r[f"exp_{count}"], r[f"exp_{yds}"]
        return pd.DataFrame([
            (f"Expected {ym.STATS[count]['label'].lower()}", f"{n:.1f}", "more chances = a longer best play"),
            ("Yards per " + ("catch" if v["longest"] == "rec" else "carry"), f"{y / max(n, 1e-6):.1f}",
             "stretches his position's distribution of gains"),
            ("Expected longest", f"{r[f'exp_{stat}']:.1f}", f"median {r[f'med_{stat}']:.0f}, 80% range "
                                                           f"{r[f'p10_{stat}']:.0f}–{r[f'p90_{stat}']:.0f}"),
        ], columns=["Factor", "Value", "Notes"])
    vol = v["vol"]
    c, a, b, wcoef = fit.eff_coef[stat]
    pp = fit.pos_prior.get(r["pos_group"], {}).get(stat, {})
    eff_prior = pp.get("eff", fit.league[f"eff_{stat}"])
    share = r[f"{vol}_sh"]
    eff_raw = r.get(f"eff_{stat}")
    return pd.DataFrame([
        ("Team volume", f"{r[f'vol_{vol}']:.1f} {vol}", "Team's recent volume, what the opponent faces, game script"),
        ("Player share", f"{share:.1%}" if pd.notna(share) else "–", "Recent share of team volume (weighted, shrunk)"),
        ("Player efficiency (raw)", f"{eff_raw:.2f} yds/{vol[:-1]}" if pd.notna(eff_raw) else "–",
         f"Position average {eff_prior:.2f}; shrunk toward it (weight grows with volume), exponent {a:.2f}"),
        ("Opponent yards allowed", f"×{r[f'opp_eff_{stat}']:.2f}", f"vs league average, strength {b:.2f}"),
        ("Wind", f"{r.get('wind'):.0f} mph" if pd.notna(r.get("wind")) else "none / indoors",
         f"−{wcoef:.1%} efficiency per mph above 10" if wcoef > 0 else "no effect for this stat"),
        ("Rain / snow", f"{r.get('rain_p', 0):.0%} / {r.get('snow_p', 0):.0%} chance",
         f"rain −{ym.RAIN_EFFECT[stat]:.0%}, snow −{ym.SNOW_EFFECT[stat]:.0%} efficiency if it happens"
         if ym.RAIN_EFFECT[stat] else "no measurable effect on rushing"),
        ("Expected yards", f"{r[f'exp_{stat}']:.1f}", f"median {r[f'med_{stat}']:.0f}, 80% range "
                                                     f"{r[f'p10_{stat}']:.0f}–{r[f'p90_{stat}']:.0f}"),
    ], columns=["Factor", "Value", "Notes"])


# ----------------------------------------------------------------------------- odds
def parse_yard_props(event: dict) -> list[dict]:
    rows = []
    for bk in event.get("bookmakers", []):
        for mk in bk.get("markets", []):
            stat = KEY_TO_STAT.get(mk.get("key"))
            if not stat:
                continue
            for o in mk.get("outcomes", []):
                if o.get("name") in ("Over", "Under") and o.get("point") is not None and o.get("price") is not None:
                    rows.append({"book": bk.get("title"), "player": o.get("description"), "stat": stat,
                                 "side": o["name"], "point": float(o["point"]), "price": float(o["price"])})
    return rows


def load_store() -> dict:
    try:
        return json.loads(ODDS_STORE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def fetch_week(api_key: str, games: pd.DataFrame, stats=("rush", "rec", "pass"), now: datetime | None = None) -> dict:
    got, info = fetch_props(api_key, games, [API_MARKETS[s] for s in stats], parse_yard_props, now)
    store = load_store()
    for gid, new in got:
        kept = [x for x in store.get(gid, {}).get("rows", []) if x["stat"] not in set(stats)]
        store[gid] = {"fetched_at": info["fetched_at"], "rows": kept + new}
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ODDS_STORE.write_text(json.dumps(store))
    return info


def load_manual() -> list[dict]:
    try:
        return json.loads(MANUAL.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_manual(rows: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MANUAL.write_text(json.dumps(rows, indent=1, default=str))


def consensus_lines(games: pd.DataFrame, season: int, week: int, stat: str) -> pd.DataFrame:
    """One line per (game, player): median line across books; best prices and no-vig P(over) at that line."""
    store = load_store()
    rows = [dict(r, game_id=gid) for gid in games["game_id"] for r in store.get(gid, {}).get("rows", [])
            if r["stat"] == stat]
    for m in load_manual():
        if int(m.get("season", 0)) == season and int(m.get("week", 0)) == week and m.get("stat") == stat:
            for side, col in (("Over", "over"), ("Under", "under")):
                if m.get(col) not in (None, "") and pd.notna(m.get(col)):
                    rows.append({"game_id": m["game_id"], "book": m.get("book") or "Manual", "player": m["player"],
                                 "stat": stat, "side": side, "point": float(m["line"]), "price": float(m[col])})
    cols = ["game_id", "player", "line", "best_over", "best_under", "over_book", "under_book", "book_p_over", "n_books"]
    if not rows:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(rows)
    # older refreshes stored SportsGameOdds' placeholder +100/+100 consensus price; treat it as a standard −110
    est = (df["book"] == "Consensus") & (df["price"] == 100)
    df.loc[est, "price"] = -110.0
    df.loc[est, "book"] = "Consensus line (−110 assumed)"
    out = []
    for (gid, player), d in df.groupby(["game_id", "player"]):
        line = statistics.median(d["point"])
        at = d[d["point"] == line] if (d["point"] == line).any() else d[d["point"] == d["point"].iloc[0]]
        line = at["point"].iloc[0]
        ov, un = at[at["side"] == "Over"], at[at["side"] == "Under"]
        fair = []
        for book, b in at.groupby("book"):
            o, u = b[b["side"] == "Over"]["price"], b[b["side"] == "Under"]["price"]
            if len(o) and len(u):
                fair.append(devig(o.iloc[0], u.iloc[0])[0])
        out.append({"game_id": gid, "player": player, "line": line,
                    "best_over": ov["price"].max() if len(ov) else np.nan,
                    "best_under": un["price"].max() if len(un) else np.nan,
                    "over_book": ov.loc[ov["price"].idxmax(), "book"] if len(ov) else None,
                    "under_book": un.loc[un["price"].idxmax(), "book"] if len(un) else None,
                    "book_p_over": statistics.median(fair) if fair else np.nan, "n_books": at["book"].nunique()})
    return pd.DataFrame(out, columns=cols)


def attach_lines(p: pd.DataFrame, lines: pd.DataFrame, fit, stat: str) -> pd.DataFrame:
    p = p.copy()
    p["name_key"] = p["player"].map(norm_name)
    ln = lines.copy()
    ln["name_key"] = ln["player"].map(norm_name)
    ln["name_key"] = link_names(ln, p)
    ln = ln.drop(columns=["player"]).drop_duplicates(["game_id", "name_key"])
    p = p.merge(ln, on=["game_id", "name_key"], how="left")
    mu = p[f"exp_{stat}"].values
    has = p["line"].notna().values
    p["p_over"] = np.nan
    if has.any():
        p.loc[has, "p_over"] = ym.prob_over(p.loc[has, "line"].values, mu[has], fit, stat)
    # Edges use the model shrunk toward the book (see blend.py); the lean is the side where that is above the book.
    from ..blend import blend
    p["p_over_used"] = blend(p["p_over"].values, p["book_p_over"].values, "stat")
    has_book = p["book_p_over"].notna()
    over = np.where(has_book, p["p_over"] >= p["book_p_over"], p["p_over"] >= 0.5)
    p["lean"] = np.where(p["p_over"].isna(), None, np.where(over, "Over", "Under"))
    p["lean_p"] = np.where(over, p["p_over_used"], 1 - p["p_over_used"])
    book_side = np.where(over, p["book_p_over"], 1 - p["book_p_over"])
    p["edge"] = p["lean_p"] - book_side
    price = np.where(over, p["best_over"], p["best_under"])
    p["ev_per_100"] = [expected_value(q, o) if pd.notna(o) and pd.notna(q) else np.nan for q, o in zip(p["lean_p"], price)]
    p["lean_price"] = price
    return p
