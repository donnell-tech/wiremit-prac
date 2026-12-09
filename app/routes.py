from flask import Blueprint

from app.db import get_connection

bp = Blueprint("routes", __name__)


@bp.get("/health")
def health():
    # If the database is down, get_connection() raises psycopg.OperationalError
    # and the handler in app/__init__.py answers 503.
    with get_connection() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}
