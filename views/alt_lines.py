import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import bets as bk
from nfl_elo import halves as hv
from nfl_elo import ui
from nfl_elo.model.margins import default as margin_model
from nfl_elo.odds import devig, expected_value, prob_to_american
from nfl_elo.totals import ui as tot_ui
from nfl_elo.totals.model import lean_probs, prob_over

cfg = ui.sidebar_config()
sched = ui.get_schedule()
season, week = ui.season_week_picker(sched, upcoming=True)

HOW = """
**Alt spreads / totals.** For every alternate line, two fair prices:


- **Model**: spreads use the Elo model's margin with real key-number frequencies (the same numbers as Cover % on
  Model vs Vegas); totals use the points model's projection shrunk toward the market the way it was calibrated on
  past closing lines.
- **Market**: the same distribution centered where the *main* Vegas line says (vig removed). Books price alternates
  close to this. **Edge = model − market**: when the model and Vegas disagree on the main line, the edge is similar
  across alternates and peaks around the key numbers. Type your book's price for EV.

**1st half / 1st quarter.** Fitted on every game since 2016: 1H margin ≈ 0.54 × full-game margin, 1H total ≈
0.52 × full total, 1Q ≈ 0.21 / 0.20, with the real (lumpy) spread of outcomes around those. Holdout 2024–26: results
land over the model's median 47–51% of the time and outside its 10–90% range 16–20%.
"""
ui.page_header(f"Alt lines & halves · Week {week}", "Fair prices for every alternate spread and total, and first-half "
               "/ first-quarter lines.", how=HOW)


@st.cache_resource(show_spinner="Fitting first-half and first-quarter lines…", max_entries=2)
def _halves(version):
    from nfl_elo.data.cache import cached_pickle

    def build():
        h = hv.history(ui.get_schedule())
        return hv.fit(h, sorted(h["season"].unique()))
    return cached_pickle("halves_fit", version, build, code=("halves.py", "td/data.py"))


df, _ = ui.week_table(cfg, season, week, use_injuries=True)
df = df[~df["locked"]]
if df.empty:
    st.info("Every game this week has kicked off. Pick the next week in the sidebar.")
    st.stop()
tcfg = tot_ui.TotalsConfig()
tdf, _, _ = tot_ui.totals_week(cfg, season, week, tcfg)
tmap = tdf.set_index("game_id")
store = ui.oddsapi.load_store()

labels = {r.game_id: f"{r.away_team} @ {r.home_team}" for r in df.sort_values(["gameday", "gametime"]).itertuples()}
gid = st.selectbox("Game", list(labels), format_func=labels.get, key="al_game")
r = df[df["game_id"] == gid].iloc[0]
t = tmap.loc[gid] if gid in tmap.index else None
home, away = r["home_team"], r["away_team"]
mm = margin_model()


def fair(p):
    return prob_to_american(p) if p is not None and 0 < p < 1 else np.nan


# ---------------------------------------------------------------- market-implied centers
mu_model = float(r["model_margin"])
mu_market = np.nan
if pd.notna(r["home_spread"]):
    ho, ao = r.get("home_spread_odds"), r.get("away_spread_odds")
    pc = devig(ho if pd.notna(ho) else -110, ao if pd.notna(ao) else -110)[0]
    mu_market = mm.mu_for_cover(pc, float(r["home_spread"]))
elif pd.notna(r["vegas_p_home"]):
    mu_market = mm.mu_for_cover(float(r["vegas_p_home"]), 0.0)


def total_center(p_over_main: float, line: float, sd: float) -> float:
    """Mean total that makes P(over line) = p_over_main (no push), for a normal with this sd."""
    lo, hi = line - 40, line + 40
    for _ in range(60):
        mid = (lo + hi) / 2
        po, pu, _ = prob_over(line, mid, sd)
        if po / max(po + pu, 1e-12) < p_over_main:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


tot_line = t["total_line"] if t is not None else np.nan
tot_model = tot_market = np.nan
if t is not None and pd.notna(tot_line):
    po, pu, _ = lean_probs(tot_line, t["total"], tcfg.sd_lean_total, tcfg.sd_total)
    tot_model = total_center(po / max(po + pu, 1e-12), tot_line, tcfg.sd_total)
    oo, uo = t.get("over_odds"), t.get("under_odds")
    tot_market = total_center(devig(oo if pd.notna(oo) else -110, uo if pd.notna(uo) else -110)[0], tot_line,
                              tcfg.sd_total)
elif t is not None:
    tot_model = float(t["total"])

