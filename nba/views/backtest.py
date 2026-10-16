"""Backtest results (reports/backtest_*.csv) and a button to re-run it."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nbabet import ops
from nbabet.web import common as w

st.title("Backtest")
s = w.cfg()
rep = s.reports_dir
st.markdown(
    "Walk-forward test on **Feb–Jun 2026**: bets placed at DraftKings' **opening** prices using only information "
    "available then; models and calibrations refit month by month on earlier games. **Closing-line value** (how the "
    "market moved after the bet) is the most reliable signal over a few months; ROI is noisy."
)
if not (rep / "backtest_by_stat.csv").exists():
    st.info("No backtest report yet.")
else:
    by = pd.read_csv(rep / "backtest_by_stat.csv")
    by["Market"] = by["stat"].map(lambda x: w.MARKET_NAMES.get(x, x))
    st.subheader("Bets by market")
    st.dataframe(
        pd.DataFrame(
            {
                "Market": by["Market"],
                "Bets": by["bets"].astype(int),
                "Hit rate %": 100 * by["hit_rate"],
                "ROI %": 100 * by["roi"],
                "Beat the close %": 100 * by["beat_close"],
                "Value at the close %": 100 * by["clv_roi"],
            }
        ),
        hide_index=True,
        width="stretch",
        column_config={
            c: st.column_config.NumberColumn(format="%+.1f" if "ROI" in c or "Value" in c else "%.1f")
            for c in ("Hit rate %", "ROI %", "Beat the close %", "Value at the close %")
        },
    )
    st.caption(
        "“Value at the close” = expected return of the bet price at the closing fair odds. Only assists, "
        "rebounds and reb+ast were positive; team markets showed no edge."
    )

    cal = pd.read_csv(rep / "backtest_calibration.csv")
    st.subheader("Calibration")
    pick = st.selectbox("Market", sorted(cal["stat"].unique()), format_func=lambda x: w.MARKET_NAMES.get(x, x))
    k = cal[cal["stat"] == pick]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[0, 1],
            y=[0, 1],
            mode="lines",
            name="Perfect",
            line=dict(color="rgba(128,128,128,0.6)", width=1, dash="dot"),
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=k["predicted"],
            y=k["actual"],
            mode="lines+markers",
            name="Model + market",
            line=dict(color=w.MODEL_BLUE, width=2),
            marker=dict(size=8),
            customdata=k["n"],
            hovertemplate="predicted %{x:.1%}<br>happened %{y:.1%}<br>%{customdata} bets<extra></extra>",
        )
    )
    fig.update_layout(
        height=360,
        margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(title="Predicted", tickformat=".0%"),
        yaxis=dict(title="Happened", tickformat=".0%"),
        legend=dict(orientation="h", y=1.08),
    )
    st.plotly_chart(fig, width="stretch")

    met = pd.read_csv(rep / "backtest_metrics.csv")
    with st.expander("Log loss by market (lower is better)"):
        st.dataframe(
            met[["market", "n", "ll_open", "ll_model", "ll_blend", "ll_open_same_rows", "ll_close"]],
            hide_index=True,
            width="stretch",
        )
    if (rep / "backtest.md").exists():
        with st.expander("Full report"):
            st.markdown((rep / "backtest.md").read_text())

st.divider()
if st.button("Re-run backtest (about 6 minutes, no API objects)", icon=":material/play_arrow:"):
    if ops.needs_setup(w.con()):
        st.error("Set up the data first (Setup & data).")
    else:
        with st.spinner("Running the walk-forward backtest…"):
            ops.run_backtest(s, w.con())
        w.clear_caches()
        st.rerun()
