import os
import sys
import tempfile
from pathlib import Path

os.environ["EPIDASH_DATA_DIR"] = tempfile.mkdtemp(prefix="epidash_test_")
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.pop("EPIDASH_API_KEY", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c