ui.metric_cards([
    ("Model margin", f"{home} {-mu_model:+.1f}", f"Elo, home perspective ({home} {'favored' if mu_model > 0 else 'underdog'})"),
    ("Vegas spread", f"{home} {r['home_spread']:+.1f}" if pd.notna(r["home_spread"]) else "—", r["line_source"] or ""),
    ("Model total (market-shrunk)", f"{tot_model:.1f}" if pd.notna(tot_model) else "—",
     f"raw points model {t['total']:.1f}" if t is not None else ""),
    ("Vegas total", f"{tot_line:g}" if pd.notna(tot_line) else "—", ""),
])

tab1, tab2, tab3, tab4 = st.tabs(["Alt spreads", "Alt totals", "1st half", "1st quarter"])

with tab1:
    if pd.isna(mu_market):
        st.info("No Vegas line yet, so only model prices can be shown.")
    center = r["home_spread"] if pd.notna(r["home_spread"]) else round(-mu_model * 2) / 2
    rows = []
    for L in np.arange(center - 10, center + 10.5, 0.5):
        L = float(L)
        mc, mp, ma = mm.cover(mu_model, L)
        row = {"Line": f"{home} {ui._spread(L)} / {away} {ui._spread(-L)}", "_L": L, "Push %": mp,
               f"{home} model %": mc / max(mc + ma, 1e-12), f"{home} model odds": fair(mc / max(mc + ma, 1e-12))}
        if pd.notna(mu_market):
            kc, _, ka = mm.cover(mu_market, L)
            row[f"{home} market %"] = kc / max(kc + ka, 1e-12)
            row[f"{home} market odds"] = fair(row[f"{home} market %"])
            row[f"{home} edge"] = row[f"{home} model %"] - row[f"{home} market %"]
        row[f"{away} model odds"] = fair(1 - row[f"{home} model %"])
        if pd.notna(mu_market):
            row[f"{away} market odds"] = fair(1 - row[f"{home} market %"])
        rows.append(row)
    a = pd.DataFrame(rows)
    if f"{home} edge" in a:
        best = a.iloc[a[f"{home} edge"].abs().idxmax()]
        side = home if best[f"{home} edge"] > 0 else away
        st.success(f"Biggest model-vs-market gap: **{side}** at **{best['Line']}** "
                   f"({abs(best[f'{home} edge']):.1%} edge on {side}).")
        fig = go.Figure(go.Bar(x=a["_L"], y=a[f"{home} edge"],
                               marker_color=[ui.GOOD_COLOR if e > 0 else ui.BAD_COLOR for e in a[f"{home} edge"]],
                               hovertemplate=f"{home} %{{x:+g}}<br>edge on {home}: %{{y:+.1%}}<extra></extra>"))
        fig.update_xaxes(title=f"{home} spread")
        fig.update_yaxes(title=f"Edge on {home} (model − market)", tickformat="+.0%")
        st.plotly_chart(ui.style_fig(fig, 260), width="stretch")
    ui.table(a.drop(columns=["_L"]), fmt={c: ("pct1" if "%" in c else "spct" if "edge" in c else "odds") for c in a
                                          if c not in ("Line", "_L")},
             shade={f"{home} edge": 0.08}, key="al_sp", height=min(760, 36 * len(a) + 40))
    c1, c2, c3 = st.columns(3)
    L = c1.number_input(f"Your book's alt line ({home})", value=float(center), step=0.5, key="al_sp_line")
    pr = c2.number_input("Its price (American)", value=-110, step=5, key="al_sp_price")
    side = c3.radio("Side", [home, away], horizontal=True, key="al_sp_side")
    p = bk.spread_model_prob(mu_model, L if side == home else -L, side == home)
    c3.markdown(f"Model **{p:.1%}** · EV **${expected_value(p, pr):+.2f}** per $100" if abs(pr) >= 100 else "")

with tab2:
    if pd.isna(tot_model):
        st.info("No total projection for this game.")
    else:
        center = tot_line if pd.notna(tot_line) else round(tot_model * 2) / 2
        rows = []
        for L in np.arange(center - 10, center + 10.5, 0.5):
            po, pu, pp = prob_over(float(L), tot_model, tcfg.sd_total)
            row = {"Total": float(L), "Push %": pp, "Over model %": po / max(po + pu, 1e-12)}
            row["Over model odds"] = fair(row["Over model %"])
            row["Under model odds"] = fair(1 - row["Over model %"])
            if pd.notna(tot_market):
                ko, ku, _ = prob_over(float(L), tot_market, tcfg.sd_total)
                row["Over market %"] = ko / max(ko + ku, 1e-12)
                row["Over market odds"] = fair(row["Over market %"])
                row["Under market odds"] = fair(1 - row["Over market %"])
                row["Over edge"] = row["Over model %"] - row["Over market %"]
            rows.append(row)
        a = pd.DataFrame(rows)
        if "Over edge" in a:
            best = a.iloc[a["Over edge"].abs().idxmax()]
            side = "Over" if best["Over edge"] > 0 else "Under"
            st.success(f"Biggest model-vs-market gap: **{side} {best['Total']:g}** ({abs(best['Over edge']):.1%} edge).")
        ui.table(a, fmt={c: ("f1" if c == "Total" else "pct1" if "%" in c else "spct" if "edge" in c else "odds")
                         for c in a}, shade={"Over edge": 0.08}, key="al_tot", height=min(760, 36 * len(a) + 40))

