import psycopg
from flask import Flask, current_app

from app.config import read_db_settings
from app.routes import bp


def create_app(overrides=None):
    """Build the Flask app. `overrides` replaces config values; the tests use it."""
    app = Flask(__name__)
    app.config.update(read_db_settings())
    if overrides:
        app.config.update(overrides)

    app.register_blueprint(bp)

    # Every error is JSON: clients never get an HTML page or a stack trace.
    app.register_error_handler(404, not_found)
    app.register_error_handler(405, method_not_allowed)
    app.register_error_handler(500, internal_error)
    app.register_error_handler(psycopg.OperationalError, database_unreachable)
    return app


def not_found(error):
    return {"error": "Not found"}, 404


def method_not_allowed(error):
    # A 405 must say which methods the URL does accept. Werkzeug already knows them.
    return {"error": "Method not allowed"}, 405, {"Allow": ", ".join(error.valid_methods)}


def internal_error(error):
    # Flask has already logged the stack trace. The client gets no details.
    return {"error": "Internal server error"}, 500


def database_unreachable(error):
    # psycopg raises OperationalError when it can't connect or the connection drops.
    # Log the reason (server down, wrong password, ...) for whoever runs the service.
    current_app.logger.error("Database unreachable: %s", error)
    return {"status": "error", "error": "Database unreachable"}, 503
