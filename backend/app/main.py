"""EPIDASH FastAPI application. Run: uvicorn app.main:app --reload  (docs at /docs)"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from . import config, seed, store
from .diseases import DISEASES
from .services import (assistant, forecasting, ingest, overview, report, resources, risk, signals,
                       simulator, spatial, surveillance)


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed.seed()
    yield


app = FastAPI(title="EPIDASH API", version="1.0.0", lifespan=lifespan,
              description="AI-powered epidemiological surveillance, prediction and analytics.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def auth(x_api_key: str | None = Header(default=None)):
    if config.API_KEY and x_api_key != config.API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


def _check_disease(d: str):
    if d not in store.diseases():
        raise HTTPException(404, f"Unknown disease '{d}'. Known: {store.diseases()}")
    return d


def _region(r: str):
    try:
        store.resolve_region(r)
    except KeyError as e:
        raise HTTPException(404, str(e))
    return r


class AckBody(BaseModel):
    note: str = ""


class SimBody(BaseModel):
    disease: str
    district_id: str = "ALL"
    days: int = Field(180, ge=30, le=365)
    vaccinated: float = Field(0.0, ge=0, le=1)
    efficacy: float = Field(0.8, ge=0, le=1)
    contact_reduction: float = Field(0.0, ge=0, le=0.95)
    intervention_start_day: int = Field(14, ge=0, le=365)
    R0: float | None = Field(None, gt=0, le=20)
    initial_infected: float = Field(10.0, gt=0)


class SignalBody(BaseModel):
    text: str = Field(..., min_length=5, max_length=1000)
    source_type: str = "news"
    source_name: str = "User submitted"
    disease: str | None = None
    district_id: str | None = None


class ChatBody(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    lang: str = "en"


@app.get("/health")
def health():
    return {"status": "ok", "data_version": store.version(), "llm_enabled": bool(config.ANTHROPIC_API_KEY),
            "auth_enabled": bool(config.API_KEY)}


@app.get("/meta", dependencies=[Depends(auth)])
def meta():
    wk = store.week_index()
    d = store.load_districts()
    return {"diseases": store.diseases(), "districts": d.to_dict("records"), "states": sorted(d["state"].unique()),
            "first_week": str(wk[0].date()), "latest_week": str(wk[-1].date()), "weeks": len(wk),
            "data_source": store.get_meta("data_source", "unknown"), "source_types": signals.SOURCE_TYPES,
            "disease_info": {k: {"mode": v["mode"], "R0": v["R0"]} for k, v in DISEASES.items()}}


@app.get("/summary", dependencies=[Depends(auth)])
def summary():
    return overview.summary()


@app.get("/timeseries", dependencies=[Depends(auth)])
def timeseries(disease: str, region: str = "ALL"):
    return overview.timeseries(_check_disease(disease), _region(region))


@app.get("/map", dependencies=[Depends(auth)])
def map_layer(disease: str, week: str | None = None):
    return overview.map_layer(_check_disease(disease), week)


@app.get("/alerts", dependencies=[Depends(auth)])
def alerts(disease: str | None = None, severity: str | None = None, district_id: str | None = None,
           lang: str = Query("en", pattern="^(en|hi|te)$"), include_acknowledged: bool = True):
    return surveillance.get_alerts(disease, severity, district_id, lang, include_acknowledged)


@app.post("/alerts/{alert_id}/ack", dependencies=[Depends(auth)])
def ack(alert_id: str, body: AckBody = AckBody()):
    if not surveillance.acknowledge(alert_id, body.note):
        raise HTTPException(404, "Alert not found (alerts refer to the latest week only).")
    return {"acknowledged": alert_id}


@app.get("/detection", dependencies=[Depends(auth)])
def detection(disease: str, region: str = "ALL", weeks: int = Query(52, ge=12, le=200)):
    return surveillance.detection_history(_check_disease(disease), _region(region), weeks)


@app.get("/forecast", dependencies=[Depends(auth)])
def forecast(disease: str, region: str = "ALL", horizon: int = Query(4, ge=1, le=8), explain: bool = True):
    try:
        return forecasting.forecast(_check_disease(disease), _region(region), horizon, explain)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/risk", dependencies=[Depends(auth)])
def risk_ranking(disease: str):
    return {"disease": _check_disease(disease),
            "weights": risk.WEIGHTS, "districts": risk.risk_table(disease)}


@app.get("/hotspots", dependencies=[Depends(auth)])
def hotspots(disease: str, k: int = Query(5, ge=3, le=8)):
    return spatial.hotspots(_check_disease(disease), k)


@app.post("/simulate", dependencies=[Depends(auth)])
def simulate(body: SimBody):
    _check_disease(body.disease)
    ids, pop, label = store.resolve_region(_region(body.district_id))
    res = simulator.scenario(body.disease, pop, body.days, body.vaccinated, body.efficacy, body.intervention_start_day,
                             body.contact_reduction, body.R0, None, None, body.initial_infected)
    res["region"] = label
    return res


@app.get("/resources", dependencies=[Depends(auth)])
def resource_plan(disease: str, region: str = "ALL", horizon: int = Query(4, ge=1, le=8),
                  beds_per_1000: float = Query(resources.DEFAULT_BEDS_PER_1000_AVAILABLE, gt=0),
                  icu_per_1000: float = Query(resources.DEFAULT_ICU_PER_1000_AVAILABLE, gt=0),
                  reporting_rate: float = Query(resources.DEFAULT_REPORTING_RATE, gt=0, le=1)):
    _check_disease(disease)
    if region == "ALL_DISTRICTS":
        return {"disease": disease, "districts": resources.plan_all(disease, horizon, beds_per_1000, icu_per_1000, reporting_rate)}
    try:
        return resources.plan(disease, _region(region), horizon, beds_per_1000, icu_per_1000, reporting_rate)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/signals", dependencies=[Depends(auth)])
def list_signals():
    return signals.score_all()


@app.post("/signals", dependencies=[Depends(auth)])
def create_signal(body: SignalBody):
    try:
        return signals.add_signal(body.text, body.source_type, body.source_name, body.disease, body.district_id)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/signals/preview", dependencies=[Depends(auth)])
def preview_signal(body: SignalBody):
    d, did, place = signals.extract(body.text)
    return {"disease": d, "district_id": did, "district": place}


@app.post("/assistant/chat", dependencies=[Depends(auth)])
def chat(body: ChatBody):
    return assistant.answer(body.question, body.lang if body.lang in ("en", "hi", "te") else "en")


@app.get("/report", response_class=PlainTextResponse, dependencies=[Depends(auth)])
def situation_report(disease: str | None = None, lang: str = Query("en", pattern="^(en|hi|te)$")):
    if disease:
        _check_disease(disease)
    return report.build(disease, lang)


@app.get("/data/template", response_class=PlainTextResponse)
def template():
    return ingest.TEMPLATE


@app.post("/data/upload", dependencies=[Depends(auth)])
async def upload(file: UploadFile = File(...), mode: str = "merge"):
    content = await file.read()
    if len(content) > 20_000_000:
        raise HTTPException(413, "File too large (max 20 MB)")
    try:
        return ingest.ingest(content, mode)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/admin/reseed", dependencies=[Depends(auth)])
def reseed():
    seed.seed(force=True)
    return {"status": "reseeded with synthetic demo data"}
