"""Flask application factory and entry point."""

import os
import secrets
from pathlib import Path
from flask import Flask, jsonify, request, session

from backend.config import Config
from cloud.cloud_service import FirebaseCloudService
from backend.database.init_db import init_database
from backend.extensions import db, limiter
from backend.routes.auth_routes import auth_bp
from backend.routes.dashboard_routes import dashboard_bp
from backend.routes.device_routes import device_bp
from backend.routes.driver_routes import driver_bp
from backend.routes.event_routes import event_bp
from backend.routes.location_routes import location_bp
from backend.routes.notification_routes import notification_bp
from backend.routes.trip_routes import trip_bp
from backend.routes.vehicle_routes import vehicle_bp

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "frontend" / "templates"),
        static_folder=str(PROJECT_ROOT / "frontend" / "static"),
    )
    app.config.from_object(config_class)
    weak = {"", "dev-only-insecure-key-change-in-env", "change-this-to-a-long-random-secret-key"}
    if app.config.get("SECRET_KEY") in weak:
        app.config["SECRET_KEY"] = secrets.token_hex(32)
        app.logger.warning("SECRET_KEY not set; using a temporary key (logins reset on restart).")

    db.init_app(app)
    app.extensions["cloud"] = FirebaseCloudService(
        enabled=app.config.get("FIREBASE_ENABLED", False),
        database_url=app.config.get("FIREBASE_DATABASE_URL", ""),
        service_account_path=str(PROJECT_ROOT / app.config.get("FIREBASE_SERVICE_ACCOUNT_PATH", "")),
        root_path=app.config.get("FIREBASE_ROOT_PATH", ""),
    )
    limiter.init_app(app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(vehicle_bp)
    app.register_blueprint(driver_bp)
    app.register_blueprint(device_bp)
    app.register_blueprint(trip_bp)
    app.register_blueprint(location_bp)
    app.register_blueprint(event_bp)
    app.register_blueprint(notification_bp)

    @app.context_processor
    def inject_globals():
        return {
            "system_mode": app.config.get("SYSTEM_MODE", "SIMULATION"),
            "sms_provider": app.config.get("SMS_PROVIDER", "mock"),
            "current_username": session.get("username", ""),
            "current_full_name": session.get("full_name", "Owner"),
        }

    # Security response headers
    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Clean JSON error handlers for API routes
    @app.errorhandler(404)
    def not_found(exc):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Resource not found."}), 404
        return exc

    @app.errorhandler(429)
    def rate_limited(exc):
        return (
            jsonify({"ok": False, "error": "Rate limit exceeded. Please try again shortly."}),
            429,
        )

    @app.errorhandler(500)
    def server_error(exc):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Internal server error."}), 500
        return exc

    # Ensure tables and default settings exist
    init_database(app)
    return app


app = create_app()


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)
