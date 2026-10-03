import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nfl_elo import ui
from nfl_elo.cfb import service as svc
from nfl_elo.cfb import ui as cu

sched, season, wk = cu.sidebar()
ui.page_header("College backtest", "How the college models would have done against the closing lines.", how=f"""
Every game is predicted with only what was known before kickoff. Settings were tuned on **{svc.TRAIN[0]}-{svc.TRAIN[1]}**
and are checked on **{svc.TEST[0]}-{svc.TEST[1]}**, which the tuning never saw. Vegas = consensus closing line from
CollegeFootballData (no-vig moneyline, or the spread when there's no moneyline).

**Log loss** (lower is better) scores the win probabilities. **ATS / O/U** = the model's side against the closing
spread / total (pushes excluded); 52.4% breaks even at −110.
""")


@st.cache_data(show_spinner="Scoring every game since 2014…", max_entries=2)
def _frame(ver):
    sched, _, _, lines = cu.get_data()
    return svc.backtest_frame(cu.get_models(), sched, lines)


h = _frame(cu.fit_version(sched))
h = h[h["season"] >= 2014]


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


rows = []
for s, d in h.groupby("season"):
    d = d[d["margin"] != 0]
    y = (d["margin"] > 0).astype(float)
    v = d[d["vegas_p_home"].notna()]
    yv = (v["margin"] > 0).astype(float)
    rows.append({"Season": s, "Games": len(d), "Model LL": ll(v["p_home"], yv) if len(v) else np.nan,
                 "Vegas LL": ll(v["vegas_p_home"], yv) if len(v) else np.nan,
                 "Model SU": float(((d["p_home"] >= 0.5) == (y == 1)).mean()),
                 "Vegas SU": float(((v["vegas_p_home"] >= 0.5) == (yv == 1)).mean()) if len(v) else np.nan,
                 "ATS": d["ats_result"].mean(), "ATS games": int(d["ats_result"].notna().sum()),
                 "O/U": d["ou_result"].mean(), "Margin MAE": float((d["margin"] - d["model_margin"]).abs().mean()),
                 "Vegas MAE": float((d["margin"] + d["home_spread"]).abs().mean()),
                 "Set": "tuning" if s <= svc.TRAIN[1] else "holdout" if s <= svc.TEST[1] else "this season"})
t = pd.DataFrame(rows)
ho = t[t["Set"] == "holdout"]
w = ho["Games"]
ui.metric_cards([
    ("Straight up (holdout)", f"{np.average(ho['Model SU'], weights=w):.1%}", f"Vegas favorites {np.average(ho['Vegas SU'].fillna(0), weights=w):.1%}"),
    ("Log loss (holdout)", f"{np.average(ho['Model LL'].fillna(0), weights=w):.3f}",
     f"Vegas {np.average(ho['Vegas LL'].fillna(0), weights=w):.3f}"),
    ("ATS (holdout)", f"{np.average(ho['ATS'].fillna(0.5), weights=ho['ATS games']):.1%}", "52.4% breaks even"),
    ("O/U (holdout)", f"{np.average(ho['O/U'].fillna(0.5), weights=w):.1%}", "52.4% breaks even"),
])
c1, c2 = st.columns(2)
with c1:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t["Season"], y=t["Model LL"], name="Model", mode="lines+markers",
                             line=dict(color=ui.MODEL_COLOR, width=2)))
    fig.add_trace(go.Scatter(x=t["Season"], y=t["Vegas LL"], name="Vegas", mode="lines+markers",
                             line=dict(color=ui.VEGAS_COLOR, width=2)))
    fig.add_vrect(x0=svc.TEST[0] - 0.5, x1=svc.TEST[1] + 0.5, fillcolor="rgba(128,128,128,.1)", line_width=0,
                  annotation_text="holdout")
    fig.update_layout(hovermode="x unified")
    st.markdown("**Log loss by season** (lower is better)")
    st.plotly_chart(ui.style_fig(fig, 320), width="stretch")
with c2:
    gaps = []
    for th in (0, 3, 5, 7, 10):
        d = h[h["season"].between(*svc.TEST)]
        a, o = d[d["spread_gap"] >= th], d[d["total_gap"] >= th]
        gaps.append({"Model vs line, at least": f"{th} pts", "ATS": a["ats_result"].mean(),
                     "ATS games": int(a["ats_result"].notna().sum()), "O/U": o["ou_result"].mean(),
                     "O/U games": int(o["ou_result"].notna().sum())})
    st.markdown("**Holdout record by size of disagreement**")
    ui.table(pd.DataFrame(gaps), fmt={"ATS": "pct1", "O/U": "pct1", "ATS games": "int", "O/U games": "int"})
    st.caption("Around 50% at every gap size: the college closing line already includes what this model knows. "
               "The model is most useful for straight-up picks and fair prices.")
ui.table(t, fmt={"Model LL": "f3", "Vegas LL": "f3", "Model SU": "pct1", "Vegas SU": "pct1", "ATS": "pct1",
                 "O/U": "pct1", "Margin MAE": "f1", "Vegas MAE": "f1", "Games": "int", "ATS games": "int"})
