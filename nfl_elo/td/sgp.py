"""Same-game parlay (SGP) pricing for TD scorers (+ game total and moneyline legs).

Legs in one game aren't independent. The model has two parts:

1. **Game simulation (structure).** A shared game "pace" factor G (lognormal, variance φ_g) scales
   both offenses; each team's TDs come from a limited number of scoring chances
   (Binomial(n, λ·G/n)), which reproduces the fact that NFL team TD counts vary *less* than a
   Poisson count; each TD is handed to a player with probability = his share of the team's
   expected TDs. This yields teammates competing for TDs, shootouts lifting everyone, and correct
   2+ TD / first-TD-scorer behavior. φ_g and n come from the observed variance and cross-team
   covariance of team TD counts.
2. **Pair corrections (calibration).** The simulation understates some links (two RBs on a team
   substitute for each other much more than "shares" imply), so each pair type gets a
   correction = actual joint rate / simulated joint rate on 2017-2023 games.

Joint probability = Π(calibrated leg probabilities) × simulated lift × Π(pair corrections)
× Π(player-vs-game-leg lifts). Game legs (over/under, team to win) use empirical lifts vs. each
player leg. Impossible combos are zero.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import pandas as pd

PHI_G = 0.057        # variance of the shared game factor (cross-team TD covariance, 2017-2023)
N_CHANCES = 6        # scoring chances per team (matches the under-dispersion of team TD counts)

# actual / simulated joint rate by pair type (2017-2023); refresh with estimate_corrections()
# (2017-2023: the simulation alone is within ~4% for every type except two RBs on one team, who
#  substitute for each other far more than their shares imply; two QBs on one team is too rare to
#  estimate, so it is heavily shrunk)
PAIR_CORRECTION = {"same_RB": 0.71, "same_WR": 1.03, "same_TE": 1.00, "same_QB": 0.5,
                   "same_QB_other": 1.03, "same_diff": 0.99, "opposing": 1.01}
# player-leg × game-leg lifts by position (2017-2023, shrunk)
GAME_LEG_LIFT = {
    "over": {"QB": 1.37, "RB": 1.13, "WR": 1.33, "TE": 1.35},
    "under": {"QB": 0.88, "RB": 0.72, "WR": 0.74, "TE": 0.85},
    "win": {"QB": 1.32, "RB": 1.12, "WR": 1.19, "TE": 1.29},
    "lose": {"QB": 0.90, "RB": 0.70, "WR": 0.86, "TE": 0.89},
}
PLAYER_KINDS = ("anytime", "2plus", "first")


@dataclass
class Leg:
    kind: str                 # "anytime" | "2plus" | "first" | "over" | "under" | "win"
    prob: float               # calibrated model probability of this leg alone
    player_id: str | None = None
    team: str | None = None   # player's team, or the team to win
    pos: str | None = None    # player's position group
    label: str = ""
    book_fair: float | None = None
    extra: dict = field(default_factory=dict)


def pair_category(a: Leg, b: Leg) -> str:
    if a.team != b.team:
        return "opposing"
    if a.pos == b.pos:
        return f"same_{a.pos}"
    if "QB" in (a.pos, b.pos):
        return "same_QB_other"
    return "same_diff"


# ---------------------------------------------------------------------------- simulation
def simulate_game(players: pd.DataFrame, lam_off: dict, lam_dst: dict | None = None, n_sims: int = 20000,
                  phi_g: float = PHI_G, n_ch: int = N_CHANCES, seed: int = 7) -> dict:
    """Simulate one game. ``players``: player_id, team, lam (expected TDs if he plays).

    Returns {"counts": sims × players TD counts, "first": sims array of first-TD scorer index
    (−1 = someone else / D/ST, −2 = no TD), "ids": player ids}.
    """
    rng = np.random.default_rng(seed)
    sig = np.sqrt(np.log1p(phi_g))
    G = rng.lognormal(-sig ** 2 / 2, sig, n_sims)
    P = len(players)
    counts = np.zeros((n_sims, P), dtype=np.int16)
    tot_all = np.zeros(n_sims, dtype=np.int32)
    first_pool = []  # (count matrix, index mapping) for first-TD draw
    for team, lo in lam_off.items():
        idx = np.where(players["team"].values == team)[0]
        q = np.clip(lo * G / n_ch, 0, 0.95)
        N = rng.binomial(n_ch, q)
        s = np.clip(players["lam"].values[idx] / max(lo, 1e-9), 0, None)
        if s.sum() > 0.98:
            s = s * 0.98 / s.sum()
        pv = np.r_[s, max(0.0, 1 - s.sum())]
        m = rng.multinomial(N, pv)
        counts[:, idx] = m[:, :-1]
        tot_all += N
        first_pool.append((m, np.r_[idx, -1]))
    for team, ld in (lam_dst or {}).items():
        d = rng.poisson(ld * G)
        tot_all += d
        first_pool.append((d[:, None], np.array([-1])))
    # first TD: each TD in the game is equally likely to be the first one
    mats = np.hstack([m for m, _ in first_pool])
    labels = np.concatenate([l for _, l in first_pool])
    u = rng.random(n_sims) * np.maximum(tot_all, 1)
    cum = np.cumsum(mats, axis=1)
    pick = (cum > u[:, None]).argmax(axis=1)
    first = np.where(tot_all > 0, labels[pick], -2)
    return {"counts": counts, "first": first, "ids": list(players["player_id"])}


def _indicator(sim: dict, leg: Leg) -> np.ndarray:
    j = sim["ids"].index(leg.player_id)
    if leg.kind == "anytime":
        return sim["counts"][:, j] >= 1
    if leg.kind == "2plus":
        return sim["counts"][:, j] >= 2
    return sim["first"] == j


def collapse(legs: list[Leg]) -> tuple[list[Leg], str | None]:
    """Detect impossible combos and drop legs implied by others on the same player."""
    firsts = [l for l in legs if l.kind == "first"]
    if len({l.player_id for l in firsts}) > 1:
        return legs, "Two different first-TD scorers can't both hit."
    game = [l for l in legs if l.kind not in PLAYER_KINDS]
    kinds = {l.kind for l in game}
    if {"over", "under"} <= kinds:
        return legs, "Over and under can't both hit."
    if len({l.team for l in game if l.kind == "win"}) > 1:
        return legs, "Both teams can't win."
    out, seen = [], {}
    for l in legs:
        if l.kind in PLAYER_KINDS:
            seen.setdefault(l.player_id, []).append(l)
        else:
            out.append(l)
    for pid, ls in seen.items():
        ks = {l.kind for l in ls}
        if "anytime" in ks and len(ks) > 1:  # anytime is implied by 2+ or first
            ls = [l for l in ls if l.kind != "anytime"]
        out.extend(ls)
    return out, None


def joint_probability(legs: list[Leg], sim: dict | None = None) -> dict:
    legs, impossible = collapse(legs)
    if impossible:
        return {"joint": 0.0, "independent": 0.0, "impossible": impossible, "pairs": []}
    probs = np.array([l.prob for l in legs], dtype=float)
    indep = float(np.prod(probs))
    pl = [l for l in legs if l.kind in PLAYER_KINDS]
    gl = [l for l in legs if l.kind not in PLAYER_KINDS]
    factor, pairs = 1.0, []

    sim_lift = 1.0
    if sim is not None and len(pl) >= 2 and all(l.player_id in sim["ids"] for l in pl):
        ind = np.column_stack([_indicator(sim, l) for l in pl])
        marg = ind.mean(axis=0)
        if (marg > 0).all():
            sim_lift = float(ind.all(axis=1).mean() / np.prod(marg))
    factor *= sim_lift
    for a, b in combinations(pl, 2):
        if a.player_id == b.player_id:
            continue
        c = PAIR_CORRECTION.get(pair_category(a, b), 1.0) if sim is not None else 1.0
        factor *= c
        pairs.append({"leg_a": a.label, "leg_b": b.label, "type": pair_category(a, b), "correction": c})
    for p_leg in pl:
        for g in gl:
            key = g.kind if g.kind in ("over", "under") else ("win" if g.team == p_leg.team else "lose")
            f = GAME_LEG_LIFT[key].get(p_leg.pos, 1.0)
            factor *= f
            pairs.append({"leg_a": p_leg.label, "leg_b": g.label, "type": key, "correction": f})
    joint = float(min(indep * factor, probs.min()))
    return {"joint": joint, "independent": indep, "factor": joint / indep if indep else np.nan,
            "sim_lift": sim_lift, "impossible": None, "pairs": pairs}


# ---------------------------------------------------------------------------- research helpers
def _game_players(p, gid, thr):
    d = p[(p["game_id"] == gid) & (p["p_td"] > thr)].reset_index(drop=True)
    d["lam"] = -np.log(1 - d["p_td"].clip(1e-6, 0.999))
    return d


def pair_study(p: pd.DataFrame, trx: pd.DataFrame, seasons, played: pd.DataFrame, use_corrections: bool,
               thr: float = 0.10, max_games: int | None = None, n_sims: int = 4000) -> pd.DataFrame:
    """Predicted (independent / model) vs actual joint rates for pairs and triples of anytime legs."""
    pl = p[p["completed"] & p["season"].isin(seasons)].merge(played, on=["game_id", "player_id"])
    lo = trx.set_index(["game_id", "team"])["lam_off"]
    games = pl["game_id"].unique()[:max_games] if max_games else pl["game_id"].unique()
    rows = []
    global PAIR_CORRECTION
    saved = dict(PAIR_CORRECTION)
    if not use_corrections:
        PAIR_CORRECTION = {k: 1.0 for k in saved}
    try:
        for gid in games:
            d = _game_players(pl, gid, thr)
            if len(d) < 2:
                continue
            sim = simulate_game(d, {t: lo[(gid, t)] for t in d["team"].unique()}, n_sims=n_sims, seed=hash(gid) % 2**32)
            legs = [Leg("anytime", r.p_td, r.player_id, r.team, r.pos_group) for r in d.itertuples()]
            y = (d["tds"].values > 0)
            for k in (2, 3):
                for combo in combinations(range(len(d)), k):
                    ls = [legs[i] for i in combo]
                    jp = joint_probability(ls, sim)
                    same = len({l.team for l in ls}) == 1
                    typ = pair_category(*ls) if k == 2 else ("same-team triple" if same else "mixed triple")
                    rows.append((typ, jp["independent"], jp["joint"], int(y[list(combo)].all())))
    finally:
        PAIR_CORRECTION = saved
    df = pd.DataFrame(rows, columns=["type", "independent", "model", "actual"])
    return df.groupby("type").agg(combos=("actual", "size"), independent=("independent", "mean"),
                                  model=("model", "mean"), actual=("actual", "mean")).reset_index()


# Holdout check (2024-2026 games, model fit on 2017-2023): average predicted vs actual joint hit rate.
HOLDOUT = pd.DataFrame([
    ("Same-team triples", 59489, 0.0129, 0.0091, 0.0096),
    ("Two RBs, same team", 1767, 0.0781, 0.0514, 0.0594),
    ("Same team, different positions", 16258, 0.0602, 0.0549, 0.0588),
    ("QB + teammate", 5574, 0.0421, 0.0395, 0.0422),
    ("Opposing players", 30718, 0.0547, 0.0574, 0.0613),
    ("Mixed-team triples", 203889, 0.0127, 0.0126, 0.0135),
], columns=["Combo type", "Combos", "Independent", "Model", "Actual"])
