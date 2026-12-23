import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import api
import ui


def render(ctx):
    meta, disease = ctx["meta"], ctx["disease"]
    st.title(f"Forecast: {disease}")
    ui.demo_banner(meta)
    region, label = ui.region_picker(meta, "fc")
    horizon = st.slider("Horizon (weeks)", 1, 8, 4, key="fc_h")
    with st.spinner("Backtesting models and forecasting..."):
        f = api.get("/forecast", disease=disease, region=region, horizon=horizon)

    hist = pd.DataFrame(f["history"])
    fut = pd.DataFrame(f["forecast"])
    hist["week_start"], fut["week_start"] = pd.to_datetime(hist["week_start"]), pd.to_datetime(fut["week_start"])
    last = hist.iloc[-1]
    bridge = pd.DataFrame([{"week_start": last["week_start"], "predicted": last["cases"], "lower": last["cases"], "upper": last["cases"]}])
    fa = pd.concat([bridge, fut], ignore_index=True)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=fa["week_start"], y=fa["upper"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=fa["week_start"], y=fa["lower"], mode="lines", line=dict(width=0), fill="tonexty",
                             fillcolor="rgba(230,81,0,0.18)", name="~80% interval"))
    fig.add_trace(go.Scatter(x=hist["week_start"], y=hist["cases"], mode="lines", name="Reported", line=dict(color=ui.ACCENT, width=2.5)))
    fig.add_trace(go.Scatter(x=fa["week_start"], y=fa["predicted"], mode="lines+markers", name="Forecast",
                             line=dict(color="#E65100", width=2.5, dash="dot")))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10), hovermode="x unified", title=f"{disease} in {f['region']}",
                      legend=dict(orientation="h", y=-0.2), yaxis_title="Weekly cases")
    st.plotly_chart(fig, width="stretch")

    c = st.columns(4)
    c[0].metric("Selected model", f["model"])
    c[1].metric("Skill vs naive baseline", "n/a" if f["skill_vs_naive"] is None else f"{f['skill_vs_naive'] * 100:.0f}%",
                help="1 - MAE(model) / MAE(naive recent-mean baseline), from rolling backtests. 0% means no better than naive.")
    c[2].metric("Change vs last 4 wks", f"{f['change_vs_last4wk_pct']:+.1f}%")
    c[3].metric("Next week (80% range)", f"{fut.iloc[0]['predicted']:.0f}", help=f"Approximate range: {fut.iloc[0]['lower']:.0f} to {fut.iloc[0]['upper']:.0f}")
    if f.get("outbreak_mode"):
        st.warning("Outbreak mode: the latest week is a confirmed alert, so a damped-trend projection with a wider interval is used instead of the backtest winner.", icon="⚠️")

    left, right = st.columns(2)
    with left:
        st.subheader("Model leaderboard (backtest)")
        bt = pd.DataFrame(f["backtest"]).rename(columns={"model": "Model", "mae": "MAE", "smape_pct": "sMAPE %", "n_points": "Points", "selected": "Chosen"})
        st.dataframe(bt, hide_index=True, width="stretch")
        st.caption("Rolling-origin backtests over the last 16 weeks (4-week horizon). The lowest-MAE model is used automatically.")
    with right:
        st.subheader("What drives this forecast?")
        if f["drivers"]:
            d = pd.DataFrame(f["drivers"])
            fig = px.bar(d.sort_values("share_pct"), x="share_pct", y="driver", orientation="h", height=250,
                         labels={"share_pct": "Share of importance (%)", "driver": ""})
            fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
            st.plotly_chart(fig, width="stretch")
            st.caption("Permutation importance of a gradient-boosting model on recent data (explainability).")
        else:
            st.info("Driver analysis needs at least 90 weeks of history.")
    st.caption(f["interval_note"] + " Forecasts are estimates for planning, not guarantees. Sudden outbreaks can break trained patterns.")
