from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE / "config"
RAW_DIR = BASE / "raw"
DATA_DIR = BASE / "data"
PROCESSED_RAW_DIR = BASE / "processed_raw"
PROCESSED_DIR = BASE / "processed"
DB_PATH = DATA_DIR / "financas.db"
