import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
AUTH_FILE = ROOT / ".auth" / "token.json"
BASE_URL = "https://neapi.hoymiles.com"
LOGIN_URL = "https://global.hoymiles.com/website/login"
USER = os.getenv("HOYMILES_USER", "")
PASSWORD = os.getenv("HOYMILES_PASSWORD", "")
REQUESTS_PER_SECOND = float(os.getenv("REQUESTS_PER_SECOND", "1"))
PLANT_URL = "https://global.hoymiles.com/website/plant/detail/{sid}/layout"
