from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
API_DIR = APP_DIR.parent
ROOT_DIR = API_DIR.parent.parent
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "app.db"
MASTER_KEY_PATH = DATA_DIR / ".master.key"

API_HOST = "127.0.0.1"
API_PORT = 8000
