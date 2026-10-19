"""Visual pieces shared with the NFL app's look: chips, game header (logos + team color strips) and the model vs
Vegas comparison grid. HTML strings for st.markdown(..., unsafe_allow_html=True)."""

from __future__ import annotations

import math

import pandas as pd

from ..board import fmt_line, fmt_odds
from ..sgo.parse import ET

MODEL_COLOR, VEGAS_COLOR = "#2a78d6", "#eb6834"
GOOD_COLOR, BAD_COLOR, WARN_COLOR = "#1a9e5c", "#d64545", "#d98a00"

TEAM_PRIMARY = {
    "ATL": "#E03A3E",
    "BOS": "#007A33",
    "BKN": "#000000",
    "CHA": "#1D1160",
    "CHI": "#CE1141",
    "CLE": "#860038",
    "DAL": "#00538C",
    "DEN": "#0E2240",
    "DET": "#C8102E",
    "GSW": "#1D428A",
    "HOU": "#CE1141",
    "IND": "#002D62",
    "LAC": "#C8102E",
    "LAL": "#552583",
    "MEM": "#5D76A9",
    "MIA": "#98002E",
    "MIL": "#00471B",
    "MIN": "#0C2340",
    "NOP": "#0C2340",
    "NYK": "#F58426",
    "OKC": "#007AC1",
    "ORL": "#0077C0",
    "PHI": "#006BB6",
    "PHX": "#E56020",
    "POR": "#E03A3E",
    "SAC": "#5A2D81",
    "SAS": "#8A8D8F",
    "TOR": "#CE1141",
    "UTA": "#002B5C",
    "WAS": "#002B5C",
}
_ESPN_SLUG = {"GSW": "gs", "NOP": "no", "NYK": "ny", "SAS": "sa", "UTA": "utah", "WAS": "wsh"}

CSS = f"""
<style>
.chip {{display:inline-flex; align-items:center; gap:4px; padding:1px 9px; margin:0 4px 3px 0; border-radius:999px;
       font-size:.74rem; font-weight:600; line-height:1.55; white-space:nowrap; border:1px solid transparent;}}
.chip.good {{background:{GOOD_COLOR}1f; color:{GOOD_COLOR}; border-color:{GOOD_COLOR}55;}}
.chip.bad {{background:{BAD_COLOR}1c; color:{BAD_COLOR}; border-color:{BAD_COLOR}55;}}
.chip.warn {{background:{WARN_COLOR}1f; color:{WARN_COLOR}; border-color:{WARN_COLOR}55;}}
.chip.info {{background:{MODEL_COLOR}1a; color:{MODEL_COLOR}; border-color:{MODEL_COLOR}55;}}
.chip.muted {{background:rgba(128,128,128,.12); color:inherit; opacity:.8; border-color:rgba(128,128,128,.3);}}
.gh {{display:flex; align-items:center; flex-wrap:wrap; gap:6px 14px; margin-bottom:4px;}}
.gh .teams {{display:flex; align-items:center; gap:8px; font-weight:750; font-size:1.12rem;}}
.gh .tm {{display:inline-flex; align-items:center; gap:6px; padding-left:7px; border-left:4px solid var(--tc);}}
.gh .lg {{width:30px; height:30px; background-size:contain; background-repeat:no-repeat; background-position:center;}}
.gh .at {{opacity:.5; font-weight:500; font-size:.9rem;}}
.gh .meta {{font-size:.82rem; opacity:.72;}}
.gh .pick {{margin-left:auto;}}
.cmp {{display:grid; grid-template-columns:auto auto minmax(110px,1fr) auto auto auto; gap:5px 16px;
       align-items:center; font-size:.92rem; margin:4px 0 6px 0; font-variant-numeric:tabular-nums;}}
.cmp .hd {{font-size:.68rem; letter-spacing:.05em; text-transform:uppercase; opacity:.6; white-space:nowrap;}}
.cmp .who {{font-weight:800; white-space:nowrap;}} .cmp .who.m {{color:{MODEL_COLOR};}}
.cmp .who.v {{color:{VEGAS_COLOR};}} .cmp .who.d {{opacity:.6; font-weight:600; font-size:.8rem;}}
.cmp .num {{font-weight:600; text-align:right; white-space:nowrap;}}
.cmp .d {{font-size:.8rem; opacity:.75; white-space:nowrap;}}
.cmp .bar {{position:relative; height:22px; border-radius:6px; background:rgba(128,128,128,.13); overflow:hidden;}}
.cmp .fill {{position:absolute; inset:0 auto 0 0; border-radius:6px;}}
.cmp .fill.m {{background:{MODEL_COLOR}33; border-right:3px solid {MODEL_COLOR};}}
.cmp .fill.v {{background:{VEGAS_COLOR}33; border-right:3px solid {VEGAS_COLOR};}}
.cmp .pct {{position:relative; padding-left:8px; line-height:22px; font-weight:600;}}
.cmp .na {{opacity:.45;}}
.vd {{display:grid; grid-template-columns:96px minmax(0,1fr); gap:5px 8px; align-items:baseline; font-size:.86rem;
      margin:2px 0 4px 0;}}
.vd .chip {{text-align:center; display:block; margin:0;}}
@media (max-width: 640px) {{
  .cmp {{grid-template-columns:auto auto minmax(60px,1fr) auto auto auto; gap:4px 7px; font-size:.84rem;}}
  .vd {{grid-template-columns:84px minmax(0,1fr);}}
}}
</style>
"""


