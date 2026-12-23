"""Grounded AI assistant.

Every answer is built from *facts computed by EPIDASH itself* (alerts, forecasts,
risk, hotspots, signals, resource plans). Each fact has an ID that the answer cites
so users can verify it. Two modes:

* offline (default) - intent routing + templated answers; no external calls
* LLM (optional)    - if ANTHROPIC_API_KEY is set, the same facts are given to
                      Claude, instructed to answer ONLY from them (reduces hallucination,
                      the main weakness of general-purpose chatbots in this domain).
"""
import json
import re

import pandas as pd

from .. import config, store
from ..geo import ALIASES
from . import forecasting, overview, resources, risk, signals, spatial, surveillance


def _find_disease(q: str):
    for d in store.diseases():
        if d.lower() in q:
            return d
    d, _, _ = signals.extract(q)
    return d


def _find_region(q: str):
    dist = store.load_districts()
    for alias, name in ALIASES.items():
        if alias in q:
            r = dist[dist["name"] == name]
            if len(r):
                return r.iloc[0]["id"], name
    for _, r in dist.iterrows():
        if r["name"].lower() in q:
            return r["id"], r["name"]
    for st in sorted(dist["state"].unique(), key=len, reverse=True):
        if st.lower() in q:
            return st, st
    return None, None


def _default_disease():
    al = surveillance.compute_alerts()
    if al:
        counts = {}
        for a in al:
            counts[a["disease"]] = counts.get(a["disease"], 0) + 1
        return max(counts, key=counts.get)
    return store.diseases()[0]


class Facts:
    def __init__(self):
        self.items = []

    def add(self, kind, text, data=None):
        fid = f"F{len(self.items) + 1}"
        self.items.append({"id": fid, "type": kind, "text": text, "data": data or {}})
        return fid


def _alerts_facts(f, disease, did, region_name):
    al = surveillance.get_alerts(disease=disease, district_id=did if did and did.startswith("d") else None)
    if region_name and not (did or "").startswith("d"):
        al = [a for a in al if a["state"] == region_name]
    if not al:
        f.add("alerts", f"No active alerts{' for ' + disease if disease else ''}{' in ' + region_name if region_name else ''} in the latest week.")
    for a in al[:5]:
        f.add("alert", f"{a['severity']} alert: {a['disease']} in {a['district']} - {a['cases']} cases vs about {a['expected']:.0f} expected "
                       f"({a['ratio']}x), detectors: {', '.join(a['why'])}; active {a['weeks_active']} week(s).", a)
    if len(al) > 5:
        f.add("alerts", f"{len(al) - 5} more alert(s) not shown.")


def _forecast_facts(f, disease, region):
    fc = forecasting.forecast(disease, region or "ALL", 4, False)
    vals = "; ".join(f"{x['week_start']}: {x['predicted']:.0f} ({x['lower']:.0f}-{x['upper']:.0f})" for x in fc["forecast"])
    f.add("forecast", f"{disease} forecast for {fc['region']} (next 4 weeks, ~80% interval): {vals}. Mean change vs last 4 weeks: "
                      f"{fc['change_vs_last4wk_pct']:+.1f}%. Model: {fc['model']}; skill vs naive baseline: {fc['skill_vs_naive']}.", fc)
    if fc["drivers"]:
        d = fc["drivers"][:2]
        f.add("drivers", "Main forecast drivers: " + ", ".join(f"{x['driver']} ({x['share_pct']}%)" for x in d) + ".")


def _risk_facts(f, disease):
    for r in risk.risk_table(disease)[:5]:
        f.add("risk", f"{disease} risk - {r['district']}: score {r['risk_score']} ({r['category']}), weekly incidence "
                      f"{r['weekly_incidence_per_100k']}/100k, 2-week growth {r['growth_2wk_pct']:+.0f}%.", r)


def _hotspot_facts(f, disease):
    h = spatial.hotspots(disease)
    hot = [d for d in h["districts"] if d["gi_z"] >= 1.96][:5]
    f.add("spatial", f"{disease}: global Moran's I = {h['moran_i']} (p={h['moran_p']}); "
                     f"{'significant spatial clustering' if h['clustered'] else 'no significant clustering'}.")
    for d in hot:
        f.add("hotspot", f"Hotspot: {d['district']} (Gi* z={d['gi_z']}, {d['trend']}); neighbours: {', '.join(d['neighbours'][:3])}.", d)


def _resource_facts(f, disease, did):
    if did and did.startswith("d"):
        p = resources.plan(disease, did, 4)
        f.add("resources", f"{disease} in {p['region']}: expected peak bed demand {p['peak_bed_demand']} (high case {p['peak_bed_demand_high']}) "
                           f"vs {p['bed_capacity_available']} available beds; status {p['status']}; peak in week {p['peak_week']}. "
                           f"Assumptions are illustrative.", p)
    else:
        for r in resources.plan_all(disease)[:4]:
            f.add("resources", f"{disease} - {r['district']}: peak bed demand {r['peak_bed_demand']} vs {r['bed_capacity_available']} beds "
                               f"({r['peak_utilisation_pct']}% utilisation, {r['status']}).", r)


def _signal_facts(f, disease):
    sig = [s for s in signals.score_all() if not disease or s["disease"] == disease]
    for s in sig[:4]:
        f.add("signal", f"Signal ({s['source_type']}, credibility {s['credibility']} {s['level']}): {s['text'][:120]}", s)
    for s in [s for s in sig if s["possible_misinformation"]][:2]:
        f.add("signal", f"Possible misinformation flagged: {s['text'][:100]}", s)


