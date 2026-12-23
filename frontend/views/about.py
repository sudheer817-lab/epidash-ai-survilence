import pandas as pd
import streamlit as st

# "Y" = described in the sources reviewed; "-" = not described there (not proof of absence).
MATRIX = [
    ("Open-source monitoring of news / web signals", "Y", "Y", "Y", "Y", "Y", "Y (X)", "-", "Partial (manual/API)"),
    ("LLM / AI-generated reports", "-", "-", "Y (AI)", "Y", "Y", "-", "-", "Y (grounded)"),
    ("Statistical anomaly detection on case counts", "-", "-", "-", "-", "-", "Y", "-", "Y (3 detectors)"),
    ("Explainable alerts (which detector, why)", "-", "-", "-", "Partial", "-", "-", "-", "Y"),
    ("Case forecasting with backtests and model selection", "-", "-", "-", "-", "-", "-", "-", "Y"),
    ("Spatial hotspot statistics (Gi*, Moran's I)", "-", "-", "-", "-", "-", "-", "-", "Y"),
    ("Automated source-credibility scoring", "-", "-", "-", "Expert vetting", "-", "-", "-", "Y"),
    ("Forecast-driven hospital bed / ICU planning", "-", "-", "-", "-", "-", "-", "-", "Y"),
    ("What-if scenario simulator (SEIR)", "-", "-", "Separate prototype", "-", "-", "-", "-", "Y"),
    ("Hindi / Telugu interface and alerts", "-", "-", "-", "-", "Hindi app", "-", "-", "Y"),
    ("Bring-your-own CSV data with validation", "-", "-", "-", "-", "-", "-", "-", "Y"),
    ("Open-source code", "-", "-", "-", "Y", "Y (observatory)", "Y", "-", "Y"),
]
COLS = ["Feature", "HealthMap", "BlueDot", "WHO EIOS", "BEACON", "EPIWATCH", "epitweetr", "IHIP", "EPIDASH"]


def render(ctx):
    st.title("About EPIDASH")
    st.write("EPIDASH is an AI-powered epidemiological surveillance, prediction and analytics system. It monitors disease counts, "
             "detects unusual rises, forecasts the coming weeks, maps hotspots, plans hospital capacity, simulates interventions "
             "and answers questions through a grounded assistant.")

    st.subheader("Architecture")
    st.code("""Streamlit dashboard (Plotly + Leaflet)  ->  FastAPI backend  ->  services  ->  SQLite
                                                  |-- surveillance (EARS-C2, seasonal, CUSUM)
                                                  |-- forecasting (baselines, Ridge, GBM, ensemble, backtests)
                                                  |-- spatial (Gi*, Moran's I)    |-- risk (explainable score)
                                                  |-- resources (beds / ICU)      |-- simulator (SEIR)
                                                  |-- signals (credibility)       |-- assistant (grounded; optional Claude)
""", language="text")

    st.subheader("What is new compared with earlier systems")
    st.dataframe(pd.DataFrame(MATRIX, columns=COLS), hide_index=True, width="stretch")
    st.caption("Systems compared: HealthMap (Boston Children's), BlueDot, WHO EIOS, BEACON (Boston University), EPIWATCH (UNSW), "
               "epitweetr (ECDC), IHIP (India). 'Y' = described in the sources reviewed; '-' = not described there, which is not proof it is absent. "
               "EPIDASH does not crawl the web: signals are entered manually, by API, or via the seeded demo.")

    st.subheader("Research gaps addressed")
    st.markdown("""
- **Cross-source correlation** (2025 base paper): signals are checked against case data and against each other.
- **Misinformation filtering** (2025 base paper): credibility scoring and rumour flags.
- **Detection plus response** (2025 base paper): alerts, forecasts and hospital capacity in one workflow.
- **Explainability** (2025 base paper): detector evidence on alerts, forecast drivers, risk-score components.
- **Reduced hallucination** (2026 ARIES paper): the assistant answers only from computed facts and cites them.
- **Human in the loop** (both papers): alerts are acknowledged by an analyst; recommendations are generic and advisory.
- **Quantified evaluation** (missing in ARIES): forecasts report backtest errors and skill versus a naive baseline.
""")
    st.subheader("Important limitations")
    st.markdown("""
- Demo data is **synthetic**. Population and coordinates are approximate. Disease parameters (admission rates, R0, stay length) are illustrative placeholders.
- Detection thresholds and risk weights are reasonable defaults, not clinically validated; tune them on real data.
- SEIR is a reasonable approximation only for directly transmitted diseases.
- Hindi and Telugu strings are machine-written; have a native speaker review them.
- EPIDASH is decision support, not a substitute for public-health judgement or medical advice.
""")
