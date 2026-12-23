import pandas as pd
import plotly.express as px
import streamlit as st

import api
import ui
from i18n import t


def render(ctx):
    lang, meta, disease = ctx["lang"], ctx["meta"], ctx["disease"]
    s = api.get("/summary")
    st.title("EPIDASH")
    st.caption("AI-Powered Epidemiological Disease Surveillance, Prediction and Analytics System  |  "
               f"Latest week starting {s['latest_week']}")
    ui.demo_banner(meta)

    c = st.columns(5)
    c[0].metric(t("cases_last_week", lang), f"{s['total_cases_last_week']:,}",
                None if s["total_wow_change_pct"] is None else f"{s['total_wow_change_pct']:+.1f}% WoW", delta_color="inverse")
    c[1].metric(t("active_alerts", lang), s["active_alerts"])
    c[2].metric(t("critical_alerts", lang), s["critical_alerts"])
    c[3].metric("Districts with alerts", s["districts_with_alerts"])
    tr = s["top_risk"]
    c[4].metric(f"{t('highest_risk', lang)} ({tr['disease']})", tr["district"], help=f"Composite risk score {tr['risk_score']:.0f} / 100")

    st.subheader(t("alerts", lang))
    alerts = api.get("/alerts", lang=lang)
    f1, f2 = st.columns(2)
    sev = f1.multiselect("Severity", ["Critical", "High", "Medium", "Low"], default=["Critical", "High", "Medium", "Low"], key="ov_sev")
    dis = f2.multiselect(t("disease", lang), meta["diseases"], default=meta["diseases"], key="ov_dis")
    shown = [a for a in alerts if a["severity"] in sev and a["disease"] in dis]
    if not shown:
        st.success("No alerts match the filters.")
    else:
        st.dataframe(ui.severity_df(shown), hide_index=True, width="stretch")
        st.caption("Each alert is explained below: which detectors fired and why. Acknowledge alerts you have reviewed.")
        for a in shown[:8]:
            icon = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🔵"}[a["severity"]]
            with st.expander(f"{icon} {a['severity_label']} - {a['disease']} - {a['district']} ({a['ratio']}x expected)"):
                st.write(a["message"])
                e1, e2, e3 = st.columns(3)
                e1.metric("EARS-C2 z-score", "n/a" if a["z_ears"] is None else f"{a['z_ears']:.1f}")
                e2.metric("Seasonal z-score", "n/a" if a["z_seasonal"] is None else f"{a['z_seasonal']:.1f}")
                e3.metric("CUSUM", "n/a" if a["cusum"] is None else f"{a['cusum']:.1f}")
                st.write("**Why it fired:** " + (", ".join(a["why"]) or "-"))
                if a["acknowledged"]:
                    st.caption(f"Acknowledged {a['ack']['ts']}")
                elif st.button("Acknowledge", key=f"ack_{a['id']}"):
                    try:
                        api.post(f"/alerts/{a['id']}/ack", json={"note": "Reviewed in dashboard"})
                        api.clear()
                        st.rerun()
                    except api.ApiError as e:
                        st.error(str(e))

    st.subheader("Diseases at a glance")
    df = pd.DataFrame(s["diseases"])
    left, right = st.columns([3, 2])
    with left:
        st.dataframe(df.rename(columns={"disease": "Disease", "cases_last_week": "Cases (last wk)", "wow_change_pct": "WoW %",
                                        "avg_last_4wk": "4-wk avg", "deaths_last_week": "Deaths", "incidence_per_100k": "Per 100k",
                                        "alerts": "Alerts", "critical": "Critical", "high": "High"})
                     .drop(columns=["cases_prev_week"]), hide_index=True, width="stretch")
    with right:
        fig = px.bar(df, x="disease", y="cases_last_week", color="alerts", color_continuous_scale="OrRd", height=280,
                     labels={"cases_last_week": "Cases last week", "disease": ""})
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, width="stretch")

    st.subheader(f"National trend: {disease}")
    det = api.get("/detection", disease=disease, region="ALL", weeks=104)
    st.plotly_chart(ui.detection_chart(det), width="stretch")
