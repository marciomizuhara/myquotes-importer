import os
from pathlib import Path

# -------------------------------
# Base directories
# -------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
INPUT_DIR = DATA_DIR / "input"
OUTPUT_DIR = DATA_DIR / "output"

# -------------------------------
# Files
# -------------------------------
INPUT_FILE = INPUT_DIR / "My Clippings.txt"
EXCEL_FILE = OUTPUT_DIR / "quotes.xlsx"
CACHE_FILE = DATA_DIR / "quote_cache.json"

# -------------------------------
# Backup (Kindle)
# -------------------------------
BACKUP_DIR = Path(r"C:\Users\marci\Desktop\myclippings_backup")

# -------------------------------
# Import rules
# -------------------------------
CUTOFF_BOOK_ID = 63

# -------------------------------
# Vocabulary translation
# -------------------------------
# Load secrets from the local .env file (GEMINI_API_KEY, DATABASE_URL).
# An existing environment variable takes precedence.
_env_file = BASE_DIR / ".env"
if _env_file.is_file():
    for _line in _env_file.read_text(encoding="utf-8-sig").splitlines():
        _name, _sep, _value = _line.strip().partition("=")
        if _sep and _name.strip() in ("GEMINI_API_KEY", "DATABASE_URL") and not os.getenv(_name.strip(), "").strip():
            _value = _value.strip()
            if len(_value) >= 2 and _value[0] == _value[-1] and _value[0] in ("'", '"'):
                _value = _value[1:-1]
            if _value:
                os.environ[_name.strip()] = _value

ENABLE_VOCABULARY_TRANSLATION = True
