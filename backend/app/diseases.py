"""Disease parameters used by the data generator, resource planner and simulator.

All values are ILLUSTRATIVE placeholders chosen to give plausible demo behaviour.
Replace hosp / los / R0 etc. with locally validated values before operational use.
"""

DISEASES = {
    "Dengue": dict(
        base=0.6, peak=40, amp=0.9, cfr=0.002, hosp=0.15, los=4.5, icu=0.03, icu_los=4.0,
        R0=2.0, incubation=5.5, infectious=6.0, mode="Vector-borne",
        zone={"south": 1.4, "east": 1.3, "north": 1.0, "west": 1.0, "central": 0.8, "northeast": 0.9},
        hi="डेंगू", te="డెంగ్యూ",
    ),
    "Malaria": dict(
        base=0.5, peak=33, amp=0.8, cfr=0.003, hosp=0.10, los=4.0, icu=0.04, icu_los=4.0,
        R0=1.8, incubation=10.0, infectious=7.0, mode="Vector-borne",
        zone={"south": 0.6, "east": 1.8, "north": 0.7, "west": 0.8, "central": 1.8, "northeast": 1.5},
        hi="मलेरिया", te="మలేరియా",
    ),
    "Cholera": dict(
        base=0.12, peak=31, amp=0.9, cfr=0.01, hosp=0.20, los=3.0, icu=0.02, icu_los=3.0,
        R0=2.0, incubation=2.0, infectious=5.0, mode="Water-borne",
        zone={"south": 0.7, "east": 1.6, "north": 1.0, "west": 1.0, "central": 1.0, "northeast": 1.2},
        hi="हैजा", te="కలరా",
    ),
    "Typhoid": dict(
        base=1.2, peak=25, amp=0.5, cfr=0.005, hosp=0.12, los=6.0, icu=0.02, icu_los=5.0,
        R0=2.5, incubation=10.0, infectious=14.0, mode="Water/food-borne",
        zone={"south": 1.0, "east": 1.1, "north": 1.2, "west": 1.0, "central": 1.0, "northeast": 1.0},
        hi="टाइफाइड", te="టైఫాయిడ్",
    ),
    "Influenza": dict(
        base=2.0, peak=3, amp=0.7, peak2=30, amp2=0.5, cfr=0.004, hosp=0.05, los=4.0,
        icu=0.08, icu_los=6.0, R0=1.5, incubation=2.0, infectious=4.0, mode="Respiratory",
        zone={"south": 1.0, "east": 1.0, "north": 1.2, "west": 1.0, "central": 1.0, "northeast": 1.0},
        hi="इन्फ्लुएंजा", te="ఇన్ఫ్లుఎంజా",
    ),
    "COVID-19": dict(
        base=0.4, peak=0, amp=0.0, cfr=0.006, hosp=0.06, los=7.0, icu=0.15, icu_los=9.0,
        R0=2.5, incubation=4.0, infectious=7.0, mode="Respiratory",
        zone={"south": 1.0, "east": 1.0, "north": 1.0, "west": 1.1, "central": 1.0, "northeast": 1.0},
        waves=[(3, 18.0), (28, 2.5), (75, 2.0), (128, 3.0), (190, 1.5), (238, 1.2)],
        hi="कोविड-19", te="కోవిడ్-19",
    ),
    "Acute Diarrhoeal Disease": dict(
        base=1.5, peak=29, amp=0.7, cfr=0.002, hosp=0.08, los=3.0, icu=0.01, icu_los=3.0,
        R0=1.8, incubation=2.0, infectious=5.0, mode="Water-borne",
        zone={"south": 0.9, "east": 1.4, "north": 1.1, "west": 1.0, "central": 1.1, "northeast": 1.2},
        hi="तीव्र दस्त रोग", te="తీవ్ర విరేచన వ్యాధి",
    ),
    "Chikungunya": dict(
        base=0.25, peak=38, amp=0.9, cfr=0.0005, hosp=0.05, los=4.0, icu=0.01, icu_los=3.0,
        R0=2.0, incubation=4.0, infectious=6.0, mode="Vector-borne",
        zone={"south": 1.5, "east": 1.0, "north": 0.9, "west": 1.1, "central": 0.9, "northeast": 0.8},
        hi="चिकनगुनिया", te="చికున్‌గున్యా",
    ),
    "Acute Encephalitis Syndrome": dict(
        base=0.08, peak=33, amp=0.9, cfr=0.12, hosp=0.9, los=8.0, icu=0.25, icu_los=7.0,
        R0=1.2, incubation=7.0, infectious=7.0, mode="Vector-borne",
        zone={"south": 0.6, "east": 1.8, "north": 1.5, "west": 0.6, "central": 1.0, "northeast": 1.6},
        hi="तीव्र मस्तिष्क ज्वर सिंड्रोम", te="తీవ్ర మెదడువాపు సిండ్రోమ్",
    ),
}

SEVERITY_ORDER = ["Low", "Medium", "High", "Critical"]

# Translations for alert text (English / Hindi / Telugu).
SEVERITY_I18N = {
    "hi": {"Low": "कम", "Medium": "मध्यम", "High": "उच्च", "Critical": "गंभीर"},
    "te": {"Low": "తక్కువ", "Medium": "మధ్యస్థం", "High": "అధికం", "Critical": "తీవ్రం"},
}
ALERT_TEMPLATES = {
    "en": "{disease} cases in {district} are {ratio:.1f}x the expected level ({cases} vs about {expected:.0f}) in the week of {week}.",
    "hi": "{district} में {disease} के मामले अपेक्षित स्तर से {ratio:.1f} गुना अधिक हैं ({cases} बनाम लगभग {expected:.0f}), सप्ताह {week}।",
    "te": "{district}లో {disease} కేసులు ఆశించిన స్థాయికి {ratio:.1f} రెట్లు ఎక్కువ ({cases} vs సుమారు {expected:.0f}), వారం {week}.",
}


def disease_name(name: str, lang: str = "en") -> str:
    if lang in ("hi", "te") and name in DISEASES:
        return DISEASES[name][lang]
    return name
