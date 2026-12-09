import os


def read_db_settings():
    """Read the database settings from the DB_* environment variables.

    All five are required. A missing one raises KeyError when the app is created,
    so a misconfigured server fails at startup, not on its first request.
    """
    return {
        "DB_HOST": os.environ["DB_HOST"],
        "DB_PORT": int(os.environ["DB_PORT"]),
        "DB_NAME": os.environ["DB_NAME"],
        "DB_USER": os.environ["DB_USER"],
        "DB_PASSWORD": os.environ["DB_PASSWORD"],
    }
