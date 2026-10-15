"""The spread & moneyline board: what the model says vs what Vegas says, game by game, and which bets are worth it.

Flagged bets (rules in market.py): a moneyline whose blended model + Vegas win chance gives EV ≥ 2% (and isn't on a
7+ point underdog), or a spread the model disagrees with by 3+ points in weeks 1-9. Both rules beat the closing line
on 2008-19 and again on 2020-25.

``verdict`` turns one week_table row into plain-language pieces for the game cards; ``week_board`` lists every
flagged bet.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import market as mk
from . import parlay
from .odds import american_payout, prob_to_american

KINDS = ("Moneyline", "Spread")


def _side(r, home: bool):
    return r.home_team if home else r.away_team


def _fmt_line(x) -> str:
    return "PK" if abs(x) < 0.25 else f"{x:+g}"


def _ml_text(o) -> str:
    return "—" if o is None or pd.isna(o) else f"{o:+.0f}"


def verdict(r, mv: dict | None = None) -> dict:
    """Plain-language model-vs-Vegas summary for one week_table row (itertuples).

    Keys: agree (bool|None), winner_text, spread_text, spread_kind ('bet'|'lean'|'none'), ml_text, ml_kind
    ('value'|'none'), move_text, move_kind ('toward'|'away'|None), ref (team the grid is shown for), rows (Model /
    Vegas: pick, win %, moneyline, spread for ``ref``), diff (model − Vegas), items [(chip kind, label, text)]."""
    out = {}
    m_home = r.p_home >= 0.5
    m_fav = _side(r, m_home)
    has_v = pd.notna(r.vegas_p_home)
    v_home = has_v and r.vegas_p_home >= 0.5
    v_fav = _side(r, v_home) if has_v else None
    out["agree"] = (m_fav == v_fav) if has_v else None
    if not has_v:
        out["winner_text"] = f"Model picks {m_fav} ({max(r.p_home, 1 - r.p_home):.0%}); no Vegas line yet"
    elif out["agree"]:
        out["winner_text"] = (f"Both pick {m_fav}: model {max(r.p_home, 1 - r.p_home):.0%}, "
                              f"Vegas {max(r.vegas_p_home, 1 - r.vegas_p_home):.0%}")
    else:
        out["winner_text"] = (f"Split: model picks {m_fav} ({max(r.p_home, 1 - r.p_home):.0%}), "
                              f"Vegas picks {v_fav} ({max(r.vegas_p_home, 1 - r.vegas_p_home):.0%})")

    # spread: model line vs Vegas line, both from the home team's side
    model_line = -r.model_margin
    out["spread_kind"] = "none"
    if pd.notna(r.home_spread):
        gap = abs(r.spread_diff)
        side_home = r.spread_diff >= 0
        team = _side(r, side_home)
        line = r.home_spread if side_home else -r.home_spread
        bet = f"{team} {_fmt_line(line)}"
        if bool(r.ats_signal):
            out["spread_kind"] = "bet"
            out["spread_text"] = (f"{bet}: model is {gap:.1f} pts off the line; that kind of gap (3+ pts, weeks 1-9) "
                                  f"has covered {mk.MC.ats_hit_early:.0%} of the time")
            if line >= mk.MC.max_dog:
                out["spread_text"] += (". Big underdogs: the spread has covered about as often (58%), but the model "
                                       "overrates their chance to win outright, so their moneyline is never flagged")
        elif gap >= 1.5:
            out["spread_kind"] = "lean"
            why = "late-season gaps have been coin flips" if gap >= mk.MC.ats_gap else f"under the {mk.MC.ats_gap:g}-pt signal"
            out["spread_text"] = f"Lean {bet}: model {gap:.1f} pts off the line ({why})"
        else:
            out["spread_text"] = f"No spread play: model within {gap:.1f} pts of the line"
        out["spread_bet"] = bet
        out["spread_gap"] = gap
    else:
        out["spread_text"] = "No spread posted yet"

    out["ml_kind"] = "value" if bool(getattr(r, "value", False)) else "none"
    if out["ml_kind"] == "value":
        out["ml_text"] = (f"{r.value_side} at {_ml_text(r.value_odds)} (consensus): blended win chance "
                          f"{r.value_side_p:.0%}, EV {r.ev_per_100 / 100:+.1%}")
    elif pd.notna(getattr(r, "ev_per_100", np.nan)):
        why = (f"{r.value_side} is a {r.value_team_line:g}-pt underdog (value there has lost)"
               if pd.notna(r.value_team_line) and r.value_team_line >= mk.MC.max_dog and r.ev_per_100 > 0
               else f"best side {r.value_side} {_ml_text(r.value_odds)}, EV {r.ev_per_100 / 100:+.1%}")
        out["ml_text"] = f"No moneyline value ({why})"
    else:
        out["ml_text"] = "No moneyline posted yet"

    out["move_kind"] = None
    out["move_text"] = None
    if mv and mv.get("open_spread") is not None and mv.get("now_spread") is not None:
        o, n = float(mv["open_spread"]), float(mv["now_spread"])
        if abs(o - n) >= 0.25:
            toward = abs(n - model_line) < abs(o - model_line)
            out["move_kind"] = "toward" if toward else "away"
            out["move_text"] = (f"{r.home_team} opened {_fmt_line(o)}, now {_fmt_line(n)}: moved "
                                + ("toward the model" if toward else "away from the model"))

    # side-by-side grid, everything from one team's point of view (Vegas's favorite) so the rows compare directly
    ref = v_fav or m_fav
    ref_home = ref == r.home_team
    pm = r.p_home if ref_home else 1 - r.p_home
    pv = (r.vegas_p_home if ref_home else 1 - r.vegas_p_home) if has_v else np.nan
    m_line = model_line if ref_home else -model_line
    v_line = (r.home_spread if ref_home else -r.home_spread) if pd.notna(r.home_spread) else np.nan
    out["ref"] = ref
    out["rows"] = [
        {"who": "Model", "pick": m_fav, "win": pm, "ml": prob_to_american(pm) if 0 < pm < 1 else np.nan,
         "spread": m_line},
        {"who": "Vegas", "pick": v_fav, "win": pv, "ml": (r.home_ml if ref_home else r.away_ml) if has_v else np.nan,
         "spread": v_line},
    ]
    out["diff"] = {"win": pm - pv if has_v else np.nan, "spread": m_line - v_line if pd.notna(v_line) else np.nan}
    out["items"] = [
        ("good" if out["spread_kind"] == "bet" else "muted", "Spread", out["spread_text"]),
        ("good" if out["ml_kind"] == "value" else "muted", "Moneyline", out["ml_text"]),
    ]
    if out["move_text"]:
        out["items"].append(("good" if out["move_kind"] == "toward" else "warn", "Line move", out["move_text"]))
    return out


def week_board(df: pd.DataFrame, season: int, week: int, store: dict, moves: dict) -> pd.DataFrame:
    """Every flagged spread / moneyline bet for games in ``df`` (a week_table) that haven't kicked off.

    Moneylines use the best price at any book from the last odds refresh when it beats the consensus.
    Columns: kind, game_id, game, kickoff, market, bet, team, line, price, book, p (win chance used), ev (per $1),
    why, move_kind, leg (for the parlay slip / tracker)."""
    rows = []
    for r in df[~df["locked"]].itertuples():
        line = store.get(r.game_id) or {}
        game = f"{r.away_team} @ {r.home_team}"
        kick = f"{pd.Timestamp(r.gameday):%a} {r.gametime}" if pd.notna(r.gameday) else ""
        v = verdict(r, moves.get(r.game_id))
        ctx = {"home_team": r.home_team, "away_team": r.away_team, "mu_margin": float(r.model_margin)}
        base = {"game_id": r.game_id, "game": game, "kickoff": kick, "move_kind": v["move_kind"]}

        def leg(market, label, odds, p, team, ln=None):
            kw = {"selection": team, "team": team, "ctx": ctx}
            if ln is not None:
                kw["line"] = float(ln)
            return parlay._base(season, week, r.game_id, market, label, odds, p, **kw)

        if v["ml_kind"] == "value":
            team = r.value_side
            side = "home" if team == r.home_team else "away"
            best, book = line.get(f"best_{side}_ml"), line.get(f"best_{side}_ml_book")
            use = best is not None and pd.notna(best) and best > r.value_odds
            price = float(best) if use else float(r.value_odds)
            p = r.value_side_p
            rows.append({**base, "kind": KINDS[0], "market": "Moneyline", "bet": f"{team} ML", "team": team,
                         "line": np.nan, "price": price, "book": book if use else "consensus", "p": p,
                         "ev": p * american_payout(price) / 100 - (1 - p), "why": v["ml_text"],
                         "leg": leg("Moneyline", f"{team} ML", price, p, team)})
        if v["spread_kind"] == "bet":
            home = r.spread_diff >= 0
            team = _side(r, home)
            ln = r.home_spread if home else -r.home_spread
            price = float(r.ats_odds)
            p, push = r.ats_cover_p, r.ats_push_p if pd.notna(r.ats_push_p) else 0.0
            ev = p * (1 - push) * american_payout(price) / 100 - (1 - p) * (1 - push)
            rows.append({**base, "kind": KINDS[1], "market": "Spread", "bet": f"{team} {_fmt_line(ln)}", "team": team,
                         "line": ln, "price": price, "book": "consensus", "p": p, "ev": ev, "why": v["spread_text"],
                         "leg": leg("Spread", f"{team} {_fmt_line(ln)}", price, p, team, ln)})
    cols = ["kind", "game_id", "game", "kickoff", "market", "bet", "team", "line", "price", "book", "p", "ev", "why",
            "move_kind", "leg"]
    return pd.DataFrame(rows, columns=cols).sort_values("ev", ascending=False).reset_index(drop=True)
