# EPIDASH: AI-Powered Epidemiological Disease Surveillance, Prediction and Analytics System

Python project: **FastAPI** backend + **Streamlit** frontend (**Plotly** charts and **Leaflet** maps via folium).
It monitors disease counts, detects unusual rises, forecasts coming weeks, maps hotspots, plans hospital capacity,
simulates interventions and answers questions through a grounded AI assistant.

> **Demo data is synthetic.** On first start the backend generates weekly counts for 40 Indian districts and 9 diseases
> (Dengue, Malaria, Cholera, Typhoid, Influenza, COVID-19, Acute Diarrhoeal Disease, Chikungunya, Acute Encephalitis Syndrome) from 2022 to the last complete week, with a few outbreaks injected
> so the alerts have something to find. Replace it with real data on the **Data** page (CSV upload). Nothing here is
> real surveillance data; it is not for operational public-health decisions without validation.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
./run.sh                                              # Windows: run.bat
```
* Dashboard: http://localhost:8501
* API docs (Swagger): http://localhost:8000/docs

Or run the two parts yourself:
```bash
cd backend  && uvicorn app.main:app --port 8000
cd frontend && streamlit run app.py --server.port 8501
```
Docker: `docker compose up --build`.

## Configuration (environment variables, see `.env.example`)
| Variable | Purpose |
|---|---|
| `EPIDASH_API_URL` | API address used by Streamlit (default `http://localhost:8000`) |
| `EPIDASH_API_KEY` | If set, all API calls need header `X-API-Key` (the frontend sends it too) |
| `ANTHROPIC_API_KEY` | Optional. Lets the assistant phrase answers with Claude, strictly from computed facts |
| `ANTHROPIC_MODEL` | Default `claude-sonnet-5-5` |
| `EPIDASH_DATA_DIR` | Where `epidash.db` (SQLite) lives; default `backend/data` |

## Features
| Page | What it does |
|---|---|
| Overview | KPIs, active alerts with explanations, acknowledge workflow |
| Disease map | Plotly or Leaflet map of incidence, alerts and risk by district |
| Trends and detection | Time series with the three detectors' expected band and flagged weeks |
| Forecast | 4-12 week forecast, backtested model selection, 80% interval, skill vs naive, drivers |
| Hotspots and risk | Getis-Ord Gi* hotspots, Moran's I, explainable 0-100 district risk score |
| Scenario simulator | SEIR what-if: vaccination, contact reduction |
| Resource planner | Forecast cases to bed and ICU demand vs capacity per district |
| Signals and credibility | News/social signals (English, Hindi, Telugu) with credibility score and misinformation flag |
| AI assistant | Grounded Q&A with fact citations [F1]...; works offline, better with an API key |
| Situation report | One-click Markdown report |
| Data | CSV template, validation, merge or replace |
| About and novelty | Architecture and comparison with earlier systems |

Interface languages: English, Hindi, Telugu (the Hindi/Telugu strings are machine-written; have a native speaker review them before real use).

## What is new compared with earlier systems
Reviewed: HealthMap, BlueDot, WHO EIOS, BEACON, EPIWATCH, epitweetr, IHIP, ARIES. Most focus on collecting news/web signals.
EPIDASH adds, in one open-source package:
1. **Explainable multi-detector alerts** (EARS-C2, seasonal baseline, CUSUM; an alert needs agreement or a very strong single signal).
2. **Backtested forecasting with automatic model selection**, honest intervals and skill vs a naive baseline; outbreak mode.
3. **Spatial hotspot statistics** (Gi*, Moran's I with permutation p-values).
4. **Source credibility scoring** with corroboration against case data and a misinformation flag.
5. **Forecast-to-capacity planning** (beds/ICU) per district.
6. **SEIR what-if simulator** integrated with the same data.
7. **Grounded assistant**: every statement traces to a computed fact.
8. **Hindi/Telugu support** and **bring-your-own CSV** ingestion with validation.

## Method summary
* **Detection**: EARS-C2 (7-week baseline with a 2-week guard band), seasonal (+-2 weeks in previous years), CUSUM. Alert if >= 2 detectors fire, or one with z >= 4.5, and >= 5 cases. Severity from ratio to expected and z.
* **Forecast**: recent mean, damped trend, seasonal naive, ridge, gradient boosting, ensemble; rolling-origin backtest (origins 16/12/8/4 weeks back, horizon 4); lowest MAE wins; intervals from log-errors.
* **Risk score** = incidence rank 25% + growth 25% + anomaly 30% + projection 20%.
* **Resources**: beds = weekly cases / reporting rate x hospitalisation x length of stay / 7 (defaults are illustrative; set your own).
* **Signal credibility** = 50% source prior + 20% corroboration + 15% case-data support + 10% specificity + 5% recency.

## API (selected)
`GET /summary /timeseries /map /alerts /detection /forecast /risk /hotspots /resources /signals /report`,
`POST /simulate /signals /signals/preview /assistant/chat /data/upload /alerts/{id}/ack`, `GET /health`. Full list at `/docs`.

## CSV format
Columns: `week_start` (YYYY-MM-DD), `district` (name or id), `disease`, `cases` (>= 0). Download the template on the Data page or at `/data/template`.

## Tests
```bash
cd backend  && pytest -q                       # 14 API/service tests
# with the backend running on :8000:
cd frontend && pytest -q                       # Streamlit page smoke tests (skipped if API is down)
```

## Project layout
```
backend/app/        main.py (FastAPI), store.py, seed.py, geo.py, diseases.py, services/*
backend/tests/      API tests
frontend/app.py     Streamlit entry; views/*  one file per page; api.py, i18n.py, ui.py
```

## Limitations
* Synthetic demo data; district coordinates and populations are approximate.
* Map tiles come from OpenStreetMap and need internet access.
* The SEIR simulator is a simple compartmental model, not a calibrated forecast.
* Credibility scores and misinformation flags are heuristics for triage, not verdicts.
* Base papers: Kaur and Butt 2025 (Frontiers in AI, doi 10.3389/frai.2025.1645467) and ARIES 2026 (arXiv 2601.01831).

## Real data
`real_data/` holds the converters and CSVs built from public sources (EpiClim, Zenodo 14580510; covid19india, GitHub covid19india/data). Upload `real_data/epidash_real_upload_all_v2.csv` on the Data page with mode **replace**. These are historical (up to 2021-2022), sparse for the outbreak-based diseases, and not live. Typhoid and Influenza have no public district-level real data and stay empty unless you add your own.
