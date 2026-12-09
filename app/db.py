import psycopg
from flask import current_app
from psycopg.rows import dict_row


def get_connection():
    """Open a new database connection for the current request.

    Use it as `with get_connection() as conn:`. When the block ends, psycopg
    commits (or rolls back if there was an error) and closes the connection.
    Rows come back as dicts, for example {"id": 1, "status": "PENDING"}.
    """
    config = current_app.config
    return psycopg.connect(
        host=config["DB_HOST"],
        port=config["DB_PORT"],
        dbname=config["DB_NAME"],
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        connect_timeout=3,
        row_factory=dict_row,
    )
