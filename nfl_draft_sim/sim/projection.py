"""Season projection: simulate the rest of the regular season and the playoffs.

* **Power ratings** are fit by least squares to every 2026 Vegas spread on file
  (``spread = r_home - r_away + HFA``), which is the betting market's view of each team.
  If too few spreads exist, they fall back to per-game point differential.
* **Remaining games** use the posted spread when there is one, otherwise the rating
  difference. Win probability = Φ(spread / 13.5).
* **Draft order per simulation**: the 18 non-playoff teams pick 1-18 (worst record first,
  lower strength of schedule breaks ties, then a coin flip). Playoff teams follow by the
  round they lost in (wild card 19-24, divisional 25-28, conference 29-30, Super Bowl loser
  31, champion 32), ordered by record within each group.

Full NFL tiebreakers aren't replicated inside the simulation. Ties are broken by SOS and
then randomly. ``standings.py`` still handles the exact current-standings order.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import erf, sqrt

import numpy as np
import pandas as pd

SIGMA = 13.5          # std dev of NFL game margin vs. spread
DEFAULT_HFA = 1.5


def _phi(x):
    return 0.5 * (1 + np.vectorize(erf)(np.asarray(x) / sqrt(2)))


def power_ratings(games: pd.DataFrame, teams: list[str], ridge: float = 2.0) -> tuple[pd.Series, float]:
    """Team ratings (points vs. average team, neutral field) and home-field advantage."""
    idx = {t: i for i, t in enumerate(teams)}
    g = games.dropna(subset=["spread_line"])
    if len(g) >= 40:
        y = g["spread_line"].to_numpy(float)
    else:  # early season: use actual margins
        g = games.dropna(subset=["home_score", "away_score"])
        y = (g["home_score"] - g["away_score"]).to_numpy(float)
    if len(g) == 0:
        return pd.Series(0.0, index=teams), DEFAULT_HFA
    X = np.zeros((len(g), len(teams) + 1))
    for row, (h, a, loc) in enumerate(zip(g["home_team"], g["away_team"], g.get("location", pd.Series("Home",
                                                                                                      index=g.index)))):
        X[row, idx[h]] += 1
        X[row, idx[a]] -= 1
        X[row, -1] = 0.0 if str(loc) == "Neutral" else 1.0
    reg = np.eye(len(teams) + 1) * ridge
    reg[-1, -1] = 0.0
    coef = np.linalg.solve(X.T @ X + reg, X.T @ y)
    r = coef[:-1] - coef[:-1].mean()
    return pd.Series(r, index=teams), float(coef[-1])


@dataclass
class Projection:
    pick_probs: pd.DataFrame       # team x pick (1..32) probability
    expected_pick: pd.Series       # mean pick by team
    playoff_prob: pd.Series
    mean_wins: pd.Series
    ratings: pd.Series
    hfa: float
    n_sims: int
    sample_orders: np.ndarray      # (n_sims, 32) team indices pick 1..32
    teams: list[str]

    def expected_order(self) -> list[str]:
        return list(self.expected_pick.sort_values().index)

    def simulated_order(self, seed: int) -> list[str]:
        """One full simulated season's order (deterministic for a seed)."""
        row = self.sample_orders[seed % self.n_sims]
        return [self.teams[i] for i in row]


