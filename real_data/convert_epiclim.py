"""Convert EpiClim Final_data.csv (Zenodo 14580510, IDSP-based) into the EPIDASH app CSV:
   date,district,disease,cases,deaths
Keeps only the 40 reference districts and the diseases that exist in both sources
(Dengue, Malaria, Cholera). Nothing is invented: weeks with no report stay absent.

Usage:  python convert_epiclim.py Final_data.csv epidash_real_upload.csv [--extended]
"""
import sys, re
import pandas as pd

# Reference district -> IDSP district names (lower case). District-level counts cover the WHOLE
# district, not only the city, so they are approximate for the city name used by the app.
MAP = {
 "Mumbai": ["mumbai", "mumbai suburban", "mumbai city"], "Pune": ["pune"], "Nagpur": ["nagpur"],
 "Kolkata": ["kolkata"], "Chennai": ["chennai"], "Coimbatore": ["coimbatore"], "Madurai": ["madurai"],
 "Bengaluru": ["bengaluru urban", "bangalore urban", "bangalore", "bengaluru", "bbmp"],
 "Mysuru": ["mysuru", "mysore"], "Hyderabad": ["hyderabad"], "Warangal": ["warangal", "warangal urban"],
 "Visakhapatnam": ["visakhapatnam", "vishakhapatnam"], "Guntur": ["guntur"], "Tirupati": ["tirupati"],
 "Kochi": ["ernakulam"], "Thiruvananthapuram": ["thiruvananthapuram", "trivandrum"], "Kozhikode": ["kozhikode", "calicut"],
 "Ahmedabad": ["ahmedabad", "ahmadabad"], "Surat": ["surat"], "Jaipur": ["jaipur"], "Jodhpur": ["jodhpur"],
 "Lucknow": ["lucknow"], "Kanpur": ["kanpur nagar", "kanpur"], "Varanasi": ["varanasi"], "Patna": ["patna"], "Gaya": ["gaya"],
 "Bhopal": ["bhopal"], "Indore": ["indore"], "Raipur": ["raipur"], "Ranchi": ["ranchi"],
 "Bhubaneswar": ["khordha", "khurda", "bhubaneswar"], "Guwahati": ["kamrup metropolitan", "kamrup metro", "kamrup (m)"],
 "Chandigarh": ["chandigarh"], "Ludhiana": ["ludhiana"], "Amritsar": ["amritsar"], "Dehradun": ["dehradun", "dehra dun"],
 "Srinagar": ["srinagar"], "Panaji": ["north goa"],
}
# Vijayawada sits in Krishna/NTR district, which is ambiguous in IDSP files, so it is left out unless you add it here.
# Looser, approximate matches, used only with --extended. Each is a WHOLE district (or a district the city
# belonged to in the source years), so the counts are broader than the city itself.
EXTENDED = {"Vijayawada": ["krishna", "ntr"], "Tirupati": ["chittoor"], "Guwahati": ["kamrup"], "Mumbai": ["mumbai (city)", "thane"],
            "Kolkata": ["howrah"], "Hyderabad": ["rangareddy", "ranga reddy", "medchal malkajgiri"]}
LOOKUP = {n: k for k, v in MAP.items() for n in v}
# Exact names only. Acute Diarrhoeal Disease is its own disease (NOT cholera); mixed labels such as "Dengue And Chikungunya" are skipped.
# The last three diseases need the updated EPIDASH project (they are not in the original six).
DISEASES = {"acute diarrhoeal disease": "Acute Diarrhoeal Disease", "chikungunya": "Chikungunya", "suspected chikungunya": "Chikungunya",
            "acute encephalitis syndrome": "Acute Encephalitis Syndrome","dengue": "Dengue", "suspected dengue": "Dengue", "dengue fever": "Dengue",
            "cholera": "Cholera", "suspected cholera": "Cholera", "malaria": "Malaria", "malaria (pv)": "Malaria"}
MONTHS = {m: i for i, m in enumerate(["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"], 1)}

def col(df, *names):
    low = {c.lower().strip(): c for c in df.columns}
    for n in names:
        if n in low: return low[n]
    raise SystemExit(f"Column not found, tried {names}. Columns present: {list(df.columns)}")

def month_num(v):
    s = str(v).strip().lower()
    if s.isdigit(): return int(s)
    return MONTHS.get(s[:3])

def main(src, dst, extended=False):
    if extended:
        LOOKUP.update({n: k for k, v in EXTENDED.items() for n in v})
    df = pd.read_csv(src)
    c_state = col(df, "state_ut", "state"); c_dist = col(df, "district"); c_dis = col(df, "disease")
    c_cases = col(df, "cases"); c_deaths = col(df, "deaths")
    c_day, c_mon, c_year = col(df, "day"), col(df, "mon", "month"), col(df, "year")
    n0 = len(df)
    d = pd.DataFrame({
        "state": df[c_state].astype(str).str.strip().str.lower(),
        "dist": df[c_dist].astype(str).str.strip().str.lower(),
        "disease": df[c_dis].astype(str).str.strip().str.lower(),
        "cases": pd.to_numeric(df[c_cases], errors="coerce"),
        "deaths": pd.to_numeric(df[c_deaths], errors="coerce"),
        "date": pd.to_datetime(dict(year=pd.to_numeric(df[c_year], errors="coerce"),
                                    month=df[c_mon].map(month_num), day=pd.to_numeric(df[c_day], errors="coerce")), errors="coerce"),
    })
    d["district"] = d["dist"].map(LOOKUP)
    d.loc[d["state"].str.contains("delhi"), "district"] = "Delhi"      # all Delhi districts -> Delhi
    d["disease"] = d["disease"].map(DISEASES)
    dropped = {"unmapped district": int(d["district"].isna().sum()), "disease not in list": int(d["disease"].isna().sum()),
               "bad date/cases": int((d["date"].isna() | d["cases"].isna()).sum())}
    d = d.dropna(subset=["district", "disease", "date", "cases"])
    # snap to Monday of the week, as the app works weekly
    d["date"] = d["date"] - pd.to_timedelta(d["date"].dt.weekday, unit="D")
    out = (d.groupby(["date", "district", "disease"], as_index=False)
             .agg(cases=("cases", "sum"), deaths=("deaths", lambda s: s.sum(min_count=1))))
    out["cases"] = out["cases"].astype(int)
    out["deaths"] = out["deaths"].fillna(0).astype(int)   # app treats missing deaths as 0; most source rows have no death count
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out.sort_values(["district", "disease", "date"]).to_csv(dst, index=False)
    print(f"Input rows: {n0}  ->  output rows: {len(out)}")
    print("Rows with a problem (a row can be counted in more than one):", dropped)
    print("Districts present:", out["district"].nunique(), "of 40;", "date range:", out["date"].min(), "to", out["date"].max())
    print(out.groupby("disease")["cases"].agg(["count", "sum"]).rename(columns={"count": "weekly rows", "sum": "total cases"}))
    missing = sorted((set(MAP) | {"Delhi"}) - set(out["district"]))
    print("Reference districts with no data:", missing)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--extended"]
    if len(args) != 2: raise SystemExit(__doc__)
    main(*args, extended="--extended" in sys.argv)
