import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Optional, Union


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_FOLDER = PROJECT_ROOT / "database"
DATABASE_PATH = DATABASE_FOLDER / "baggage.db"

CATEGORIES = {"Suitcase", "Backpack", "Handbag"}
DIRECTIONS = {"In", "Out"}


def _database_path(db_path: Optional[Union[str, Path]] = None) -> Path:
    """Return a database path and create its folder when needed."""
    path = Path(db_path) if db_path is not None else DATABASE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def create_database(db_path: Optional[Union[str, Path]] = None) -> Path:
    """Create the SQLite database and baggage_events table if they do not exist."""
    path = _database_path(db_path)

    create_table_sql = """
        CREATE TABLE IF NOT EXISTS baggage_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            tracking_id TEXT NOT NULL,
            category TEXT NOT NULL,
            direction TEXT NOT NULL,
            crossed_at TEXT NOT NULL,
            UNIQUE (session_id, tracking_id)
        )
    """

    try:
        with closing(sqlite3.connect(str(path))) as connection:
            with connection:
                connection.execute(create_table_sql)
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not create the baggage database: {error}") from error

    return path


def insert_baggage_event(
    session_id,
    tracking_id,
    category,
    direction,
    crossed_at=None,
    db_path: Optional[Union[str, Path]] = None,
):
    """Insert one baggage crossing event and return its event ID.

    The UNIQUE(session_id, tracking_id) constraint prevents a repeated
    tracking ID from being stored more than once in the same session.
    """
    if category not in CATEGORIES:
        raise ValueError("category must be Suitcase, Backpack, or Handbag")
    if direction not in DIRECTIONS:
        raise ValueError("direction must be In or Out")
    if session_id is None or str(session_id).strip() == "":
        raise ValueError("session_id is required")
    if tracking_id is None or str(tracking_id).strip() == "":
        raise ValueError("tracking_id is required")

    if crossed_at is None:
        crossed_at = datetime.now().isoformat(timespec="seconds")
    elif isinstance(crossed_at, datetime):
        crossed_at = crossed_at.isoformat(timespec="seconds")

    path = _database_path(db_path)
    create_database(path)

    insert_sql = """
        INSERT INTO baggage_events
            (session_id, tracking_id, category, direction, crossed_at)
        VALUES (?, ?, ?, ?, ?)
    """

    try:
        with closing(sqlite3.connect(str(path))) as connection:
            with connection:
                cursor = connection.execute(
                    insert_sql,
                    (str(session_id), str(tracking_id), category, direction, str(crossed_at)),
                )
                return cursor.lastrowid
    except sqlite3.IntegrityError as error:
        raise sqlite3.IntegrityError(
            f"Duplicate baggage event for session '{session_id}' "
            f"and tracking ID '{tracking_id}'"
        ) from error
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not insert the baggage event: {error}") from error


def get_baggage_events(
    session_id=None,
    db_path: Optional[Union[str, Path]] = None,
):
    """Return baggage events as dictionaries, optionally filtered by session ID."""
    path = _database_path(db_path)
    create_database(path)

    try:
        with closing(sqlite3.connect(str(path))) as connection:
            connection.row_factory = sqlite3.Row

            if session_id is None:
                rows = connection.execute(
                    """
                    SELECT event_id, session_id, tracking_id,
                           category, direction, crossed_at
                    FROM baggage_events
                    ORDER BY event_id
                    """
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT event_id, session_id, tracking_id,
                           category, direction, crossed_at
                    FROM baggage_events
                    WHERE session_id = ?
                    ORDER BY event_id
                    """,
                    (str(session_id),),
                ).fetchall()

            return [dict(row) for row in rows]
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not retrieve baggage events: {error}") from error


# Make the database available automatically when this module is imported.
create_database()
