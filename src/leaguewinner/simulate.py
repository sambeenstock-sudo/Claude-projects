"""Draft-and-season simulation: does drafting late rounds with the model win more leagues?

For each backtest season we simulate many 12-team, 15-round snake drafts:

* Every team drafts by its own noisy view of ADP (ADP x lognormal noise, re-drawn per team and
  draft), subject to roster caps and filling the starting lineup before the draft ends.
* One team, at a random draft slot, is the test team. Each draft is replayed once per policy in
  ``POLICIES`` with identical randomness, changing only how the test team picks from round
  ``model_from_round`` on (see ``POLICIES``).
* Each team's best weekly lineup (1 QB, 2 RB, 3 WR, 1 TE, 1 FLEX) is scored from actual weekly
  PPR. Weeks 1-14 are the regular season (ranked by points); the top 4 make playoffs (week 15
  semifinal, week 16 final, seeded 1v4 and 2v3).
* ``model_selected`` is the honest headline: for season Y it uses whichever model policy had
  the best title rate in the simulations of seasons before Y (``model_top6`` for the first).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

N_TEAMS = 12
N_ROUNDS = 15
STARTERS = {"QB": 1, "RB": 2, "WR": 3, "TE": 1}
FLEX = ("RB", "WR", "TE")
CAPS = {"QB": 2, "RB": 6, "WR": 7, "TE": 2}
REG_WEEKS = 14
# Test-team policies from round `model_from_round` on:
#   baseline      - drafts like every other team (its own noisy view of ADP)
#   adp_value     - disciplined: best available by consensus ADP (top-1 by ADP)
#   model_topN    - the model as a tiebreaker: highest P(league winner) among the N best-ADP
#                   available players (they cost about the same draft capital)
#   model_reach30 - highest P(league winner) among anyone with ADP within 30 picks
POLICIES = {
    "baseline": ("baseline", None),
    "adp_value": ("topN", 1),
    "model_top3": ("topN", 3),
    "model_top6": ("topN", 6),
    "model_top10": ("topN", 10),
    "model_reach30": ("reach", 30),
}
MODEL_POLICIES = [p for p in POLICIES if p.startswith("model_")]
POS_IDX = {"QB": 0, "RB": 1, "WR": 2, "TE": 3}


def _snake_order() -> list[int]:
    order = []
    for r in range(N_ROUNDS):
        order += list(range(N_TEAMS)) if r % 2 == 0 else list(range(N_TEAMS - 1, -1, -1))
    return order


def _allowed(counts: np.ndarray, picks_left: int, pos_arr: np.ndarray) -> np.ndarray:
    """Boolean mask over players' positions allowed for this team now."""
    cap_ok = np.array([counts[i] < CAPS[p] for p, i in POS_IDX.items()])
    need = np.array([max(0, STARTERS[p] - counts[i]) for p, i in POS_IDX.items()])
    flex_have = sum(max(0, counts[POS_IDX[p]] - STARTERS[p]) for p in FLEX)
    flex_need = max(0, 1 - flex_have)
    must = need.sum() + flex_need
    if picks_left <= must:
        # only positions that still fill a starting slot
        fill = need > 0
        if flex_need and need.sum() < picks_left:
            fill |= np.array([p in FLEX for p in POS_IDX])
        ok = fill & cap_ok
    else:
        ok = cap_ok
    return ok[pos_arr]


def lineup_points(weekly: np.ndarray, pos_arr: np.ndarray) -> np.ndarray:
    """Best-lineup points per week for one roster. weekly: (n_players, n_weeks)."""
    total = np.zeros(weekly.shape[1])
    leftovers = []
    for p, i in POS_IDX.items():
        w = weekly[pos_arr == i]
        if len(w) == 0:
            continue
        s = -np.sort(-w, axis=0)
        n = STARTERS[p]
        total += s[:n].sum(axis=0)
        if p in FLEX and len(s) > n:
            leftovers.append(s[n:])
    if leftovers:
        total += np.max(np.vstack(leftovers), axis=0)
    return total


