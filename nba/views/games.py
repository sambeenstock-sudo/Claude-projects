"""Model vs Vegas for each game: win %, moneyline, spread and total side by side, with the model's spread side."""

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nbabet import board, ops
from nbabet.web import common as w
from nbabet.web import design as d

st.title("Model vs Vegas")
if w.setup_banner():
    st.stop()
s_, c_ = w.cfg(), w.con()
day = w.day_picker()


def fetch_bar(g: pd.DataFrame) -> None:
    """How many games have Vegas lines, and a button that fetches this date's odds (1 API object per game)."""
    n = len(g)
    with_lines = int(g["vegas_spread"].notna().sum()) if n else 0
    last = c_.execute(
        "SELECT max(s.snapshot_ts) FROM odds_snapshots s JOIN events e USING (event_id) WHERE e.game_key LIKE ?",
        [f"{day}%"],
    ).fetchone()[0]
    left = ops.plan_update(c_, date.fromisoformat(day))["games"]
    with st.container(border=True):
        a, b = st.columns([1, 3], vertical_alignment="center")
        go_ = a.button(
            "Fetch Vegas lines",
            icon=":material/download:",
            type="primary" if with_lines < n or not n else "secondary",
            disabled=not w.has_key() or left == 0,
            width="stretch",
        )
        b.markdown(
            f"**{with_lines} of {n}** game(s) on this date have Vegas lines · odds fetched {w.ago(last)}. "
            + (
                f"Fetching costs about **{left}** API object(s) (1 per game that hasn't tipped)."
                if left
                else "Every game on this date has tipped."
            )
            + ("" if w.has_key() else "  \n:red[Add your SportsGameOdds key on **Setup & data** first.]")
        )
        if go_:
            with st.spinner("Fetching odds…"):
                try:
                    r = ops.fetch_odds(s_, c_, date.fromisoformat(day), max_objects=left + 5)
                    st.toast(f"Fetched {r.get('events', 0)} game(s) · {r.get('objects', 0)} API objects used")
                except Exception as e:
                    st.error(f"Couldn't fetch odds: {e}")
            w.clear_caches()
            st.rerun()


g = w.games(day, w.stamp())
fetch_bar(g)
if g.empty:
    st.info(
        f"No games found for {day}. If this is a game day, press **Fetch Vegas lines** above, or **Update "
        "everything** on Today's picks (it also loads the season schedule).",
        icon=":material/sports_basketball:",
    )
    st.stop()

with st.expander("How to read this", icon=":material/help:"):
    st.markdown(
        f"""
**Model** = the team model's numbers; **Vegas** = the consensus line across books (win % with the vig removed).
Every row is shown for the same team (Vegas's favorite), so the two rows compare directly.

**Spread pick** = the side the model likes against the posted spread. **{board.STRONG_GAP:g}+ points** off the line
is shown as a pick, **{board.LEAN_GAP:g}–{board.STRONG_GAP:g}** as a lean, under {board.LEAN_GAP:g} as no side.
"Covers X%" is the model's own chance at the posted line.

**Be careful with these.** In the Feb–Jun 2026 backtest, betting the team model's side of spreads and moneylines
lost money (ROI about −16% to −20%, no closing-line value), and its totals were less accurate than the market's.
They're shown for context; **Today's picks** leaves team markets out by default.
"""
    )

st.markdown(d.CSS, unsafe_allow_html=True)
verdicts = {r.game_key: board.verdict(r) for r in g.itertuples()}
g = g.assign(
    matchup=g["away"] + " @ " + g["home"],
    gap=[v["spread"]["gap"] if v["spread"]["gap"] is not None else 0.0 for v in verdicts.values()],
    kind=[v["spread"]["kind"] for v in verdicts.values()],
    side=[v["spread"].get("bet", "") for v in verdicts.values()],
)

# --- summary -------------------------------------------------------------------------------------------------------
picks = g[g["kind"] == "strong"]
leans = g[g["kind"] == "lean"]
splits = [k for k, v in verdicts.items() if v["agree"] is False]
big = g.loc[g["gap"].idxmax()] if len(g) else None
c = st.columns(4)
c[0].metric("Games", len(g))
c[1].metric(f"Spread picks ({board.STRONG_GAP:g}+ pts)", len(picks), help=", ".join(picks["side"]) or None)
c[2].metric("Spread leans", len(leans), help=", ".join(leans["side"]) or None)
c[3].metric(
    "Biggest spread gap",
    f"{big['gap']:.1f} pts" if big is not None and big["gap"] else "—",
    help=f"{big['side']} ({big['matchup']})" if big is not None and big["side"] else None,
)
if splits:
    st.caption(f"Model and Vegas pick different winners in {len(splits)} game(s).")

