import streamlit as st

import api
import ui


def render(ctx):
    meta, lang = ctx["meta"], ctx["lang"]
    st.title("Situation report")
    st.caption("An automatically generated weekly report: headline numbers, alerts, hotspots, risk, forecasts, signals and generic actions.")
    ui.demo_banner(meta)
    scope = st.selectbox("Scope", ["All diseases"] + meta["diseases"], index=0, key="rp_scope")
    with st.spinner("Generating report..."):
        md = api.get("/report", disease=None if scope == "All diseases" else scope, lang=lang)
    st.markdown(md)
    st.download_button("Download report (Markdown)", md, file_name=f"epidash_report_{meta['latest_week']}.md", mime="text/markdown", key="rp_dl")
