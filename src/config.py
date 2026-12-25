import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


API_KEY = os.getenv("API_KEY") or os.getenv("GEMINI_API_KEY")

BASE_URL = "https://support.optisigns.com/api/v2/help_center"
LOCALE = "en-us"
MAX_ARTICLES = int(os.getenv("MAX_ARTICLES") or 0)  # 0 = tất cả

STORE_NAME = os.getenv("STORE_NAME", "kb-mini-clone")
MODEL = os.getenv("MODEL", "gemini-3.5-flash-lite")

CHUNK_TOKENS = 500
CHUNK_OVERLAP = 80
URL_EVERY_CHARS = 800

PIPELINE_VERSION = "1"

DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