def chip(label: str, kind: str = "muted", tip: str | None = None) -> str:
    t = f' title="{tip}"' if tip else ""
    return f'<span class="chip {kind}"{t}>{label}</span>'


def team_color(team: str) -> str:
    return TEAM_PRIMARY.get(str(team), "#8a8d8f")


def logo_url(team: str) -> str:
    t = str(team)
    return f"https://a.espncdn.com/i/teamlogos/nba/500/{_ESPN_SLUG.get(t, t.lower())}.png"


def _tip(ts) -> str:
    t = pd.Timestamp(ts).tz_convert(ET)
    return f"{t:%a %b %d} · {(t.hour % 12) or 12}:{t:%M %p} ET"


def game_header_html(away: str, home: str, tip, pick: str | None = None) -> str:
    def tm(t):
        # a background image (not <img>) so a blocked logo host leaves no broken-image icon
        return (
            f'<span class="tm" style="--tc:{team_color(t)}"><span class="lg" '
            f'style="background-image:url({logo_url(t)})"></span>{t}</span>'
        )

    return (
        f'<div class="gh"><span class="teams">{tm(away)}<span class="at">@</span>{tm(home)}</span>'
        f'<span class="meta">{_tip(tip)}</span>' + (f'<span class="pick">{pick}</span>' if pick else "") + "</div>"
    )


def _na(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x)) or pd.isna(x)


def compare_html(v: dict) -> str:
    """Model vs Vegas grid for one team (pick, win %, moneyline, spread, total) plus the verdict lines, from
    board.verdict()."""
    ref = v["ref"]
    cells = [
        '<div class="hd"></div><div class="hd">Picks</div>',
        f'<div class="hd">{ref} win %</div><div class="hd">{ref} ML</div><div class="hd">{ref} spread</div>'
        '<div class="hd">Total</div>',
    ]
    for row in v["rows"]:
        k = "m" if row["who"] == "Model" else "v"
        w = row["win"]
        bar = (
            (
                f'<div class="bar"><div class="fill {k}" style="width:{w * 100:.0f}%"></div>'
                f'<div class="pct">{w:.0%}</div></div>'
            )
            if not _na(w)
            else '<div class="na">no line yet</div>'
        )
        total = "–" if _na(row["total"]) else f"{row['total']:.1f}"
        cells.append(
            f'<div class="who {k}">{row["who"]}</div><div class="num" style="text-align:left">'
            f'{row["pick"] or "–"}</div>{bar}<div class="num">{fmt_odds(row["ml"])}</div>'
            f'<div class="num">{fmt_line(row["spread"])}'
            f'</div><div class="num">{total}</div>'
        )
    d = v["diff"]
    dw = (
        f"model {abs(d['win']):.0%} {'higher' if d['win'] > 0 else 'lower'}"
        if not _na(d["win"]) and abs(d["win"]) >= 0.005
        else ("same" if not _na(d["win"]) else "")
    )
    ds = (
        f"{d['spread']:.1f} pts apart"
        if not _na(d["spread"]) and d["spread"] >= 0.25
        else ("same" if not _na(d["spread"]) else "")
    )
    m, vg = v["rows"]
    dt = "" if _na(vg["total"]) else f"{m['total'] - vg['total']:+.1f}"
    cells.append(
        f'<div class="who d">Gap</div><div></div><div class="d">{dw}</div><div></div>'
        f'<div class="d" style="text-align:right">{ds}</div><div class="d" style="text-align:right">{dt}</div>'
    )
    items = "".join(f"{chip(label, kind)}<div>{text}</div>" for kind, label, text in v["items"])
    return f'<div class="cmp">{"".join(cells)}</div><div class="vd">{items}</div>'


def pick_chip(v: dict) -> str | None:
    sp = v["spread"]
    if sp["kind"] == "strong":
        return chip(f"Spread pick: {sp['bet']}", "good")
    if sp["kind"] == "lean":
        return chip(f"Lean {sp['bet']}", "info")
    if v["agree"] is False:
        return chip("split pick", "warn")
    return None
