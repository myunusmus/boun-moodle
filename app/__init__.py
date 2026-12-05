"""BOUN Moodle - application factory.

`create_app()` wires together configuration, extensions (database, migrations,
JWT), JSON error handlers, the versioned REST API blueprint and CLI commands.
"""
from __future__ import annotations

from dotenv import load_dotenv

# Load .env BEFORE importing config, because Config reads os.environ at import time.
load_dotenv()

from flask import Flask, jsonify  # noqa: E402

from .config import Config  # noqa: E402
from .extensions import db, jwt, migrate  # noqa: E402


def create_app(config_object: type = Config) -> Flask:
    """Create and configure a Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(config_object)

    from .auth.secrets_check import check_secrets
    check_secrets(app)   # production must not run with placeholder secrets

    from .auth.https import init_https
    init_https(app)      # ProxyFix behind Cloud Run + HSTS / security headers

    app.json.sort_keys = False      # keep fields in the order to_dict() defines
    app.json.ensure_ascii = False   # return "Ayşe", not "Ay\u015fe"
    # Raw UTF-8 needs an explicit charset, or browsers may decode it as Latin-1
    # and show "AyÅŸe" instead of "Ayşe".
    app.json.mimetype = "application/json; charset=utf-8"

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)

    # Import models so SQLAlchemy / Flask-Migrate know every table.
    from . import models  # noqa: F401

    from .errors import register_error_handlers
    register_error_handlers(app)

    from .api import api_bp
    app.register_blueprint(api_bp)

    from .cli import register_cli
    register_cli(app)

    @app.get("/")
    def index():
        """Landing response for the bare URL, pointing to the API and its docs."""
        return jsonify(
            service="BOUN Moodle API",
            version="v1",
            api="/api/v1",
            health="/health",
            docs="docs/API.md in the repository",
        ), 200

    @app.get("/health")
    def health():
        """Liveness probe used by Cloud Run / load balancers."""
        return jsonify(status="ok"), 200

    return app
