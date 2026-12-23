"""Event-signal ingestion with source-credibility scoring and cross-source validation.

Each free-text signal (news item, bulletin, hospital note, social post, community
report) is parsed for disease and place (English, Hindi and Telugu keywords) and
scored 0-1 from five transparent components:

  source reliability prior   50%   (WHO/government/hospital high, news medium, social low)
  corroboration              20%   (other *distinct* sources, same disease+place, last 7 days)
  case-data support          15%   (does the case data show an alert / rise there?)
  specificity                10%   (both disease and place identified)
  recency                     5%

Social/community posts with sensational language and no corroboration or data
support are flagged as possible misinformation.
"""
import re

import pandas as pd

from .. import store
from ..geo import ALIASES
from . import surveillance

PRIOR = {"who": 0.95, "government": 0.90, "hospital": 0.85, "news": 0.60, "community": 0.45, "social": 0.35}
SOURCE_TYPES = list(PRIOR)

KEYWORDS = {
    "Dengue": [r"dengue", r"डेंगू", r"డెంగ్యూ", r"\bns1\b"],
    "Malaria": [r"malaria", r"मलेरिया", r"మలేరియా"],
    "Cholera": [r"cholera", r"हैजा", r"కలరా", r"watery diarrh?oea"],
    "Typhoid": [r"typhoid", r"टाइफाइड", r"టైఫాయిడ్", r"enteric fever"],
    "Acute Diarrhoeal Disease": [r"diarrh", r"loose motion", r"gastroenteritis", r"दस्त", r"విరేచన"],
    "Chikungunya": [r"chikungunya", r"चिकनगुनिया", r"చికున్"],
    "Acute Encephalitis Syndrome": [r"encephalitis", r"\baes\b", r"चमकी", r"మెదడువాపు"],
    "Influenza": [r"influenza", r"\bflu\b", r"फ्लू", r"ఫ్లూ", r"influenza-like"],
    "COVID-19": [r"covid", r"coronavirus", r"कोविड", r"కోవిడ్"],
}
SENSATIONAL = [r"deadly", r"panic", r"secret", r"cover-?up", r"everyone", r"all over", r"hospitals are full", r"!!"]


def extract(text: str):
    t = text.lower()
    disease = next((d for d, pats in KEYWORDS.items() if any(re.search(p, t) for p in pats)), None)
    dist = store.load_districts()
    place = None
    for alias, name in ALIASES.items():
        if alias in t or alias in text:
            place = name
            break
    if place is None:
        for name in dist["name"]:
            if name.lower() in t:
                place = name
                break
    did = None
    if place:
        m = dist[dist["name"] == place]
        did = m.iloc[0]["id"] if len(m) else None
    return disease, did, place


def _support(disease, did) -> float:
    if not disease:
        return 0.0
    alerts = surveillance.compute_alerts()
    if did is None:
        return 0.3 if any(a["disease"] == disease for a in alerts) else 0.0
    if any(a["disease"] == disease and a["district_id"] == did for a in alerts):
        return 1.0
    m = store.matrix(disease)
    if did in m.columns:
        y = m[did].to_numpy(float)
        last2, prev2 = y[-2:].sum(), y[-4:-2].sum()
        if (last2 + 1) / (prev2 + 1) > 1.3:
            return 0.5
    return 0.0


def score_all() -> list:
    with store.connect() as c:
        if not store.table_exists("signals"):
            return []
        df = pd.read_sql_query("SELECT * FROM signals", c)
    if df.empty:
        return []
    df["ts"] = pd.to_datetime(df["ts"])
    dist = store.load_districts().set_index("id")
    now = max(pd.Timestamp.now(), df["ts"].max())
    rows = []
    for _, r in df.iterrows():
        did = r["district_id"] if pd.notna(r["district_id"]) else None
        dis = r["disease"] if pd.notna(r["disease"]) else None
        same = df[(df["id"] != r["id"]) & (df["disease"] == dis) &
                  (df["district_id"].fillna("") == (did or "")) &
                  ((df["ts"] - r["ts"]).abs() <= pd.Timedelta(days=7)) &
                  (df["source_name"] != r["source_name"])]
        corr = min(same["source_name"].nunique() / 3.0, 1.0)
        support = _support(dis, did)
        spec = (0.5 if dis else 0) + (0.5 if did else 0)
        age = max((now - r["ts"]).days, 0)
        recency = float(2.718281828 ** (-age / 14.0))
        prior = PRIOR.get(r["source_type"], 0.4)
        score = 0.5 * prior + 0.2 * corr + 0.15 * support + 0.1 * spec + 0.05 * recency
        text = r["text"]
        sens = sum(bool(re.search(p, text.lower())) for p in SENSATIONAL)
        flag = r["source_type"] in ("social", "community") and sens >= 2 and corr == 0 and support < 0.5
        rows.append({
            "id": int(r["id"]), "ts": r["ts"].strftime("%Y-%m-%d %H:%M"), "source_type": r["source_type"],
            "source_name": r["source_name"], "text": text, "disease": dis,
            "district_id": did, "district": dist.loc[did, "name"] if did in dist.index else None,
            "credibility": round(score, 2),
            "level": "High" if score >= 0.7 else "Medium" if score >= 0.5 else "Low",
            "possible_misinformation": bool(flag), "synthetic": bool(r.get("synthetic", 0)),
            "components": {"source_reliability": round(0.5 * prior, 3), "corroboration": round(0.2 * corr, 3),
                           "case_data_support": round(0.15 * support, 3), "specificity": round(0.1 * spec, 3),
                           "recency": round(0.05 * recency, 3)},
            "corroborating_sources": sorted(same["source_name"].unique().tolist()),
        })
    rows.sort(key=lambda x: (-x["credibility"], x["ts"]))
    return rows


def add_signal(text: str, source_type: str, source_name: str, disease=None, district_id=None, ts=None) -> dict:
    if source_type not in PRIOR:
        raise ValueError(f"source_type must be one of {SOURCE_TYPES}")
    d_auto, id_auto, _ = extract(text)
    disease = disease or d_auto
    district_id = district_id or id_auto
    ts = ts or pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
    with store.connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS signals (id INTEGER, ts TEXT, source_type TEXT, source_name TEXT,
                     text TEXT, disease TEXT, district_id TEXT, synthetic INTEGER)""")
        new_id = (c.execute("SELECT COALESCE(MAX(id), 0) FROM signals").fetchone()[0]) + 1
        c.execute("INSERT INTO signals VALUES (?,?,?,?,?,?,?,0)",
                  (new_id, ts, source_type, source_name, text, disease, district_id))
    store.bump()
    return next(s for s in score_all() if s["id"] == new_id)
