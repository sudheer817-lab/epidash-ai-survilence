"""Synthetic demo data generator.

Creates ~4.5 years of weekly counts for 6 diseases x 40 districts with realistic
seasonality, overdispersion and COVID-like waves, then injects a few ongoing
outbreaks in the last five weeks so the dashboard has live alerts to show.

ALL generated data is synthetic. It is not real surveillance data.
"""
from datetime import date, timedelta

import numpy as np
import pandas as pd

from . import store
from .diseases import DISEASES
from .geo import DISTRICTS, ZONE_BY_STATE

START = pd.Timestamp("2022-01-03")

# (disease, [(district, peak multiplier), ...]) injected over the last five weeks
OUTBREAKS = [
    ("Dengue", [("Vijayawada", 3.6), ("Guntur", 2.8), ("Visakhapatnam", 2.3), ("Tirupati", 2.0), ("Hyderabad", 1.9)]),
    ("Cholera", [("Patna", 5.0), ("Gaya", 3.6), ("Varanasi", 2.5)]),
    ("Influenza", [("Pune", 2.7), ("Mumbai", 2.1)]),
    ("Malaria", [("Ranchi", 3.2)]),
    ("Typhoid", [("Lucknow", 2.9)]),
]
RAMP = [0.1, 0.25, 0.5, 0.8, 1.0]


def last_complete_monday(today: date | None = None) -> pd.Timestamp:
    today = today or date.today()
    d = pd.Timestamp(today) - pd.Timedelta(days=7)
    return (d - pd.Timedelta(days=int(d.day_of_week))).normalize()


def _expected_curve(cfg: dict, woy: np.ndarray, t: np.ndarray, shift: float) -> np.ndarray:
    seas = np.ones_like(woy)
    if cfg.get("amp"):
        seas = seas + cfg["amp"] * np.cos(2 * np.pi * (woy - cfg["peak"]) / 52.18)
    if cfg.get("amp2"):
        seas = seas + cfg["amp2"] * np.cos(2 * np.pi * (woy - cfg["peak2"]) / 52.18)
    if cfg.get("waves"):
        w = np.full_like(woy, 0.3)
        for centre, amp in cfg["waves"]:
            w = w + amp * np.exp(-0.5 * ((t - centre - shift) / 4.0) ** 2)
        seas = w
    return np.clip(seas, 0.05, None)


def generate(seed: int = 42, end: pd.Timestamp | None = None):
    rng = np.random.default_rng(seed)
    end = end or last_complete_monday()
    weeks = pd.date_range(START, end, freq="7D")
    T = len(weeks)
    t = np.arange(T, dtype=float)
    woy = weeks.isocalendar().week.to_numpy(dtype=float)

    dist = pd.DataFrame(DISTRICTS, columns=["id", "name", "state", "lat", "lon", "pop_k"])
    dist["zone"] = dist["state"].map(ZONE_BY_STATE)
    name_to_id = dict(zip(dist["name"], dist["id"]))

    mult = {}
    for disease, items in OUTBREAKS:
        for name, peak in items:
            arr = np.ones(T)
            for i, r in enumerate(RAMP):
                arr[T - len(RAMP) + i] = 1 + (peak - 1) * r
            mult[(disease, name_to_id[name])] = arr

    rows = []
    for disease, cfg in DISEASES.items():
        for _, d in dist.iterrows():
            factor = rng.lognormal(0, 0.25)
            units = d["pop_k"] / 100.0
            shift = rng.uniform(-2, 2)
            mean = units * cfg["base"] * cfg["zone"][d["zone"]] * factor
            mean = mean * _expected_curve(cfg, woy, t, shift) * (1 + 0.03 * t / 52.0)
            lam = mean * mult.get((disease, d["id"]), np.ones(T))
            k = 14.0
            cases = rng.negative_binomial(k, k / (k + np.maximum(lam, 1e-6)))
            deaths = rng.binomial(cases, cfg["cfr"])
            rows.append(pd.DataFrame({
                "week_start": weeks, "district_id": d["id"], "disease": disease,
                "cases": cases.astype(int), "deaths": deaths.astype(int),
            }))
    cases = pd.concat(rows, ignore_index=True)
    return dist, cases, end, name_to_id


