import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.analytics import (
    calculate_average_baggage_flow,
    calculate_category_counts,
    calculate_incoming_outgoing_counts,
    calculate_total_baggage_count,
    get_baggage_traffic_over_time,
    identify_peak_traffic_intervals,
    load_baggage_events,
)
from src.database import insert_baggage_event


class AnalyticsTest(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_directory.name) / "test_analytics.db"

    def tearDown(self):
        self.temp_directory.cleanup()

    def insert_sample_events(self):
        insert_baggage_event(
            "analytics-session", "1", "Suitcase", "In",
            "2026-12-28 12:10:00", db_path=self.db_path,
        )
        insert_baggage_event(
            "analytics-session", "2", "Backpack", "Out",
            "2026-12-28 12:25:00", db_path=self.db_path,
        )
        insert_baggage_event(
            "analytics-session", "3", "Suitcase", "In",
            "2026-12-28 13:05:00", db_path=self.db_path,
        )
        insert_baggage_event(
            "analytics-session", "4", "Handbag", "Out",
            "invalid timestamp", db_path=self.db_path,
        )

    def test_load_records_and_calculate_totals(self):
        self.insert_sample_events()
        dataframe = load_baggage_events(db_path=self.db_path)

        self.assertEqual(len(dataframe), 4)
        self.assertEqual(calculate_total_baggage_count(dataframe), 4)
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(dataframe["crossed_at"]))

    def test_category_and_direction_distribution(self):
        self.insert_sample_events()
        dataframe = load_baggage_events(db_path=self.db_path)

        self.assertEqual(
            calculate_category_counts(dataframe),
            {
                "Suitcase": 2,
                "Backpack": 1,
                "Handbag": 1,
            },
        )
        self.assertEqual(
            calculate_incoming_outgoing_counts(dataframe),
            {"incoming": 2, "outgoing": 2},
        )

    def test_hourly_grouping_peak_and_average(self):
        self.insert_sample_events()
        dataframe = load_baggage_events(db_path=self.db_path)
        traffic = get_baggage_traffic_over_time(dataframe, interval="1h")

        self.assertEqual(len(traffic), 2)
        self.assertEqual(traffic["baggage_count"].tolist(), [2, 1])

        peaks = identify_peak_traffic_intervals(dataframe, interval="1h")
        self.assertEqual(len(peaks), 1)
        self.assertEqual(peaks["baggage_count"].iloc[0], 2)
        self.assertEqual(calculate_average_baggage_flow(dataframe, "1h"), 1.5)

    def test_configurable_interval_grouping(self):
        self.insert_sample_events()
        dataframe = load_baggage_events(db_path=self.db_path)
        traffic = get_baggage_traffic_over_time(dataframe, interval=30)

        self.assertGreater(len(traffic), 0)
        self.assertIn("baggage_count", traffic)

    def test_empty_database_handling(self):
        dataframe = load_baggage_events(db_path=self.db_path)

        self.assertTrue(dataframe.empty)
        self.assertEqual(calculate_total_baggage_count(dataframe), 0)
        self.assertEqual(
            calculate_category_counts(dataframe),
            {
                "Suitcase": 0,
                "Backpack": 0,
                "Handbag": 0,
            },
        )
        self.assertEqual(
            calculate_incoming_outgoing_counts(dataframe),
            {"incoming": 0, "outgoing": 0},
        )
        self.assertTrue(get_baggage_traffic_over_time(dataframe).empty)
        self.assertTrue(
            identify_peak_traffic_intervals(dataframe).empty
        )
        self.assertEqual(calculate_average_baggage_flow(dataframe), 0.0)


if __name__ == "__main__":
    unittest.main()
