"""How the models are doing this season, graded on their pre-game numbers.

Game picks use the numbers the app locked before kickoff (see snapshots.py) or, for games the app never showed
pre-game, the model as of that week. Lines are the locked pre-game line (usually the close).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import ui


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(p) else np.nan


def game_rows(cfg, season: int, weeks: list[int]) -> pd.DataFrame:
    """One row per completed game: model and Vegas win %, straight-up / ATS / total results, line movement."""
    from .totals import ui as tot_ui
    hist = ui.oddsapi.load_history()
    store = ui.oddsapi.load_store()
    rows = []
    for w in weeks:
        wk, _ = ui.week_table(cfg, season, w, use_injuries=True)
        wk = wk[wk["completed"]]
        if wk.empty:
            continue
        try:
            tdf, _, _ = tot_ui.totals_week(cfg, season, w, tot_ui.TotalsConfig())
            tmap = tdf.set_index("game_id")
        except Exception:
            tmap = None
        for r in wk.itertuples():
            home_win = 1.0 if r.home_score > r.away_score else 0.0 if r.home_score < r.away_score else 0.5
            margin = r.home_score - r.away_score
            row = {"week": w, "game_id": r.game_id, "game": f"{r.away_team} @ {r.home_team}",
                   "p_home": r.p_home, "vegas_p_home": r.vegas_p_home, "home_win": home_win,
                   "su_right": np.nan if home_win == 0.5 else float((r.p_home >= 0.5) == (home_win == 1.0)),
                   "vegas_su_right": np.nan if home_win == 0.5 or pd.isna(r.vegas_p_home)
                   else float((r.vegas_p_home >= 0.5) == (home_win == 1.0))}
            # against the spread: the model's side at the locked line
            if pd.notna(r.home_spread):
                model_home = -r.model_margin < r.home_spread  # model's line is better for home than Vegas's
                cover = margin + r.home_spread
                row["ats_result"] = np.nan if cover == 0 else float((cover > 0) == model_home)
                row["ats_side"] = r.home_team if model_home else r.away_team
                # line movement: opening vs the locked (closing) line, relative to the model's number
                o = (store.get(r.game_id) or {}).get("open_home_spread")
                if o is None and hist.get(r.game_id):
                    o = hist[r.game_id][0].get("home_spread")
                if o is not None and abs(o - r.home_spread) >= 0.25:
                    row["moved_toward_model"] = float(abs(r.home_spread - (-r.model_margin)) < abs(o - (-r.model_margin)))
            if tmap is not None and r.game_id in tmap.index:
                t = tmap.loc[r.game_id]
                total = r.home_score + r.away_score
                if pd.notna(t["total_line"]) and isinstance(t.get("pick"), str) and total != t["total_line"]:
                    row["ou_pick"] = t["pick"]
                    row["ou_result"] = float((total > t["total_line"]) == (t["pick"] == "Over"))
                    row["ou_diff"] = t["diff"]
            rows.append(row)
    return pd.DataFrame(rows)


def weekly(g: pd.DataFrame) -> pd.DataFrame:
    out = []
    for w, d in g.groupby("week"):
        v = d[d["vegas_p_home"].notna()]
        out.append({"Week": w, "Games": len(d),
                    "Straight up": _rec(d["su_right"]), "Vegas favorites": _rec(d["vegas_su_right"]),
                    "ATS": _rec(d.get("ats_result")), "Over/under": _rec(d.get("ou_result")),
                    "Model log loss": _ll(v["p_home"], v["home_win"].clip(0, 1)),
                    "Vegas log loss": _ll(v["vegas_p_home"], v["home_win"].clip(0, 1))})
    return pd.DataFrame(out)


def _rec(s) -> str:
    if s is None:
        return "—"
    s = pd.Series(s).dropna()
    return f"{int(s.sum())}-{int(len(s) - s.sum())}" if len(s) else "—"


def rate(s) -> float:
    s = pd.Series(s).dropna() if s is not None else pd.Series(dtype=float)
    return float(s.mean()) if len(s) else np.nan


def td_rows(cfg, season: int, weeks: list[int]) -> pd.DataFrame:
    """Every modeled player in finished games: model P(TD), book fair %, and whether he scored."""
    from .td import ui as tui
    s = {"use_injuries": True, "questionable": 0.85, "doubtful": 0.25, "margin": 0.12}
    px = tui.get_td_model()[1]["px"]
    out = []
    for w in weeks:
        players, _, _ = tui.td_week(season, w, cfg, s)
        if players.empty:
            continue
        done = players[players["game_id"].isin(ui.get_schedule().query("completed")["game_id"])]
        act = px[(px["season"] == season) & (px["week"] == w)][["game_id", "player_id", "tds"]]
        d = done.drop(columns=["tds"], errors="ignore").merge(act, on=["game_id", "player_id"], how="left")
        d["scored"] = (d["tds"].fillna(0) > 0).astype(float)
        out.append(d[["game_id", "player", "team", "position", "p_td", "book_fair", "best_odds", "scored"]].assign(week=w))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def td_summary(t: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for w, d in t.groupby("week"):
        b = d[d["book_fair"].notna()]
        rows.append({"Week": w, "Players": len(d), "Expected TD scorers": d["p_td"].sum(), "Actual": d["scored"].sum(),
                     "Model log loss": _ll(d["p_td"], d["scored"]),
                     "With book price": len(b), "Model LL (priced)": _ll(b["p_td"], b["scored"]) if len(b) else np.nan,
                     "Book LL (priced)": _ll(b["book_fair"], b["scored"]) if len(b) else np.nan})
    return pd.DataFrame(rows)


def stat_rows(season: int, weeks: list[int]) -> pd.DataFrame:
    """Stat-prop leans that had a book line locked before kickoff, graded against the box score."""
    from .snapshots import load
    from .yards import model as ym
    from .yards import service as ys
    from .yards import ui as yui

    snaps = load(ys.DATA_DIR / "yardage_snapshots.json").get("model", {})
    px = yui.get_model()[1]["px"]
    px = px[(px["season"] == season) & px["week"].isin(weeks) & px["completed"].astype(bool)]
    by = {(g, p): r for g, p, r in zip(px["game_id"], px["player_id"], px.to_dict("records"))}
    rows = []
    for key, v in snaps.items():
        parts = key.split("|")
        if len(parts) < 3 or not isinstance(v, dict):
            continue
        gid, pid, stat = parts[0], parts[1], parts[2]
        if stat not in ym.STATS or v.get("line") is None or v.get("lean") not in ("Over", "Under"):
            continue
        r = by.get((gid, pid))
        if r is None:
            continue
        actual = r.get(f"act_{ym.STATS[stat]['yds']}")
        if actual is None or pd.isna(actual) or actual == v["line"]:
            continue
        won = (actual > v["line"]) == (v["lean"] == "Over")
        rows.append({"week": r["week"], "stat": ym.STATS[stat]["label"], "player": r["player"], "line": v["line"],
                     "lean": v["lean"], "edge": v.get("edge"), "actual": actual, "won": float(won),
                     "p_over": v.get("p_over"), "book_p_over": v.get("book_p_over"),
                     "went_over": float(actual > v["line"])})
    return pd.DataFrame(rows)
