# Airport Baggage Detection

A beginner-friendly Python project that detects and tracks suitcases, backpacks, and handbags in videos with YOLO and ByteTrack.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

The first run downloads the pretrained `yolov8n.pt` model.

## Run the command-line detector

```powershell
python baggage_detector.py "path\to\video.mp4"
```

Press `Q` to close the video window. The annotated video is saved in the `outputs` folder.

## Run the dashboard

```powershell
uvicorn app:app --reload
```

Open `http://127.0.0.1:8000`, select a video, and press **Process Video**.

Each tracked bag has a sequential ID drawn on the output video, starting from 1. Brief false detections are hidden until they appear for three frames. ByteTrack keeps track of the same bag internally across consecutive frames, and the confirmed display ID stays the same throughout the video.

## Virtual line counting

The default counting line is placed 55 percent from the top of the video. A bag is
counted once when the centre of its bounding box crosses the line in either direction.
Suitcases, backpacks, and handbags are counted separately.

```powershell
python baggage_detector.py "path\to\video.mp4" --line-position 0.55
python baggage_detector.py "path\to\video.mp4" --line-orientation vertical --line-position 0.50
```

The dashboard has a **Horizontal line** or **Vertical line** button under the video
selector. The line position accepts values from `0.05` to `0.95`; it is measured
from the top for horizontal lines and from the left for vertical lines.

## SQLite baggage events

Importing `src.database` automatically creates `database/baggage.db` and the
`baggage_events` table. Store and retrieve events with:

```python
from src.database import insert_baggage_event, get_baggage_events

insert_baggage_event(
    session_id="session-001",
    tracking_id="101",
    category="Suitcase",
    direction="In",
    crossed_at="2026-12-28 12:14:36",
)

events = get_baggage_events("session-001")
```

Run the database tests:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```
