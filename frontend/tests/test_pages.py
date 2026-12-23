"""Smoke-test every page with Streamlit's AppTest. Needs the backend running (default http://127.0.0.1:8000).

Run:  cd frontend && python -m pytest tests -q
"""
import os
import sys
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
API = os.getenv("EPIDASH_API_URL", "http://127.0.0.1:8000")

try:
    requests.get(API + "/health", timeout=3).raise_for_status()
    UP = True
except Exception:
    UP = False

pytestmark = pytest.mark.skipif(not UP, reason="backend not running")

from streamlit.testing.v1 import AppTest  # noqa: E402

from i18n import NAV  # noqa: E402


def _run(page, lang="en", disease="Dengue"):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    at.session_state["page"] = page
    at.session_state["lang"] = lang
    at.session_state["disease"] = disease
    at.run()
    return at


@pytest.mark.parametrize("page", NAV)
def test_page_renders(page):
    at = _run(page)
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


@pytest.mark.parametrize("lang", ["hi", "te"])
def test_languages(lang):
    at = _run("overview", lang)
    assert not at.exception and not at.error


@pytest.mark.parametrize("disease", ["Cholera", "COVID-19", "Influenza"])
def test_other_diseases(disease):
    for page in ("overview", "forecast", "hotspots"):
        at = _run(page, disease=disease)
        assert not at.exception, (page, disease, [e.value for e in at.exception])