def project_season(games: pd.DataFrame, meta: pd.DataFrame, n_sims: int = 4000, seed: int = 2027) -> Projection:
    rng = np.random.default_rng(seed)
    teams = list(meta["team"])
    T = len(teams)
    idx = {t: i for i, t in enumerate(teams)}
    conf = meta.set_index("team").loc[teams, "conference"].to_numpy()
    div = meta.set_index("team").loc[teams, "division"].to_numpy()
    ratings, hfa = power_ratings(games, teams)
    r = ratings.to_numpy()

    done = games.dropna(subset=["home_score", "away_score"])
    rem = games[games["home_score"].isna()]
    base = np.zeros(T)
    for h, a, hs, as_ in zip(done["home_team"], done["away_team"], done["home_score"], done["away_score"]):
        if hs > as_:
            base[idx[h]] += 1
        elif hs < as_:
            base[idx[a]] += 1
        else:
            base[idx[h]] += 0.5
            base[idx[a]] += 0.5
    sched = np.zeros((T, T))
    for h, a in zip(games["home_team"], games["away_team"]):
        sched[idx[h], idx[a]] += 1
        sched[idx[a], idx[h]] += 1
    n_games = sched.sum(axis=1)

    hi = rem["home_team"].map(idx).to_numpy()
    ai = rem["away_team"].map(idx).to_numpy()
    neutral = rem.get("location", pd.Series("Home", index=rem.index)).eq("Neutral").to_numpy()
    model_spread = r[hi] - r[ai] + np.where(neutral, 0.0, hfa)
    spread = rem["spread_line"].to_numpy(float)
    spread = np.where(np.isnan(spread), model_spread, spread)
    p_home = _phi(spread / SIGMA)

    home_win = rng.random((n_sims, len(rem))) < p_home
    wins = np.tile(base, (n_sims, 1))
    np.add.at(wins.T, hi, home_win.T.astype(float))
    np.add.at(wins.T, ai, (~home_win).T.astype(float))
    pct = wins / n_games
    sos = (wins @ sched.T) / (sched @ n_games)
    noise = rng.random((n_sims, T)) * 1e-6

    def game(a: int, b: int, a_home: bool = True) -> int:
        p = 0.5 * (1 + erf((r[a] - r[b] + (hfa if a_home else 0.0)) / SIGMA / sqrt(2)))
        return a if rng.random() < p else b

    orders = np.zeros((n_sims, T), dtype=int)
    playoffs = np.zeros(T)
    divs = sorted(set(div))
    for s in range(n_sims):
        key = pct[s] + noise[s]           # "better record" key for seeding
        seeds_by_conf = {}
        for c in ("AFC", "NFC"):
            winners = [max((i for i in range(T) if div[i] == d), key=lambda i: key[i]) for d in divs
                       if d.startswith(c)]
            winners.sort(key=lambda i: -key[i])
            rest = sorted((i for i in range(T) if conf[i] == c and i not in winners), key=lambda i: -key[i])
            seeds_by_conf[c] = winners + rest[:3]
        lost: dict[int, int] = {}       # team -> round lost (1 WC, 2 DIV, 3 CONF, 4 SB), 5 champion
        champs = {}
        for c, sd in seeds_by_conf.items():
            alive = [sd[0]]
            for hi_s, lo_s in ((1, 6), (2, 5), (3, 4)):
                w = game(sd[hi_s], sd[lo_s])
                lost[sd[lo_s] if w == sd[hi_s] else sd[hi_s]] = 1
                alive.append(w)
            alive.sort(key=lambda i: sd.index(i))
            semis = [(alive[0], alive[3]), (alive[1], alive[2])]
            finalists = []
            for a, b in semis:
                w = game(a, b)
                lost[b if w == a else a] = 2
                finalists.append(w)
            finalists.sort(key=lambda i: sd.index(i))
            w = game(finalists[0], finalists[1])
            lost[finalists[1] if w == finalists[0] else finalists[0]] = 3
            champs[c] = w
        a, b = champs["AFC"], champs["NFC"]
        w = game(a, b, a_home=False)
        lost[b if w == a else a] = 4
        lost[w] = 5
        for t in lost:
            playoffs[t] += 1
        draft_key = np.array([
            (lost.get(i, 0), pct[s, i], sos[s, i], noise[s, i]) for i in range(T)
        ], dtype=[("rd", int), ("pct", float), ("sos", float), ("n", float)])
        orders[s] = np.argsort(draft_key, order=("rd", "pct", "sos", "n"))

    counts = np.zeros((T, T))
    for pick in range(T):
        np.add.at(counts[:, pick], orders[:, pick], 1)
    probs = pd.DataFrame(counts / n_sims, index=teams, columns=range(1, T + 1))
    expected = pd.Series((probs.to_numpy() * np.arange(1, T + 1)).sum(axis=1), index=teams)
    return Projection(probs, expected, pd.Series(playoffs / n_sims, index=teams),
                      pd.Series(wins.mean(axis=0), index=teams), ratings, hfa, n_sims, orders, teams)
