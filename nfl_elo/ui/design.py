"""Design system: palette, global CSS, chips, page header, metric cards, formatted tables, game cards and badges."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

# Reference palette (dataviz skill): categorical slots 1-2 and a blue/red diverging pair.
MODEL_COLOR = "#2a78d6"
VEGAS_COLOR = "#eb6834"
POS_COLOR = "#2a78d6"
NEG_COLOR = "#e34948"
TEAM_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
# Meanings used everywhere: green = good for you (positive edge/EV, won), red = bad, amber = caution.
GOOD_COLOR = "#1a9e5c"
BAD_COLOR = "#d64545"
WARN_COLOR = "#d98a00"
MUTED_COLOR = "#8a94a6"


def pct(x) -> str:
    return "–" if pd.isna(x) else f"{x:.0%}"


def signed(x, digits: int = 1) -> str:
    return "–" if pd.isna(x) else f"{x:+.{digits}f}"


def style_fig(fig, height: int = 380):
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=10, r=10, t=30, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hoverlabel=dict(font_size=13),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor="rgba(128,128,128,0.4)")
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.15)", zeroline=False)
    return fig


ODDS_BOARD_CSS = f"""
<style>
.ob {{display:grid; grid-template-columns:auto minmax(0,1fr) minmax(0,1fr) auto; gap:6px 12px;
      align-items:center; font-size:.92rem; margin:2px 0 4px 0;}}
.ob .hd {{font-size:.7rem; letter-spacing:.05em; text-transform:uppercase; opacity:.6; white-space:nowrap;}}
.ob .hd.m {{color:{MODEL_COLOR}; opacity:.95;}} .ob .hd.v {{color:{VEGAS_COLOR}; opacity:.95;}}
.ob .tm {{font-weight:700; font-size:1rem; white-space:nowrap;}}
.ob .tm small {{font-weight:500; opacity:.55; font-size:.7rem; margin-left:4px;}}
.ob .cell {{display:flex; align-items:center; gap:8px;}}
.ob .bar {{position:relative; flex:1; min-width:44px; height:24px; border-radius:6px; background:rgba(128,128,128,.13); overflow:hidden;}}
.ob .fill {{position:absolute; inset:0 auto 0 0; border-radius:6px;}}
.ob .fill.m {{background:{MODEL_COLOR}33; border-right:3px solid {MODEL_COLOR};}}
.ob .fill.v {{background:{VEGAS_COLOR}33; border-right:3px solid {VEGAS_COLOR};}}
.ob .pct {{position:relative; padding-left:8px; line-height:24px; font-weight:600;}}
.ob .ml {{min-width:48px; text-align:right; font-variant-numeric:tabular-nums; font-weight:600;}}
.ob .fav {{font-weight:800;}}
.ob .sp {{font-variant-numeric:tabular-nums; white-space:nowrap;}}
.ob .sp .m {{color:{MODEL_COLOR}; font-weight:700;}} .ob .sp .v {{color:{VEGAS_COLOR}; font-weight:700;}}
.ob .na {{opacity:.45;}}
.cmp {{display:grid; grid-template-columns:auto auto minmax(110px,1fr) auto auto; gap:5px 16px; align-items:center;
       font-size:.92rem; margin:4px 0 6px 0; font-variant-numeric:tabular-nums; max-width:720px;}}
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
.vd {{display:grid; grid-template-columns:92px minmax(0,1fr); gap:5px 8px; align-items:baseline; font-size:.86rem;
      margin:2px 0 4px 0;}}
