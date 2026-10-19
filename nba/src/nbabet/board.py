"""Model vs Vegas for one game, in plain language (the NBA counterpart of the NFL app's board.verdict).

Input is a row of picks.game_board(): model home margin / total / win chance, the consensus posted spread, total and
moneylines, Vegas's no-vig home win chance, and the model's cover / over chances at the posted lines.

The suggested spread side is the side the model likes against the posted line. In the Feb-Jun 2026 backtest the
team model had no edge on spreads (bets on its side covered ~44-50%), so the strength labels describe how far the
model is from the line, not a proven edge; Today's picks leaves team markets out by default.
"""

from __future__ import annotations

import math

import pandas as pd

from .pricing import prob_to_american

LEAN_GAP = 1.0  # points between model and line before the model has a side
STRONG_GAP = 3.0


def _na(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x)) or pd.isna(x)


def fmt_line(x) -> str:
    if _na(x):
        return "–"
    return "PK" if abs(x) < 0.05 else f"{x:+.1f}"


def fmt_odds(x) -> str:
    return "–" if _na(x) else f"{x:+.0f}"


def verdict(r) -> dict:
    """Keys: agree (both pick the same winner; None without a line), ref (team the grid is shown for: Vegas's
    favorite), rows (Model / Vegas: pick, win %, moneyline, spread for ``ref``), diff (model − Vegas for ``ref``),
    spread (side, line, gap, kind 'strong'|'lean'|'none', cover chance, text), total (side, gap, kind, text),
    winner_text, items [(chip kind, label, text)] for the card."""
    home, away = r.home, r.away
    m_p = float(r.model_p_home)
    has_v = not _na(r.market_p_home)
    v_p = float(r.market_p_home) if has_v else math.nan
    m_fav = home if m_p >= 0.5 else away
    v_fav = (home if v_p >= 0.5 else away) if has_v else None
    out: dict = {"agree": (m_fav == v_fav) if has_v else None}
    if not has_v:
        out["winner_text"] = f"Model picks {m_fav} ({max(m_p, 1 - m_p):.0%}); no Vegas line yet"
    elif out["agree"]:
        out["winner_text"] = f"Both pick {m_fav}: model {max(m_p, 1 - m_p):.0%}, Vegas {max(v_p, 1 - v_p):.0%}"
    else:
        out["winner_text"] = (f"Split: model picks {m_fav} ({max(m_p, 1 - m_p):.0%}), Vegas picks {v_fav} "
                              f"({max(v_p, 1 - v_p):.0%})")  # fmt: skip

    # spread: both lines from the home side, betting sign (negative = home favored)
    m_line, v_line = float(r.model_spread), r.vegas_spread
    sp: dict = {"kind": "none", "side": None, "line": None, "gap": None, "cover": None}
    if _na(v_line):
        sp["text"] = "No spread posted yet"
    else:
        gap = float(v_line) - m_line  # > 0: model has home stronger than the line does
        side_home = gap > 0
        side = home if side_home else away
        line = float(v_line) if side_home else -float(v_line)
        cover = r.p_home_cover if side_home else 1 - r.p_home_cover
        sp.update(side=side, line=line, gap=abs(gap), cover=cover)
        bet = f"{side} {fmt_line(line)}"
        if abs(gap) >= STRONG_GAP:
            sp["kind"] = "strong"
            sp["text"] = f"{bet}: model is {abs(gap):.1f} pts off the line (covers {cover:.0%} in the model)"
        elif abs(gap) >= LEAN_GAP:
            sp["kind"] = "lean"
            sp["text"] = f"Lean {bet}: model {abs(gap):.1f} pts off the line (covers {cover:.0%} in the model)"
        else:
            sp["text"] = f"No spread side: model within {abs(gap):.1f} pts of the line"
        sp["bet"] = bet
    out["spread"] = sp

    # total
    tot: dict = {"kind": "none", "side": None, "gap": None}
    if _na(r.vegas_total):
        tot["text"] = "No total posted yet"
    else:
        g = float(r.model_total) - float(r.vegas_total)
        side = "Over" if g > 0 else "Under"
        p = r.p_over if g > 0 else 1 - r.p_over
        tot.update(side=side, gap=abs(g))
        if abs(g) >= 2 * LEAN_GAP:
            tot["kind"] = "lean"
            tot["text"] = (f"Lean {side} {r.vegas_total:g}: model total {r.model_total:.1f} "
                           f"({abs(g):.1f} pts {'over' if g > 0 else 'under'}, {p:.0%} in the model)")  # fmt: skip
        else:
            tot["text"] = f"No total side: model {r.model_total:.1f} vs {r.vegas_total:g}"
    out["total"] = tot

    # side-by-side grid from one team's view (Vegas's favorite) so the rows compare directly
    ref = v_fav or m_fav
    ref_home = ref == home
    pm = m_p if ref_home else 1 - m_p
    pv = (v_p if ref_home else 1 - v_p) if has_v else math.nan
    ml_v = r.home_ml if ref_home else r.away_ml
    out["ref"] = ref
    out["rows"] = [
        {"who": "Model", "pick": m_fav, "win": pm, "ml": prob_to_american(pm) if 0 < pm < 1 else math.nan,
         "spread": m_line if ref_home else -m_line, "total": float(r.model_total)},
        {"who": "Vegas", "pick": v_fav, "win": pv, "ml": ml_v,
         "spread": (float(v_line) if ref_home else -float(v_line)) if not _na(v_line) else math.nan,
         "total": r.vegas_total},
    ]  # fmt: skip
    m, v = out["rows"]
    out["diff"] = {"win": m["win"] - v["win"] if has_v else math.nan, "spread": abs(m["spread"] - v["spread"])
                   if not _na(v["spread"]) else math.nan}  # fmt: skip

    chip_kind = {"strong": "good", "lean": "info", "none": "muted"}
    out["items"] = [
        ("info" if out["agree"] is not False else "warn", "Winner", out["winner_text"]),
        (chip_kind[sp["kind"]], "Spread pick" if sp["kind"] != "none" else "Spread", sp["text"]),
        (chip_kind[tot["kind"]], "Total", tot["text"]),
    ]
    return out
