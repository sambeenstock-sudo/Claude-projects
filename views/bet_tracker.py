import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import bets as bk
from nfl_elo import ui
from nfl_elo.odds import margin_to_prob

cfg = ui.sidebar_config()
sched = ui.get_schedule()


st.title("📒 Bet tracker")
st.caption("Log every bet. After kickoff the closing line fills in automatically, and results grade themselves from final "
           "scores and play-by-play. **Closing-line value (CLV)** tells you within a few dozen bets whether you're "
           "beating the market. Win/loss records need hundreds.")

raw = bk.load_bets()
df = bk.enrich(raw, sched, bk.make_td_lookup(), bk.make_yard_lookup())
s = bk.summary(df) if not df.empty else {}

# ------------------------------------------------------------------ summary
if s:
    c = st.columns(6)
    c[0].metric("Record", f"{s['wins']}-{s['losses']}" + (f"-{s['pushes']}" if s["pushes"] else ""),
                help=f"{s['pending']} pending")
    c[1].metric("Profit", f"${s['profit']:,.2f}")
    c[2].metric("ROI", "–" if pd.isna(s["roi"]) else f"{s['roi']:+.1%}")
    c[3].metric("Avg CLV", "–" if pd.isna(s["avg_clv"]) else f"{s['avg_clv']:+.1%}",
                help="Expected return of your bets if the closing line is the truth. Positive = beating the market.")
    c[4].metric("Beat the close", "–" if pd.isna(s["beat_close_rate"]) else f"{s['beat_close_rate']:.0%}",
                help=f"Share of {s['clv_bets']} bets with a closing price")
    c[5].metric("Luck", f"${s['luck']:+,.2f}",
                help="On bets with a known closing price: actual profit minus the profit your prices deserved at the "
                     "close. Over time this drifts toward 0.")

    settled = df[df["result"].isin(["win", "loss", "push"])].copy()
    if len(settled) >= 2:
        settled["when"] = pd.to_datetime(settled["gameday"].fillna(settled["placed_at"]))
        settled = settled.sort_values("when")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(range(1, len(settled) + 1)), y=settled["profit"].cumsum(), name="Actual profit",
                                 mode="lines", line=dict(color=ui.MODEL_COLOR, width=2),
                                 hovertemplate="Bet %{x}<br>$%{y:,.2f}<extra></extra>"))
        fig.add_trace(go.Scatter(x=list(range(1, len(settled) + 1)), y=settled["expected_profit_close"].fillna(0).cumsum(),
                                 name="Expected from CLV", mode="lines", line=dict(color=ui.VEGAS_COLOR, width=2, dash="dot"),
                                 hovertemplate="Bet %{x}<br>$%{y:,.2f}<extra></extra>"))
        fig.add_hline(y=0, line=dict(color="rgba(128,128,128,.5)", width=1))
        fig.update_xaxes(title="Bets settled", tickformat="d", dtick=max(1, len(settled) // 10))
        fig.update_yaxes(title="Cumulative $", tickprefix="$")
        fig.update_layout(hovermode="x unified")
        st.plotly_chart(ui.style_fig(fig, 320), width="stretch")
        st.caption("If the dotted line trends up, your prices beat the close: that's real edge, even if the solid line "
                   "(actual results) is temporarily below it.")

# ------------------------------------------------------------------ log a bet
with st.expander("➕ Log a bet", expanded=not raw):
    seasons = sorted(sched["season"].unique(), reverse=True)
    c1, c2, c3 = st.columns(3)
    season = c1.selectbox("Season", seasons, key="bt_season")
    from nfl_elo.model.predict import current_week  # noqa: E402

    weeks = sorted(sched.loc[sched["season"] == season, "week"].unique())
    cw = current_week(sched, season)
    week = c2.selectbox("Week", weeks, index=weeks.index(cw) if cw in weeks else 0, key="bt_week")
    games = sched[(sched["season"] == season) & (sched["week"] == week)].copy()
    games["label"] = games["away_team"] + " @ " + games["home_team"]
    glabel = c3.selectbox("Game", games["label"].tolist(), key="bt_game")
    g = games[games["label"] == glabel].iloc[0]
    market = st.selectbox("Market", bk.MARKETS, key="bt_market")

    wk, _ = ui.week_table(cfg, season, week, use_injuries=True)
    w = wk[wk["game_id"] == g["game_id"]].iloc[0]
    bet = {"season": int(season), "week": int(week), "game_id": g["game_id"], "market": market}
    model_p, default_odds, default_line = np.nan, -110.0, 0.0
    c1, c2, c3 = st.columns(3)
    if market == "Moneyline":
        team = c1.selectbox("Team", [g["home_team"], g["away_team"]], key="bt_team")
        home = team == g["home_team"]
        model_p = w["p_home"] if home else 1 - w["p_home"]
        default_odds = w["home_ml"] if home else w["away_ml"]
        bet.update(selection=team, team=team)
    elif market == "Spread":
        team = c1.selectbox("Team", [g["home_team"], g["away_team"]], key="bt_team")
        home = team == g["home_team"]
        vegas = w["home_spread"] if home else -w["home_spread"]
        default_line = float(vegas) if pd.notna(vegas) else 0.0
        line = c2.number_input("Line (your team, e.g. -3.5)", value=default_line, step=0.5, key="bt_line")
        margin = w["model_margin"] if home else -w["model_margin"]
        model_p = margin_to_prob(margin + line, cfg.spread_sd)
        bet.update(selection=team, team=team, line=float(line))
    elif market in ("Total", "Team total"):
        from nfl_elo.totals import ui as tot_ui  # noqa: E402
        from nfl_elo.totals.model import lean_probs  # noqa: E402

        tdf, tteams, _ = tot_ui.totals_week(cfg, season, week, tot_ui.TotalsConfig())
        side = c1.selectbox("Side", ["Over", "Under"], key="bt_side")
        if market == "Total":
            r = tdf[tdf["game_id"] == g["game_id"]].iloc[0]
            default_line = float(r["total_line"]) if pd.notna(r["total_line"]) else round(r["total"] * 2) / 2
            line = c2.number_input("Total", value=default_line, step=0.5, key="bt_line")
            po, pu, _ = lean_probs(line, r["total"], tot_ui.TotalsConfig().sd_lean_total, tot_ui.TotalsConfig().sd_total)
            default_odds = r["over_odds"] if side == "Over" else r["under_odds"]
            bet.update(selection=side, line=float(line))
        else:
            team = c3.selectbox("Team", [g["home_team"], g["away_team"]], key="bt_team")
            r = tteams[(tteams["game_id"] == g["game_id"]) & (tteams["team"] == team)].iloc[0]
            default_line = float(round(r["implied"] * 2) / 2) if pd.notna(r["implied"]) else round(r["proj"] * 2) / 2
            line = c2.number_input("Team total", value=default_line, step=0.5, key="bt_line")
            po, pu, _ = lean_probs(line, r["proj"], tot_ui.TotalsConfig().sd_lean_team, tot_ui.TotalsConfig().sd_team)
            bet.update(selection=f"{team} {side}", team=team, side=side, line=float(line))
        tot = po + pu
        model_p = (po if side == "Over" else pu) / tot if tot > 0 else np.nan
    elif market in ("Anytime TD", "First TD", "2+ TDs"):
        from nfl_elo.td import ui as td_ui  # noqa: E402

        players, _, _ = td_ui.td_week(season, week, cfg, {"use_injuries": True, "questionable": 0.85,
                                                           "doubtful": 0.25, "margin": 0.12})
        gp = players[players["game_id"] == g["game_id"]].sort_values("p_td", ascending=False)
        if gp.empty:
            st.info("No modeled players for this game; enter the player manually.")
            name = c1.text_input("Player", key="bt_player")
            pid = None
        else:
            labels = (gp["player"] + " (" + gp["team"] + ")").tolist()
            lab = c1.selectbox("Player", labels, key="bt_player")
            r = gp.iloc[labels.index(lab)]
            name, pid = r["player"], r["player_id"]
            col = {"Anytime TD": "p_td", "First TD": "p_first_td", "2+ TDs": "p_2plus"}[market]
            model_p = r[col] if col in r and pd.notna(r.get(col)) else np.nan
            ocol = {"Anytime TD": "best_odds", "First TD": "best_odds_first", "2+ TDs": "best_odds_2plus"}[market]
            if pd.notna(r.get(ocol)):
                default_odds = r[ocol]
        bet.update(selection=name, player_id=pid)
    elif market in bk.YARD_MARKETS:
        from nfl_elo.td import data as tdd  # noqa: E402
        from nfl_elo.yards import model as ym  # noqa: E402
        from nfl_elo.yards import service as ys  # noqa: E402

        stat, _ = bk.YARD_MARKETS[market]
        from nfl_elo.yards import ui as yui  # noqa: E402

        yfit, yframes = yui.get_model()
        yp = ys.week_yards(yfit, yframes, sched, season, week, ui.get_injuries(season)[0])
        yp = yp[(yp["game_id"] == g["game_id"]) & (yp[f"exp_{stat}"] >= ym.MIN_LINE_EXP[stat] * 0.6)]
        yp = ys.attach_lines(yp, ys.consensus_lines(games, season, week, stat), yfit, stat)
        yp = yp.sort_values(f"exp_{stat}", ascending=False)
        if yp.empty:
            st.info("No projected players for this game.")
            st.stop()
        labels = (yp["player"] + " (" + yp["team"] + ")").tolist()
        r = yp.iloc[labels.index(c1.selectbox("Player", labels, key="bt_yplayer"))]
        side = c2.selectbox("Side", ["Over", "Under"], key="bt_yside")
        default_line = float(r["line"]) if pd.notna(r["line"]) else float(np.floor(r[f"med_{stat}"]) + 0.5)
        line = c3.number_input("Line", value=default_line, step=0.5, key=f"bt_yline_{r['player_id']}_{stat}")
        po = float(ym.prob_over([line], [r[f"exp_{stat}"]], yfit, stat)[0])
        model_p = po if side == "Over" else 1 - po
        pr = r["best_over"] if side == "Over" else r["best_under"]
        default_odds = pr if pd.notna(pr) else -115.0
        bet.update(selection=r["player"], player_id=r["player_id"], side=side, line=float(line))
    else:
        bet["selection"] = c1.text_input("Selection / description", key="bt_sel")
        ln = c2.text_input("Line (optional)", key="bt_line_txt")
        if ln:
            try:
                bet["line"] = float(ln)
            except ValueError:
                pass

    c1, c2, c3, c4 = st.columns(4)
    odds = c1.number_input("Your odds (American)", value=float(default_odds) if pd.notna(default_odds) else -110.0,
                           step=5.0, key=f"bt_odds_{market}_{g['game_id']}")
    stake = c2.number_input("Stake ($)", value=10.0, min_value=0.0, step=5.0, key="bt_stake")
    book = c3.text_input("Book", value="", key="bt_book")
    mp = c4.number_input("Model % (auto)", value=float(model_p * 100) if pd.notna(model_p) else 0.0, min_value=0.0,
                         max_value=100.0, step=0.5, key=f"bt_mp_{market}_{g['game_id']}_{bet.get('selection')}_{bet.get('line')}")
    notes = st.text_input("Notes", key="bt_notes")
    if pd.notna(model_p) and mp > 0:
        ev = mp / 100 * bk.decimal(odds) - 1
        st.caption(f"Model EV at {odds:+.0f}: **{ev:+.1%}** · break-even win rate {1 / bk.decimal(odds):.1%}")
    if st.button("Save bet", type="primary", disabled=abs(odds) < 100 or not bet.get("selection")):
        bk.add_bet({**bet, "odds": float(odds), "stake": float(stake), "book": book or None,
                    "model_prob": mp / 100 if mp > 0 else None, "notes": notes or None})
        st.success("Saved.")
        st.rerun()

# ------------------------------------------------------------------ bet list
st.subheader("Your bets")
if df.empty:
    st.info("No bets logged yet.")
    st.stop()
show = df.copy()
show["when"] = pd.to_datetime(show["gameday"].fillna(show["placed_at"])).dt.strftime("%Y-%m-%d")
show = show.sort_values("placed_at", ascending=False)
table = pd.DataFrame({
    "id": show["id"], "Date": show["when"], "Game": show.get("matchup"), "Market": show["market"],
    "Pick": show["selection"].astype(str) + (" " + show["side"].fillna("") if "side" in show else "")
    + show["line"].map(lambda x: f" {x:+g}" if isinstance(x, (int, float)) and pd.notna(x)
                                                             else "") if "line" in show else show["selection"],
    "Odds": show["odds"], "Stake": show["stake"], "Book": show.get("book"),
    "Model %": show.get("model_prob"), "Close line": show["close_line"], "Close odds": show["close_odds"],
    "CLV": show["clv_ev"], "Result": show["result"], "Profit": show["profit"],
    "Override result": ["auto" if not b.get("result_manual") else b.get("result") for b in show.to_dict("records")],
    "Manual close odds": show.get("close_odds_manual"), "Delete": False,
})
edited = st.data_editor(
    table, hide_index=True, width="stretch", key="bt_editor",
    disabled=[c for c in table.columns if c not in ("Override result", "Manual close odds", "Delete")],
    column_config={
        "id": None,
        "Odds": st.column_config.NumberColumn(format="%+d"), "Stake": st.column_config.NumberColumn(format="$%.0f"),
        "Model %": st.column_config.NumberColumn(format="percent"),
        "Close line": st.column_config.NumberColumn(format="%+.1f"),
        "Close odds": st.column_config.NumberColumn(format="%+d"),
        "CLV": st.column_config.NumberColumn(format="percent", help="Expected return vs. the no-vig closing line"),
        "Profit": st.column_config.NumberColumn(format="$%.2f"),
        "Override result": st.column_config.SelectboxColumn(options=["auto", "win", "loss", "push", "void"]),
        "Manual close odds": st.column_config.NumberColumn(format="%+d", help="For markets without an automatic close"),
    })
if st.button("Save changes"):
    for r in edited.to_dict("records"):
        if r["Delete"]:
            bk.delete_bet(r["id"])
            continue
        ch = {"close_odds_manual": None if pd.isna(r["Manual close odds"]) else float(r["Manual close odds"])}
        if r["Override result"] == "auto":
            ch.update(result_manual=False)
        else:
            ch.update(result_manual=True, result=r["Override result"])
        bk.update_bet(r["id"], ch)
    st.success("Saved.")
    st.rerun()

st.subheader("By market")
grp = []
for m, d in df.groupby("market"):
    ss = bk.summary(d)
    grp.append({"Market": m, "Bets": ss["bets"], "Record": f"{ss['wins']}-{ss['losses']}-{ss['pushes']}",
                "Profit": ss["profit"], "ROI": ss["roi"], "Avg CLV": ss["avg_clv"], "Beat close": ss["beat_close_rate"]})
st.dataframe(pd.DataFrame(grp), hide_index=True, width="stretch", column_config={
    "Profit": st.column_config.NumberColumn(format="$%.2f"), "ROI": st.column_config.NumberColumn(format="percent"),
    "Avg CLV": st.column_config.NumberColumn(format="percent"), "Beat close": st.column_config.NumberColumn(format="percent")})

st.download_button("⬇️ Export CSV", df.drop(columns=[c for c in ("decimal",) if c in df]).to_csv(index=False),
                   file_name="nfl_bets.csv", mime="text/csv")

with st.expander("How CLV is calculated"):
    st.markdown("""
- **Closing line** = the market's last number before kickoff. For moneylines, spreads, totals and team totals it comes
  from nflverse's closing lines and prices. For TD props it's the last sportsbook price the app fetched before kickoff
  (same book if possible). You can type a closing price for anything else.
- **CLV (expected return at the close)** = no-vig closing probability of your bet × your decimal odds − 1.
  Example: you bet +150 (decimal 2.5) and the close implies 44% after removing the vig: CLV = 0.44 × 2.5 − 1 = **+10%**.
- **When the line moved** (you took −3, it closed −4.5), the 1.5 points of value are converted to probability with a
  normal model of the final margin (SD 13.5 for spreads, 13.4 for totals, 9.6 for team totals). Key numbers like 3 and 7
  are worth a bit more than this assumes.
- **Luck** = actual profit − the profit your CLV predicted. It swings wildly for dozens of bets and should drift toward
  zero. Persistent positive CLV is the signal that your edges are real.
""")