.vd .chip {{text-align:center; display:block; margin:0;}}
@media (max-width: 640px) {{ .cmp {{grid-template-columns:auto auto minmax(70px,1fr) auto auto; gap:4px 8px;}} }}
</style>
"""


def _ml(p) -> str:
    from ..odds import prob_to_american
    if p is None or pd.isna(p) or not 0 < p < 1:
        return "–"
    return f"{prob_to_american(p):+.0f}"


def _odds(x) -> str:
    return "–" if x is None or pd.isna(x) else f"{x:+.0f}"


def _spread(x) -> str:
    if x is None or pd.isna(x):
        return "–"
    return "PK" if abs(x) < 0.05 else f"{x:+.1f}"


def compare_html(v: dict) -> str:
    """Model vs Vegas grid (pick, win %, moneyline, spread, all for one team) plus the verdict lines, from
    board.verdict()."""
    ref = v["ref"]
    cells = ['<div class="hd"></div><div class="hd">Picks</div>',
             f'<div class="hd">{ref} win %</div><div class="hd">{ref} ML</div><div class="hd">{ref} spread</div>']
    for row in v["rows"]:
        k = "m" if row["who"] == "Model" else "v"
        w = row["win"]
        bar = (f'<div class="bar"><div class="fill {k}" style="width:{w * 100:.0f}%"></div>'
               f'<div class="pct">{w:.0%}</div></div>') if w is not None and pd.notna(w) else '<div class="na">–</div>'
        cells.append(f'<div class="who {k}">{row["who"]}</div><div class="num" style="text-align:left">'
                     f'{row["pick"] or "–"}</div>{bar}<div class="num">{_odds(row["ml"])}</div>'
                     f'<div class="num">{_spread(row["spread"])}</div>')
    d = v["diff"]
    dw = (f'model {abs(d["win"]):.0%} {"higher" if d["win"] > 0 else "lower"}' if pd.notna(d["win"]) and abs(d["win"]) >= 0.005
          else ("same" if pd.notna(d["win"]) else ""))
    ds = (f'{abs(d["spread"]):.1f} pts apart' if pd.notna(d["spread"]) and abs(d["spread"]) >= 0.25
          else ("same" if pd.notna(d["spread"]) else ""))
    cells.append(f'<div class="who d">Gap</div><div></div><div class="d">{dw}</div><div></div>'
                 f'<div class="d" style="text-align:right">{ds}</div>')
    items = "".join(f"{chip(label, kind)}<div>{text}</div>" for kind, label, text in v["items"])
    return f'<div class="cmp">{"".join(cells)}</div><div class="vd">{items}</div>'


def odds_board_html(r) -> str:
    """Both teams' win % and moneylines, model (fair price) vs Vegas (no-vig % and the book's moneyline),
    plus each side's spread. ``r`` is a row of ``week_table``."""
    rows = [(r.away_team, "away", 1 - r.p_home,
             None if pd.isna(r.vegas_p_home) else 1 - r.vegas_p_home, r.away_ml,
             r.model_margin, None if pd.isna(r.home_spread) else -r.home_spread),
            (r.home_team, "home", r.p_home, r.vegas_p_home, r.home_ml,
             -r.model_margin, r.home_spread)]
    html = ['<div class="ob">', '<div class="hd">Team</div>', '<div class="hd m" title="Model win % and fair moneyline">'
            'Model % · ML</div>', '<div class="hd v" title="Vegas no-vig win % and the book\'s moneyline">Vegas % · ML</div>',
            '<div class="hd" title="Spread for this team: model / Vegas">Spread</div>']
    for team, side, mp, vp, vml, m_sp, v_sp in rows:
        m_fav = "fav" if mp >= 0.5 else ""
        v_fav = "fav" if vp is not None and vp >= 0.5 else ""
        html.append(f'<div class="tm">{team}<small>{side}</small></div>')
        html.append(f'<div class="cell"><div class="bar"><div class="fill m" style="width:{mp * 100:.1f}%"></div>'
                    f'<span class="pct {m_fav}">{mp:.0%}</span></div><span class="ml {m_fav}">{_ml(mp)}</span></div>')
        if vp is None:
            html.append('<div class="cell na">no line yet</div>')
        else:
            html.append(f'<div class="cell"><div class="bar"><div class="fill v" style="width:{vp * 100:.1f}%"></div>'
                        f'<span class="pct {v_fav}">{vp:.0%}</span></div><span class="ml {v_fav}">{_odds(vml)}</span></div>')
        html.append(f'<div class="sp"><span class="m">{_spread(m_sp)}</span> / <span class="v">{_spread(v_sp)}</span></div>')
    html.append("</div>")
    return "".join(html)


