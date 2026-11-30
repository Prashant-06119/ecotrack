"""Vercel Flask entry point for EcoTrack."""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

os.environ.setdefault("FLASK_ENV", "production")

# Explicit top-level imports BEFORE binding `app` so Vercel's bundler traces all submodules
import app.public  # noqa: E402, F401
import app.auth  # noqa: E402, F401
import app.citizen  # noqa: E402, F401
import app.admin  # noqa: E402, F401
import app.staff  # noqa: E402, F401
import app.tracking  # noqa: E402, F401
from database.seed import seed  # noqa: E402
from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import User  # noqa: E402

app = create_app(os.getenv("FLASK_ENV", "production"))
_db_initialized = False


@app.before_request
def _ensure_vercel_sqlite_seeded():
    """Lazily initialize /tmp SQLite on first request when no external DB is set."""
    global _db_initialized
    if _db_initialized:
        return
    if app.config.get("SQLALCHEMY_DATABASE_URI", "").startswith("sqlite:"):
        db.create_all()
        if User.query.count() == 0:
            seed()
    _db_initialized = True
