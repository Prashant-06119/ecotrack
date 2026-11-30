"""Public website routes: landing page and waste segregation guide."""

from flask import render_template

from app.public import public_bp
from app.services.analytics_service import get_public_impact_stats


@public_bp.route("/", methods=["GET"])
def index():
    """Render the public EcoTrack landing page with live platform stats."""
    stats = get_public_impact_stats()
    return render_template("public/index.html", stats=stats)


@public_bp.route("/segregation-guide", methods=["GET"])
def segregation_guide():
    """Render the Waste Segregation Guide page."""
    return render_template("public/segregation_guide.html")
