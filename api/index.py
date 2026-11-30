"""Vercel serverless WSGI entry point for EcoTrack."""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

os.environ.setdefault("FLASK_ENV", "production")

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import User  # noqa: E402

app = create_app(os.getenv("FLASK_ENV", "production"))

# Bootstrap ephemeral /tmp SQLite on Vercel when no external DATABASE_URL is configured
if app.config.get("SQLALCHEMY_DATABASE_URI", "").startswith("sqlite:"):
    with app.app_context():
        db.create_all()
        if User.query.count() == 0:
            try:
                from database.seed import seed

                seed()
            except Exception:
                db.session.rollback()
