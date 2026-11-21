"""
Optional MySQL connection helper.

The app never needs a database to launch. Nothing in the current interface calls
get_connection(); it is here so future features (history, accounts, saved chats)
have one obvious place to connect.

Credentials come from config/settings.py, which reads them from the .env file.
The table definitions live in database/schema.sql.
"""
from config.settings import get_settings


def is_configured() -> bool:
    """True when enough database settings exist to attempt a connection."""
    settings = get_settings()
    return bool(settings.db_name and settings.db_user)


def get_connection():
    """
    Open a new MySQL connection, or raise RuntimeError with a readable reason.
    Remember to close the connection when you are done with it.
    """
    if not is_configured():
        raise RuntimeError("Database is not configured. Set DB_USER and DB_NAME in the .env file.")

    try:
        # The driver is imported here so the app starts even if PyMySQL is not installed.
        import pymysql
    except ImportError as error:
        raise RuntimeError("PyMySQL is not installed. Run: pip install pymysql") from error

    settings = get_settings()
    # CONFIGURATION: Add extra connection options (SSL, timeouts) to this call if you need them.
    return pymysql.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
        database=settings.db_name,
        charset="utf8mb4",
        connect_timeout=5,
    )


def database_status() -> str:
    """Short human-readable status, for display in the interface."""
    if not is_configured():
        return "Database: not configured (optional)"
    try:
        connection = get_connection()
        connection.close()
        return "Database: connected"
    except Exception as error:  # Any failure should be reported, never hidden.
        return f"Database: configured but not reachable ({error})"
