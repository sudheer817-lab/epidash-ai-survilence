"""Runtime configuration, read from environment variables."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("EPIDASH_DATA_DIR", BASE_DIR / "data"))
DB_PATH = DATA_DIR / "epidash.db"

# Optional: protect the API with a key (clients send it as the X-API-Key header).
API_KEY = os.getenv("EPIDASH_API_KEY") or None

# Optional: enable the LLM-backed assistant. Without a key the assistant runs in
# offline, rule-based mode and answers only from computed facts.
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY") or None
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
