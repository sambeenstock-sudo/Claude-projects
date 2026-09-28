"""Season simulation: playoff, division, #1 seed and Super Bowl odds, and win-total distributions.

Every remaining regular-season game is played out many times with the Elo model's pre-game numbers (home field,
travel and rest included). Two kinds of uncertainty, as FiveThirtyEight did:

* each team's true strength differs from its rating by a random amount drawn once per simulated season, and
* ratings move during the simulated season ("hot" simulation): a simulated win raises the winner's rating by
  K × (1 − expected), so a team that starts 3-0 in a simulation is rated higher for its next game.

Playoffs: 4 division winners seeded 1-4 by record, 3 wild cards, the 1 seed has a bye; higher seed hosts. Ties in
the standings are broken by a coin flip weighted slightly toward the better-rated team (the real tiebreakers need
head-to-head and conference records per simulation, which move odds by a percent or two at most).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import ELO_PER_POINT

DIVISIONS = {
    "AFC East": ["BUF", "MIA", "NE", "NYJ"], "AFC North": ["BAL", "CIN", "CLE", "PIT"],
    "AFC South": ["HOU", "IND", "JAX", "TEN"], "AFC West": ["DEN", "KC", "LV", "LAC"],
    "NFC East": ["DAL", "NYG", "PHI", "WAS"], "NFC North": ["CHI", "DET", "GB", "MIN"],
    "NFC South": ["ATL", "CAR", "NO", "TB"], "NFC West": ["ARI", "LA", "SF", "SEA"],
}
TEAMS = [t for d in DIVISIONS.values() for t in d]
DIV_OF = {t: d for d, ts in DIVISIONS.items() for t in ts}
CONF_OF = {t: d[:3] for t, d in DIV_OF.items()}


def simulate(model, sched: pd.DataFrame, season: int, n: int = 10000, strength_sd: float = 35.0, k: float = 20.0,
             hfa: float = 48.0, seed: int = 7, focus_week: int | None = None) -> dict:
    """Returns {'teams': per-team summary DataFrame, 'wins': (n × 32) simulated win totals, 'teams_order': TEAMS}."""
    from .model.predict import predict_games

    rng = np.random.default_rng(seed)
    idx = {t: i for i, t in enumerate(TEAMS)}
    reg = sched[(sched["season"] == season) & (sched["game_type"] == "REG")]
    done, todo = reg[reg["completed"]], reg[~reg["completed"]].sort_values(["gameday", "gametime"])

    wins = np.zeros((n, 32))
    for r in done.itertuples():
        h, a = idx.get(r.home_team), idx.get(r.away_team)
        if h is None or a is None:
            continue
        res = 1.0 if r.home_score > r.away_score else 0.0 if r.home_score < r.away_score else 0.5
        wins[:, h] += res
        wins[:, a] += 1 - res
    base_wins = wins[0].copy()

    rt = model.ratings_frame().set_index("team")["elo"]
    rating = np.array([rt.get(t, 1505.0) for t in TEAMS])
    shock = rng.normal(0, strength_sd, (n, 32))
    delta = np.zeros((n, 32))

    next_week = int(todo["week"].min()) if len(todo) else None
    focus_week = focus_week or next_week  # the week whose games the playoff picture looks at
    watch = {next_week, focus_week}
    watched: dict[str, tuple] = {}  # next week's games: game_id -> (home idx, away idx, home_win per sim, p)
    if len(todo):
        pg = predict_games(model, todo)
        for g, (_, r) in zip(todo.itertuples(), pg.iterrows()):
            h, a = idx.get(g.home_team), idx.get(g.away_team)
            if h is None or a is None:
                continue
            diff = r["elo_diff"] + shock[:, h] - shock[:, a] + delta[:, h] - delta[:, a]
            p = 1 / (1 + 10 ** (-diff / 400))
            home_win = rng.random(n) < p
            if g.week in watch:
                watched[g.game_id] = (h, a, home_win, float(np.mean(p)))
            res = home_win.astype(float)
            wins[:, h] += res
            wins[:, a] += 1 - res
            upd = k * (res - p)
            delta[:, h] += upd
            delta[:, a] -= upd

    strength = rating[None, :] + shock + delta  # end-of-season strength per simulation
    # seeding with a tiny tiebreak toward stronger teams
    score = wins + 1e-3 * (strength - 1500) / 100 + rng.random((n, 32)) * 1e-4

    div_win = np.zeros((n, 32), bool)
    for ts in DIVISIONS.values():
        cols = [idx[t] for t in ts]
        best = np.array(cols)[np.argmax(score[:, cols], axis=1)]
        div_win[np.arange(n), best] = True

    seeds = np.zeros((n, 32), int)  # 0 = missed playoffs
    for conf in ("AFC", "NFC"):
        cols = np.array([idx[t] for t in TEAMS if CONF_OF[t] == conf])
        s = score[:, cols]
        dw = div_win[:, cols]
        order_div = np.argsort(-(s + dw * 1000), axis=1)[:, :4]  # division winners by record
        rest = np.where(dw, -np.inf, s)
        order_wc = np.argsort(-rest, axis=1)[:, :3]
        for seed_i in range(4):
            seeds[np.arange(n), cols[order_div[:, seed_i]]] = seed_i + 1
        for j in range(3):
            seeds[np.arange(n), cols[order_wc[:, j]]] = 5 + j

    conf_champ, sb_win = _playoffs(seeds, strength, hfa, rng)

    lines = [w + 0.5 for w in range(3, 15)]
    out = pd.DataFrame({
        "team": TEAMS, "division": [DIV_OF[t] for t in TEAMS], "rating": rating,
        "record": [f"{int(base_wins[i])}-{int(len(done[(done['home_team'] == t) | (done['away_team'] == t)]) - base_wins[i])}"
                   for i, t in enumerate(TEAMS)],
        "left": [int(((todo["home_team"] == t) | (todo["away_team"] == t)).sum()) for t in TEAMS],
        "mean_wins": wins.mean(0), "p10_wins": np.quantile(wins, 0.1, axis=0), "p90_wins": np.quantile(wins, 0.9, axis=0),
        "playoffs": (seeds > 0).mean(0), "win_div": div_win.mean(0),
        "seed1": (seeds == 1).mean(0), "conf": conf_champ.mean(0), "sb": sb_win.mean(0),
    })
    return {"teams": out, "wins": wins, "order": TEAMS, "lines": lines, "n": n,
            **picture(watched, seeds, div_win, sched, focus_week, todo)}


def picture(watched: dict, seeds: np.ndarray, div_win: np.ndarray, sched: pd.DataFrame, week, todo) -> dict:
    """Playoff odds if each team wins / loses its next game, and how much each of next week's games moves
    everyone's playoff chances (sum over all 32 teams of |P(playoffs | home wins) − P(playoffs | away wins)|)."""
    made = seeds > 0
    team_rows, game_rows = [], []
    week_of = dict(zip(todo["game_id"], todo["week"]))
    seen_team = set()
    for gid, (h, a, hw, p) in watched.items():  # in schedule order, so each team's first game comes first
        if hw.all() or (~hw).all():
            continue
        po_h, po_a = made[hw].mean(0), made[~hw].mean(0)
        swing = np.abs(po_h - po_a)
        others = [(TEAMS[i], float(po_h[i] - po_a[i])) for i in np.argsort(-swing) if i not in (h, a)][:3]
        if week_of.get(gid) == week:
            game_rows.append({"game_id": gid, "game": f"{TEAMS[a]} @ {TEAMS[h]}", "home_win_p": p,
                              "leverage": float(swing.sum()), "home_swing": float(po_h[h] - po_a[h]),
                              "away_swing": float(po_a[a] - po_h[a]),
                              "also_moves": ", ".join(f"{t} {d:+.0%}" for t, d in others if abs(d) >= 0.005)})
        for i, win_mask, p_win, opp in ((h, hw, p, a), (a, ~hw, 1 - p, h)):
            if i in seen_team:  # only each team's next game
                continue
            seen_team.add(i)
            po_w, po_l = float(made[win_mask, i].mean()), float(made[~win_mask, i].mean())
            team_rows.append({"team": TEAMS[i], "opp": TEAMS[opp], "home": i == h, "p_win": p_win,
                              "po_now": float(made[:, i].mean()), "po_win": po_w, "po_loss": po_l,
                              "leverage": po_w - po_l, "div_win": float(div_win[win_mask, i].mean()),
                              "div_loss": float(div_win[~win_mask, i].mean())})
    return {"picture_week": week, "picture_teams": pd.DataFrame(team_rows), "picture_games": pd.DataFrame(game_rows)}


