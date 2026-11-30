"""Public landing and informational pages blueprint."""

from flask import Blueprint

public_bp = Blueprint("public", __name__)

from app.public import routes  # noqa: F401, E402
