import os

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path=None):
        """Fallback .env reader if python-dotenv is not installed."""
        if not dotenv_path or not os.path.exists(dotenv_path):
            return False
        with open(dotenv_path, "r", encoding="utf-8") as env_file:
            for line in env_file:
                cleaned = line.strip()
                if not cleaned or cleaned.startswith("#") or "=" not in cleaned:
                    continue
                key, value = cleaned.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return True

# Anchor all project paths to the repository root folder
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
DB_PATH = os.path.join(BASE_DIR, "railway.db")
EXPORTS_DIR = os.path.join(BASE_DIR, "exports")

load_dotenv(dotenv_path=ENV_PATH)

API_KEY = os.getenv("RAILRADAR_API_KEY", "").strip()
BASE_URL = "https://api.railradar.in"
REQUEST_TIMEOUT = 12  # seconds

# Cache lifetimes (in hours) to preserve RailRadar's 500 req/month free quota
SCHEDULE_CACHE_HOURS = 24
LOOKUP_CACHE_HOURS = 24
BETWEEN_CACHE_HOURS = 6
