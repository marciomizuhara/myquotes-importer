from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from pathlib import Path
import os

# -------------------------------
# App & Database
# -------------------------------
app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
_env = BASE_DIR / ".env"
if _env.is_file():
    for _line in _env.read_text(encoding="utf-8-sig").splitlines():
        _n, _sep, _v = _line.strip().partition("=")
        if _sep and _n.strip() and not os.getenv(_n.strip(), "").strip():
            os.environ[_n.strip()] = _v.strip().strip("'\"")

# Ajuste o caminho se o banco estiver em outro lugar
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ['DATABASE_URL']

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