def simulate_season(
    pool: pd.DataFrame,
    weekly_pts: pd.DataFrame,
    n_sims: int = 300,
    model_col: str = "p_model",
    model_from_round: int = 8,
    noise_sd: float = 0.18,
    seed: int = 0,
) -> pd.DataFrame:
    """pool: one row per draftable player (gsis_id, pos, adp, <model_col>).
    weekly_pts: (gsis_id, week, ppr) actual regular-season points."""
    pool = pool.dropna(subset=["adp"]).sort_values("adp").reset_index(drop=True)
    n = len(pool)
    pos_arr = pool["pos"].map(POS_IDX).to_numpy()
    adp = pool["adp"].to_numpy()
    score = pool[model_col].to_numpy()
    wk = weekly_pts[weekly_pts["week"] <= 16].pivot_table(
        index="gsis_id", columns="week", values="ppr", aggfunc="sum")
    wk = wk.reindex(columns=range(1, 17)).reindex(pool["gsis_id"]).fillna(0.0).to_numpy()
    order = _snake_order()
    rng = np.random.default_rng(seed)
    results = []
    for sim in range(n_sims):
        noisy = adp[None, :] * np.exp(rng.normal(0, noise_sd, size=(N_TEAMS, n)))
        slot = int(rng.integers(N_TEAMS))
        outcome = {}
        for policy in POLICIES:
            taken = np.zeros(n, dtype=bool)
            rosters = [[] for _ in range(N_TEAMS)]
            counts = np.zeros((N_TEAMS, 4), dtype=int)
            for pick_no, team in enumerate(order):
                rnd = pick_no // N_TEAMS + 1
                picks_left = N_ROUNDS - len(rosters[team])
                ok = ~taken & _allowed(counts[team], picks_left, pos_arr)
                if not ok.any():
                    ok = ~taken
                kind, param = POLICIES[policy]
                if kind != "baseline" and team == slot and rnd >= model_from_round:
                    if kind == "reach":  # highest model score within `param` picks of ADP
                        cand = ok & (adp <= pick_no + 1 + param)
                    else:  # "topN": the N best-available players by consensus ADP
                        idx = np.flatnonzero(ok)[:param]  # pool is sorted by ADP
                        cand = np.zeros(n, dtype=bool)
                        cand[idx] = True
                    if not cand.any():
                        choice = int(np.flatnonzero(ok)[np.argmin(noisy[team][ok])])
                    else:
                        choice = int(np.flatnonzero(cand)[np.argmax(score[cand])])
                else:
                    choice = int(np.flatnonzero(ok)[np.argmin(noisy[team][ok])])
                taken[choice] = True
                rosters[team].append(choice)
                counts[team, pos_arr[choice]] += 1
            weekly_scores = np.array([lineup_points(wk[r], pos_arr[r]) for r in rosters])
            reg = weekly_scores[:, :REG_WEEKS].sum(axis=1)
            seeds = np.argsort(-reg)[:4]
            s1 = seeds[0] if weekly_scores[seeds[0], 14] >= weekly_scores[seeds[3], 14] else seeds[3]
            s2 = seeds[1] if weekly_scores[seeds[1], 14] >= weekly_scores[seeds[2], 14] else seeds[2]
            champ = s1 if weekly_scores[s1, 15] >= weekly_scores[s2, 15] else s2
            outcome[policy] = {
                "title": float(champ == slot),
                "playoffs": float(slot in seeds),
                "reg_points": reg[slot],
                "points_rank": int((reg > reg[slot]).sum()) + 1,
            }
        results.append({"sim": sim, "slot": slot,
                         **{f"{p}_{k}": v for p, o in outcome.items() for k, v in o.items()}})
    return pd.DataFrame(results)


DEFAULT_POLICY = "model_top6"


def add_selected_policy(sims: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Walk-forward choice of model policy: for season Y, the model policy with the best title
    rate (ties: playoff rate) across simulations of seasons < Y."""
    sims = sims.copy()
    chosen = []
    for season in sorted(sims["season"].unique()):
        prior = sims[sims["season"] < season]
        if prior.empty:
            pick = DEFAULT_POLICY
        else:
            pick = max(MODEL_POLICIES, key=lambda p: (prior[f"{p}_title"].mean(),
                                                      prior[f"{p}_playoffs"].mean()))
        chosen.append({"season": season, "selected_policy": pick})
        m = sims["season"] == season
        for k in ("title", "playoffs", "reg_points", "points_rank"):
            sims.loc[m, f"model_selected_{k}"] = sims.loc[m, f"{pick}_{k}"]
    return sims, pd.DataFrame(chosen)


def summarize_sims(sims: pd.DataFrame, n_boot: int = 2000, seed: int = 0) -> pd.DataFrame:
    """Title/playoff rates per policy, per season and pooled, with paired bootstrap CIs for
    model policies versus the two baselines.

    Per-season CIs resample simulated drafts (they capture draft randomness only, because every
    draft in a season shares the same real player outcomes). The pooled rows resample whole
    seasons, which is the honest unit of independent evidence."""
    rng = np.random.default_rng(seed)
    policies = [p for p in list(POLICIES) + ["model_selected"] if f"{p}_title" in sims]
    rows = []
    for season, g in list(sims.groupby("season")) + [("all", sims)]:
        for p in policies:
            row = {"season": season, "policy": p, "n_sims": len(g),
                   "title_rate": g[f"{p}_title"].mean(),
                   "playoff_rate": g[f"{p}_playoffs"].mean(),
                   "mean_points": g[f"{p}_reg_points"].mean()}
            if p.startswith("model_"):
                for ref in ("baseline", "adp_value"):
                    diff = g[f"{p}_title"] - g[f"{ref}_title"]
                    if season == "all":
                        per = diff.groupby(g["season"]).mean().to_numpy()
                        boots = [per[rng.integers(0, len(per), len(per))].mean() for _ in range(n_boot)]
                    else:
                        d = diff.to_numpy()
                        boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(n_boot)]
                    row[f"title_gain_vs_{ref}"] = diff.mean()
                    row[f"title_gain_vs_{ref}_ci95"] = (
                        f"[{np.percentile(boots, 2.5):+.3f}, {np.percentile(boots, 97.5):+.3f}]")
            rows.append(row)
    return pd.DataFrame(rows)
