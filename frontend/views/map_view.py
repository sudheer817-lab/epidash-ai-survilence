import pandas as pd
import plotly.express as px
import streamlit as st

import api
import ui

try:
    import folium
    from folium.plugins import HeatMap
    from streamlit_folium import st_folium
    HAS_LEAFLET = True
except Exception:  # optional dependency
    HAS_LEAFLET = False

METRICS = {"Incidence per 100k": "incidence_per_100k", "Cases": "cases", "Risk score (latest week only)": "risk_score"}


def _leaflet(df, metric_col, label, show_heat):
    m = folium.Map(location=[22.5, 79.0], zoom_start=5, tiles="OpenStreetMap")
    vals = df[metric_col].fillna(0)
    vmax = max(float(vals.max()), 1e-9)
    for _, r in df.iterrows():
        v = float(r[metric_col] or 0)
        frac = v / vmax
        color = "#B71C1C" if frac > 0.75 else "#E65100" if frac > 0.5 else "#F9A825" if frac > 0.25 else "#2E7D32"
        sev = r.get("alert_severity")
        folium.CircleMarker(
            location=[r["lat"], r["lon"]], radius=5 + 18 * frac, color=ui.SEV_COLORS.get(sev, color) if sev else color,
            weight=3 if sev else 1, fill=True, fill_color=color, fill_opacity=0.6,
            tooltip=f"{r['district']} ({r['state']}): {label} = {v:.1f}" + (f" | ALERT: {sev}" if sev else ""),
        ).add_to(m)
    if show_heat:
        HeatMap([[r["lat"], r["lon"], float(r[metric_col] or 0)] for _, r in df.iterrows()], radius=40, blur=30, min_opacity=0.25).add_to(m)
    st_folium(m, height=560, use_container_width=True, returned_objects=[])


def render(ctx):
    meta, disease = ctx["meta"], ctx["disease"]
    st.title(f"Disease map: {disease}")
    ui.demo_banner(meta)
    base = api.get("/map", disease=disease)
    c1, c2, c3 = st.columns([2, 2, 2])
    metric = c1.selectbox("Colour and size by", list(METRICS), key="map_metric")
    options = ["Plotly"] + (["Leaflet"] if HAS_LEAFLET else [])
    engine = c2.radio("Map engine", options, horizontal=True, key="map_engine")
    week = c3.select_slider("Week", options=base["weeks"], value=base["weeks"][-1], key="map_week")
    data = api.get("/map", disease=disease, week=week) if week != base["weeks"][-1] else base
    df = pd.DataFrame(data["districts"])
    col = METRICS[metric]
    if col == "risk_score" and df["risk_score"].isna().all():
        st.warning("Risk score is only available for the latest week; showing incidence instead.")
        col, metric = "incidence_per_100k", "Incidence per 100k"
    show_heat = st.checkbox("Heat layer (Leaflet)", value=False, key="map_heat", disabled=engine != "Leaflet")

    if engine == "Leaflet":
        _leaflet(df, col, metric, show_heat)
    else:
        d = df.copy()
        d["size"] = d[col].fillna(0).clip(lower=0) + 0.5
        d["alert"] = d["alert_severity"].fillna("None")
        fig = px.scatter_map(d, lat="lat", lon="lon", size="size", color=col, color_continuous_scale="YlOrRd", size_max=38,
                             hover_name="district", hover_data={"state": True, "cases": True, "incidence_per_100k": True,
                                                                  "alert": True, "lat": False, "lon": False, "size": False},
                             zoom=3.8, center={"lat": 22.5, "lon": 79.0}, height=580, map_style="open-street-map")
        fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), coloraxis_colorbar=dict(title=metric))
        st.plotly_chart(fig, width="stretch")
    st.caption(f"Week starting {data['week_start']}. Circle size and colour show {metric.lower()}; "
               "on Leaflet a coloured outline marks districts with an active alert.")
    top = df.sort_values(col, ascending=False).head(10)
    st.dataframe(top[["district", "state", "cases", "incidence_per_100k", "risk_score", "alert_severity"]]
                 .rename(columns={"alert_severity": "alert"}), hide_index=True, width="stretch")
