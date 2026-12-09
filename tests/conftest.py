from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv
from psycopg import sql

from app import create_app
from app.config import read_db_settings

# Locally the DB_* settings come from .env. In CI there is no .env: the workflow
# sets the variables, and load_dotenv never replaces a variable that is already set.
load_dotenv()

SCHEMA_FILE = Path(__file__).parent.parent / "db" / "schema.sql"


def connect(dbname):
    """Open an autocommit connection to `dbname` on the configured server."""
    settings = read_db_settings()
    return psycopg.connect(
        host=settings["DB_HOST"],
        port=settings["DB_PORT"],
        dbname=dbname,
        user=settings["DB_USER"],
        password=settings["DB_PASSWORD"],
        connect_timeout=3,
        autocommit=True,  # CREATE DATABASE can't run inside a transaction
    )


@pytest.fixture(scope="session")
def database_name():
    """Create <DB_NAME>_test if it is missing and load a fresh schema into it, once per run."""
    name = read_db_settings()["DB_NAME"] + "_test"

    # The tests empty every table in this database, so it must never be a real one.
    if not name.endswith("_test"):
        pytest.exit(f"Refusing to run tests against database {name}: its name must end in _test")

    # The "postgres" database always exists, so connect to it to create ours.
    with connect("postgres") as conn:
        found = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if found is None:
            # A database name is an identifier, not a value, so it can't be a %s
            # parameter. sql.Identifier quotes it safely.
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))

    # Drop the tables from the last run so they always match the current schema.sql.
    with connect(name) as conn:
        conn.execute("DROP TABLE IF EXISTS transfers, recipients, customers")
        conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))

    return name


@pytest.fixture
def client(database_name):
    """A test client for an app that uses the test database, with every table empty."""
    with connect(database_name) as conn:
        conn.execute("TRUNCATE transfers, recipients, customers RESTART IDENTITY")
    app = create_app({"TESTING": True, "DB_NAME": database_name})
    return app.test_client()


@pytest.fixture
def db(database_name):
    """A connection to the test database, so a test can insert the rows it needs.

    It is autocommit, so each insert is visible to the app straight away. Tests
    use it together with `client`, which empties the tables first.
    """
    with connect(database_name) as conn:
        yield conn