def _trend_facts(f, disease, region):
    r = region or "ALL"
    ts = overview.timeseries(disease, r)["points"]
    last, prev = ts[-1]["cases"], ts[-2]["cases"]
    avg4 = sum(p["cases"] for p in ts[-4:]) / 4
    yoy_week = str((pd.Timestamp(ts[-1]["week_start"]) - pd.Timedelta(days=364)).date())
    yoy = next((p["cases"] for p in ts if p["week_start"] == yoy_week), None)
    txt = f"{disease} in {overview.timeseries(disease, r)['region']}: {last} cases in the latest week ({ts[-1]['week_start']}), vs {prev} the week before; 4-week average {avg4:.0f}."
    if yoy is not None:
        txt += f" Same week last year: {yoy}."
    f.add("trend", txt)


def _summary_facts(f):
    s = overview.summary()
    f.add("summary", f"Latest week {s['latest_week']}: {s['total_cases_last_week']:,} cases across all diseases; {s['active_alerts']} active alerts "
                     f"({s['critical_alerts']} critical) in {s['districts_with_alerts']} districts. Data source: {s['data_source']}.")
    for r in s["diseases"]:
        f.add("disease", f"{r['disease']}: {r['cases_last_week']:,} cases ({r['wow_change_pct']:+.1f}% WoW), {r['alerts']} alert(s).", r)


def build_facts(question: str) -> tuple:
    q = question.lower()
    disease, (did, rname) = _find_disease(q), _find_region(q)
    f = Facts()
    intent = "summary"
    if re.search(r"alert|outbreak|anomal|unusual|spike|surge", q):
        intent = "alerts"
    elif re.search(r"\bbed|hospital|capacity|icu|resource|admission", q):
        intent = "resources"
    elif re.search(r"forecast|predict|projection|next week|next month|expect|will ", q):
        intent = "forecast"
    elif re.search(r"hotspot|cluster|spatial|spread|neighbou?r", q):
        intent = "hotspots"
    elif re.search(r"risk|dangerous|worst|highest|most affected|priorit", q):
        intent = "risk"
    elif re.search(r"signal|news|rumou?r|credib|misinfo|source", q):
        intent = "signals"
    elif re.search(r"trend|rising|falling|increas|decreas|compare|last week|this week|how many|cases", q):
        intent = "trend"
    elif re.search(r"scenario|what if|vaccin|simulat|intervention", q):
        intent = "simulator"
    elif re.search(r"help|what can you", q):
        intent = "help"

    dis = disease or _default_disease()
    if intent == "alerts":
        _alerts_facts(f, disease, did, rname)
    elif intent == "forecast":
        _forecast_facts(f, dis, did)
    elif intent == "hotspots":
        _hotspot_facts(f, dis)
    elif intent == "risk":
        _risk_facts(f, dis)
    elif intent == "resources":
        _resource_facts(f, dis, did)
    elif intent == "signals":
        _signal_facts(f, disease)
    elif intent == "trend":
        _trend_facts(f, dis, did)
    elif intent == "simulator":
        f.add("info", "Use the Scenario Simulator page: choose a district and disease, then set vaccination coverage and contact reduction "
                      "to compare baseline and intervention SEIR curves. For vector- or water-borne diseases the simulator is illustrative only.")
    elif intent == "help":
        f.add("info", "Ask about: active alerts, forecasts, highest-risk districts, hotspots, hospital bed demand, news signals and their credibility, "
                      "or weekly trends. Mention a disease and/or district, e.g. 'Forecast dengue for Vijayawada'.")
    else:
        _summary_facts(f)
    ctx = {"intent": intent, "disease": disease or (dis if intent not in ("summary", "help", "signals", "alerts") else None), "region": rname}
    return f, ctx


SYSTEM = ("You are the EPIDASH epidemiology assistant. Answer ONLY using the FACTS provided. Cite fact IDs like [F1]. "
          "If the facts do not contain the answer, say so plainly. Never invent numbers, places or causes. "
          "Be concise (under 150 words). Note that forecasts are estimates, and that this is decision support, not medical advice. "
          "Reply in the requested language.")
LANG_NAME = {"en": "English", "hi": "Hindi", "te": "Telugu"}


def _llm_answer(question, facts, lang):
    import anthropic
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    payload = json.dumps([{"id": x["id"], "text": x["text"]} for x in facts], ensure_ascii=False)
    msg = client.messages.create(
        model=config.ANTHROPIC_MODEL, max_tokens=600, system=SYSTEM,
        messages=[{"role": "user", "content": f"FACTS:\n{payload}\n\nQUESTION: {question}\nLanguage: {LANG_NAME.get(lang, 'English')}"}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()


SUGGESTIONS = ["What alerts are active right now?", "Forecast dengue for Vijayawada", "Which districts have the highest cholera risk?",
               "Are there dengue hotspots?", "Will hospitals in Vijayawada have enough beds for dengue?", "Which news signals are credible?"]


def answer(question: str, lang: str = "en") -> dict:
    facts, ctx = build_facts(question)
    mode = "offline-grounded"
    text = None
    if config.ANTHROPIC_API_KEY:
        try:
            text = _llm_answer(question, facts.items, lang)
            mode = "llm-grounded"
        except Exception as e:  # network / key problems fall back to offline mode
            mode = f"offline-grounded (LLM unavailable: {type(e).__name__})"
    if text is None:
        lines = [f"{x['text']} [{x['id']}]" for x in facts.items]
        text = "\n\n".join(lines)
        if lang != "en":
            text = "(Offline mode answers in English; set ANTHROPIC_API_KEY for Hindi/Telugu answers.)\n\n" + text
    return {"answer": text, "mode": mode, "intent": ctx["intent"],
            "evidence": [{"id": x["id"], "type": x["type"], "text": x["text"]} for x in facts.items],
            "suggestions": SUGGESTIONS}
