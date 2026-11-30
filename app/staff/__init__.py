"""Collection staff panel blueprint."""

from flask import Blueprint

staff_bp = Blueprint("staff", __name__)

from app.staff import routes  # noqa: F401, E402