# Team primary colors (for thin accent strips) and ESPN logo slugs.
TEAM_PRIMARY = {
    "ARI": "#97233F", "ATL": "#A71930", "BAL": "#241773", "BUF": "#00338D", "CAR": "#0085CA", "CHI": "#C83803",
    "CIN": "#FB4F14", "CLE": "#FF3C00", "DAL": "#003594", "DEN": "#FB4F14", "DET": "#0076B6", "GB": "#203731",
    "HOU": "#A71930", "IND": "#002C5F", "JAX": "#006778", "KC": "#E31837", "LA": "#003594", "LAC": "#0080C6",
    "LV": "#A5ACAF", "MIA": "#008E97", "MIN": "#4F2683", "NE": "#C60C30", "NO": "#D3BC8D", "NYG": "#0B2265",
    "NYJ": "#125740", "PHI": "#004C54", "PIT": "#FFB612", "SEA": "#69BE28", "SF": "#AA0000", "TB": "#D50A0A",
    "TEN": "#4B92DB", "WAS": "#5A1414",
}


_ESPN_SLUG = {"LA": "lar", "WAS": "wsh"}


def team_color(team: str) -> str:
    return TEAM_PRIMARY.get(str(team), MUTED_COLOR)


def logo_url(team: str) -> str:
    t = str(team)
    return f"https://a.espncdn.com/i/teamlogos/nfl/500/{_ESPN_SLUG.get(t, t.lower())}.png"


GLOBAL_CSS = f"""
<style>
/* tighter page top and calmer headings */
.block-container {{padding-top: 2.2rem; padding-bottom: 3rem;}}
h1 {{font-size: 2.0rem !important; letter-spacing: -.01em;}}
h2, h3 {{letter-spacing: -.005em;}}
/* chips: small rounded labels whose color always means the same thing */
.chip {{display:inline-flex; align-items:center; gap:4px; padding:1px 9px; margin:0 4px 3px 0; border-radius:999px;
       font-size:.74rem; font-weight:600; line-height:1.55; white-space:nowrap; border:1px solid transparent;}}
.chip.good {{background:{GOOD_COLOR}1f; color:{GOOD_COLOR}; border-color:{GOOD_COLOR}55;}}
.chip.bad {{background:{BAD_COLOR}1c; color:{BAD_COLOR}; border-color:{BAD_COLOR}55;}}
.chip.warn {{background:{WARN_COLOR}1f; color:{WARN_COLOR}; border-color:{WARN_COLOR}55;}}
.chip.info {{background:{MODEL_COLOR}1a; color:{MODEL_COLOR}; border-color:{MODEL_COLOR}55;}}
.chip.vegas {{background:{VEGAS_COLOR}1a; color:{VEGAS_COLOR}; border-color:{VEGAS_COLOR}55;}}
.chip.muted {{background:rgba(128,128,128,.12); color:inherit; opacity:.8; border-color:rgba(128,128,128,.3);}}
/* game header: logos, team color strips, kickoff and badges */
.gh {{display:flex; align-items:center; flex-wrap:wrap; gap:6px 14px;}}
.gh .teams {{display:flex; align-items:center; gap:8px; font-weight:750; font-size:1.12rem;}}
.gh .tm {{display:inline-flex; align-items:center; gap:6px; padding-left:7px; border-left:4px solid var(--tc);}}
.gh .lg {{width:28px; height:28px; background-size:contain; background-repeat:no-repeat; background-position:center;}}
.gh .at {{opacity:.5; font-weight:500; font-size:.9rem;}}
.gh .meta {{font-size:.82rem; opacity:.72;}}
.gh .pick {{margin-left:auto;}}
.muted-note {{font-size:.82rem; opacity:.7;}}
/* metric cards */
.mc-grid {{display:grid; grid-template-columns:repeat(auto-fit, minmax(190px, 1fr)); gap:12px; margin:4px 0 16px;}}
.mc {{border:1px solid rgba(128,128,128,.28); border-radius:12px; padding:12px 16px; background:rgba(128,128,128,.04);}}
.mc .l {{font-size:.78rem; text-transform:uppercase; letter-spacing:.04em; opacity:.68;}}
.mc .v {{font-size:1.7rem; font-weight:750; line-height:1.2; margin-top:2px;}}
.mc .s {{font-size:.8rem; opacity:.72; margin-top:2px;}}
.pos {{color:{GOOD_COLOR};}} .neg {{color:{BAD_COLOR};}}
/* bet cards on Best bets */
.bb {{border:1px solid rgba(128,128,128,.28); border-left:4px solid var(--tc, {MODEL_COLOR}); border-radius:10px;
      padding:10px 14px; margin-bottom:6px;}}
.bb .t {{font-weight:700; font-size:1rem;}}
.bb .g {{font-size:.8rem; opacity:.7;}}
.bb .n {{display:flex; gap:14px; flex-wrap:wrap; margin-top:4px; font-size:.86rem; font-variant-numeric:tabular-nums;}}
.bb .n b.m {{color:{MODEL_COLOR};}} .bb .n b.v {{color:{VEGAS_COLOR};}}
</style>
"""


