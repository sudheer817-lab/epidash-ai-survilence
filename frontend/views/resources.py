import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import api
import ui

STATUS_COLOR = {"OK": "#2E7D32", "At risk": "#E65100", "Over capacity": "#B71C1C"}


def render(ctx):
    meta, disease = ctx["meta"], ctx["disease"]
    st.title(f"Resource planner: {disease}")
    st.caption("Turns the case forecast into expected admissions and bed demand, then compares it with available capacity.")
    ui.demo_banner(meta)
    with st.expander("Assumptions (illustrative defaults: replace with local data)", expanded=False):
        a1, a2, a3 = st.columns(3)
        beds = a1.number_input("Available beds per 1,000 people", 0.001, 5.0, 0.015, 0.005, format="%.3f", key="rs_beds")
        icu = a2.number_input("Available ICU beds per 1,000", 0.0001, 1.0, 0.002, 0.001, format="%.4f", key="rs_icu")
        rep = a3.slider("Reporting rate (share of true cases that are notified)", 0.05, 1.0, 0.25, 0.05, key="rs_rep")
    horizon = st.slider("Horizon (weeks)", 1, 8, 4, key="rs_h")
    tab1, tab2 = st.tabs(["One region", "All districts ranked"])

    with tab1:
        region, label = ui.region_picker(meta, "rs")
        p = api.get("/resources", disease=disease, region=region, horizon=horizon, beds_per_1000=beds, icu_per_1000=icu, reporting_rate=rep)
        c = st.columns(4)
        c[0].metric("Status", p["status"])
        c[1].metric("Peak bed demand", f"{p['peak_bed_demand']:.0f}", help=f"High case: {p['peak_bed_demand_high']:.0f}")
        c[2].metric("Available beds", f"{p['bed_capacity_available']:.0f}")
        c[3].metric("Gap at peak", f"{p['bed_gap_at_peak']:+.0f}", help="Negative means spare capacity.")
        w = pd.DataFrame(p["weeks"])
        fig = go.Figure()
        fig.add_trace(go.Bar(x=w["week"], y=w["bed_demand"], name="Expected bed demand", marker_color=ui.ACCENT,
                             error_y=dict(type="data", symmetric=False, array=w["bed_demand_high"] - w["bed_demand"],
                                          arrayminus=w["bed_demand"] - w["bed_demand_low"])))
        fig.add_hline(y=p["bed_capacity_available"], line_dash="dash", line_color="#B71C1C", annotation_text="available beds")
        fig.update_layout(height=360, xaxis_title="Weeks ahead", yaxis_title="Occupied beds", margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, width="stretch")
        st.dataframe(w.rename(columns={"week": "Week", "bed_demand": "Bed demand", "bed_demand_low": "Low", "bed_demand_high": "High",
                                       "icu_demand": "ICU demand", "bed_utilisation_pct": "Bed util %", "icu_utilisation_pct": "ICU util %"}),
                     hide_index=True, width="stretch")
        a = p["assumptions"]
        st.caption(f"Admission rate {a['hosp'] * 100:.0f}%, mean stay {a['los']} days, ICU share {a['icu'] * 100:.0f}%. {a['note']}")

    with tab2:
        res = api.get("/resources", disease=disease, region="ALL_DISTRICTS", horizon=horizon, beds_per_1000=beds, icu_per_1000=icu, reporting_rate=rep)
        df = pd.DataFrame(res["districts"])
        fig = px.bar(df.head(15).iloc[::-1], x="peak_utilisation_pct", y="district", orientation="h", color="status", height=450,
                     color_discrete_map=STATUS_COLOR, labels={"peak_utilisation_pct": "Peak bed utilisation (%)", "district": ""})
        fig.add_vline(x=100, line_dash="dash", line_color="#B71C1C")
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, width="stretch")
        st.dataframe(df[["district", "state", "status", "peak_utilisation_pct", "peak_bed_demand", "bed_capacity_available", "peak_icu_demand", "peak_week"]],
                     hide_index=True, width="stretch")
        st.caption("Quick Ridge-based forecast per district; use the One region tab for the fully backtested forecast.")
