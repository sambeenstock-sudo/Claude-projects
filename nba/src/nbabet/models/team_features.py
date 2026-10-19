"""Pre-game team features, built in one chronological pass so every number for a game uses only earlier games.

For each game (finished or upcoming), in tip-off order:
  1. read each team's current state -> the game's features (Elo, opponent-adjusted offense/defense, pace, rest,
     back-to-back, 3-in-4, travel and time-zone change since its last game)
  2. only then, if the game has a result, update both teams' state with it.

Ratings are per 100 possessions relative to the league average at the time; the league averages themselves are
running averages of past games. Upcoming games (no score) get features but never update anything.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .geo import miles, tz_shift

BUBBLE = ("2020-07-29", "2020-10-12")  # Orlando bubble: no home court


@dataclass(frozen=True)
class TeamConfig:
    """Defaults chosen on 2016-17..2022-23 (log loss of the Elo win probability; RMSE of the closed-form margin)."""

    elo_k: float = 15.0
    elo_hca: float = 60.0  # Elo points for home court (~28 Elo per point)
    elo_carry: float = 0.6  # share of last season's Elo distance from the mean kept
    elo_b2b: float = 50.0  # Elo off for playing on the second night of a back-to-back (~1.8 points)
    elo_tz: float = 0.0  # Elo off per hour of time-zone change since the last game (no gain on 2016-23)
    rating_halflife: float = 20.0  # games, for offense/defense/pace averages
    rating_carry: float = 0.6  # share of last season's ratings kept
    league_halflife: float = 200.0  # games, for league averages
    league_regular_only: bool = True  # league averages from regular-season games only (playoffs are slower and
    # lower scoring; including them started every season from a depressed scoring level: total RMSE 18.71 -> 18.68)


@dataclass
class _Team:
    elo: float = 1505.0
    off: float = 0.0  # points per 100 possessions above league, opponent-adjusted
    deff: float = 0.0  # points allowed per 100 above league, opponent-adjusted (lower is better)
    pace: float = 100.0
    games: int = 0  # this season
    wins: int = 0  # this season
    last_tip: pd.Timestamp | None = None
    last_site: str | None = None
    tips: list = field(default_factory=list)
    season: str | None = None


def _decay(halflife: float) -> float:
    return 1 - 0.5 ** (1 / halflife)


def games_frame(team_games: pd.DataFrame) -> pd.DataFrame:
    """team_game_stats (one row per team) -> one row per game, home perspective."""
    h = (
        team_games[team_games["home"]]
        .drop(columns=["home"])
        .rename(columns={"team": "home", "opp": "away", "pts": "home_pts", "opp_pts": "away_pts", "poss": "home_poss"})
    )
    a = team_games[~team_games["home"]][["game_key", "poss"]].rename(columns={"poss": "away_poss"})
    g = h.merge(a, on="game_key", how="left")
    g["poss"] = g[["home_poss", "away_poss"]].mean(axis=1)
    cols = ["game_key", "season", "season_type", "tip", "home", "away", "home_pts", "away_pts", "poss"]
    return g[cols].sort_values(["tip", "game_key"]).reset_index(drop=True)


def build(games: pd.DataFrame, cfg: TeamConfig | None = None, state: dict | None = None) -> pd.DataFrame:
    """Features for every row of ``games`` (game_key, season, tip, home, away, home_pts, away_pts, poss;
    upcoming games have NaN scores). Pass a dict as ``state`` to get the ratings after the last finished game:
    {"teams": {team: _Team}, "lg_ortg": ..., "lg_pace": ...}."""
    cfg = cfg or TeamConfig()
    games = games.sort_values(["tip", "game_key"]).reset_index(drop=True)
    teams: dict[str, _Team] = {}
    lg_ortg, lg_pace = 110.0, 100.0
    a_rate, lg_rate = _decay(cfg.rating_halflife), _decay(cfg.league_halflife)
    out = []
    for g in games.itertuples(index=False):
        tip = pd.Timestamp(g.tip)
        neutral = BUBBLE[0] <= tip.strftime("%Y-%m-%d") <= BUBBLE[1]
        site = g.home
        feats = {"game_key": g.game_key, "season": g.season, "tip": tip, "home": g.home, "away": g.away,
                 "neutral": neutral, "lg_ortg": lg_ortg, "lg_pace": lg_pace}  # fmt: skip
        for side, team in (("home", g.home), ("away", g.away)):
            t = teams.setdefault(team, _Team())
            if t.season != g.season:  # new season: regress
                if t.season is not None:
                    t.elo = 1505 + cfg.elo_carry * (t.elo - 1505)
                    t.off, t.deff = cfg.rating_carry * t.off, cfg.rating_carry * t.deff
                t.games, t.wins, t.tips, t.season = 0, 0, [], g.season
            rest = 7.0 if t.last_tip is None else min((tip - t.last_tip).total_seconds() / 86400, 7.0)
            day = tip.tz_convert("America/New_York").date() if tip.tzinfo else tip.date()
            prev_days = [(day - d).days for d in t.tips]
            feats.update({
                f"{side}_elo": t.elo, f"{side}_off": t.off, f"{side}_def": t.deff, f"{side}_pace": t.pace,
                f"{side}_games": t.games, f"{side}_rest": rest, f"{side}_wpct": (t.wins + 2) / (t.games + 4),
                f"{side}_b2b": bool(prev_days and min(prev_days) == 1),
                f"{side}_3in4": sum(1 for x in prev_days if x <= 3) >= 2,
                f"{side}_miles": miles(t.last_site, site) if t.last_site else 0.0,
                f"{side}_tz": abs(tz_shift(t.last_site, site)) if t.last_site else 0,
            })  # fmt: skip
        adj = (0 if neutral else cfg.elo_hca) - cfg.elo_b2b * (feats["home_b2b"] - feats["away_b2b"])
        adj -= cfg.elo_tz * (feats["home_tz"] - feats["away_tz"])
        feats["elo_diff"] = feats["home_elo"] - feats["away_elo"] + adj
        feats["elo_p_home"] = 1 / (1 + 10 ** (-feats["elo_diff"] / 400))
        feats["progress"] = (feats["home_games"] + feats["away_games"]) / 164  # share of the season played
        # closed-form expectations from the ratings, used as features and as a baseline
        pace = (feats["home_pace"] + feats["away_pace"]) / 2
        h_rtg = lg_ortg + feats["home_off"] + feats["away_def"]
        a_rtg = lg_ortg + feats["away_off"] + feats["home_def"]
        feats["exp_total"] = pace * (h_rtg + a_rtg) / 100
        feats["exp_margin"] = pace * (h_rtg - a_rtg) / 100 + (0 if neutral else 2.5)
        out.append(feats)

        if pd.isna(g.home_pts) or pd.isna(g.away_pts):
            continue  # upcoming: no update
        th, ta = teams[g.home], teams[g.away]
        mov = g.home_pts - g.away_pts
        s = 1.0 if mov > 0 else 0.0
        dw = feats["elo_diff"] if mov > 0 else -feats["elo_diff"]
        mult = ((abs(mov) + 3) ** 0.8) / (7.5 + 0.006 * dw)
        shift = cfg.elo_k * mult * (s - feats["elo_p_home"])
        th.elo += shift
        ta.elo -= shift
        poss = g.poss if pd.notna(g.poss) and g.poss > 0 else 100.0
        h_ortg, a_ortg = 100 * g.home_pts / poss, 100 * g.away_pts / poss
        # opponent-adjusted: credit offense relative to what the opponent's defense usually allows
        h_off_obs, a_off_obs = h_ortg - lg_ortg - ta.deff, a_ortg - lg_ortg - th.deff
        h_def_obs, a_def_obs = a_ortg - lg_ortg - ta.off, h_ortg - lg_ortg - th.off
        th.wins += int(mov > 0)
        ta.wins += int(mov < 0)
        for t, off_obs, def_obs in ((th, h_off_obs, h_def_obs), (ta, a_off_obs, a_def_obs)):
            t.off += a_rate * (off_obs - t.off)
            t.deff += a_rate * (def_obs - t.deff)
            t.pace += a_rate * (poss - t.pace)
            t.games += 1
            t.last_tip, t.last_site = tip, site
            t.tips = [d for d in t.tips if (day - d).days <= 6] + [day]
        if not (cfg.league_regular_only and getattr(g, "season_type", "regular") not in ("regular", None)):
            lg_ortg += lg_rate * ((h_ortg + a_ortg) / 2 - lg_ortg)
            lg_pace += lg_rate * (poss - lg_pace)
    if state is not None:
        state.update(teams=teams, lg_ortg=lg_ortg, lg_pace=lg_pace)
    f = pd.DataFrame(out)
    f = f.merge(games[["game_key", "home_pts", "away_pts"]], on="game_key", how="left")
    f["margin"] = f["home_pts"] - f["away_pts"]
    f["total"] = f["home_pts"] + f["away_pts"]
    return f


AVAIL = ["missing_min", "missing_pts", "missing_starters"]


def add_availability(f: pd.DataFrame, missing: pd.DataFrame) -> pd.DataFrame:
    """Join availability.team_missing() onto the game features as home_*/away_* columns (0 when nobody's out)."""
    out = f.copy()
    for side in ("home", "away"):
        m = missing.rename(columns={"team": side, **{c: f"{side}_{c}" for c in AVAIL}})
        out = out.merge(m[["game_key", side] + [f"{side}_{c}" for c in AVAIL]], on=["game_key", side], how="left")
        for c in AVAIL:
            out[f"{side}_{c}"] = out[f"{side}_{c}"].fillna(0.0)
    out["missing_pts_diff"] = out["home_missing_pts"] - out["away_missing_pts"]
    return out


LEGACY_FEATURES = [
    "elo_diff",
    "exp_margin",
    "exp_total",
    "home_off",
    "home_def",
    "away_off",
    "away_def",
    "home_pace",
    "away_pace",
    "lg_ortg",
    "lg_pace",
    "home_rest",
    "away_rest",
    "home_b2b",
    "away_b2b",
    "home_3in4",
    "away_3in4",
    "home_miles",
    "away_miles",
    "home_tz",
    "away_tz",
    "home_games",
    "away_games",
    "neutral",
    "home_missing_min",
    "home_missing_pts",
    "home_missing_starters",
    "away_missing_min",
    "away_missing_pts",
    "away_missing_starters",
    "missing_pts_diff",
]  # fmt: skip  (models saved before October 2026)
LUCK_COLS = ["elo_diff", "exp_margin", "exp_total", "home_off", "home_def", "away_off", "away_def"]
LUCK = ["lk_" + c for c in LUCK_COLS]
LINEUP = ["home_p_gs", "away_p_gs", "home_p_pm", "away_p_pm", "p_gs_diff", "p_pm_diff"]
FEATURES = LEGACY_FEATURES + LUCK + LINEUP
MARGIN_EXTRA = ["home_wpct", "away_wpct", "progress"]  # helped margins / win % but not totals (2023-24 and 2024-26)


def luck_adjusted(games: pd.DataFrame, threes: pd.DataFrame, halflife: float = 300.0) -> pd.DataFrame:
    """``games`` with each side's points re-scored as if its 3-pointers had gone in at the league rate (made 3s
    replaced by attempts × league 3P% from earlier games only): 3-point percentage swings are mostly luck, so ratings
    built on these scores are steadier. ``threes``: game_key, team, fg3m, fg3a. Upcoming games pass through."""
    g = games.merge(threes.rename(columns={"team": "home", "fg3m": "h3m", "fg3a": "h3a"}), on=["game_key", "home"],
                    how="left")  # fmt: skip
    g = g.merge(threes.rename(columns={"team": "away", "fg3m": "a3m", "fg3a": "a3a"}), on=["game_key", "away"],
                how="left")  # fmt: skip
    g = g.sort_values(["tip", "game_key"]).reset_index(drop=True)
    made, att = (g["h3m"] + g["a3m"]).fillna(0), (g["h3a"] + g["a3a"]).fillna(0)
    lg3 = (made.ewm(halflife=halflife).mean() / att.ewm(halflife=halflife).mean()).shift(1).fillna(0.36)
    for s, col in (("h", "home_pts"), ("a", "away_pts")):
        g[col] = g[col] + (3 * (g[f"{s}3a"] * lg3 - g[f"{s}3m"])).fillna(0)
    return g[games.columns]


def matrix(f: pd.DataFrame, cols: list[str] | None = None) -> pd.DataFrame:
    return f[cols or FEATURES].astype(float)
