"""Small UI translation table (English, Hindi, Telugu). Missing keys fall back to English.

Machine-written translations: have a native speaker review them before public use.
"""
T = {
    "en": {
        "nav_overview": "Overview", "nav_map": "Disease map", "nav_trends": "Trends and detection",
        "nav_forecast": "Forecast", "nav_hotspots": "Hotspots and risk", "nav_simulator": "Scenario simulator",
        "nav_resources": "Resource planner", "nav_signals": "Signals and credibility", "nav_assistant": "AI assistant",
        "nav_reports": "Situation report", "nav_data": "Data", "nav_about": "About and novelty",
        "language": "Language", "disease": "Disease", "page": "Page", "active_alerts": "Active alerts",
        "critical_alerts": "Critical alerts", "cases_last_week": "Cases last week", "highest_risk": "Highest risk",
        "region": "Region", "alerts": "Alerts",
    },
    "hi": {
        "nav_overview": "अवलोकन", "nav_map": "रोग मानचित्र", "nav_trends": "रुझान और पहचान",
        "nav_forecast": "पूर्वानुमान", "nav_hotspots": "हॉटस्पॉट और जोखिम", "nav_simulator": "परिदृश्य सिमुलेटर",
        "nav_resources": "संसाधन योजना", "nav_signals": "संकेत और विश्वसनीयता", "nav_assistant": "एआई सहायक",
        "nav_reports": "स्थिति रिपोर्ट", "nav_data": "डेटा", "nav_about": "परिचय और नवीनता",
        "language": "भाषा", "disease": "रोग", "page": "पृष्ठ", "active_alerts": "सक्रिय अलर्ट",
        "critical_alerts": "गंभीर अलर्ट", "cases_last_week": "पिछले सप्ताह के मामले", "highest_risk": "सर्वाधिक जोखिम",
        "region": "क्षेत्र", "alerts": "अलर्ट",
    },
    "te": {
        "nav_overview": "అవలోకనం", "nav_map": "వ్యాధి మ్యాప్", "nav_trends": "ధోరణులు మరియు గుర్తింపు",
        "nav_forecast": "అంచనా", "nav_hotspots": "హాట్‌స్పాట్‌లు మరియు ప్రమాదం", "nav_simulator": "దృశ్య అనుకరణ",
        "nav_resources": "వనరుల ప్రణాళిక", "nav_signals": "సంకేతాలు మరియు విశ్వసనీయత", "nav_assistant": "AI సహాయకుడు",
        "nav_reports": "పరిస్థితి నివేదిక", "nav_data": "డేటా", "nav_about": "గురించి మరియు కొత్తదనం",
        "language": "భాష", "disease": "వ్యాధి", "page": "పేజీ", "active_alerts": "క్రియాశీల హెచ్చరికలు",
        "critical_alerts": "తీవ్ర హెచ్చరికలు", "cases_last_week": "గత వారం కేసులు", "highest_risk": "అత్యధిక ప్రమాదం",
        "region": "ప్రాంతం", "alerts": "హెచ్చరికలు",
    },
}
LANGS = {"en": "English", "hi": "हिन्दी", "te": "తెలుగు"}

NAV = ["overview", "map", "trends", "forecast", "hotspots", "simulator", "resources", "signals", "assistant", "reports", "data", "about"]


def t(key: str, lang: str = "en") -> str:
    return T.get(lang, {}).get(key) or T["en"].get(key, key)
