"""EcoTrack Flask application factory."""

import os
from flask import Flask, jsonify
from sqlalchemy import text

from config import CONFIG_MAP, _build_database_uri
from app.extensions import csrf, db, login_manager, migrate


def create_app(config_name: str | None = None, *, require_shared_database: bool = False) -> Flask:
    """Create and configure the EcoTrack Flask application."""
    app = Flask(__name__)

    selected_env = config_name or os.getenv("FLASK_ENV", "development")
    config_class = CONFIG_MAP.get(selected_env, CONFIG_MAP["development"])
    app.config.from_object(config_class)
    if selected_env != "testing":
        app.config["SQLALCHEMY_DATABASE_URI"] = _build_database_uri()
        app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", config_class.SECRET_KEY)
    if require_shared_database or (selected_env == "production" and os.getenv("VERCEL")):
        uri = app.config["SQLALCHEMY_DATABASE_URI"]
        if not os.getenv("DATABASE_URL") or not uri.startswith(("mysql+pymysql://", "postgresql+psycopg2://")):
            raise RuntimeError("Serverless EcoTrack requires a persistent MySQL or PostgreSQL DATABASE_URL.")
        if len(os.getenv("SECRET_KEY", "").strip()) < 32 or app.config["SECRET_KEY"] in ("dev-insecure-secret-key-change-in-prod", "change-me-to-a-long-random-secret-key"):
            raise RuntimeError("Set a strong, shared SECRET_KEY (at least 32 characters).")

    # Initialize Flask extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)

    # Register blueprints
    from app.public import public_bp
    from app.auth import auth_bp
    from app.citizen import citizen_bp
    from app.admin import admin_bp
    from app.staff import staff_bp
    from app.tracking import tracking_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(citizen_bp, url_prefix="/citizen")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(staff_bp, url_prefix="/staff")
    app.register_blueprint(tracking_bp, url_prefix="/api/tracking")

    # Health check endpoint for Docker & cloud load balancers
    @app.route("/health", methods=["GET"])
    def health_check():
        """Verify application and database connectivity."""
        try:
            db.session.execute(text("SELECT 1 FROM users LIMIT 1"))
            return jsonify({"status": "healthy", "database": "connected"}), 200
        except Exception as exc:
            app.logger.warning("Database health check failed", exc_info=True)
            return jsonify({"status": "unhealthy", "database": "unavailable"}), 503

    @app.cli.command("init-db")
    def init_db():
        """Create missing tables without deleting existing data."""
        db.create_all()
        print("Database schema initialized.")

    # Prevent private, role-specific responses from being shared or cached.
    @app.after_request
    def no_private_cache(response):
        from flask import request
        if request.path.startswith(("/citizen", "/admin", "/staff", "/api/tracking", "/auth")):
            response.headers["Cache-Control"] = "private, no-store"
        return response

    # Error handlers
    from flask import render_template

    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("errors/403.html"), 403

    @app.errorhandler(500)
    def internal_error(e):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    return app
