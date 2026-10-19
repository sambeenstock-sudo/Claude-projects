"""Today's picks: one Update button, the bet rules, who's out, and the ranked bets with a Log button."""

from datetime import date

import pandas as pd
import streamlit as st

from nbabet import backtest as bt
from nbabet import ops, pricing
from nbabet import picks as pk
from nbabet.models import props_pipeline as pp
from nbabet.web import common as w

st.title("Today's picks")
if w.setup_banner():
    st.stop()
s, c = w.cfg(), w.con()

# --- date + status -------------------------------------------------------------------------------------------------
day = w.day_picker()
last_snap = c.execute("SELECT max(snapshot_ts) FROM odds_snapshots").fetchone()[0]
n_games = ops.games_on(c, date.fromisoformat(day))
usage = w.api_usage(str(w.has_key())) if w.has_key() else None
log = pk.read_log(ops.bet_log_path(s))
m1, m2, m3, m4 = st.columns(4)
m1.metric("Odds updated", w.ago(last_snap))
m2.metric("Games that day", n_games)
m3.metric("API objects left", "—" if not usage else f"{usage['left']:,}", help="Free plan: 2,500 a month")
m4.metric("Open bets", int((log["status"] == "open").sum()) if len(log) else 0)

# --- update --------------------------------------------------------------------------------------------------------
plan = ops.plan_update(c, date.fromisoformat(day))
with st.container(border=True):
    a, b = st.columns([1, 3], vertical_alignment="center")
    go = a.button(
        "Update everything",
        type="primary",
        icon=":material/refresh:",
        disabled=not w.has_key(),
        width="stretch",
    )
    b.markdown(
        f"Gets results for **{plan['pending_results']}** finished game(s), refreshes box scores, grades your bets, "
        f"then pulls the odds for **{date.fromisoformat(day):%a %b %d}** (the date above; {plan['games']} game(s) left "
        f"to tip). About **{plan['estimate']}** API objects (1 per game)."
        + ("" if w.has_key() else "  \n:red[Add your SportsGameOdds key on **Setup & data** first.]")
    )
    if go:
        with st.status("Updating…", expanded=True) as box:
            try:
                res = ops.update(
                    s, c, max_objects=max(20, plan["estimate"] + 10), note=st.write, day=date.fromisoformat(day)
                )
                g = res.get("grade", {})
                box.update(
                    label=f"Updated · {res['objects_used']} API objects used · {g.get('newly_graded', 0)} "
                    "bet(s) graded",
                    state="complete",
                    expanded=False,
                )
            except Exception as e:
                box.update(label=f"Update failed: {e}", state="error")
        w.clear_caches()

# --- rules ---------------------------------------------------------------------------------------------------------
ss = st.session_state
ss.setdefault("markets", w.DEFAULT_MARKETS)
ss.setdefault("min_ev", 4)
ss.setdefault("bankroll", 100.0)
ss.setdefault("kelly", 0.25)
ss.setdefault("cap", 3)
with st.expander("Bet rules", icon=":material/tune:"):
    st.multiselect(
        "Markets",
        list(w.MARKET_NAMES),
        format_func=w.MARKET_NAMES.get,
        key="markets",
        help="Default: the three markets that beat the closing line by more than the vig in the backtest",
    )
    r1, r2, r3, r4 = st.columns(4)
    r1.slider("Minimum EV (%)", 0, 15, key="min_ev")
    r2.number_input("Bankroll (units)", 1.0, 1e6, key="bankroll", step=10.0)
    r3.select_slider("Kelly fraction", [0.1, 0.25, 0.5, 1.0], key="kelly")
    r4.slider("Max stake (% of bankroll)", 1, 10, key="cap")

# --- who's out -----------------------------------------------------------------------------------------------------
all_p = w.prices(day, w.stamp())
out_path = w.expected_out_path()

current_out = pp.load_expected_out(out_path)
names = sorted(set(all_p.loc[~all_p["market"].isin(["moneyline", "spread", "total"]), "player"])) if len(all_p) else []
names = sorted(set(names) | set(current_out["player"].dropna()))
from nbabet.stats import injuries as inj_mod  # noqa: E402

