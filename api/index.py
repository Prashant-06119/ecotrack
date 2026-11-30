"""Vercel serverless WSGI entry point for EcoTrack."""

import os
import sys
import traceback

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

os.environ.setdefault("FLASK_ENV", "production")

_db_initialized = False

try:
    from app import create_app
    from app.extensions import db
    from app.models import User

    app = create_app(os.getenv("FLASK_ENV", "production"))

    @app.before_request
    def _ensure_vercel_sqlite_seeded():
        """Lazily initialize /tmp SQLite on first request when no external DB is set."""
        global _db_initialized
        if _db_initialized:
            return
        if app.config.get("SQLALCHEMY_DATABASE_URI", "").startswith("sqlite:"):
            db.create_all()
            if User.query.count() == 0:
                from database.seed import seed

                seed()
        _db_initialized = True

except Exception:
    _startup_error = traceback.format_exc()
    print(_startup_error, file=sys.stderr)

    def app(environ, start_response):
        body = f"EcoTrack startup error:\n\n{_startup_error}".encode("utf-8")
        start_response(
            "500 Internal Server Error",
            [("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(body)))],
        )
        return [body]
