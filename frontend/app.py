"""EPIDASH Streamlit app. Run: streamlit run app.py"""
import sys
from pathlib import Path
from typing import cast

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

st.set_page_config(page_title="EPIDASH", page_icon="🦠", layout="wide")

import api  # noqa: E402
import i18n  # noqa: E402
from views import (about, assistant, data_page, forecast, hotspots, map_view, overview, reports,  # noqa: E402
                   resources, signals, simulator, trends)

PAGES = {
    "overview": overview.render, "map": map_view.render, "trends": trends.render, "forecast": forecast.render,
    "hotspots": hotspots.render, "simulator": simulator.render, "resources": resources.render, "signals": signals.render,
    "assistant": assistant.render, "reports": reports.render, "data": data_page.render, "about": about.render,
}

with st.sidebar:
    st.markdown("## 🦠 EPIDASH")
    lang = st.selectbox("Language / भाषा / భాష", list(i18n.LANGS), format_func=lambda code: str(i18n.LANGS.get(code, code)), key="lang")
    page = st.radio(i18n.t("page", lang), i18n.NAV, format_func=lambda k: i18n.t(f"nav_{k}", lang), key="page")

try:
    meta = cast(dict[str, object], api.get("/meta"))
except api.ApiError as e:
    st.error(str(e))
    st.stop()

with st.sidebar:
    diseases = cast(list[str], meta["diseases"])
    disease = st.selectbox(i18n.t("disease", lang), diseases, key="disease")
    st.caption(f"Data: {meta['data_source']} | latest week {meta['latest_week']}")
    if st.button("Refresh data", key="refresh"):
        api.clear()
        st.rerun()

try:
    PAGES[page]({"meta": meta, "disease": disease, "lang": lang})
except api.ApiError as e:
    st.error(f"API error: {e}")