inj = inj_mod.load(s.data_dir / "injuries.csv")
day_teams = set(
    c.execute(
        "SELECT home FROM schedule WHERE game_key LIKE ? UNION SELECT away FROM schedule WHERE game_key LIKE ? UNION "
        "SELECT home_abbr FROM events WHERE game_key LIKE ? UNION SELECT away_abbr FROM events WHERE game_key LIKE ?",
        [f"{day}%"] * 4,
    )
    .df()
    .iloc[:, 0]
)
inj_day = inj[inj["team"].isin(day_teams)]
n_espn_out = int(inj_day["status"].map(inj_mod.is_out).sum())
with st.expander(
    f"Who's out? ({n_espn_out} from ESPN's injury report · {len(current_out)} added by you)",
    icon=":material/personal_injury:",
):
    st.caption(
        "Players ruled out or expected to sit. Their props are dropped, they come off their team's expected lineup and "
        "their minutes count as missing (teammates' minutes and usage go up). ESPN's report is refreshed by **Update "
        "everything**: Out, Doubtful and suspended players are removed automatically; Day-To-Day players stay in, so "
        "add them below if you hear they're sitting."
    )
    if len(inj_day):
        st.dataframe(
            inj_day.assign(Removed=inj_day["status"].map(inj_mod.is_out))[
                ["team", "player", "status", "detail", "Removed"]
            ]
            .rename(columns=str.title)
            .sort_values(["Removed", "Team"], ascending=[False, True]),
            hide_index=True,
            width="stretch",
        )
    else:
        st.caption("No injury report loaded for these teams yet (press Update everything).")
    st.markdown("**Add players yourself**")
    chosen = st.multiselect(
        "Out",
        names,
        default=list(current_out["player"].dropna()),
        label_visibility="collapsed",
        accept_new_options=True,
        placeholder="Type or pick players",
    )
    if st.button("Save list", icon=":material/save:"):
        pd.DataFrame({"player": chosen, "team": None}).to_csv(out_path, index=False)
        st.rerun()

# --- picks ---------------------------------------------------------------------------------------------------------
if all_p.empty:
    st.info(
        "No odds for this date yet. Press **Update everything** above: it fetches the odds for the date you picked "
        "(books usually post lines the day before).",
        icon=":material/schedule:",
    )
    st.stop()
rules = bt.BetRules(min_ev=ss.min_ev / 100, kelly_fraction=ss.kelly, cap=ss.cap / 100, bankroll=ss.bankroll)
p = all_p[all_p["market"].isin(ss.markets)].copy()
p["kelly"] = [
    pricing.kelly(pr * (1 - pu), o, pu, ss.kelly, ss.cap / 100) if pd.notna(pr) else 0.0
    for pr, o, pu in zip(p["p"], p["odds"], p["p_push"])
]
p = pk.select(p, rules)
st.subheader(f"{len(p)} bets" + (f" · {p['stake'].sum():.1f} units" if len(p) else ""))
if p.empty:
    st.info("Nothing clears the rules for this date. Lower the minimum EV or add markets under **Bet rules**.")
    st.stop()
view = pd.DataFrame(
    {
        "Tip": w.tip_et(p["tip"]),
        "Player / game": p["player"],
        "Market": p["market"].map(w.MARKET_NAMES),
        "Bet": [w.bet_label(sd, ln, mk) for sd, ln, mk in zip(p["side"], p["line"], p["market"])],
        "Book": w.book(p["bookmaker"]),
        "Odds": p["odds"].map(w.american),
        "Model %": 100 * p["p"],
        "Market %": 100 * p["p_market"],
        "EV %": 100 * p["ev"],
        "Stake": p["stake"],
        "Projection": p.get("proj"),
    }
)
sel = st.dataframe(
    view,
    hide_index=True,
    width="stretch",
    on_select="rerun",
    selection_mode="multi-row",
    column_config={
        "Model %": st.column_config.NumberColumn(format="%.1f", help="Calibrated model + market chance of the bet"),
        "Market %": st.column_config.NumberColumn(format="%.1f", help="De-vigged market chance"),
        "EV %": st.column_config.ProgressColumn(format="%.1f", min_value=0, max_value=20),
        "Stake": st.column_config.NumberColumn(format="%.2f u"),
        "Projection": st.column_config.NumberColumn(format="%.1f", help="Model's average for the stat"),
    },
)
rows = sel.selection.rows
b1, b2, _ = st.columns([1, 1, 3])
if b1.button(f"Log {len(rows)} selected", disabled=not rows, icon=":material/add_task:"):
    n = pk.log_bets(ops.bet_log_path(s), p.iloc[rows])
    st.toast(f"Logged {n} bet(s)")
if b2.button("Log all", icon=":material/playlist_add:"):
    n = pk.log_bets(ops.bet_log_path(s), p)
    st.toast(f"Logged {n} bet(s) (already-logged ones skipped)")
st.caption(
    "Best price across books for each bet. Stakes are ¼ Kelly by default. The default markets were chosen on "
    "the same Feb–Jun 2026 games they were tested on, so watch **closing-line value** on **My bets** before "
    "trusting them."
)
