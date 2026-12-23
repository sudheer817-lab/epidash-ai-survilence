"""Composite, explainable district risk score (0-100)."""
import numpy as np

from .. import store
from . import surveillance

WEIGHTS = {"incidence": 0.25, "growth": 0.25, "anomaly": 0.30, "projection": 0.20}


def _category(score: float) -> str:
    return "Low" if score < 25 else "Moderate" if score < 50 else "High" if score < 75 else "Very high"


@store.memo
def risk_table(disease: str) -> list:
    m = store.matrix(disease)
    dist = store.load_districts().set_index("id").loc[m.columns]
    pop_units = dist["pop_k"].to_numpy(float) / 100.0
    last2 = m.iloc[-2:].sum().to_numpy(float)
    prev2 = m.iloc[-4:-2].sum().to_numpy(float)
    inc = last2 / pop_units / 2.0  # weekly incidence per 100k
    pct = inc.argsort().argsort() / max(len(inc) - 1, 1)  # percentile rank 0..1
    growth = np.log((last2 + 1) / (prev2 + 1))
    alerts = {a["district_id"]: a for a in surveillance.compute_alerts() if a["disease"] == disease}
    rows = []
    t = len(m) - 1
    for i, did in enumerate(m.columns):
        y = m[did].to_numpy(float)
        ev = surveillance.evaluate(y, t)
        zs = [z for z in (ev["z_ears"], ev["z_seasonal"]) if z is not None]
        zmax = max(zs + [0.0])
        ly = np.log1p(y[-6:])
        slope = float(np.polyfit(np.arange(6), ly, 1)[0])
        proj = slope * 4.0
        comp = {
            "incidence": float(pct[i]),
            "growth": float(np.clip(growth[i] / np.log(2), 0, 1)),
            "anomaly": float(np.clip(zmax / 8.0, 0, 1)),
            "projection": float(np.clip(proj / np.log(3), 0, 1)),
        }
        score = 100 * sum(WEIGHTS[k] * v for k, v in comp.items())
        rows.append({
            "district_id": did, "district": dist.loc[did, "name"], "state": dist.loc[did, "state"],
            "lat": float(dist.loc[did, "lat"]), "lon": float(dist.loc[did, "lon"]),
            "weekly_incidence_per_100k": round(float(inc[i]), 2), "cases_last_week": int(y[-1]),
            "growth_2wk_pct": round(float((np.exp(growth[i]) - 1) * 100), 1),
            "risk_score": round(score, 1), "category": _category(score),
            "has_alert": did in alerts, "alert_severity": alerts[did]["severity"] if did in alerts else None,
            "components": {k: round(100 * WEIGHTS[k] * v, 1) for k, v in comp.items()},
        })
    rows.sort(key=lambda r: -r["risk_score"])
    return rows
