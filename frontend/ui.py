"""Shared UI helpers and charts."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

SEV_COLORS = {"Critical": "#B71C1C", "High": "#E65100", "Medium": "#F9A825", "Low": "#1E88E5", None: "#9E9E9E"}
RISK_COLORS = {"Low": "#2E7D32", "Moderate": "#F9A825", "High": "#E65100", "Very high": "#B71C1C"}
ACCENT = "#1F3A5F"


def region_picker(meta: dict, key: str, label: str = "Region"):
    """National / State / District selector -> (region code for the API, display label)."""
    level = st.radio(label, ["National", "State", "District"], horizontal=True, key=f"{key}_level")
    if level == "National":
        return "ALL", "India"
    if level == "State":
        s = st.selectbox("State", meta["states"], key=f"{key}_state")
        return s, s
    names = {d["name"]: d["id"] for d in meta["districts"]}
    n = st.selectbox("District", sorted(names), index=sorted(names).index("Vijayawada") if "Vijayawada" in names else 0, key=f"{key}_dist")
    return names[n], n


def demo_banner(meta: dict):
    if meta.get("data_source") == "synthetic":
        st.info("Demo mode: all data is synthetic (generated for demonstration). Upload real data on the Data page.", icon="ℹ️")


def detection_chart(det: dict, title: str = "") -> go.Figure:
    df = pd.DataFrame(det["points"])
    df["week_start"] = pd.to_datetime(df["week_start"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["week_start"], y=df["upper"], mode="lines", name="Alert threshold",
                             line=dict(color="#B0B7C3", dash="dash", width=1)))
    fig.add_trace(go.Scatter(x=df["week_start"], y=df["expected"], mode="lines", name="Expected",
                             line=dict(color="#7A8CA5", width=2), fill="tonexty", fillcolor="rgba(176,183,195,0.15)"))
    fig.add_trace(go.Scatter(x=df["week_start"], y=df["cases"], mode="lines+markers", name="Cases",
                             line=dict(color=ACCENT, width=2.5), marker=dict(size=4)))
    fl = df[df["flagged"]]
    if len(fl):
        fig.add_trace(go.Scatter(x=fl["week_start"], y=fl["cases"], mode="markers", name="Anomaly",
                                 marker=dict(size=12, color=[SEV_COLORS[s] for s in fl["severity"]], symbol="diamond",
                                             line=dict(color="white", width=1))))
    fig.update_layout(title=title, height=380, margin=dict(l=10, r=10, t=40, b=10), hovermode="x unified",
                      legend=dict(orientation="h", y=-0.2), yaxis_title="Weekly cases")
    return fig


def severity_df(alerts: list) -> pd.DataFrame:
    return pd.DataFrame([{
        "Severity": a["severity_label"], "Disease": a["disease"], "District": a["district"], "State": a["state"],
        "Cases": a["cases"], "Expected": a["expected"], "x Expected": a["ratio"],
        "Weeks active": a["weeks_active"], "Detectors": len(a["why"]), "Status": "Acknowledged" if a["acknowledged"] else "Open",
    } for a in alerts])
