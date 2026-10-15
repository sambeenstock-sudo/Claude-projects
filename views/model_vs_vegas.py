import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import board, market, ui

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched)
mc = market.MC

HOW = f"""
**Spread gap** = how many points the model's line differs from Vegas's, toward the team the model likes more.
Gaps of **{mc.ats_gap:g}+ points in weeks 1-{mc.early_weeks}** are flagged: the model's side covered 57-59% of those
on both 2008-19 and 2020-25 (52.4% breaks even). Smaller gaps, and any gap after week {mc.early_weeks}, have been coin
flips, so they're shown as leans only.

**Win %**: the model's and Vegas's (no-vig moneyline) chances for the same team. Moneyline edges and EV use a
**blend** of the two: the model gets {mc.w_early:.0%} of the weight in weeks 1-{mc.early_weeks} and {mc.w_late:.0%}
after (the mix that predicted results best; this week: {float(market.model_weight(week)):.0%}). A moneyline is flagged at blended EV ≥ {mc.min_ev:.0%}, never on a {mc.max_dog:g}+ point underdog.

**Line move**: the opening spread vs now. A line moving toward the model's number is the market agreeing with it
(the same idea as closing-line value). 🔒 = kicked off; numbers frozen at their pre-game values.
"""
pop = ui.page_header(f"Model vs Vegas · Week {week}", "Where the model and the market disagree, and whether the "
                     "disagreement has been worth betting.", how=HOW, settings=True)
with pop:
    use_inj = st.toggle("Apply injury adjustments", value=True, key="mv_inj")

df, flagged, moves, info = ui.spread_ml_board(cfg, season, week, use_inj)
if info.get("espn_error"):
    st.caption("ESPN lines unavailable right now; using stored or nflverse lines.")
if df.empty or df["vegas_p_home"].isna().all():
    st.warning("No Vegas lines found for this week. Refresh odds on the Sportsbook odds page.")
    st.stop()

df["matchup"] = df["away_team"] + " @ " + df["home_team"]
verdicts = {r.game_id: board.verdict(r, moves.get(r.game_id)) for r in df.itertuples()}
up = df[~df["locked"]]
gap = df["spread_diff"].abs()
big = df.loc[gap.idxmax()] if gap.notna().any() else None
moved = [v["move_kind"] for v in verdicts.values() if v["move_kind"]]
ui.metric_cards([
    ("Spread signals", int(up["ats_signal"].sum()),
     ", ".join(verdicts[g]["spread_bet"] for g in up.loc[up["ats_signal"], "game_id"]) or
     (f"none (off after week {mc.early_weeks})" if week > mc.early_weeks else f"no {mc.ats_gap:g}+ pt gaps"),
     "pos" if up["ats_signal"].any() else ""),
    ("Moneyline value", int(up["value"].sum()),
     ", ".join(f"{s} {o:+.0f}" for s, o in zip(up.loc[up["value"], "value_side"], up.loc[up["value"], "value_odds"]))
     or "none at EV ≥ 2%", "pos" if up["value"].any() else ""),
    ("Biggest spread gap", f"{gap.max():.1f} pts" if big is not None else "—",
     f"{verdicts[big['game_id']].get('spread_bet', '')} ({big['matchup']})" if big is not None else ""),
    ("Lines moved toward model", f"{moved.count('toward')} of {len(moved)}" if moved else "—",
     "games whose spread has moved" if moved else "no moves since the open yet"),
])

# --- charts --------------------------------------------------------------------------------------------
t1, t2 = st.tabs(["Spread gap", "Win % gap"])
with t1:
    d = df[df["home_spread"].notna()].copy()
    d["side"] = [verdicts[g].get("spread_bet", "") for g in d["game_id"]]
    d["pts"] = d["spread_diff"].abs()
    d = d.sort_values("pts")
    colors = [ui.GOOD_COLOR if s else ("rgba(128,128,128,.55)" if p < mc.ats_gap else ui.WARN_COLOR)
              for s, p in zip(d["ats_signal"], d["pts"])]
    fig = go.Figure(go.Bar(
        x=d["pts"], y=d["side"] + "  (" + d["matchup"] + ")", orientation="h", marker_color=colors,
        customdata=list(zip(-d["model_margin"], d["home_spread"], d["home_team"])),
        hovertemplate="%{y}<br>model %{customdata[2]} %{customdata[0]:+.1f} vs Vegas %{customdata[1]:+.1f}"
                      "<br>gap %{x:.1f} pts<extra></extra>"))
    fig.add_vline(x=mc.ats_gap, line=dict(color=ui.GOOD_COLOR, width=1, dash="dot"),
                  annotation_text=f"{mc.ats_gap:g}-pt signal", annotation_position="top")
    fig.update_xaxes(title="Points the model likes this side more than Vegas", rangemode="tozero")
    fig.update_yaxes(title=None)
    st.plotly_chart(ui.style_fig(fig, height=max(280, 28 * len(d) + 90)), width="stretch")
    st.caption("Green = flagged spread bet. Amber = a big gap after week "
               f"{mc.early_weeks} (historically a coin flip). Grey = under {mc.ats_gap:g} points.")