def inject_css() -> None:
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


def use_dash_for_blanks() -> None:
    """Make every st.dataframe / st.data_editor show '—' instead of 'None' for missing values (app-wide default;
    a page can still pass its own ``placeholder``)."""
    from streamlit.delta_generator import DeltaGenerator

    for name in ("dataframe", "data_editor"):
        orig = getattr(DeltaGenerator, name)
        if getattr(orig, "_dash", False):
            continue

        def wrapped(self, *a, _orig=orig, **k):
            k.setdefault("placeholder", NA)
            return _orig(self, *a, **k)

        wrapped._dash = True
        setattr(DeltaGenerator, name, wrapped)
        setattr(st, name, getattr(st._main, name))


def chip(text: str, kind: str = "muted", title: str | None = None) -> str:
    """Small colored label. kinds: good, bad, warn, info (model blue), vegas (orange), muted."""
    t = f' title="{title}"' if title else ""
    return f'<span class="chip {kind}"{t}>{text}</span>'


STATUS_KIND = {"out": "bad", "ir": "bad", "doubtful": "warn", "questionable": "warn", "suspended": "bad"}


def status_chip(status) -> str:
    if not isinstance(status, str) or not status.strip():
        return ""
    return chip(status, STATUS_KIND.get(status.strip().lower(), "muted"))


def edge_chip(edge, label: str | None = None) -> str:
    if edge is None or pd.isna(edge):
        return chip("no line", "muted")
    kind = "good" if edge >= 0.02 else "bad" if edge < 0 else "muted"
    return chip(f"{label + ' ' if label else ''}{edge:+.1%}", kind)


def page_header(title: str, sub: str | None = None, how: str | None = None, settings: bool = False):
    """Title row used by every page: title + one-line subtitle on the left; on the right an optional
    '⚙ Settings' popover (returned, for the page's own options) and an 'How it works' popover."""
    inject_css()
    n = int(settings) + int(bool(how))
    if n == 0:
        st.title(title)
        if sub:
            st.caption(sub)
        return None
    cols = st.columns([5] + [1.45] * n, vertical_alignment="center")
    cols[0].title(title)
    if sub:
        cols[0].caption(sub)
    pop = None
    i = 1
    if settings:
        pop = cols[i].popover("Settings", icon=":material/settings:", use_container_width=True)
        i += 1
    if how:
        with cols[i].popover("How it works", icon=":material/info:", use_container_width=True):
            st.markdown(how)
    return pop


def metric_cards(items: list[tuple]) -> None:
    """Row of metric cards. items: (label, value, sub[, css class for value])."""
    html = ['<div class="mc-grid">']
    for it in items:
        label, value, sub = it[0], it[1], it[2] if len(it) > 2 else ""
        klass = it[3] if len(it) > 3 else ""
        html.append(f'<div class="mc"><div class="l">{label}</div><div class="v {klass}">{value}</div>'
                    + (f'<div class="s">{sub}</div>' if sub else "") + "</div>")
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


NA = "—"
_FMT = {
    "pct": lambda v: f"{v:.0%}", "pct1": lambda v: f"{v:.1%}", "spct": lambda v: f"{v:+.1%}",
    "money": lambda v: f"${v:,.2f}", "smoney": lambda v: f"{'+' if v > 0 else '−' if v < 0 else ''}${abs(v):,.2f}",
    "odds": lambda v: f"{v:+.0f}", "f0": lambda v: f"{v:.0f}", "f1": lambda v: f"{v:.1f}", "f2": lambda v: f"{v:.2f}",
    "f3": lambda v: f"{v:.3f}", "f4": lambda v: f"{v:.4f}", "sf1": lambda v: f"{v:+.1f}", "sf2": lambda v: f"{v:+.2f}", "sf3": lambda v: f"{v:+.3f}",
    "int": lambda v: f"{v:.0f}", "x": lambda v: f"{v:.2f}×",
}


