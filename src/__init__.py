import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv() 

API_KEY = os.getenv("API_KEY") or os.getenv("GEMINI_API_KEY")

BASE_URL = "https://support.optisigns.com/api/v2/help_center"
LOCALE = "en-us"
MAX_ARTICLES = int(os.getenv("MAX_ARTICLES") or 0)

DATA_DIR = Path(os.getenv("DATA_DIR", "data"))