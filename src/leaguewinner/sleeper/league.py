"""Load a Sleeper league into analysable tables: teams, rosters, picks, lineup strength."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from leaguewinner.sleeper.client import SleeperClient
from leaguewinner.sleeper.values import build_player_table, load_dp, pick_value

SLOT_ELIGIBLE = {
    "QB": {"QB"}, "RB": {"RB"}, "WR": {"WR"}, "TE": {"TE"},
    "WRRB_FLEX": {"WR", "RB"}, "REC_FLEX": {"WR", "TE"}, "FLEX": {"RB", "WR", "TE"},
    "SUPER_FLEX": {"QB", "RB", "WR", "TE"},
}
# fill most restrictive slots first; for these nested slot types greedy filling is optimal
SLOT_ORDER = ["QB", "RB", "WR", "TE", "WRRB_FLEX", "REC_FLEX", "FLEX", "SUPER_FLEX"]


def best_lineup(players: pd.DataFrame, slots: list[str], col: str) -> tuple[float, list[str]]:
    """Max total of ``col`` over a legal starting lineup. Returns (total, starter sleeper_ids)."""
    avail = players.sort_values(col, ascending=False)
    used: set[str] = set()
    total = 0.0
    for slot in sorted((s for s in slots if s in SLOT_ELIGIBLE), key=SLOT_ORDER.index):
        ok = avail[avail["pos"].isin(SLOT_ELIGIBLE[slot]) & ~avail["sleeper_id"].isin(used)]
        if len(ok):
            used.add(ok.iloc[0]["sleeper_id"])
            total += float(ok.iloc[0][col])
    return total, list(used)


def roster_dynasty_value(values: np.ndarray, decay: float = 0.96) -> float:
    """Depth-discounted roster value: the 1st asset counts fully, each next one a bit less, so
    two mid assets are worth less than one star (consolidation premium)."""
    v = np.sort(np.asarray(values, dtype=float))[::-1]
    return float((v * decay ** np.arange(len(v))).sum())


@dataclass
class League:
    league_id: str
    name: str
    season: int
    week: int
    slots: list[str]
    n_teams: int
    superflex: bool
    playoff_week_start: int
    playoff_teams: int
    trade_deadline: int
    scoring: dict
    players: pd.DataFrame                 # player table (all QB/RB/WR/TE)
    teams: pd.DataFrame                   # one row per roster
    roster_of: dict[str, int]             # sleeper_id -> roster_id
    picks: pd.DataFrame                   # future picks with current owner and value
    trending: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def roster(self, roster_id: int) -> pd.DataFrame:
        ids = [p for p, r in self.roster_of.items() if r == roster_id]
        return self.players[self.players["sleeper_id"].isin(ids)]


def load_league(league_id: str, client: SleeperClient | None = None) -> League:
    c = client or SleeperClient()
    lg = c.league(league_id)
    st = c.state()
    s = lg["settings"]
    season = int(lg["season"])
    week = int(st.get("leg") or st.get("week") or 1) if st.get("season") == lg["season"] else 1
    slots = list(lg["roster_positions"])
    n_qb_slots = sum(sl in ("QB", "SUPER_FLEX") for sl in slots)
    superflex = n_qb_slots >= 2
    playoff_start = int(s.get("playoff_week_start") or 15)
    n_playoff = int(s.get("playoff_teams") or 6)
    rounds = int(np.ceil(np.log2(max(n_playoff, 2))))
    last_week = playoff_start + rounds - 1

    players = build_player_table(c.players(), lg["scoring_settings"], superflex, season, week, last_week)
    notes = []
    if players.attrs.get("unmodelled_scoring"):
        notes.append("Scoring rules not modelled (small effect): " + ", ".join(players.attrs["unmodelled_scoring"]))
    notes.append(f"Stats through week {players.attrs['last_stats_week']}; projections cover weeks "
                 f"{week}-{last_week} (rest of regular season + fantasy playoffs).")

    users = {u["user_id"]: u for u in c.users(league_id)}
    rosters = c.rosters(league_id)
    roster_of, rows = {}, []
    for r in rosters:
        rid = r["roster_id"]
        u = users.get(r.get("owner_id"), {})
        taxi = set(r.get("taxi") or [])
        reserve = set(r.get("reserve") or [])
        for pid in r.get("players") or []:
            roster_of[str(pid)] = rid
        st_ = r.get("settings") or {}
        rows.append({
            "roster_id": rid, "owner_id": r.get("owner_id"),
            "manager": u.get("display_name") or f"Team {rid}",
            "team_name": ((u.get("metadata") or {}).get("team_name") or "").strip() or (u.get("display_name") or f"Team {rid}"),
            "wins": st_.get("wins", 0), "losses": st_.get("losses", 0), "ties": st_.get("ties", 0),
            "points_for": st_.get("fpts", 0) + st_.get("fpts_decimal", 0) / 100,
            "taxi": taxi, "reserve": reserve,
        })
    teams = pd.DataFrame(rows).set_index("roster_id").sort_index()

    league = League(
        league_id=league_id, name=lg["name"], season=season, week=week, slots=slots,
        n_teams=len(teams), superflex=superflex, playoff_week_start=playoff_start,
        playoff_teams=n_playoff, trade_deadline=int(s.get("trade_deadline") or 99),
        scoring=lg["scoring_settings"], players=players, teams=teams, roster_of=roster_of,
        picks=pd.DataFrame(), notes=notes,
        trending={t["player_id"]: t["count"] for t in c.trending_adds()},
    )
    _team_strength(league)
    league.picks = _future_picks(league, c.traded_picks(league_id), int(s.get("draft_rounds") or 4))
    _team_dynasty(league)
    return league


def _team_strength(lg: League) -> None:
    """Rest-of-season lineup strength, standings, and contender / middle / rebuilder status."""
    t = lg.teams
    t["ros_lineup"] = [best_lineup(lg.roster(rid), lg.slots, "ros_points")[0] for rid in t.index]
    t["weekly_lineup"] = [best_lineup(lg.roster(rid), lg.slots, "proj_ppg")[0] for rid in t.index]
    reg_left = max(0, lg.playoff_week_start - lg.week)
    games = t["wins"] + t["losses"] + t["ties"]
    t["win_pct"] = (t["wins"] + 0.5 * t["ties"]) / games.where(games > 0, 1)
    # simple projection: remaining regular-season wins ~ weekly-lineup strength percentile
    strength = t["weekly_lineup"].rank(pct=True)
    t["proj_wins"] = t["wins"] + reg_left * (0.2 + 0.6 * strength)
    cutoff_wins = t["proj_wins"].sort_values(ascending=False).iloc[min(lg.playoff_teams, len(t)) - 1]
    t["max_wins"] = t["wins"] + reg_left
    t["playoff_rank"] = (t["proj_wins"] + t["points_for"] / 1e5).rank(ascending=False, method="first")
    status = []
    for rid, row in t.iterrows():
        if row["max_wins"] < cutoff_wins - 0.5 or (reg_left == 0 and row["playoff_rank"] > lg.playoff_teams):
            status.append("rebuilder")
        elif row["playoff_rank"] <= max(2, lg.playoff_teams // 2) or (
                row["playoff_rank"] <= lg.playoff_teams and strength[rid] >= 0.5):
            status.append("contender")
        else:
            status.append("middle")
    t["status"] = status
    # projected rookie-draft slot for the upcoming draft: non-playoff teams by projected wins first
    order = t.assign(_po=t["playoff_rank"] <= lg.playoff_teams).sort_values(["_po", "proj_wins"])
    t["proj_draft_slot"] = pd.Series(range(1, len(t) + 1), index=order.index)


def _future_picks(lg: League, traded: list[dict], rounds: int) -> pd.DataFrame:
    vals, _ = load_dp()
    upcoming = lg.season + 1
    owner = {(s, r, rid): rid for s in range(upcoming, upcoming + 3) for r in range(1, rounds + 1)
             for rid in lg.teams.index}
    for tp in traded:
        key = (int(tp["season"]), int(tp["round"]), int(tp["roster_id"]))
        if key in owner:
            owner[key] = int(tp["owner_id"])
    rows = []
    for (season, rnd, orig), cur in owner.items():
        slot = int(lg.teams.loc[orig, "proj_draft_slot"]) if season == upcoming else None
        label, value = pick_value(vals, season, rnd, slot, lg.n_teams, lg.superflex, upcoming)
        orig_name = lg.teams.loc[orig, "team_name"]
        rows.append({"pick_id": f"PICK:{season}:{rnd}:{orig}", "season": season, "round": rnd,
                     "original_roster": orig, "owner": cur, "dyn_value": value,
                     "label": label + ("" if cur == orig else f" (from {orig_name})")})
    return pd.DataFrame(rows)


def _team_dynasty(lg: League) -> None:
    t = lg.teams
    t["dyn_roster"] = [
        roster_dynasty_value(np.concatenate([lg.roster(rid)["dyn_value"].to_numpy(),
                                             lg.picks.loc[lg.picks["owner"] == rid, "dyn_value"].to_numpy()]))
        for rid in t.index
    ]
    t["dyn_rank"] = t["dyn_roster"].rank(ascending=False, method="min").astype(int)
    t["avg_age_top10"] = [
        lg.roster(rid).nlargest(10, "dyn_value")["age"].mean() for rid in t.index
    ]
    # positional strength: projected weekly points of this team's best players at each position
    # (as many as start there) vs the league average
    for pos, n in {"QB": sum(s in ("QB",) for s in lg.slots) or 1, "RB": 2, "WR": 2, "TE": 1}.items():
        t[f"{pos}_ppg"] = [lg.roster(rid).query("pos == @pos").nlargest(n, "proj_ppg")["proj_ppg"].sum()
                           for rid in t.index]
        t[f"{pos}_need"] = t[f"{pos}_ppg"] / t[f"{pos}_ppg"].mean() - 1
