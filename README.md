# Airport Baggage and Luggage Analytics

A complete FastAPI application that uploads baggage videos, runs YOLO + ByteTrack
detection and tracking, counts unique virtual-line crossings, stores events in SQLite,
and presents live database analytics in an HTML/CSS/JavaScript dashboard.

## Technology

- Python 3.10+
- FastAPI and Uvicorn
- YOLO/Ultralytics
- ByteTrack
- OpenCV
- SQLite
- Pandas and NumPy
- HTML, CSS, JavaScript and Chart.js

## Project structure

```text
BagTracking/
├── src/
│   ├── __init__.py
│   ├── database.py
│   ├── analytics.py
│   └── video_processor.py
├── templates/
│   └── index.html
├── static/
│   ├── css/style.css
│   └── js/dashboard.js
├── database/baggage.db
├── uploads/
├── outputs/
├── tests/
│   ├── test_database.py
│   └── test_analytics.py
├── app.py
├── baggage_detector.py
├── requirements.txt
└── README.md
```

## Installation

```powershell
cd "D:\Venkat2\Venkat's Directory\Projects\BagTracking"
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

The existing YOLO weights/model configuration are preserved. The first model use
may download or initialize required model assets.

## Run

```powershell
uvicorn app:app --reload
```

Open <http://127.0.0.1:8000>.

Upload an MP4, AVI, MOV or MKV video, select the virtual-line direction and
position, and start processing. Processing runs in a background worker rather than
blocking the dashboard request.

## Processing workflow

1. A video is uploaded and assigned a unique processing session.
2. YOLO detects suitcases, backpacks and handbags.
3. ByteTrack assigns tracking IDs.
4. A virtual counting line determines In or Out crossings.
5. A tracking ID is counted once for its processing session.
6. Crossing events are stored in SQLite with category, direction and timestamp.
7. The annotated output video and database analytics become available.

Tracking IDs are scoped by session, so IDs from different videos do not conflict.

## Database

The application uses `database/baggage.db` and does not create a second database.

The existing `baggage_events` table contains:

```text
event_id, session_id, tracking_id, category, direction, crossed_at
```

It has a unique constraint on `(session_id, tracking_id)`. `processing_sessions`
stores video/session status and processing results.

## Analytics

The dashboard reads actual database records through `src/analytics.py`. It provides
unique total counts, category counts, incoming/outgoing counts, hourly traffic,
peak intervals, average flow and session-wise counts. Invalid timestamps and empty
databases are handled safely.

## API

- `POST /process` — upload and queue a video
- `GET /process/{session_id}/status` — processing status and result
- `GET /api/dashboard` — KPI and chart analytics
- `GET /api/events` — historical events
- `GET /api/sessions` — processing sessions
- `GET /outputs/{filename}` — annotated output video

Dashboard filters use `session_id`, `category`, `direction`, `start_date`, and
`end_date` query parameters.

## Tests

```powershell
python -m unittest discover -s tests -v
```

Tests use temporary SQLite databases and do not modify production event records.

## Current limitations

- The dashboard relies on an internet connection for the Chart.js CDN.
- Processing is limited to the configured local worker pool.
- Direction is defined by movement across the counting line: movement toward the
  bottom/right is recorded as `In`, while the reverse crossing is `Out`.
- The model and tracking configuration are the existing project model; no retraining
  or prediction/anomaly system is included.
