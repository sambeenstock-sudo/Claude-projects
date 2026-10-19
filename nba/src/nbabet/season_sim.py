"""Season odds: play the rest of the regular season, the play-in and the playoffs many times.

Regular season: every remaining game on the schedule gets the team model's expected home margin (home court, rest,
back-to-backs, travel, current ratings) and its error SD. Each simulated season also draws how far each team's true
strength is from its rating (one draw per team per season), and ratings move with simulated results ("hot"
simulation: a win raises the winner by k × (1 − its win chance) points), as in the NFL app.

Postseason, per conference: seeds by wins (ties broken by a coin flip weighted toward the stronger team; the real
tiebreakers move odds by a point or two); 1-6 go straight to the playoffs; play-in: 7 v 8 (winner = 7 seed), 9 v 10,
then the 7-8 loser v the 9-10 winner (winner = 8 seed). Best-of-7 series with home court to the higher seed (games
1, 2, 5, 7); playing all seven games picks the same winner as stopping at four, so every game is drawn. Finals home
court goes to the better record.

Games whose teams aren't known yet (NBA Cup knockout rounds) aren't simulated, so teams play 80-81 of 82 games.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from .league import CONF_OF, ELO_PER_POINT, TEAMS
from .models import team_pipeline as tp
from .models.team_model import TeamModel

HCA_POINTS = 60.0 / ELO_PER_POINT  # home court in the postseason (TeamConfig.elo_hca)


def simulate_core(
    base_wins: np.ndarray,
    games: pd.DataFrame,
    rating: np.ndarray,
    sigma: float,
    n: int = 10000,
    strength_sd: float = 2.5,
    hot_k: float = 0.5,
    hca: float = HCA_POINTS,
    seed: int = 7,
    teams: list[str] = TEAMS,
    conf_of: dict = CONF_OF,
) -> dict:
    """``games``: remaining games in tip order with columns h, a (team indexes) and mu (expected home margin).
    ``rating``: each team's strength in points vs an average team (for the postseason). Returns per-sim arrays."""
    rng = np.random.default_rng(seed)
    k = len(teams)
    rows = np.arange(n)
    wins = np.tile(np.asarray(base_wins, float), (n, 1))
    shock = rng.normal(0, strength_sd, (n, k))
    delta = np.zeros((n, k))
    for h, a, mu in zip(games["h"].to_numpy(), games["a"].to_numpy(), games["mu"].to_numpy()):
        m = mu + shock[:, h] - shock[:, a] + delta[:, h] - delta[:, a]
        p = norm.cdf(m / sigma)
        res = (rng.random(n) < p).astype(float)
        wins[:, h] += res
        wins[:, a] += 1 - res
        upd = hot_k * (res - p)
        delta[:, h] += upd
        delta[:, a] -= upd
    strength = np.asarray(rating, float)[None, :] + shock + delta

    def game(home, away):  # one game, per simulation: True if ``home`` (team index arrays) wins
        d = strength[rows, home] - strength[rows, away] + hca
        return rng.random(n) < norm.cdf(d / sigma)

    def series(high, low):  # best of 7, higher seed hosts games 1, 2, 5, 7
        d = strength[rows, high] - strength[rows, low]
        p_home, p_away = norm.cdf((d + hca) / sigma), norm.cdf((d - hca) / sigma)
        w = sum((rng.random(n) < (p_home if g in (0, 1, 4, 6) else p_away)).astype(int) for g in range(7))
        return np.where(w >= 4, high, low)

    seed_of = np.zeros((n, k), int)
    made = np.zeros((n, k), bool)
    finalists = []
    tiebreak = 1e-3 * strength + 1e-6 * rng.random((n, k))
    for conf in ("East", "West"):
        idx = np.array([i for i, t in enumerate(teams) if conf_of[t] == conf])
        order = idx[np.argsort(-(wins[:, idx] + tiebreak[:, idx]), axis=1)]  # (n, 15): seed 1 first
        seed_of[rows[:, None], order] = np.arange(1, len(idx) + 1)
        s = [order[:, i] for i in range(10)]  # s[0] = 1 seed
        w78 = game(s[6], s[7])
        seven, l78 = np.where(w78, s[6], s[7]), np.where(w78, s[7], s[6])
        w910 = np.where(game(s[8], s[9]), s[8], s[9])
        eight = np.where(game(l78, w910), l78, w910)
        field = [s[0], s[1], s[2], s[3], s[4], s[5], seven, eight]
        for t in field:
            made[rows, t] = True
        r1 = [series(field[0], field[7]), series(field[3], field[4]), series(field[2], field[5]),
              series(field[1], field[6])]  # fmt: skip
        sd = np.zeros((n, k), int)
        sd[rows[:, None], np.stack(field, 1)] = np.arange(1, 9)

        def pair(x, y, sd=sd):
            return series(*_order(sd, rows, x, y))

        r2 = [pair(r1[0], r1[1]), pair(r1[2], r1[3])]
        finalists.append(pair(r2[0], r2[1]))
    east, west = finalists
    east_home = wins[rows, east] + tiebreak[rows, east] >= wins[rows, west] + tiebreak[rows, west]
    champ = series(np.where(east_home, east, west), np.where(east_home, west, east))
    return {"wins": wins, "seed": seed_of, "playoffs": made, "finalists": np.stack(finalists, 1), "champion": champ}