# --- charts --------------------------------------------------------------------------------------------------------
t1, t2 = st.tabs(["Spread gap", "Win % gap"])
with t1:
    s = g[g["vegas_spread"].notna()].sort_values("gap")
    colors = [
        d.GOOD_COLOR if k == "strong" else (d.MODEL_COLOR if k == "lean" else "rgba(128,128,128,.55)")
        for k in s["kind"]
    ]
    fig = go.Figure(
        go.Bar(
            x=s["gap"],
            y=s["side"].where(s["side"] != "", s["matchup"]) + "  (" + s["matchup"] + ")",
            orientation="h",
            marker_color=colors,
            customdata=list(zip(s["model_spread"], s["vegas_spread"], s["home"])),
            hovertemplate="%{y}<br>model %{customdata[2]} %{customdata[0]:+.1f} vs Vegas %{customdata[1]:+.1f}"
            "<br>gap %{x:.1f} pts<extra></extra>",
        )
    )
    fig.add_vline(x=board.STRONG_GAP, line=dict(color=d.GOOD_COLOR, width=1, dash="dot"))
    fig.update_xaxes(title="Points the model likes this side more than Vegas", rangemode="tozero")
    fig.update_layout(height=max(220, 34 * len(s) + 90), margin=dict(l=10, r=10, t=10, b=10), showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Green = {board.STRONG_GAP:g}+ point gap, blue = lean, grey = under {board.LEAN_GAP:g} point.")
with t2:
    s = g.assign(edge=(g["model_p_home"] - g["market_p_home"]).abs()).sort_values("edge", ascending=False)
    fig = go.Figure()
    for r in s.itertuples():
        if pd.notna(r.market_p_home):
            fig.add_trace(
                go.Scatter(
                    x=[r.market_p_home, r.model_p_home],
                    y=[r.matchup] * 2,
                    mode="lines",
                    line=dict(color="rgba(128,128,128,.45)", width=2),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
    fig.add_trace(
        go.Scatter(
            x=s["market_p_home"],
            y=s["matchup"],
            mode="markers",
            name="Vegas (no-vig)",
            marker=dict(color=d.VEGAS_COLOR, size=11, line=dict(color="white", width=2)),
            hovertemplate="%{y}<br>Vegas home win: %{x:.1%}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=s["model_p_home"],
            y=s["matchup"],
            mode="markers",
            name="Model",
            marker=dict(color=d.MODEL_COLOR, size=11, line=dict(color="white", width=2)),
            hovertemplate="%{y}<br>Model home win: %{x:.1%}<extra></extra>",
        )
    )
    fig.add_vline(x=0.5, line=dict(color="rgba(128,128,128,.5)", width=1, dash="dot"))
    fig.update_xaxes(tickformat=".0%", range=[0, 1], title="Home team win probability")
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        height=max(240, 36 * len(s) + 90), margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=1.1)
    )
    st.plotly_chart(fig, width="stretch")

# --- every game ----------------------------------------------------------------------------------------------------
a, b = st.columns([3, 2], vertical_alignment="center")
view = a.segmented_control("View", ["Cards", "Table"], default="Cards", label_visibility="collapsed") or "Cards"
sort = b.segmented_control("Sort", ["Biggest gap", "Tip-off"], default="Biggest gap", label_visibility="collapsed")
g = g.sort_values("gap", ascending=False) if sort != "Tip-off" else g.sort_values("tip")

if view == "Cards":
    rows = list(g.itertuples())
    for i in range(0, len(rows), 2):
        cols = st.columns(2)
        for col, r in zip(cols, rows[i : i + 2]):
            v = verdicts[r.game_key]
            with col.container(border=True):
                st.markdown(d.game_header_html(r.away, r.home, r.tip, d.pick_chip(v)), unsafe_allow_html=True)
                st.markdown(d.compare_html(v), unsafe_allow_html=True)
else:
    out = []
    for r in g.itertuples():
        v = verdicts[r.game_key]
        m, vg = v["rows"]
        sp = v["spread"]
        out.append(
            {
                "Game": r.matchup,
                "Tip": w.tip_et(pd.Series([r.tip])).iloc[0],
                "Team": v["ref"],
                "Model line": m["spread"],
                "Vegas line": vg["spread"],
                "Gap (pts)": sp["gap"],
                "Spread call": {"strong": f"PICK {sp.get('bet', '')}", "lean": f"lean {sp.get('bet', '')}"}.get(
                    sp["kind"], "—"
                ),
                "Model cover %": None if sp["cover"] is None else 100 * sp["cover"],
                "Model win %": 100 * m["win"],
                "Vegas win %": None if pd.isna(vg["win"]) else 100 * vg["win"],
                "Vegas ML": vg["ml"],
                "Model total": m["total"],
                "Vegas total": vg["total"],
            }
        )
    st.dataframe(
        pd.DataFrame(out),
        hide_index=True,
        width="stretch",
        column_config={
            "Model line": st.column_config.NumberColumn(format="%+.1f"),
            "Vegas line": st.column_config.NumberColumn(format="%+.1f"),
            "Gap (pts)": st.column_config.NumberColumn(format="%.1f"),
            "Model cover %": st.column_config.NumberColumn(format="%.0f"),
            "Model win %": st.column_config.NumberColumn(format="%.0f"),
            "Vegas win %": st.column_config.NumberColumn(format="%.0f"),
            "Vegas ML": st.column_config.NumberColumn(format="%+d"),
            "Model total": st.column_config.NumberColumn(format="%.1f"),
            "Vegas total": st.column_config.NumberColumn(format="%.1f"),
        },
    )
