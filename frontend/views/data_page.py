import streamlit as st

import api
import ui


def render(ctx):
    meta = ctx["meta"]
    st.title("Data")
    c = st.columns(4)
    c[0].metric("Source", meta["data_source"])
    c[1].metric("Weeks", meta["weeks"])
    c[2].metric("Diseases", len(meta["diseases"]))
    c[3].metric("Districts", len(meta["districts"]))
    st.caption(f"Coverage: {meta['first_week']} to {meta['latest_week']} (weekly, Monday start).")
    ui.demo_banner(meta)

    st.subheader("Upload your own surveillance data")
    st.write("CSV with columns **date, district, disease, cases** and optional **deaths**. District names must match the 40 districts "
             "in the reference list; disease names must be one of: " + ", ".join(meta["diseases"]) + ".")
    tmpl = api.get("/data/template")
    st.download_button("Download CSV template", tmpl, file_name="epidash_template.csv", mime="text/csv", key="dt_tmpl")
    up = st.file_uploader("CSV file", type=["csv"], key="dt_file")
    mode = st.radio("Mode", ["merge", "replace"], horizontal=True, key="dt_mode",
                    help="merge: add/overwrite matching weeks; replace: discard existing data and use only this file.")
    if up is not None and st.button("Ingest file", key="dt_go"):
        try:
            r = api.post("/data/upload", files={"file": (up.name, up.getvalue(), "text/csv")}, params={"mode": mode})
            api.clear()
            st.success(f"Accepted {r['accepted_rows']} rows; rejected {r['rejected_rows']}.")
            if r["rejected"]:
                st.dataframe(r["rejected"], hide_index=True, width="stretch")
        except api.ApiError as e:
            st.error(str(e))

    st.subheader("Reference districts")
    st.dataframe(meta["districts"], hide_index=True, width="stretch")
    st.subheader("Admin")
    if st.button("Reset to synthetic demo data", key="dt_reset"):
        try:
            api.post("/admin/reseed")
            api.clear()
            st.success("Demo data restored.")
        except api.ApiError as e:
            st.error(str(e))
