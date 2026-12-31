import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.database import (
    clear_database,
    create_processing_session,
    get_baggage_events,
    get_processing_session,
    get_processing_sessions,
    insert_baggage_event,
)


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_directory.name) / "test_baggage.db"

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_insert_and_retrieve_sample_records(self):
        first_id = insert_baggage_event(
            "session-001",
            101,
            "Suitcase",
            "In",
            "2026-12-28 12:14:36",
            db_path=self.db_path,
        )
        insert_baggage_event(
            "session-001",
            102,
            "Backpack",
            "Out",
            "2026-12-28 12:15:00",
            db_path=self.db_path,
        )

        events = get_baggage_events(db_path=self.db_path)
        session_events = get_baggage_events("session-001", db_path=self.db_path)

        self.assertEqual(len(events), 2)
        self.assertEqual(len(session_events), 2)
        self.assertEqual(first_id, 1)
        self.assertEqual(session_events[0]["tracking_id"], "101")
        self.assertEqual(session_events[0]["category"], "Suitcase")

    def test_duplicate_session_and_tracking_id_is_rejected(self):
        insert_baggage_event(
            "session-002",
            201,
            "Handbag",
            "In",
            "2026-12-28 12:20:00",
            db_path=self.db_path,
        )

        with self.assertRaises(sqlite3.IntegrityError):
            insert_baggage_event(
                "session-002",
                201,
                "Handbag",
                "Out",
                "2026-12-28 12:21:00",
                db_path=self.db_path,
            )

    def test_processing_session_is_stored_and_retrieved(self):
        create_processing_session(
            "session-003",
            "airport.mp4",
            "horizontal",
            0.55,
            db_path=self.db_path,
        )

        session = get_processing_session("session-003", db_path=self.db_path)
        self.assertEqual(session["video_name"], "airport.mp4")
        self.assertEqual(session["status"], "queued")

    def test_clear_database_removes_events_and_sessions(self):
        create_processing_session(
            "session-004",
            "baggage.mp4",
            "vertical",
            0.5,
            db_path=self.db_path,
        )
        insert_baggage_event(
            "session-004",
            301,
            "Backpack",
            "In",
            "2026-12-28 12:30:00",
            db_path=self.db_path,
        )

        clear_database(db_path=self.db_path)

        self.assertEqual(get_baggage_events(db_path=self.db_path), [])
        self.assertEqual(get_processing_sessions(db_path=self.db_path), [])


if __name__ == "__main__":
    unittest.main()