def _game(sa, sb, home_a, hfa, rng):
    diff = sa - sb + np.where(home_a, hfa, 0.0)
    return rng.random(len(sa)) < 1 / (1 + 10 ** (-diff / 400))


def _playoffs(seeds, strength, hfa, rng):
    n = seeds.shape[0]
    rows = np.arange(n)
    conf_champ = np.zeros_like(seeds, bool)
    champs = {}
    for conf in ("AFC", "NFC"):
        cols = np.array([i for i, t in enumerate(TEAMS) if CONF_OF[t] == conf])
        # team index for each seed 1..7
        by_seed = np.zeros((n, 8), int)
        for c in cols:
            s = seeds[:, c]
            by_seed[rows[s > 0], s[s > 0]] = c

        def play(a_seed, b_seed):
            """Higher (lower number) seed hosts. Returns winner seed per sim."""
            a_idx, b_idx = by_seed[rows, a_seed], by_seed[rows, b_seed]
            a_home = a_seed < b_seed
            win_a = _game(strength[rows, a_idx], strength[rows, b_idx], a_home, hfa, rng)
            return np.where(win_a, a_seed, b_seed)

        ones = np.ones(n, int)
        w1 = play(2 * ones, 7 * ones)
        w2 = play(3 * ones, 6 * ones)
        w3 = play(4 * ones, 5 * ones)
        alive = np.sort(np.stack([w1, w2, w3], 1), axis=1)
        d1 = play(ones, alive[:, 2])            # 1 seed hosts the lowest remaining seed
        d2 = play(alive[:, 0], alive[:, 1])
        cc = play(np.minimum(d1, d2), np.maximum(d1, d2))
        champ = by_seed[rows, cc]
        conf_champ[rows, champ] = True
        champs[conf] = champ
    a, b = champs["AFC"], champs["NFC"]
    win_a = _game(strength[rows, a], strength[rows, b], np.zeros(n, bool), 0.0, rng)
    sb = np.zeros_like(seeds, bool)
    sb[rows, np.where(win_a, a, b)] = True
    return conf_champ, sb


def win_total_probs(wins: np.ndarray, team_idx: int, line: float) -> tuple[float, float, float]:
    w = wins[:, team_idx]
    return float((w > line).mean()), float((w == line).mean()), float((w < line).mean())


def points_per_elo() -> float:
    return 1 / ELO_PER_POINT
