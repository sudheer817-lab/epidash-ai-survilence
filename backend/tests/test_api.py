import numpy as np
import pytest


def test_health_and_meta(client):
    assert client.get("/health").json()["status"] == "ok"
    m = client.get("/meta").json()
    assert len(m["districts"]) == 40 and "Dengue" in m["diseases"]
    assert m["data_source"] == "synthetic"


def test_summary_and_alerts(client):
    s = client.get("/summary").json()
    assert s["total_cases_last_week"] > 0 and s["active_alerts"] >= 3
    a = client.get("/alerts", params={"disease": "Dengue"}).json()
    assert any(x["district"] == "Vijayawada" for x in a), "injected dengue outbreak should be detected"
    first = a[0]
    assert first["why"] and first["message"]
    for lang in ("hi", "te"):
        loc = client.get("/alerts", params={"disease": "Dengue", "lang": lang}).json()
        assert loc[0]["message"] != first["message"]


def test_ack_alert(client):
    a = client.get("/alerts").json()[0]
    assert client.post(f"/alerts/{a['id']}/ack", json={"note": "checked"}).status_code == 200
    again = client.get("/alerts").json()
    assert next(x for x in again if x["id"] == a["id"])["acknowledged"]
    assert all(x["id"] != a["id"] for x in client.get("/alerts", params={"include_acknowledged": False}).json())
    assert client.post("/alerts/nope/ack", json={}).status_code == 404


def test_timeseries_map_detection(client):
    ts = client.get("/timeseries", params={"disease": "Dengue", "region": "Andhra Pradesh"}).json()
    assert ts["region"] == "Andhra Pradesh" and len(ts["points"]) > 200
    mp = client.get("/map", params={"disease": "Cholera"}).json()
    assert len(mp["districts"]) == 40
    det = client.get("/detection", params={"disease": "Dengue", "region": "d14"}).json()
    assert det["latest"]["flagged"] and det["points"][-1]["flagged"]
    assert client.get("/timeseries", params={"disease": "Nope"}).status_code == 404
    assert client.get("/timeseries", params={"disease": "Dengue", "region": "Atlantis"}).status_code == 404


def test_forecast(client):
    f = client.get("/forecast", params={"disease": "Influenza", "region": "ALL", "horizon": 4}).json()
    assert len(f["forecast"]) == 4 and f["model"]
    for p in f["forecast"]:
        assert p["lower"] <= p["predicted"] <= p["upper"]
    assert f["backtest"] and f["drivers"]
    assert client.get("/forecast", params={"disease": "Dengue", "horizon": 20}).status_code == 422


def test_outbreak_mode_forecast(client):
    f = client.get("/forecast", params={"disease": "Dengue", "region": "d14", "horizon": 4}).json()
    last = client.get("/timeseries", params={"disease": "Dengue", "region": "d14"}).json()["points"][-1]["cases"]
    assert f["outbreak_mode"] and f["forecast"][0]["predicted"] >= 0.9 * last, "growing outbreak must not be under-forecast"
    assert "widened" in f["interval_note"]


def test_risk_hotspots(client):
    r = client.get("/risk", params={"disease": "Dengue"}).json()["districts"]
    assert r[0]["risk_score"] >= r[-1]["risk_score"] and r[0]["district"] in ("Vijayawada", "Visakhapatnam", "Guntur")
    h = client.get("/hotspots", params={"disease": "Dengue"}).json()
    assert h["clustered"] and h["districts"][0]["gi_z"] > 1.96


def test_simulate(client):
    base = {"disease": "Influenza", "district_id": "d03"}
    a = client.post("/simulate", json=base).json()
    b = client.post("/simulate", json={**base, "vaccinated": 0.2, "contact_reduction": 0.1}).json()
    assert b["comparison"]["infections_averted"] > 0
    assert a["baseline"]["metrics"]["attack_rate_pct"] > 10
    s, e, i, r = (np.array(a["baseline"][k]) for k in "SEIR")
    assert np.allclose(s + e + i + r, a["population"], rtol=1e-6)
    assert client.post("/simulate", json={**base, "vaccinated": 2}).status_code == 422


def test_resources(client):
    p = client.get("/resources", params={"disease": "Dengue", "region": "d14"}).json()
    assert p["status"] in ("OK", "At risk", "Over capacity") and len(p["weeks"]) == 4
    cheap = client.get("/resources", params={"disease": "Dengue", "region": "d14", "beds_per_1000": 0.001}).json()
    assert cheap["status"] == "Over capacity"
    allr = client.get("/resources", params={"disease": "Dengue", "region": "ALL_DISTRICTS"}).json()
    assert len(allr["districts"]) == 40


def test_signals(client):
    sigs = client.get("/signals").json()
    assert len(sigs) >= 10
    mis = [s for s in sigs if s["possible_misinformation"]]
    assert mis and all(s["source_type"] in ("social", "community") for s in mis)
    gov = next(s for s in sigs if s["source_type"] == "government")
    assert gov["credibility"] > mis[0]["credibility"]
    pre = client.post("/signals/preview", json={"text": "Vizag me dengue ke cases badh rahe hain"}).json()
    assert pre["disease"] == "Dengue" and pre["district"] == "Visakhapatnam"
    new = client.post("/signals", json={"text": "Hospital reports more dengue cases in Hyderabad", "source_type": "hospital",
                                        "source_name": "Test Hospital"}).json()
    assert new["district"] == "Hyderabad" and new["credibility"] > 0.5
    assert client.post("/signals", json={"text": "some text here", "source_type": "bogus"}).status_code == 422


def test_assistant(client):
    for q, intent in [("What alerts are active for dengue?", "alerts"), ("Forecast dengue for Vijayawada", "forecast"),
                      ("Which districts have the highest cholera risk?", "risk"), ("Any influenza hotspots?", "hotspots"),
                      ("Will hospitals in Vijayawada have enough beds for dengue?", "resources"),
                      ("Which signals are credible?", "signals"), ("hello, what can you do? help", "help")]:
        r = client.post("/assistant/chat", json={"question": q}).json()
        assert r["intent"] == intent, (q, r["intent"])
        assert r["evidence"] and "[F1]" in r["answer"]
    r = client.post("/assistant/chat", json={"question": "Tell me about everything"}).json()
    assert r["mode"].startswith("offline")


def test_report(client):
    md = client.get("/report", params={"disease": "Dengue"}).text
    assert "Situation Report" in md and "SYNTHETIC" in md and "Vijayawada" in md
    assert "Situation Report" in client.get("/report").text


def test_upload_validation_and_merge(client):
    bad = client.post("/data/upload", files={"file": ("x.csv", b"a,b\n1,2\n", "text/csv")})
    assert bad.status_code == 422 and "Missing required columns" in bad.json()["detail"]
    last = client.get("/meta").json()["latest_week"]
    csv = f"date,district,disease,cases,deaths\n{last},Vijayawada,Dengue,500,2\n{last},Atlantis,Dengue,5,0\n{last},Delhi,Plague,5,0\n"
    ok = client.post("/data/upload", files={"file": ("x.csv", csv.encode(), "text/csv")}).json()
    assert ok["accepted_rows"] == 1 and ok["rejected_rows"] == 2
    ts = client.get("/timeseries", params={"disease": "Dengue", "region": "d14"}).json()["points"]
    assert ts[-1]["cases"] == 500
    assert "uploaded" in client.get("/meta").json()["data_source"]
    assert client.get("/data/template").text.startswith("date,district")


def test_reseed(client):
    assert client.post("/admin/reseed").status_code == 200
    assert client.get("/meta").json()["data_source"] == "synthetic"
