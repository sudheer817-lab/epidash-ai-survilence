"""Forecast-driven hospital resource planner (beds and ICU).

Links forecasted case counts to expected admissions and bed occupancy so
surveillance feeds directly into capacity planning. All rates and capacities are
ASSUMPTIONS that can be overridden per request - replace them with local data.
"""
import numpy as np

from .. import store
from ..diseases import DISEASES
from . import forecasting

DEFAULT_BEDS_PER_1000_AVAILABLE = 0.015  # beds realistically dedicated / surge-available for this disease
DEFAULT_ICU_PER_1000_AVAILABLE = 0.002
DEFAULT_REPORTING_RATE = 0.25            # share of true clinical cases that appear in notified counts


def _occupancy(cases_weekly, rate, los):
    """Average occupied beds ~ weekly admissions x length-of-stay / 7."""
    return np.asarray(cases_weekly, float) * rate * los / 7.0


def plan_for_series(disease, pop_k, pred, lo, hi, beds_per_1000, icu_per_1000, hosp=None, los=None, icu=None,
                    icu_los=None, reporting_rate=DEFAULT_REPORTING_RATE):
    cfg = DISEASES[disease]
    hosp = cfg["hosp"] if hosp is None else hosp
    los = cfg["los"] if los is None else los
    icu = cfg["icu"] if icu is None else icu
    icu_los = cfg["icu_los"] if icu_los is None else icu_los
    scale = 1.0 / max(reporting_rate, 0.01)
    pred, lo, hi = np.asarray(pred, float) * scale, np.asarray(lo, float) * scale, np.asarray(hi, float) * scale
    beds_cap = pop_k * beds_per_1000
    icu_cap = pop_k * icu_per_1000
    occ = _occupancy(pred, hosp, los)
    occ_hi = _occupancy(hi, hosp, los)
    occ_lo = _occupancy(lo, hosp, los)
    icu_occ = _occupancy(pred, hosp * icu, icu_los)
    weeks = []
    for i in range(len(pred)):
        weeks.append({
            "week": i + 1, "bed_demand": round(float(occ[i]), 1), "bed_demand_low": round(float(occ_lo[i]), 1),
            "bed_demand_high": round(float(occ_hi[i]), 1), "icu_demand": round(float(icu_occ[i]), 1),
            "bed_utilisation_pct": round(float(100 * occ[i] / max(beds_cap, 1e-9)), 1),
            "icu_utilisation_pct": round(float(100 * icu_occ[i] / max(icu_cap, 1e-9)), 1),
        })
    peak = int(np.argmax(occ_hi))
    status = "OK"
    util = max(w["bed_utilisation_pct"] for w in weeks)
    util_hi = 100 * float(occ_hi.max()) / max(beds_cap, 1e-9)
    if util >= 100:
        status = "Over capacity"
    elif util_hi >= 100 or util >= 80:
        status = "At risk"
    return {
        "bed_capacity_available": round(beds_cap, 1), "icu_capacity_available": round(icu_cap, 1),
        "peak_week": peak + 1, "peak_bed_demand": round(float(occ.max()), 1),
        "peak_bed_demand_high": round(float(occ_hi.max()), 1),
        "bed_gap_at_peak": round(float(occ.max() - beds_cap), 1),
        "peak_icu_demand": round(float(icu_occ.max()), 1), "status": status, "weeks": weeks,
    }


def plan(disease, region="ALL", horizon=4, beds_per_1000=DEFAULT_BEDS_PER_1000_AVAILABLE,
         icu_per_1000=DEFAULT_ICU_PER_1000_AVAILABLE, reporting_rate=DEFAULT_REPORTING_RATE, **overrides):
    f = forecasting.forecast(disease, region, horizon, False)
    pred = [x["predicted"] for x in f["forecast"]]
    lo = [x["lower"] for x in f["forecast"]]
    hi = [x["upper"] for x in f["forecast"]]
    p = plan_for_series(disease, f["population_k"], pred, lo, hi, beds_per_1000, icu_per_1000,
                        reporting_rate=reporting_rate, **overrides)
    p.update({"disease": disease, "region": f["region"], "model": f["model"],
              "forecast": f["forecast"],
              "assumptions": {**{k: DISEASES[disease][k] for k in ("hosp", "los", "icu", "icu_los")},
                              "beds_per_1000_available": beds_per_1000, "icu_per_1000_available": icu_per_1000,
                              "reporting_rate": reporting_rate,
                              "note": "Illustrative assumptions. Replace with local admission rates and capacity."}})
    return p


@store.memo
def plan_all(disease, horizon=4, beds_per_1000=DEFAULT_BEDS_PER_1000_AVAILABLE, icu_per_1000=DEFAULT_ICU_PER_1000_AVAILABLE,
             reporting_rate=DEFAULT_REPORTING_RATE):
    """Ridge-based quick plan for every district, ranked by stress."""
    m = store.matrix(disease)
    dist = store.load_districts().set_index("id")
    dates = list(m.index)
    rows = []
    for did in m.columns:
        y = m[did].to_numpy(float)
        pred = forecasting.quick_forecast(y, dates, horizon)
        sig = max(float(np.std(np.diff(np.log1p(y[-13:])))), 0.15)
        hi = np.expm1(np.log1p(pred) + 1.2816 * sig * (1 + 0.25 * np.arange(horizon)))
        lo = np.maximum(np.expm1(np.log1p(pred) - 1.2816 * sig * (1 + 0.25 * np.arange(horizon))), 0)
        p = plan_for_series(disease, float(dist.loc[did, "pop_k"]), pred, lo, hi, beds_per_1000, icu_per_1000,
                            reporting_rate=reporting_rate)
        rows.append({"district_id": did, "district": dist.loc[did, "name"], "state": dist.loc[did, "state"],
                     "lat": float(dist.loc[did, "lat"]), "lon": float(dist.loc[did, "lon"]),
                     **{k: p[k] for k in ("bed_capacity_available", "peak_week", "peak_bed_demand", "peak_bed_demand_high",
                                           "bed_gap_at_peak", "peak_icu_demand", "status")},
                     "peak_utilisation_pct": round(100 * p["peak_bed_demand"] / max(p["bed_capacity_available"], 1e-9), 1)})
    rows.sort(key=lambda r: -r["peak_utilisation_pct"])
    return rows