def _order(sd: np.ndarray, rows: np.ndarray, x: np.ndarray, y: np.ndarray):
    """(higher seed, lower seed) of two teams per simulation."""
    x_high = sd[rows, x] <= sd[rows, y]
    return np.where(x_high, x, y), np.where(x_high, y, x)


def summarize(sim: dict, teams: list[str] = TEAMS) -> pd.DataFrame:
    w, seed = sim["wins"], sim["seed"]
    k = len(teams)
    n = w.shape[0]
    reach = np.zeros(k)
    for col in range(sim["finalists"].shape[1]):
        reach += np.bincount(sim["finalists"][:, col], minlength=k)
    return pd.DataFrame({
        "team": teams, "conf": [CONF_OF.get(t, "") for t in teams], "mean_wins": w.mean(0),
        "p10_wins": np.percentile(w, 10, axis=0), "p90_wins": np.percentile(w, 90, axis=0),
        "seed1": (seed == 1).mean(0), "top6": ((seed >= 1) & (seed <= 6)).mean(0),
        "playin": ((seed >= 7) & (seed <= 10)).mean(0), "playoffs": sim["playoffs"].mean(0),
        "finals": reach / n, "title": np.bincount(sim["champion"], minlength=k) / n,
    })  # fmt: skip


def win_total_probs(wins: np.ndarray, i: int, line: float) -> tuple[float, float, float]:
    """(over, push, under) for team ``i``'s simulated regular-season wins against a book's line."""
    x = wins[:, i]
    return float((x > line).mean()), float((x == line).mean()), float((x < line).mean())


def simulate(con, s, season: str, n: int = 10000, strength_sd: float = 2.5, hot_k: float = 0.5) -> dict:
    """Season odds from the stored schedule, results and the saved team model."""
    model = TeamModel.load(s.data_dir / "models" / "team.pkl")
    idx = {t: i for i, t in enumerate(TEAMS)}
    sched = con.execute(
        "SELECT game_key, tip, home, away, completed, home_score, away_score FROM schedule "
        "WHERE season = ? AND season_type = 'regular' ORDER BY tip",
        [season],
    ).df()
    done = con.execute(
        "SELECT game_key, team AS home, opp AS away, pts AS home_pts, opp_pts AS away_pts FROM team_game_stats "
        "WHERE season = ? AND season_type = 'regular' AND home",
        [season],
    ).df()
    base = np.zeros(len(TEAMS))
    for r in done.itertuples():
        if r.home in idx and r.away in idx:
            base[idx[r.home if r.home_pts > r.away_pts else r.away]] += 1
    # finished on the schedule but not yet in the box scores: count the result from the schedule's score
    late = sched[sched["completed"] & ~sched["game_key"].isin(done["game_key"])]
    for r in late.itertuples():
        if r.home in idx and r.away in idx and pd.notna(r.home_score):
            base[idx[r.home if r.home_score > r.away_score else r.away]] += 1
    todo = sched[~sched["completed"] & ~sched["game_key"].isin(done["game_key"])]
    state: dict = {}
    f = tp.features(con, state=state)
    pred = model.predict(f[f["game_key"].isin(todo["game_key"])]).set_index("game_key")
    todo = todo[todo["game_key"].isin(pred.index) & todo["home"].isin(idx) & todo["away"].isin(idx)]
    games = pd.DataFrame({
        "h": todo["home"].map(idx).to_numpy(), "a": todo["away"].map(idx).to_numpy(),
        "mu": pred.loc[todo["game_key"], "mu_margin"].to_numpy(),
    })  # fmt: skip
    rating = np.array([(state["teams"][t].elo - 1505) / ELO_PER_POINT if t in state.get("teams", {}) else 0.0
                       for t in TEAMS])  # fmt: skip
    sim = simulate_core(base, games, rating, model.sigma_margin, n=n, strength_sd=strength_sd, hot_k=hot_k)
    t = summarize(sim)
    played = np.zeros(len(TEAMS))
    for col in ("home", "away"):
        for x in done[col]:
            if x in idx:
                played[idx[x]] += 1
    t["record"] = [f"{int(w)}-{int(p - w)}" for w, p in zip(base, played + _late_count(late, idx))]
    t["left"] = np.bincount(games["h"], minlength=len(TEAMS)) + np.bincount(games["a"], minlength=len(TEAMS))
    return {"teams": t, "wins": sim["wins"], "n": n, "games_left": len(games)}


def _late_count(late: pd.DataFrame, idx: dict) -> np.ndarray:
    c = np.zeros(len(idx))
    for col in ("home", "away"):
        for x in late[col]:
            if x in idx:
                c[idx[x]] += 1
    return c
