"""Pandas and NumPy analytics for baggage events stored in SQLite."""

from pathlib import Path
from typing import Optional, Union

import numpy as np
import pandas as pd

from src.database import get_baggage_events


CATEGORIES = ("Suitcase", "Backpack", "Handbag")
DIRECTIONS = ("In", "Out")


def load_baggage_events(
    db_path: Optional[Union[str, Path]] = None,
    session_id: Optional[str] = None,
    category: Optional[str] = None,
    direction: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    """Load baggage events from SQLite into a DataFrame."""
    records = get_baggage_events(
        session_id=session_id,
        db_path=db_path,
        category=category,
        direction=direction,
        start_date=start_date,
        end_date=end_date,
    )
    columns = [
        "event_id",
        "session_id",
        "tracking_id",
        "category",
        "direction",
        "crossed_at",
    ]
    dataframe = pd.DataFrame(records, columns=columns)
    if dataframe.empty:
        return dataframe

    dataframe["category"] = dataframe["category"].astype("string").str.strip()
    dataframe["direction"] = dataframe["direction"].astype("string").str.strip()
    dataframe["crossed_at"] = pd.to_datetime(
        dataframe["crossed_at"], errors="coerce"
    )
    return dataframe


# A concise alias that is useful for beginner applications.
load_baggage_data = load_baggage_events


def calculate_total_baggage_count(dataframe: pd.DataFrame) -> int:
    """Return the number of unique baggage crossings."""
    if dataframe is None or dataframe.empty:
        return 0
    if "session_id" not in dataframe or "tracking_id" not in dataframe:
        return int(len(dataframe))
    return int(dataframe.drop_duplicates(["session_id", "tracking_id"]).shape[0])


# Alternate name kept for clear and reusable call sites.
calculate_total_count = calculate_total_baggage_count


def calculate_category_counts(dataframe: pd.DataFrame) -> dict[str, int]:
    """Return counts for the four supported baggage categories."""
    counts = {category: 0 for category in CATEGORIES}
    if dataframe is None or dataframe.empty or "category" not in dataframe:
        return counts

    categories = dataframe["category"].astype("string").str.strip()
    categories = categories.str.title().replace(
        {
            "Suitcases": "Suitcase",
            "Backpacks": "Backpack",
            "Handbags": "Handbag",
        }
    )
    for category in CATEGORIES:
        counts[category] = int(categories.eq(category).sum())
    return counts


get_category_counts = calculate_category_counts


def calculate_session_counts(dataframe: pd.DataFrame) -> dict[str, int]:
    """Return unique baggage counts grouped by processing session."""
    if dataframe is None or dataframe.empty:
        return {}
    if "session_id" not in dataframe or "tracking_id" not in dataframe:
        return {}
    unique_events = dataframe.drop_duplicates(["session_id", "tracking_id"])
    counts = unique_events.groupby("session_id").size()
    return {str(session): int(count) for session, count in counts.items()}


def calculate_direction_counts(dataframe: pd.DataFrame) -> dict[str, int]:
    """Return incoming and outgoing event counts using database labels."""
    counts = {direction: 0 for direction in DIRECTIONS}
    if dataframe is None or dataframe.empty or "direction" not in dataframe:
        return counts

    directions = dataframe["direction"].astype("string").str.strip().str.title()
    for direction in DIRECTIONS:
        counts[direction] = int(directions.eq(direction).sum())
    return counts


def calculate_incoming_outgoing_counts(
    dataframe: pd.DataFrame,
) -> dict[str, int]:
    """Return incoming/outgoing counts with human-readable keys."""
    counts = calculate_direction_counts(dataframe)
    return {"incoming": counts["In"], "outgoing": counts["Out"]}


def _normalize_interval(interval: Union[str, int]) -> str:
    """Convert a simple interval name or minute count to a pandas offset."""
    if isinstance(interval, int):
        if interval <= 0:
            raise ValueError("interval must be positive")
        return f"{interval}min"

    normalized = str(interval).strip().lower()
    aliases = {
        "hour": "1h",
        "hourly": "1h",
        "day": "1d",
        "daily": "1d",
        "minute": "1min",
    }
    return aliases.get(normalized, normalized)


def group_baggage_events(
    dataframe: pd.DataFrame,
    interval: Union[str, int] = "1h",
) -> pd.DataFrame:
    """Group valid baggage timestamps into configurable time intervals."""
    empty = pd.DataFrame(columns=["interval_start", "baggage_count"])
    if dataframe is None or dataframe.empty or "crossed_at" not in dataframe:
        return empty

    timestamps = pd.to_datetime(dataframe["crossed_at"], errors="coerce")
    valid = timestamps.dropna()
    if valid.empty:
        return empty

    offset = _normalize_interval(interval)
    traffic = pd.DataFrame({"crossed_at": valid})
    traffic["interval_start"] = traffic["crossed_at"].dt.floor(offset)
    grouped = (
        traffic.groupby("interval_start", as_index=False)
        .size()
        .rename(columns={"size": "baggage_count"})
        .sort_values("interval_start")
        .reset_index(drop=True)
    )
    return grouped


calculate_baggage_traffic = group_baggage_events
group_by_time_interval = group_baggage_events


def get_baggage_traffic_over_time(
    dataframe: pd.DataFrame,
    interval: Union[str, int] = "1h",
) -> pd.DataFrame:
    """Return baggage event traffic grouped over time."""
    return group_baggage_events(dataframe, interval=interval)


def identify_peak_traffic_intervals(
    dataframe: pd.DataFrame,
    interval: Union[str, int] = "1h",
) -> pd.DataFrame:
    """Return intervals with the highest baggage traffic."""
    traffic = group_baggage_events(dataframe, interval=interval)
    if traffic.empty:
        return traffic

    maximum = traffic["baggage_count"].max()
    peaks = traffic.loc[
        traffic["baggage_count"].eq(maximum)
    ].reset_index(drop=True)
    return peaks


identify_peak_traffic = identify_peak_traffic_intervals


def calculate_average_baggage_flow(
    dataframe: pd.DataFrame,
    interval: Union[str, int] = "1h",
) -> float:
    """Return the NumPy mean baggage count for populated time intervals."""
    traffic = group_baggage_events(dataframe, interval=interval)
    if traffic.empty:
        return 0.0

    counts = traffic["baggage_count"].to_numpy(dtype=float)
    return float(np.mean(counts))
