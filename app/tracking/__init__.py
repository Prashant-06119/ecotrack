"""Real-time GPS tracking blueprint."""

from flask import Blueprint

tracking_bp = Blueprint("tracking", __name__)

from app.tracking import routes  # noqa: E402, F401
