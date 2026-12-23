"""Convert covid19india districts.csv (cumulative daily counts by district) into the EPIDASH CSV:
   date,district,disease,cases,deaths      (weekly new COVID-19 cases and deaths)
Source: https://github.com/covid19india/data (gh-pages branch, csv/latest/districts.csv), CC BY-SA 4.0 data.
Usage:  python convert_covid.py districts.csv epidash_covid_upload.csv
Method: cumulative value on each Sunday, minus the previous Sunday = new cases for the week starting Monday.
The first week of each district is dropped (no baseline). Negative weeks (source corrections) are set to 0 and counted.
"""
import sys
import pandas as pd

MAP = {  # reference district -> [(state, district in source)] (summed if several)
 "Delhi": [("Delhi", "Delhi")], "Mumbai": [("Maharashtra", "Mumbai")], "Pune": [("Maharashtra", "Pune")], "Nagpur": [("Maharashtra", "Nagpur")],
 "Kolkata": [("West Bengal", "Kolkata")], "Chennai": [("Tamil Nadu", "Chennai")], "Coimbatore": [("Tamil Nadu", "Coimbatore")],
 "Madurai": [("Tamil Nadu", "Madurai")], "Bengaluru": [("Karnataka", "Bengaluru Urban")], "Mysuru": [("Karnataka", "Mysuru")],
 "Visakhapatnam": [("Andhra Pradesh", "Visakhapatnam")], "Guntur": [("Andhra Pradesh", "Guntur")],
 "Vijayawada": [("Andhra Pradesh", "Krishna")],   # APPROXIMATE: Vijayawada lies in Krishna district
 "Tirupati": [("Andhra Pradesh", "Chittoor")],    # APPROXIMATE: Tirupati was part of Chittoor district
 "Kochi": [("Kerala", "Ernakulam")], "Thiruvananthapuram": [("Kerala", "Thiruvananthapuram")], "Kozhikode": [("Kerala", "Kozhikode")],
 "Ahmedabad": [("Gujarat", "Ahmedabad")], "Surat": [("Gujarat", "Surat")], "Jaipur": [("Rajasthan", "Jaipur")], "Jodhpur": [("Rajasthan", "Jodhpur")],
 "Lucknow": [("Uttar Pradesh", "Lucknow")], "Kanpur": [("Uttar Pradesh", "Kanpur Nagar")], "Varanasi": [("Uttar Pradesh", "Varanasi")],
 "Patna": [("Bihar", "Patna")], "Gaya": [("Bihar", "Gaya")], "Bhopal": [("Madhya Pradesh", "Bhopal")], "Indore": [("Madhya Pradesh", "Indore")],
 "Raipur": [("Chhattisgarh", "Raipur")], "Ranchi": [("Jharkhand", "Ranchi")], "Bhubaneswar": [("Odisha", "Khordha")],
 "Chandigarh": [("Chandigarh", "Chandigarh")], "Ludhiana": [("Punjab", "Ludhiana")], "Amritsar": [("Punjab", "Amritsar")],
 "Dehradun": [("Uttarakhand", "Dehradun")], "Srinagar": [("Jammu and Kashmir", "Srinagar")],
}  # Hyderabad, Warangal, Guwahati, Panaji: the source reports no district detail for Telangana, Assam (mostly) and Goa.

def main(src, dst):
    df = pd.read_csv(src, parse_dates=["Date"])
    rows, negs = [], 0
    for ref, parts in MAP.items():
        sub = pd.concat([df[(df.State == s) & (df.District == d)] for s, d in parts])
        if sub.empty: continue
        daily = sub.groupby("Date")[["Confirmed", "Deceased"]].sum().sort_index()
        daily = daily.reindex(pd.date_range(daily.index.min(), daily.index.max())).ffill()
        wk = daily.resample("W-SUN").last()                  # cumulative at each Sunday (label = Sunday)
        wk = wk[wk.index <= daily.index.max()]
        new = wk.diff().dropna()
        for col in new:
            negs += int((new[col] < 0).sum()); new[col] = new[col].clip(lower=0)
        for sunday, r in new.iterrows():
            if sunday > daily.index.max(): continue
            rows.append((sunday - pd.Timedelta(days=6), ref, "COVID-19", int(r.Confirmed), int(r.Deceased)))
    out = pd.DataFrame(rows, columns=["date", "district", "disease", "cases", "deaths"])
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out.sort_values(["district", "date"]).to_csv(dst, index=False)
    print(f"Rows: {len(out)}  districts: {out.district.nunique()} of 40  dates: {out.date.min()} to {out.date.max()}")
    print(f"Total new cases: {out.cases.sum():,}  deaths: {out.deaths.sum():,}  negative weeks set to 0: {negs}")
    print("Reference districts with no data:", sorted(set(pd.Series(list(MAP)).tolist() + ['Hyderabad','Warangal','Guwahati','Panaji']) - set(out.district)))

if __name__ == "__main__":
    if len(sys.argv) != 3: raise SystemExit(__doc__)
    main(*sys.argv[1:])