def _shade(v, scale: float):
    if v is None or not isinstance(v, (int, float, np.floating, np.integer)) or pd.isna(v) or v == 0:
        return ""
    a = min(abs(float(v)) / scale, 1.0)
    if v > 0:
        return f"background-color: rgba(26,158,92,{0.08 + 0.32 * a:.2f}); font-weight: 600"
    return f"background-color: rgba(214,69,69,{0.05 + 0.22 * a:.2f})"


def styled(df: pd.DataFrame, fmt: dict, shade: dict | None = None):
    """A Styler: number formats per column (see _FMT), '—' for missing values, and green/red shading on
    ``shade`` columns ({column: value that gets full color}). Positive = green, negative = red."""
    fmts = {c: (lambda f: (lambda v: NA if v is None or (isinstance(v, float) and np.isnan(v)) else f(v)))(_FMT[k])
            for c, k in fmt.items() if c in df.columns}
    sty = df.style.format(na_rep=NA).format(fmts, na_rep=NA)
    for c, scale in (shade or {}).items():
        if c in df.columns:
            sty = sty.map(lambda v, s=scale: _shade(v, s), subset=[c])
    return sty


def table(df: pd.DataFrame, fmt: dict | None = None, shade: dict | None = None, core: list | None = None,
          key: str | None = None, select: bool = False, height: int | None = None, column_config: dict | None = None,
          toggle_label: str = "All columns"):
    """Standard table: formatted, '—' for blanks, edge/EV shading, and (when ``core`` is given) only the core
    columns until the 'All columns' switch is on. ``select=True`` makes rows clickable; returns the selected
    row position (or None)."""
    order = None
    if core and key:
        extra = [c for c in df.columns if c not in core]
        if extra:
            show_all = st.toggle(toggle_label, key=f"{key}_all", help="Show: " + ", ".join(map(str, extra)))
            order = None if show_all else [c for c in core if c in df.columns]
    kw = dict(hide_index=True, width="stretch", column_order=order, column_config=column_config or {}, placeholder=NA)
    if height:
        kw["height"] = height
    data = styled(df.reset_index(drop=True), fmt or {}, shade)
    if select and key:
        ev = st.dataframe(data, key=key, on_select="rerun", selection_mode="single-row", **kw)
        rows = ev.selection.rows if ev and hasattr(ev, "selection") else []
        return rows[0] if rows else None
    st.dataframe(data, key=key, **kw) if key else st.dataframe(data, **kw)
    return None


def game_badges(r, sched_row=None, wx: dict | None = None, inj_note: str | None = None) -> list[str]:
    """Chips for rest, travel, weather, QB/injury news and model confidence on a week_table row."""
    out = []
    if sched_row is not None:
        for team, rest in ((r.away_team, sched_row.get("away_rest")), (r.home_team, sched_row.get("home_rest"))):
            if pd.notna(rest) and rest >= 13:
                out.append(chip(f"{team} off bye", "good", f"{int(rest)} days rest"))
            elif pd.notna(rest) and rest <= 5:
                out.append(chip(f"{team} short week", "warn", f"{int(rest)} days rest"))
    trav = getattr(r, "adj_travel", 0) or 0
    if abs(trav) >= 12:
        out.append(chip("long trip", "muted", f"travel/time zones worth {trav:+.0f} Elo to the home team"))
    if wx:
        if wx.get("indoor"):
            out.append(chip("dome", "muted"))
        else:
            w, t = wx.get("wind"), wx.get("temp")
            if w is not None and w >= 15:
                out.append(chip(f"wind {w:.0f} mph", "warn", "Wind above ~15 mph lowers passing and scoring"))
            if t is not None and t <= 32:
                out.append(chip(f"{t:.0f}°F", "info"))
            if (wx.get("snow_p") or 0) >= 0.3:
                out.append(chip(f"snow {wx['snow_p']:.0%}", "warn"))
            elif (wx.get("rain_p") or 0) >= 0.4:
                out.append(chip(f"rain {wx['rain_p']:.0%}", "warn"))
    if isinstance(getattr(r, "qb_injury_note", None), str) and r.qb_injury_note:
        out.append(chip("QB news", "bad", r.qb_injury_note))
    inj = getattr(r, "adj_injuries", 0) or 0
    if abs(inj) >= 15:
        hurt = r.home_team if inj < 0 else r.away_team
        out.append(chip(f"{hurt} injuries {abs(inj) / 25:.1f} pts", "warn", inj_note or "Key players out or limited"))
    conf, why = confidence(r)
    out.append(chip(f"{conf} confidence", {"High": "good", "Medium": "muted", "Low": "warn"}[conf], "; ".join(why)))
    return out


