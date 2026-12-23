"""Outbreak / anomaly detection with explainable, multi-detector alerts.

Three complementary detectors run on every weekly series:

* EARS-C2 style  - recent 7-week baseline with a 2-week guard band (sudden spikes)
* Seasonal       - same calendar weeks in previous years (+/-2 weeks), overdispersion-aware
* CUSUM          - cumulative drift on log counts (slow, sustained rises)

An alert fires when two detectors agree, or one detector is very strong. Each
alert carries the detector evidence so users can see *why* it fired.
"""
import numpy as np
import pandas as pd

from .. import store
from ..diseases import ALERT_TEMPLATES, SEVERITY_I18N, disease_name

MIN_CASES = 5  # ignore statistically meaningless tiny counts


def _ears(y: np.ndarray, t: int):
    if t < 9:
        return None
    base = y[t - 9:t - 2]
    mu = float(base.mean())
    sd = max(float(base.std(ddof=1)), 0.5 * np.sqrt(max(mu, 1.0)), 1.0)
    return mu, sd, (y[t] - mu) / sd


def _seasonal(y: np.ndarray, t: int):
    vals = []
    for k in (1, 2, 3):
        c = t - 52 * k
        if c - 2 < 0:
            break
        vals.extend(y[c - 2:c + 3])
    if len(vals) < 8:
        return None
    v = np.asarray(vals, float)
    mu = float(v.mean())
    sd = float(np.sqrt(max(v.var(ddof=1), 1.5 * mu, 1.0)))
    return mu, sd, (y[t] - mu) / sd


def _cusum(y: np.ndarray, t: int):
    if t < 30:
        return None
    lo = max(0, t - 60)
    base = np.log1p(y[lo:t - 8])
    if len(base) < 15:
        return None
    mu = float(base.mean())
    sd = max(float(base.std(ddof=1)), 0.15)
    z = (np.log1p(y[t - 7:t + 1]) - mu) / sd
    s = 0.0
    for v in z:
        s = max(0.0, s + v - 0.75)
    return s


def evaluate(y: np.ndarray, t: int) -> dict:
    """Run all detectors at index t and return an explanation record."""
    e = _ears(y, t)
    s = _seasonal(y, t)
    c = _cusum(y, t)
    cases = float(y[t])
    trig = {}
    if e:
        trig["EARS-C2 (recent baseline)"] = bool(e[2] > 3.0)
    if s:
        trig["Seasonal (previous years)"] = bool(s[2] > 3.0)
    if c is not None:
        trig["CUSUM (sustained rise)"] = bool(c > 6.0)
    zmax = max([x[2] for x in (e, s) if x] + [0.0])
    n = sum(trig.values())
    flagged = cases >= MIN_CASES and (n >= 2 or (n == 1 and zmax >= 3.0))
    if s:
        expected, upper = s[0], s[0] + 3 * s[1]
    elif e:
        expected, upper = e[0], e[0] + 3 * e[1]
    else:
        expected, upper = cases, cases
    ratio = cases / max(expected, 1.0)
    if not flagged:
        sev = None
    elif ratio >= 3 or zmax >= 8:
        sev = "Critical"
    elif ratio >= 2 or zmax >= 5:
        sev = "High"
    elif n >= 2:
        sev = "Medium"
    else:
        sev = "Low"
    return {
        "cases": cases, "expected": float(expected), "upper": float(upper), "ratio": float(ratio),
        "flagged": bool(flagged), "severity": sev, "triggers": trig,
        "z_ears": float(e[2]) if e else None, "z_seasonal": float(s[2]) if s else None,
        "cusum": float(c) if c is not None else None, "n_triggered": int(n),
    }


def _consecutive(y: np.ndarray, t: int, max_back: int = 6) -> int:
    k = 0
    for i in range(max_back):
        if t - i < 10 or not evaluate(y, t - i)["flagged"]:
            break
        k += 1
    return k


@store.memo
def compute_alerts() -> list:
    """Alerts for the latest week across all diseases and districts (English text)."""
    dist = store.load_districts().set_index("id")
    out = []
    for dis in store.diseases():
        m = store.matrix(dis)
        wk = m.index
        t = len(wk) - 1
        for did in m.columns:
            y = m[did].to_numpy(float)
            r = evaluate(y, t)
            if not r["flagged"]:
                continue
            d = dist.loc[did]
            out.append({
                "id": f"{dis}-{did}-{wk[t].date()}",
                "disease": dis, "district_id": did, "district": d["name"], "state": d["state"],
                "lat": float(d["lat"]), "lon": float(d["lon"]),
                "week_start": str(wk[t].date()), "cases": int(r["cases"]),
                "expected": round(r["expected"], 1), "ratio": round(r["ratio"], 2),
                "severity": r["severity"], "triggers": r["triggers"],
                "z_ears": r["z_ears"], "z_seasonal": r["z_seasonal"], "cusum": r["cusum"],
                "weeks_active": _consecutive(y, t),
            })
    order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    out.sort(key=lambda a: (order[a["severity"]], -a["ratio"]))
    return out


def acked_ids() -> dict:
    if not store.table_exists("alert_ack"):
        return {}
    with store.connect() as c:
        return {r[0]: {"ts": r[1], "note": r[2]} for r in c.execute("SELECT alert_id, ts, note FROM alert_ack")}


def localise(alert: dict, lang: str = "en") -> dict:
    a = dict(alert)
    tmpl = ALERT_TEMPLATES.get(lang, ALERT_TEMPLATES["en"])
    a["message"] = tmpl.format(
        disease=disease_name(a["disease"], lang), district=a["district"], ratio=a["ratio"],
        cases=a["cases"], expected=a["expected"], week=a["week_start"])
    a["severity_label"] = SEVERITY_I18N.get(lang, {}).get(a["severity"], a["severity"])
    a["why"] = [k for k, v in a["triggers"].items() if v]
    return a


def get_alerts(disease: str | None = None, severity: str | None = None, district_id: str | None = None,
               lang: str = "en", include_acked: bool = True) -> list:
    acks = acked_ids()
    res = []
    for a in compute_alerts():
        if disease and a["disease"] != disease:
            continue
        if severity and a["severity"] != severity:
            continue
        if district_id and a["district_id"] != district_id:
            continue
        loc = localise(a, lang)
        loc["acknowledged"] = a["id"] in acks
        if loc["acknowledged"]:
            loc["ack"] = acks[a["id"]]
            if not include_acked:
                continue
        res.append(loc)
    return res


def acknowledge(alert_id: str, note: str = "") -> bool:
    if alert_id not in {a["id"] for a in compute_alerts()}:
        return False
    with store.connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS alert_ack (alert_id TEXT PRIMARY KEY, ts TEXT, note TEXT)")
        c.execute("INSERT OR REPLACE INTO alert_ack VALUES (?,?,?)",
                  (alert_id, pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"), note))
    return True


def detection_history(disease: str, region: str = "ALL", weeks: int = 52) -> dict:
    """Series plus expected level / threshold / flags for charting."""
    s, pop, label = store.series(disease, region)
    y = s.to_numpy(float)
    n = len(y)
    start = max(10, n - weeks)
    rows = []
    for t in range(start, n):
        r = evaluate(y, t)
        rows.append({
            "week_start": str(s.index[t].date()), "cases": int(y[t]), "expected": round(r["expected"], 1),
            "upper": round(r["upper"], 1), "flagged": r["flagged"], "severity": r["severity"],
        })
    last = evaluate(y, n - 1)
    return {"region": label, "disease": disease, "population_k": pop, "points": rows, "latest": last}
