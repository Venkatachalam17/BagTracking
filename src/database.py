import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any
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

    create_events_table_sql = """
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
    create_sessions_table_sql = """
        CREATE TABLE IF NOT EXISTS processing_sessions (
            session_id TEXT PRIMARY KEY,
            video_name TEXT NOT NULL,
            line_orientation TEXT NOT NULL,
            line_position REAL NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            completed_at TEXT,
            frame_count INTEGER DEFAULT 0,
            total_count INTEGER DEFAULT 0,
            category_counts TEXT,
            output_video TEXT,
            error_message TEXT
        )
    """

    try:
        with closing(sqlite3.connect(str(path))) as connection:
            with connection:
                connection.execute(create_events_table_sql)
                connection.execute(create_sessions_table_sql)
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not create the baggage database: {error}") from error

    return path


def create_processing_session(
    session_id: str,
    video_name: str,
    line_orientation: str,
    line_position: float,
    db_path: Optional[Union[str, Path]] = None,
) -> None:
    """Create a processing-session record."""
    path = _database_path(db_path)
    create_database(path)
    try:
        with closing(sqlite3.connect(str(path))) as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO processing_sessions
                        (session_id, video_name, line_orientation, line_position,
                         status, created_at)
                    VALUES (?, ?, ?, ?, 'queued', ?)
                    """,
                    (
                        str(session_id),
                        str(video_name),
                        str(line_orientation),
                        float(line_position),
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not create the processing session: {error}") from error


def update_processing_session(
    session_id: str,
    updates: dict[str, Any],
    db_path: Optional[Union[str, Path]] = None,
) -> None:
    """Update selected processing-session fields safely."""
    allowed = {
        "status",
        "completed_at",
        "frame_count",
        "total_count",
        "category_counts",
        "output_video",
        "error_message",
    }
    fields = [(key, value) for key, value in updates.items() if key in allowed]
    if not fields:
        return

    path = _database_path(db_path)
    create_database(path)
    set_clause = ", ".join(f"{key} = ?" for key, _ in fields)
    values = [value for _, value in fields]
    values.append(str(session_id))

    try:
        with closing(sqlite3.connect(str(path))) as connection:
            with connection:
                connection.execute(
                    f"UPDATE processing_sessions SET {set_clause} WHERE session_id = ?",
                    values,
                )
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not update the processing session: {error}") from error


def get_processing_sessions(
    db_path: Optional[Union[str, Path]] = None,
) -> list[dict[str, Any]]:
    """Return processing sessions ordered by newest first."""
    path = _database_path(db_path)
    create_database(path)
    try:
        with closing(sqlite3.connect(str(path))) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT * FROM processing_sessions
                ORDER BY created_at DESC
                """
            ).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not retrieve processing sessions: {error}") from error


def get_processing_session(
    session_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[dict[str, Any]]:
    """Return one processing session."""
    path = _database_path(db_path)
    create_database(path)
    try:
        with closing(sqlite3.connect(str(path))) as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                "SELECT * FROM processing_sessions WHERE session_id = ?",
                (str(session_id),),
            ).fetchone()
            return dict(row) if row else None
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not retrieve the processing session: {error}") from error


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
    category=None,
    direction=None,
    start_date=None,
    end_date=None,
):
    """Return baggage events with optional session, category, direction and date filters."""
    path = _database_path(db_path)
    create_database(path)

    try:
        with closing(sqlite3.connect(str(path))) as connection:
            connection.row_factory = sqlite3.Row
            clauses = []
            parameters = []
            if session_id:
                clauses.append("session_id = ?")
                parameters.append(str(session_id))
            if category:
                clauses.append("category = ?")
                parameters.append(str(category))
            if direction:
                clauses.append("direction = ?")
                parameters.append(str(direction))
            if start_date:
                clauses.append("DATE(crossed_at) >= DATE(?)")
                parameters.append(str(start_date))
            if end_date:
                clauses.append("DATE(crossed_at) <= DATE(?)")
                parameters.append(str(end_date))

            where_clause = f" WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = connection.execute(
                """
                SELECT event_id, session_id, tracking_id,
                       category, direction, crossed_at
                FROM baggage_events
                """
                + where_clause
                + " ORDER BY event_id",
                parameters,
            ).fetchall()

            return [dict(row) for row in rows]
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not retrieve baggage events: {error}") from error


def clear_database(db_path: Optional[Union[str, Path]] = None) -> None:
    """Delete all stored baggage events and processing sessions."""
    path = _database_path(db_path)
    create_database(path)
    try:
        with closing(sqlite3.connect(str(path))) as connection:
            with connection:
                connection.execute("DELETE FROM baggage_events")
                connection.execute("DELETE FROM processing_sessions")
    except sqlite3.Error as error:
        raise RuntimeError(f"Could not clear the baggage database: {error}") from error


# Make the database available automatically when this module is imported.
create_database()
