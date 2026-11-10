"""How CPU teams choose a player: consensus value x team need x positional value, sampled."""
from __future__ import annotations

import math
import random

import pandas as pd

from .trade_value import pick_value

CANDIDATES = 40   # how deep on the board a CPU team looks
SAMPLE_TOP = 6    # sample among this many best-scoring players


def score_players(avail: pd.DataFrame, team_needs: dict[str, float], pos_value: dict[str, float],
                  overall: int) -> pd.DataFrame:
    """Score the top available players for a team picking at ``overall``."""
    c = avail.nsmallest(CANDIDATES, "rank").copy()
    needs = c["pos"].map(lambda p: team_needs.get(p, 0.05))
    pv = c["pos"].map(lambda p: pos_value.get(p, 1.0))
    base = c["rank"].map(pick_value)
    s = base * (0.75 + 0.5 * needs) * pv.pow(0.3)
    # strong reluctance to take a QB when the starter is set
    s = s.where(~((c["pos"] == "QB") & (needs < 0.25)), s * 0.35)
    # don't reach wildly past consensus
    s = s.where(c["rank"] <= overall + 30, s * 0.6)
    c["need"] = needs
    c["score"] = s
    return c.sort_values("score", ascending=False)


def choose(avail: pd.DataFrame, team_needs: dict[str, float], pos_value: dict[str, float],
           overall: int, randomness: float, rng: random.Random) -> str:
    """Return the pid of the chosen player. ``randomness`` in [0, 1]; 0 = always top score."""
    scored = score_players(avail, team_needs, pos_value, overall).head(SAMPLE_TOP)
    if randomness <= 0 or len(scored) == 1:
        return scored.iloc[0]["pid"]
    temp = 0.03 + 0.3 * randomness
    logs = [math.log(max(s, 1e-9)) for s in scored["score"]]
    top = max(logs)
    weights = [math.exp((v - top) / temp) for v in logs]
    return rng.choices(list(scored["pid"]), weights=weights, k=1)[0]