for tab, period in ((tab3, "h1"), (tab4, "q1")):
    with tab:
        f = _halves(ui.fit_version(sched))
        name = hv.PERIODS[period]
        full_total = t["total"] if t is not None else np.nan
        m_mar, m_tot = hv.expected(f, period, mu_model, full_total if pd.notna(full_total) else 44.0)
        k_mar, k_tot = (hv.expected(f, period, -r["home_spread"], tot_line) if pd.notna(r["home_spread"])
                        and pd.notna(tot_line) else (np.nan, np.nan))
        s = store.get(gid) or {}
        b_sp, b_tot = s.get(f"{period}_home_spread"), s.get(f"{period}_total")
        ui.metric_cards([
            (f"Model {name} margin", f"{home} {-m_mar:+.1f}", f"total {m_tot:.1f}"),
            ("From the full-game Vegas line", f"{home} {-k_mar:+.1f}" if pd.notna(k_mar) else "—",
             f"total {k_tot:.1f}" if pd.notna(k_tot) else ""),
            (f"Book {name} line", f"{home} {b_sp:+g}" if b_sp is not None else "—",
             f"total {b_tot:g}" if b_tot is not None else "refresh odds to load book lines"),
        ])
        sp_line = b_sp if b_sp is not None else round(-m_mar * 2) / 2
        to_line = b_tot if b_tot is not None else round(m_tot * 2) / 2
        rows = []
        for label, line, kind in ((f"{home} {sp_line:+g}", sp_line, "sp"), (f"{away} {-sp_line:+g}", sp_line, "sp_a"),
                                  (f"Over {to_line:g}", to_line, "ov"), (f"Under {to_line:g}", to_line, "un")):
            if kind.startswith("sp"):
                c, pu, a_ = hv.cover(f, period, m_mar, line)
                p = (c if kind == "sp" else a_) / max(c + a_, 1e-12)
                odds = s.get(f"{period}_home_spread_odds") if kind == "sp" else s.get(f"{period}_away_spread_odds")
                other = s.get(f"{period}_away_spread_odds") if kind == "sp" else s.get(f"{period}_home_spread_odds")
            else:
                o, pu, u = hv.over(f, period, m_tot, line)
                p = (o if kind == "ov" else u) / max(o + u, 1e-12)
                odds = s.get(f"{period}_over_odds") if kind == "ov" else s.get(f"{period}_under_odds")
                other = s.get(f"{period}_under_odds") if kind == "ov" else s.get(f"{period}_over_odds")
            book_p = devig(odds, other)[0] if odds is not None and other is not None else np.nan
            rows.append({"Bet": label, "Model %": p, "Push %": pu, "Model fair odds": fair(p),
                         "Book price": odds, "Book no-vig %": book_p,
                         "Edge": p - book_p if pd.notna(book_p) else np.nan,
                         "EV / $100": expected_value(p, odds) if odds is not None else np.nan})
        # moneyline (3-way-ish: a tie at the end of the period pushes a 2-way line at most books)
        hl, tie, al = hv.win(f, period, m_mar)
        rows.append({"Bet": f"{home} to lead ({name} ML)", "Model %": hl / max(hl + al, 1e-12), "Push %": tie,
                     "Model fair odds": fair(hl / max(hl + al, 1e-12)), "Book price": s.get(f"{period}_home_ml")})
        rows.append({"Bet": f"{away} to lead ({name} ML)", "Model %": al / max(hl + al, 1e-12), "Push %": tie,
                     "Model fair odds": fair(al / max(hl + al, 1e-12)), "Book price": s.get(f"{period}_away_ml")})
        ui.table(pd.DataFrame(rows), fmt={"Model %": "pct1", "Push %": "pct1", "Model fair odds": "odds",
                                          "Book price": "odds", "Book no-vig %": "pct1", "Edge": "spct",
                                          "EV / $100": "smoney"}, shade={"Edge": 0.08, "EV / $100": 20})
        st.caption(f"{name} moneylines: a tie at the end of the period usually pushes (refund) on two-way lines.")