with t2:
    d = df.sort_values("edge_home", key=lambda s: s.abs(), ascending=False)
    fig = go.Figure()
    for r in d.itertuples():
        fig.add_trace(go.Scatter(x=[r.vegas_p_home, r.p_home], y=[r.matchup] * 2, mode="lines",
                                 line=dict(color="rgba(128,128,128,0.45)", width=2), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=d["vegas_p_home"], y=d["matchup"], mode="markers", name="Vegas (no-vig)",
                             marker=dict(color=ui.VEGAS_COLOR, size=11, line=dict(color="white", width=2)),
                             hovertemplate="%{y}<br>Vegas home win: %{x:.1%}<extra></extra>"))
    fig.add_trace(go.Scatter(x=d["p_blend"], y=d["matchup"], mode="markers", name="Blend (used for edges)",
                             marker=dict(color=ui.MODEL_COLOR, size=8, symbol="diamond-open", line=dict(width=2)),
                             hovertemplate="%{y}<br>Blended home win: %{x:.1%}<extra></extra>"))
    fig.add_trace(go.Scatter(x=d["p_home"], y=d["matchup"], mode="markers", name="Model",
                             marker=dict(color=ui.MODEL_COLOR, size=11, line=dict(color="white", width=2)),
                             hovertemplate="%{y}<br>Model home win: %{x:.1%}<extra></extra>"))
    fig.add_vline(x=0.5, line=dict(color="rgba(128,128,128,0.5)", width=1, dash="dot"))
    fig.update_xaxes(tickformat=".0%", range=[0, 1], title="Home team win probability")
    fig.update_yaxes(autorange="reversed", title=None)
    st.plotly_chart(ui.style_fig(fig, height=max(300, 30 * len(d) + 80)), width="stretch")

# --- every game ----------------------------------------------------------------------------------------
c1, c2 = st.columns([3, 2], vertical_alignment="center")
view = c1.segmented_control("View", ["Cards", "Table"], default="Cards", key="mv_view",
                            label_visibility="collapsed") or "Cards"
sort = c2.segmented_control("Sort", ["Flagged first", "Kickoff"], default="Flagged first", key="mv_sort",
                            label_visibility="collapsed") or "Flagged first"
df = df.assign(_flag=df["ats_signal"].astype(int) + df["value"].astype(int), _gap=gap.fillna(0))
df = (df.sort_values(["locked", "_flag", "_gap"], ascending=[True, False, False]) if sort == "Flagged first"
      else df.sort_values(["gameday", "gametime"]))

if view == "Cards":
    st.markdown(ui.ODDS_BOARD_CSS, unsafe_allow_html=True)
    legs_by_game = ui.week_game_legs(cfg, season, week, df)
    cards = list(df.itertuples())
    for i in range(0, len(cards), 2):
        cols = st.columns(2)
        for col, r in zip(cols, cards[i:i + 2]):
            v = verdicts[r.game_id]
            with col.container(border=True):
                pick = (ui.chip("flagged", "good") if (r.ats_signal or r.value) and not r.locked
                        else ui.chip("split pick", "warn") if v["agree"] is False else None)
                st.markdown(ui.game_header_html(r, [], pick), unsafe_allow_html=True)
                st.markdown(ui.compare_html(v), unsafe_allow_html=True)
                if not r.locked:
                    ui.parlay_popover(st, legs_by_game.get(r.game_id, {}), key=f"mv_{r.game_id}")
else:
    def call(r, v):
        return {"bet": "BET " + v.get("spread_bet", ""), "lean": "lean " + v.get("spread_bet", "")}.get(
            v["spread_kind"], "—")

    rows = []
    for r in df.itertuples():
        v = verdicts[r.game_id]
        m, vg = v["rows"]
        rows.append({
            "Game": r.matchup,
            "Status": "🔒 Final" if r.completed else "🔒 Live" if r.locked else "Upcoming",
            "Team": v["ref"], "Model line": m["spread"], "Vegas line": vg["spread"],
            "Gap (pts)": abs(r.spread_diff) if pd.notna(r.spread_diff) else None, "Spread call": call(r, v),
            "Model win %": m["win"], "Vegas win %": vg["win"],
            "Blend win %": (r.p_blend if v["ref"] == r.home_team else 1 - r.p_blend),
            "Moneyline call": f"BET {r.value_side} {r.value_odds:+.0f}" if r.value else "—",
            "ML EV": r.ev_per_100 / 100 if pd.notna(r.ev_per_100) else None,
            "Line move": v["move_text"] or "—",
            "Source": r.line_source,
        })
    t = pd.DataFrame(rows)
    ui.table(t, fmt={"Model line": "sf1", "Vegas line": "sf1", "Gap (pts)": "f1", "Model win %": "pct1",
                     "Vegas win %": "pct1", "Blend win %": "pct1", "ML EV": "spct"},
             shade={"ML EV": 0.06},
             core=["Game", "Team", "Model line", "Vegas line", "Gap (pts)", "Spread call", "Model win %",
                   "Vegas win %", "Moneyline call", "Line move"], key="mv_table",
             height=min(700, 36 * len(t) + 40))
    st.caption("Lines and win % are for the **Team** column (Vegas's favorite), so each row compares like with like.")
