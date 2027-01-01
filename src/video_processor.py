"""Video-processing orchestration for the existing detection pipeline."""

from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from baggage_detector import process_video
from src.database import insert_baggage_event


def process_baggage_video(
    video_path: Path,
    output_path: Path,
    session_id: str,
    line_orientation: str = "horizontal",
    line_position: float = 0.55,
    progress_callback: Optional[Any] = None,
    db_path: Optional[Path] = None,
) -> dict[str, Any]:
    """Run detection/counting and persist each unique crossing event."""
    def save_crossing(tracking_id, category, direction):
        insert_baggage_event(
            session_id=session_id,
            tracking_id=tracking_id,
            category=category,
            direction=direction,
            crossed_at=datetime.now().isoformat(timespec="seconds"),
            db_path=db_path,
        )
        if progress_callback:
            progress_callback(
                {
                    "session_id": session_id,
                    "tracking_id": str(tracking_id),
                    "category": category,
                    "direction": direction,
                }
            )

    result = process_video(
        video_path,
        output_path=output_path,
        show_window=False,
        confidence_threshold=0.25,
        line_position=line_position,
        line_orientation=line_orientation,
        event_callback=save_crossing,
        frame_stride=2,
        inference_size=480,
    )
    result["session_id"] = session_id
    result["output_video"] = str(output_path)
    return result
