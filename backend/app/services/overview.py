"""Headline numbers, time series and map layers."""
import numpy as np

from .. import store
from . import risk, surveillance


def _pct(a, b):
    return round(100.0 * (a - b) / b, 1) if b else None


@store.memo
def summary() -> dict:
    wk = store.week_index()
    alerts = surveillance.compute_alerts()
    rows = []
    for dis in store.diseases():
        s, pop, _ = store.series(dis, "ALL")
        d, _, _ = store.series(dis, "ALL", "deaths")
        last, prev = float(s.iloc[-1]), float(s.iloc[-2])
        al = [a for a in alerts if a["disease"] == dis]
        rows.append({
            "disease": dis, "cases_last_week": int(last), "cases_prev_week": int(prev), "wow_change_pct": _pct(last, prev),
            "avg_last_4wk": round(float(s.iloc[-4:].mean()), 1), "deaths_last_week": int(d.iloc[-1]),
            "incidence_per_100k": round(last / (pop / 100.0), 2),
            "alerts": len(al), "critical": sum(a["severity"] == "Critical" for a in al),
            "high": sum(a["severity"] == "High" for a in al),
        })
    total_last = sum(r["cases_last_week"] for r in rows)
    total_prev = sum(r["cases_prev_week"] for r in rows)
    top = None
    best = (-1, None)
    for dis in store.diseases():
        r = risk.risk_table(dis)[0]
        if r["risk_score"] > best[0]:
            best = (r["risk_score"], {**r, "disease": dis})
    top = best[1]
    return {
        "latest_week": str(wk[-1].date()), "first_week": str(wk[0].date()), "weeks": len(wk),
        "data_source": store.get_meta("data_source", "unknown"),
        "total_cases_last_week": total_last, "total_wow_change_pct": _pct(total_last, total_prev),
        "active_alerts": len(alerts), "critical_alerts": sum(a["severity"] == "Critical" for a in alerts),
        "districts_with_alerts": len({a["district_id"] for a in alerts}),
        "top_risk": top, "diseases": rows,
    }


def timeseries(disease: str, region: str = "ALL", years_back: int = 3) -> dict:
    s, pop, label = store.series(disease, region)
    d, _, _ = store.series(disease, region, "deaths")
    return {
        "disease": disease, "region": label, "population_k": pop,
        "points": [{"week_start": str(i.date()), "cases": int(v), "deaths": int(d.loc[i]),
                    "incidence_per_100k": round(float(v) / (pop / 100.0), 3)} for i, v in s.items()],
    }


def map_layer(disease: str, week: str | None = None) -> dict:
    m = store.matrix(disease)
    dist = store.load_districts().set_index("id")
    idx = len(m) - 1
    if week:
        import pandas as pd
        w = pd.Timestamp(week)
        idx = int(np.searchsorted(m.index.values, np.datetime64(w)))
        idx = min(max(idx, 0), len(m) - 1)
    rk = {r["district_id"]: r for r in risk.risk_table(disease)}
    al = {a["district_id"]: a for a in surveillance.compute_alerts() if a["disease"] == disease}
    rows = []
    for did in m.columns:
        cases = float(m.iloc[idx][did])
        d = dist.loc[did]
        rows.append({
            "district_id": did, "district": d["name"], "state": d["state"], "lat": float(d["lat"]), "lon": float(d["lon"]),
            "cases": int(cases), "incidence_per_100k": round(cases / (d["pop_k"] / 100.0), 2),
            "population_k": float(d["pop_k"]),
            "risk_score": rk[did]["risk_score"] if idx == len(m) - 1 else None,
            "alert_severity": al[did]["severity"] if (did in al and idx == len(m) - 1) else None,
        })
    return {"disease": disease, "week_start": str(m.index[idx].date()), "districts": rows,
            "weeks": [str(w.date()) for w in m.index[-104:]]}
