import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import api
import ui


def render(ctx):
    meta, disease = ctx["meta"], ctx["disease"]
    st.title(f"Hotspots and risk: {disease}")
    ui.demo_banner(meta)
    tab1, tab2 = st.tabs(["Spatial hotspots (Getis-Ord Gi*)", "District risk ranking"])

    with tab1:
        k = st.slider("Neighbours per district (k)", 3, 8, 5, key="hs_k")
        h = api.get("/hotspots", disease=disease, k=k)
        c = st.columns(3)
        c[0].metric("Moran's I", h["moran_i"], help="Global spatial autocorrelation of 2-week incidence. Above 0 means similar values cluster.")
        c[1].metric("p-value", h["moran_p"], "clustered" if h["clustered"] else "no clear clustering", delta_color="off")
        c[2].metric("Hotspots (95%+)", sum(d["gi_z"] >= 1.96 for d in h["districts"]))
        df = pd.DataFrame(h["districts"])
        df["size"] = df["incidence_2wk_per_100k"] + 1
        fig = px.scatter_map(df, lat="lat", lon="lon", size="size", color="gi_z", size_max=30, height=520,
                             color_continuous_scale="RdBu_r", range_color=[-4, 4], zoom=3.8, center={"lat": 22.5, "lon": 79.0},
                             hover_name="district", hover_data={"status": True, "trend": True, "gi_z": True, "lat": False, "lon": False, "size": False},
                             map_style="open-street-map")
        fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), coloraxis_colorbar=dict(title="Gi* z"))
        st.plotly_chart(fig, width="stretch")
        st.caption("Red = statistically significant high-incidence cluster (z of 1.96 or more is the 95% level); blue = cold spot. "
                   "'New hotspot' means the district was not a hotspot four weeks earlier.")
        show = df[df["gi_z"] >= 1.0][["district", "state", "incidence_2wk_per_100k", "gi_z", "status", "trend"]]
        st.dataframe(show.rename(columns={"incidence_2wk_per_100k": "2-wk incidence /100k", "gi_z": "Gi* z"}), hide_index=True, width="stretch")

    with tab2:
        r = api.get("/risk", disease=disease)
        df = pd.DataFrame(r["districts"])
        top = df.head(15)
        comp = pd.DataFrame(list(top["components"]))
        comp["district"] = top["district"].values
        long = comp.melt(id_vars="district", var_name="Component", value_name="Points")
        fig = px.bar(long, y="district", x="Points", color="Component", orientation="h", height=520,
                     category_orders={"district": list(top["district"])[::-1]},
                     color_discrete_sequence=["#1F3A5F", "#E65100", "#B71C1C", "#7A8CA5"])
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=-0.15))
        st.plotly_chart(fig, width="stretch")
        st.caption("Risk score (0-100) = incidence rank 25% + 2-week growth 25% + anomaly strength 30% + 4-week trend projection 20%. "
                   "Bars show how much each component contributes, so the score is explainable.")
        st.dataframe(df[["district", "state", "risk_score", "category", "weekly_incidence_per_100k", "growth_2wk_pct", "cases_last_week", "alert_severity"]],
                     hide_index=True, width="stretch")
