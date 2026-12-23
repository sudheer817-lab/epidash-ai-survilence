import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import api
import ui


def render(ctx):
    meta, disease = ctx["meta"], ctx["disease"]
    st.title(f"Trends and anomaly detection: {disease}")
    ui.demo_banner(meta)
    region, label = ui.region_picker(meta, "tr")
    weeks = st.slider("History (weeks)", 26, 200, 104, key="tr_weeks")
    det = api.get("/detection", disease=disease, region=region, weeks=weeks)
    st.plotly_chart(ui.detection_chart(det, f"{disease} in {label}"), width="stretch")

    last = det["latest"]
    st.subheader("Why is (or isn't) the latest week flagged?")
    c = st.columns(4)
    c[0].metric("Cases", int(last["cases"]), f"{last['ratio']:.1f}x expected", delta_color="off")
    c[1].metric("EARS-C2 z", "n/a" if last["z_ears"] is None else f"{last['z_ears']:.1f}", "fires above 3")
    c[2].metric("Seasonal z", "n/a" if last["z_seasonal"] is None else f"{last['z_seasonal']:.1f}", "fires above 3")
    c[3].metric("CUSUM", "n/a" if last["cusum"] is None else f"{last['cusum']:.1f}", "fires above 6")
    st.write(f"**Result:** {'ALERT (' + last['severity'] + ')' if last['flagged'] else 'No alert'}. "
             "An alert needs two detectors to agree, or one very strong signal (z of 4.5 or more) with at least 5 cases.")

    ts = api.get("/timeseries", disease=disease, region=region)
    df = pd.DataFrame(ts["points"])
    df["week_start"] = pd.to_datetime(df["week_start"])
    df["year"] = df["week_start"].dt.isocalendar().year.astype(int)
    df["week"] = df["week_start"].dt.isocalendar().week.astype(int)

    t1, t2, t3 = st.tabs(["Year-on-year", "Deaths and CFR", "Compare districts"])
    with t1:
        yrs = sorted(df["year"].unique())[-4:]
        fig = px.line(df[df["year"].isin(yrs)], x="week", y="cases", color="year", height=360,
                      labels={"week": "ISO week", "cases": "Weekly cases"})
        st.plotly_chart(fig, width="stretch")
    with t2:
        m = df.tail(104).copy()
        m["CFR %"] = (100 * m["deaths"] / m["cases"].clip(lower=1)).round(2)
        fig = go.Figure()
        fig.add_bar(x=m["week_start"], y=m["deaths"], name="Deaths", marker_color="#B71C1C")
        fig.add_trace(go.Scatter(x=m["week_start"], y=m["CFR %"], name="CFR %", yaxis="y2", line=dict(color=ui.ACCENT)))
        fig.update_layout(height=340, yaxis2=dict(overlaying="y", side="right", title="CFR %"), yaxis_title="Deaths",
                          margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=-0.2))
        st.plotly_chart(fig, width="stretch")
    with t3:
        names = sorted(d["name"] for d in meta["districts"])
        picks = st.multiselect("Districts", names, default=["Vijayawada", "Guntur", "Visakhapatnam"], key="tr_cmp")
        rows = []
        idmap = {d["name"]: d["id"] for d in meta["districts"]}
        for n in picks:
            p = api.get("/timeseries", disease=disease, region=idmap[n])["points"][-52:]
            rows += [{"week_start": pd.to_datetime(x["week_start"]), "district": n, "incidence_per_100k": x["incidence_per_100k"]} for x in p]
        if rows:
            st.plotly_chart(px.line(pd.DataFrame(rows), x="week_start", y="incidence_per_100k", color="district", height=360,
                                    labels={"incidence_per_100k": "Weekly incidence per 100k"}), width="stretch")
