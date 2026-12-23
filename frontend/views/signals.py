import pandas as pd
import plotly.express as px
import streamlit as st

import api
import ui


def render(ctx):
    meta, disease = ctx["meta"], ctx["disease"]
    st.title("Signals and source credibility")
    st.caption("News, bulletins and reports are scored for credibility and cross-checked against the case data, "
               "so rumours can be told apart from real signals.")
    ui.demo_banner(meta)
    sigs = api.get("/signals")
    df = pd.DataFrame(sigs)
    only = st.checkbox(f"Only {disease}", value=False, key="sg_only")
    view = df[df["disease"] == disease] if only and len(df) else df
    if len(view):
        c = st.columns(3)
        c[0].metric("Signals", len(view))
        c[1].metric("High credibility", int((view["level"] == "High").sum()))
        c[2].metric("Possible misinformation", int(view["possible_misinformation"].sum()))
        show = view[["ts", "source_type", "source_name", "disease", "district", "credibility", "level", "possible_misinformation", "text"]]
        st.dataframe(show.rename(columns={"possible_misinformation": "flag"}), hide_index=True, width="stretch",
                     column_config={"credibility": st.column_config.ProgressColumn("credibility", min_value=0, max_value=1, format="%.2f")})
        pick = st.selectbox("Explain a score", [f"#{r.id} {r.source_name}: {r.text[:70]}" for r in view.itertuples()], key="sg_pick")
        row = view[view["id"] == int(pick.split()[0][1:])].iloc[0]
        comp = pd.DataFrame({"component": list(row["components"].keys()), "points": list(row["components"].values())})
        fig = px.bar(comp, x="points", y="component", orientation="h", height=240)
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, width="stretch")
        if row["corroborating_sources"]:
            st.write("**Corroborated by:** " + ", ".join(row["corroborating_sources"]))
        if row["possible_misinformation"]:
            st.warning("Flagged: sensational wording from a low-reliability source with no corroboration and no support in the case data.")
        st.caption("Score = 50% source reliability + 20% corroboration + 15% case-data support + 10% specificity + 5% recency.")

    st.subheader("Submit a signal")
    with st.form("sg_form"):
        text = st.text_area("Report text (English, Hindi or Telugu)", "Hospital in Vijayawada reports a rise in dengue admissions this week.", key="sg_text")
        f1, f2 = st.columns(2)
        stype = f1.selectbox("Source type", meta["source_types"], index=meta["source_types"].index("news"), key="sg_type")
        sname = f2.text_input("Source name", "Local news", key="sg_name")
        c1, c2 = st.columns(2)
        prev = c1.form_submit_button("Preview extraction")
        sub = c2.form_submit_button("Add and score")
    if prev or sub:
        try:
            if prev:
                p = api.post("/signals/preview", json={"text": text})
                st.info(f"Detected disease: {p['disease'] or 'none'}; place: {p['district'] or 'none'}")
            else:
                r = api.post("/signals", json={"text": text, "source_type": stype, "source_name": sname})
                api.clear()
                st.success(f"Added. Credibility {r['credibility']} ({r['level']}). Disease: {r['disease']}, district: {r['district']}.")
                if r["possible_misinformation"]:
                    st.warning("Flagged as possible misinformation.")
        except api.ApiError as e:
            st.error(str(e))
