"""Automated situation report (Markdown)."""
from .. import store
from ..diseases import DISEASES
from . import forecasting, overview, risk, signals, spatial, surveillance

ACTIONS = {
    "Vector-borne": "Intensify vector control (source reduction, fogging in affected wards), strengthen clinical triage and "
                    "diagnostic capacity, and run community awareness drives.",
    "Water-borne": "Test and chlorinate water supplies in affected areas, stock ORS and zinc, step up hygiene messaging, "
                   "and collect stool samples for confirmation.",
    "Water/food-borne": "Inspect water and food vendors in affected areas, promote safe water practices, and review "
                        "vaccination coverage where relevant.",
    "Respiratory": "Issue public advisories, review vaccination coverage, ensure antiviral and oxygen readiness, and "
                   "target messaging to high-risk groups.",
}


def build(disease: str | None = None, lang: str = "en") -> str:
    s = overview.summary()
    alerts = surveillance.get_alerts(disease=disease, lang=lang)
    diseases = [disease] if disease else store.diseases()
    out = [f"# EPIDASH Situation Report", f"**Reporting week starting {s['latest_week']}**"
           f"  |  Scope: {disease or 'All diseases'}  |  Data source: {s['data_source']}", ""]
    if s["data_source"] == "synthetic":
        out += ["> **Note:** this report was generated from SYNTHETIC demonstration data, not real surveillance data.", ""]
    out += ["## 1. Headline", "",
            f"- Total cases last week: **{s['total_cases_last_week']:,}** ({s['total_wow_change_pct']:+.1f}% vs previous week)"
            if s["total_wow_change_pct"] is not None else f"- Total cases last week: **{s['total_cases_last_week']:,}**",
            f"- Active alerts: **{len(alerts)}** ({sum(a['severity'] == 'Critical' for a in alerts)} critical)", ""]
    out += ["| Disease | Cases (last wk) | WoW % | Alerts | Critical |", "|---|---:|---:|---:|---:|"]
    for r in s["diseases"]:
        if disease and r["disease"] != disease:
            continue
        w = "n/a" if r["wow_change_pct"] is None else f"{r['wow_change_pct']:+.1f}"
        out.append(f"| {r['disease']} | {r['cases_last_week']:,} | {w} | {r['alerts']} | {r['critical']} |")
    out += ["", "## 2. Active alerts", ""]
    if not alerts:
        out.append("No active alerts this week.")
    for a in alerts[:15]:
        out.append(f"- **{a['severity_label']}** - {a['message']} Triggered by: {', '.join(a['why'])}.")
    out += ["", "## 3. Spatial hotspots", ""]
    for dis in diseases:
        h = spatial.hotspots(dis)
        hot = [d for d in h["districts"] if d["gi_z"] >= 1.96][:5]
        if hot:
            out.append(f"- **{dis}** (Moran's I {h['moran_i']}, p={h['moran_p']}): " +
                       ", ".join(f"{d['district']} (z={d['gi_z']}, {d['trend'] or 'hotspot'})" for d in hot))
    out += ["", "## 4. Highest-risk districts", ""]
    for dis in diseases:
        top = risk.risk_table(dis)[:3]
        out.append(f"- **{dis}**: " + ", ".join(f"{r['district']} ({r['risk_score']:.0f}, {r['category']})" for r in top))
    out += ["", "## 5. National forecast (next 4 weeks)", ""]
    shown = [d for d in diseases if disease or any(a["disease"] == d for a in alerts)][:4] or diseases[:2]
    for dis in shown:
        f = forecasting.forecast(dis, "ALL", 4, False)
        vals = ", ".join(f"{x['predicted']:.0f} ({x['lower']:.0f}-{x['upper']:.0f})" for x in f["forecast"])
        out.append(f"- **{dis}**: {vals}  _(model: {f['model']}, skill vs naive: {f['skill_vs_naive']})_")
    out += ["", "## 6. Signal watch", ""]
    sig = [x for x in signals.score_all() if x["level"] != "Low" and (not disease or x["disease"] == disease)][:5]
    for x in sig:
        out.append(f"- [{x['level']} credibility {x['credibility']}] {x['source_name']}: {x['text'][:140]}")
    mis = [x for x in signals.score_all() if x["possible_misinformation"]]
    if mis:
        out.append(f"- {len(mis)} signal(s) flagged as possible misinformation; verify before acting.")
    out += ["", "## 7. Suggested actions (generic)", ""]
    modes = {DISEASES[a["disease"]]["mode"] for a in alerts}
    for m in sorted(modes):
        out.append(f"- **{m} diseases:** {ACTIONS.get(m, '')}")
    out += ["", "_Generic recommendations; verify against current national and state guidelines. Decisions rest with public health officers._"]
    return "\n".join(out)