def confidence(r) -> tuple[str, list[str]]:
    """How much weight a model/Vegas disagreement deserves: lower early in the season (the preseason prior
    still carries a lot of weight), with a QB change or big injury list, or without a market line to anchor."""
    why, score = [], 0
    pw = max(getattr(r, "home_prior_w", 0) or 0, getattr(r, "away_prior_w", 0) or 0)
    if pw >= 0.6:
        score += 2
        why.append(f"early season: {pw:.0%} of the rating is still the preseason prior")
    elif pw >= 0.4:
        score += 1
        why.append(f"{pw:.0%} of the rating is still the preseason prior")
    if abs(getattr(r, "adj_qb", 0) or 0) >= 40 or (isinstance(getattr(r, "qb_injury_note", None), str) and r.qb_injury_note):
        score += 1
        why.append("QB change: starter differs from the usual one")
    if abs(getattr(r, "adj_injuries", 0) or 0) >= 30:
        score += 1
        why.append("several key players on the injury report")
    if pd.isna(getattr(r, "vegas_p_home", np.nan)):
        score += 1
        why.append("no market line to compare with")
    if not why:
        why.append("full-season ratings, usual QBs, market line available")
    return ("High" if score == 0 else "Medium" if score <= 1 else "Low"), why


def game_header_html(r, badges: list[str] | None = None, pick: str | None = None) -> str:
    at = "vs" if getattr(r, "neutral", False) else "@"
    kick = f"{pd.Timestamp(r.gameday):%a %b %d}" + (f" · {r.gametime} ET" if isinstance(r.gametime, str) else "")
    if getattr(r, "completed", False) and pd.notna(getattr(r, "home_score", np.nan)):
        kick = f"Final {int(r.away_score)}–{int(r.home_score)}"
    elif getattr(r, "locked", False):
        kick = "In progress"

    def tm(t):
        # a background image (not <img>) so a blocked logo host leaves no broken-image icon
        return (f'<span class="tm" style="--tc:{team_color(t)}"><span class="lg" '
                f'style="background-image:url({logo_url(t)})"></span>{t}</span>')

    return (f'<div class="gh"><span class="teams">{tm(r.away_team)}<span class="at">{at}</span>{tm(r.home_team)}</span>'
            f'<span class="meta">{kick}</span>{"".join(badges or [])}'
            + (f'<span class="pick">{pick}</span>' if pick else "") + "</div>")


def line_move_chip(r, mv: dict | None) -> str | None:
    """'CLE +1.5 → +2.5' chip: green when the line moved toward the model's number (the market agreeing with the
    model, the same idea as closing-line value), amber when it moved away."""
    if not mv or mv.get("open_spread") is None or mv.get("now_spread") is None:
        return None
    o, n = float(mv["open_spread"]), float(mv["now_spread"])
    if abs(o - n) < 0.25:
        return None
    model = -float(r.model_margin)
    toward = abs(n - model) < abs(o - model)
    tip = (f"Opened {r.home_team} {o:+.1f}, now {n:+.1f}. The model's line is {model:+.1f}: the market moved "
           + ("toward" if toward else "away from") + " the model.")
    return chip(f"line {r.home_team} {_spread(o)} → {_spread(n)} {'↗ model' if toward else '↘'}",
                "good" if toward else "warn", tip)


def split_week(rows: list[dict], season: int, week: int) -> tuple[list[dict], list[dict]]:
    """Saved manual prices -> (this week's rows, everyone else's)."""
    mine = [m for m in rows if int(m.get("season", 0)) == season and int(m.get("week", 0)) == week]
    return mine, [m for m in rows if m not in mine]


def odds_editor(df: pd.DataFrame, column_config: dict, key: str, save_label: str = "Save prices",
                intro: str | None = None) -> pd.DataFrame | None:
    """Editable table of manually typed sportsbook prices (TD, stat-prop and team-total pages). Returns the edited
    rows when the save button is pressed, else None; the caller turns them into its stored format."""
    if intro:
        st.markdown(intro)
    ed = st.data_editor(df, num_rows="dynamic", width="stretch", key=key, column_config=column_config)
    return ed if st.button(save_label, key=f"{key}_save") else None
