"""CSV ingestion with validation: date, district, disease, cases [, deaths]."""
import io

import pandas as pd

from .. import store
from ..diseases import DISEASES

REQUIRED = ["date", "district", "disease", "cases"]
TEMPLATE = "date,district,disease,cases,deaths\n2026-12-07,Vijayawada,Dengue,150,0\n2026-12-07,Guntur,Dengue,48,0\n"


def ingest(content: bytes, mode: str = "merge") -> dict:
    if mode not in ("merge", "replace"):
        raise ValueError("mode must be 'merge' or 'replace'")
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as e:
        raise ValueError(f"Could not read CSV: {e}")
    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}. Required: {REQUIRED} (optional: deaths)")
    if "deaths" not in df.columns:
        df["deaths"] = 0
    rejected = []
    dist = store.load_districts()
    by_name = {n.lower(): i for n, i in zip(dist["name"], dist["id"])}
    by_id = {i.lower(): i for i in dist["id"]}
    dis_map = {d.lower(): d for d in DISEASES}
    out = []
    for n, r in df.iterrows():
        try:
            date = pd.to_datetime(r["date"])
            did = by_name.get(str(r["district"]).strip().lower()) or by_id.get(str(r["district"]).strip().lower())
            dis = dis_map.get(str(r["disease"]).strip().lower())
            cases, deaths = int(r["cases"]), int(r["deaths"])
            if did is None:
                raise ValueError(f"unknown district '{r['district']}'")
            if dis is None:
                raise ValueError(f"unknown disease '{r['disease']}' (known: {list(DISEASES)})")
            if cases < 0 or deaths < 0:
                raise ValueError("negative count")
            ws = (date - pd.Timedelta(days=int(date.day_of_week))).normalize()
            out.append((ws, did, dis, cases, deaths))
        except Exception as e:
            rejected.append({"row": int(n) + 2, "reason": str(e)})
    if not out:
        raise ValueError(f"No valid rows. First problems: {rejected[:5]}")
    new = pd.DataFrame(out, columns=["week_start", "district_id", "disease", "cases", "deaths"])
    new = new.groupby(["week_start", "district_id", "disease"], as_index=False)[["cases", "deaths"]].sum()
    if mode == "merge":
        old = store.load_cases()
        merged = pd.concat([old, new], ignore_index=True).drop_duplicates(["week_start", "district_id", "disease"], keep="last")
    else:
        merged = new
    store.write_cases(merged)
    store.set_meta("data_source", "uploaded (merged with demo data)" if mode == "merge" else "uploaded")
    return {"accepted_rows": len(out), "rejected_rows": len(rejected), "rejected": rejected[:20],
            "weeks": int(merged["week_start"].nunique()), "mode": mode}
