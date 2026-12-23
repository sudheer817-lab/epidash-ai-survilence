import plotly.graph_objects as go
import streamlit as st

import api
import ui


def render(ctx):
    meta, disease = ctx["meta"], ctx["disease"]
    st.title(f"Scenario simulator: {disease}")
    st.caption("What-if analysis with an SEIR model: compare doing nothing with vaccination and contact-reduction measures.")
    ui.demo_banner(meta)
    region, label = ui.region_picker(meta, "sim")
    info = meta["disease_info"][disease]
    c1, c2, c3 = st.columns(3)
    vacc = c1.slider("Vaccination coverage", 0, 100, 0, 5, format="%d%%", key="sim_vacc") / 100
    eff = c1.slider("Vaccine efficacy", 10, 100, 80, 5, format="%d%%", key="sim_eff") / 100
    red = c2.slider("Contact reduction", 0, 90, 0, 5, format="%d%%", key="sim_red") / 100
    start = c2.slider("Intervention starts on day", 0, 120, 14, key="sim_start")
    r0 = c3.slider("R0 (basic reproduction number)", 0.8, 6.0, float(info["R0"]), 0.1, key=f"sim_r0_{disease}")
    days = c3.slider("Horizon (days)", 60, 365, 180, 10, key="sim_days")
    res = api.post("/simulate", json={"disease": disease, "district_id": region, "days": days, "vaccinated": vacc, "efficacy": eff,
                                       "contact_reduction": red, "intervention_start_day": start, "R0": r0})
    cmp_ = res["comparison"]
    st.warning(res["note"], icon="⚠️") if info["mode"] != "Respiratory" else st.caption(res["note"])

    base, scen = res["baseline"], res["scenario"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=base["day"], y=base["I"], name="No intervention", line=dict(color="#B71C1C", width=3)))
    fig.add_trace(go.Scatter(x=scen["day"], y=scen["I"], name="With intervention", line=dict(color="#2E7D32", width=3)))
    if red > 0:
        fig.add_vline(x=start, line_dash="dot", line_color="#7A8CA5", annotation_text="intervention starts")
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10), title=f"Infectious people over time in {label}",
                      xaxis_title="Day", yaxis_title="Infectious", legend=dict(orientation="h", y=-0.2), hovermode="x unified")
    st.plotly_chart(fig, width="stretch")

    m = st.columns(4)
    m[0].metric("Infections averted", f"{cmp_['infections_averted']:,.0f}", f"{cmp_['infections_averted_pct']:.0f}%", delta_color="normal")
    m[1].metric("Peak reduction", f"{cmp_['peak_reduction_pct']:.0f}%")
    m[2].metric("Peak delay", "no epidemic" if cmp_["peak_delay_days"] is None else f"{cmp_['peak_delay_days']:+d} days")
    m[3].metric("Herd-immunity threshold", f"{cmp_['herd_immunity_threshold_pct']:.0f}%", help="1 - 1/R0")
    b, s = base["metrics"], scen["metrics"]
    st.table({"": ["Peak infectious", "Peak day", "Total infections", "Attack rate %"],
              "No intervention": [f"{b['peak_infectious']:,.0f}", str(b["peak_day"]), f"{b['total_infections']:,.0f}", f"{b['attack_rate_pct']:.1f}"],
              "With intervention": [f"{s['peak_infectious']:,.0f}", str(s["peak_day"]), f"{s['total_infections']:,.0f}", f"{s['attack_rate_pct']:.1f}"]})
