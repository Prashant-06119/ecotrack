"""Citizen panel blueprint."""

from flask import Blueprint

citizen_bp = Blueprint("citizen", __name__)

from app.citizen import routes  # noqa: F401, E402