def _signals(end: pd.Timestamp, name_to_id: dict) -> pd.DataFrame:
    base = end + pd.Timedelta(days=6)

    def ts(days_ago, hour=9):
        return (base - pd.Timedelta(days=days_ago) + pd.Timedelta(hours=hour)).strftime("%Y-%m-%d %H:%M")

    S = [
        (ts(1), "government", "State health bulletin", "Health department reports a rise in dengue fever admissions in Vijayawada and Guntur; fogging drives begun.", "Dengue", "Vijayawada"),
        (ts(2), "news", "Regional daily", "Hospitals in Vizag see surge in dengue patients, platelet counts being monitored.", "Dengue", "Visakhapatnam"),
        (ts(2), "hospital", "Tertiary hospital report", "Fever clinic in Hyderabad notes more dengue-positive NS1 tests this week.", "Dengue", "Hyderabad"),
        (ts(3), "social", "Social media post", "Everyone in Kozhikode is down with dengue, deadly outbreak!! hospitals are full, secret cover-up", "Dengue", "Kozhikode"),
        (ts(1), "news", "City news portal", "Cholera cases reported from slums in Patna after contaminated water supply.", "Cholera", "Patna"),
        (ts(2), "government", "District health office", "Gaya district confirms acute diarrhoeal disease cluster, cholera suspected, samples sent to lab.", "Cholera", "Gaya"),
        (ts(4), "community", "Community health worker", "Several villagers near Varanasi with watery diarrhoea and vomiting.", "Cholera", "Varanasi"),
        (ts(2), "news", "Metro daily", "Pune sees spike in influenza-like illness, schools issue advisory.", "Influenza", "Pune"),
        (ts(3), "hospital", "Hospital network", "Mumbai hospitals report higher flu admissions among children.", "Influenza", "Mumbai"),
        (ts(1), "news", "Local channel", "Malaria cases increasing in Ranchi outskirts, health team deployed.", "Malaria", "Ranchi"),
        (ts(2), "social", "Social media post", "Typhoid is spreading all over Lucknow, panic in the city, secret hospital data!!", "Typhoid", "Lucknow"),
        (ts(5), "who", "WHO Disease Outbreak News", "Global dengue activity remains elevated in South and Southeast Asia.", "Dengue", None),
        (ts(6), "news", "Health portal", "Hindi: डेंगू के मामले बढ़ रहे हैं, लखनऊ में सतर्कता.", "Dengue", "Lucknow"),
        (ts(3), "news", "Regional daily (Telugu)", "విజయవాడలో డెంగ్యూ కేసులు పెరుగుతున్నాయి", "Dengue", "Vijayawada"),
    ]
    df = pd.DataFrame(S, columns=["ts", "source_type", "source_name", "text", "disease", "district"])
    df["district_id"] = df["district"].map(name_to_id)
    df["synthetic"] = 1
    return df.drop(columns=["district"])


def seed(force: bool = False, seed_value: int = 42) -> bool:
    if not force and store.table_exists("cases") and store.table_exists("districts"):
        with store.connect() as c:
            n = c.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
        if n > 0:
            return False
    dist, cases, end, name_to_id = generate(seed_value)
    with store.connect() as c:
        dist.to_sql("districts", c, if_exists="replace", index=False)
        _signals(end, name_to_id).to_sql("signals", c, if_exists="replace", index=True, index_label="id")
        c.execute("CREATE TABLE IF NOT EXISTS alert_ack (alert_id TEXT PRIMARY KEY, ts TEXT, note TEXT)")
        c.execute("DELETE FROM alert_ack")
    store.write_cases(cases)
    store.set_meta("data_source", "synthetic")
    return True


if __name__ == "__main__":
    print("seeded" if seed(force=True) else "already seeded")
