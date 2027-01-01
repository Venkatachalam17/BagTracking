import json
import shutil
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from src.analytics import (
    calculate_average_baggage_flow,
    calculate_category_counts,
    calculate_incoming_outgoing_counts,
    calculate_session_counts,
    calculate_total_baggage_count,
    get_baggage_traffic_over_time,
    identify_peak_traffic_intervals,
    load_baggage_events,
)
from src.database import (
    create_processing_session,
    get_baggage_events,
    get_processing_session,
    get_processing_sessions,
    update_processing_session,
)
from src.video_processor import process_baggage_video


BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app = FastAPI(title="bagTracker Airport Baggage Analytics")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

executor = ThreadPoolExecutor(max_workers=1)
jobs: dict[str, dict[str, Any]] = {}
jobs_lock = threading.Lock()


def _set_job(session_id: str, **updates) -> None:
    with jobs_lock:
        jobs.setdefault(session_id, {})
        jobs[session_id].update(updates)


def _run_processing(
    session_id: str,
    upload_path: Path,
    output_path: Path,
    line_orientation: str,
    line_position: float,
) -> None:
    try:
        _set_job(session_id, status="processing", progress=0)
        update_processing_session(session_id, {"status": "processing"})
        result = process_baggage_video(
            upload_path,
            output_path,
            session_id=session_id,
            line_orientation=line_orientation,
            line_position=line_position,
        )
        category_counts = result["category_counts"]
        update_processing_session(
            session_id,
            {
                "status": "completed",
                "completed_at": datetime.now().isoformat(timespec="seconds"),
                "frame_count": result["frame_count"],
                "total_count": result["total_count"],
                "category_counts": json.dumps(category_counts),
                "output_video": str(output_path),
                "error_message": None,
            },
        )
        _set_job(
            session_id,
            status="completed",
            progress=100,
            frame_count=result["frame_count"],
            total_count=result["total_count"],
            category_counts=category_counts,
            video_url=f"/outputs/{output_path.name}",
        )
    except Exception as error:
        update_processing_session(
            session_id,
            {
                "status": "failed",
                "completed_at": datetime.now().isoformat(timespec="seconds"),
                "error_message": str(error),
            },
        )
        _set_job(session_id, status="failed", progress=0, error=str(error))


@app.get("/")
def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.post("/process")
async def start_processing(
    video: UploadFile = File(...),
    line_orientation: str = Form("horizontal"),
    line_position: float = Form(0.55),
):
    if not video.filename:
        raise HTTPException(status_code=400, detail="Please choose a video file.")
    if not video.filename.lower().endswith((".mp4", ".avi", ".mov", ".mkv")):
        raise HTTPException(status_code=400, detail="Unsupported video format.")
    if line_orientation not in ("horizontal", "vertical"):
        raise HTTPException(status_code=400, detail="Invalid line orientation.")
    if not 0.05 <= line_position <= 0.95:
        raise HTTPException(status_code=400, detail="Line position must be 0.05-0.95.")

    session_id = str(uuid.uuid4())
    safe_name = f"{session_id}_{Path(video.filename).name}"
    upload_path = UPLOAD_DIR / safe_name
    output_path = OUTPUT_DIR / f"annotated_{session_id}.mp4"

    try:
        with upload_path.open("wb") as output_file:
            shutil.copyfileobj(video.file, output_file)
        create_processing_session(
            session_id,
            video.filename,
            line_orientation,
            line_position,
        )
    finally:
        video.file.close()

    _set_job(session_id, status="queued", progress=0)
    executor.submit(
        _run_processing,
        session_id,
        upload_path,
        output_path,
        line_orientation,
        line_position,
    )
    return {
        "session_id": session_id,
        "status": "queued",
        "status_url": f"/process/{session_id}/status",
    }


@app.get("/process/{session_id}/status")
def processing_status(session_id: str):
    session = get_processing_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Processing session not found.")
    with jobs_lock:
        live = jobs.get(session_id, {})
    return {
        **session,
        "status": live.get("status", session["status"]),
        "progress": live.get("progress", 0),
        "frame_count": live.get("frame_count", session.get("frame_count") or 0),
        "total_count": live.get("total_count", session.get("total_count") or 0),
        "category_counts": live.get(
            "category_counts",
            json.loads(session["category_counts"])
            if session.get("category_counts")
            else {},
        ),
        "video_url": live.get(
            "video_url",
            f"/outputs/{Path(session['output_video']).name}"
            if session.get("output_video")
            else None,
        ),
        "error": live.get("error", session.get("error_message")),
    }


@app.get("/api/dashboard")
def dashboard_summary(
    session_id: str | None = None,
    category: str | None = None,
    direction: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
):
    events = load_baggage_events(
        session_id=session_id,
        category=category,
        direction=direction,
        start_date=start_date,
        end_date=end_date,
    )
    traffic = get_baggage_traffic_over_time(events, interval="1h")
    peaks = identify_peak_traffic_intervals(events, interval="1h")
    peak = (
        {
            "interval_start": peaks.iloc[0]["interval_start"].isoformat(),
            "baggage_count": int(peaks.iloc[0]["baggage_count"]),
        }
        if not peaks.empty
        else None
    )
    return {
        "kpis": {
            "total": calculate_total_baggage_count(events),
            "incoming": calculate_incoming_outgoing_counts(events)["incoming"],
            "outgoing": calculate_incoming_outgoing_counts(events)["outgoing"],
            **calculate_category_counts(events),
        },
        "category_counts": calculate_category_counts(events),
        "direction_counts": calculate_incoming_outgoing_counts(events),
        "traffic": [
            {
                "interval_start": row["interval_start"].isoformat(),
                "baggage_count": int(row["baggage_count"]),
            }
            for _, row in traffic.iterrows()
        ],
        "peak": peak,
        "average_flow": calculate_average_baggage_flow(events, "1h"),
        "session_counts": calculate_session_counts(events),
    }


@app.get("/api/events")
def baggage_events(
    session_id: str | None = None,
    category: str | None = None,
    direction: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
):
    return get_baggage_events(
        session_id=session_id,
        category=category,
        direction=direction,
        start_date=start_date,
        end_date=end_date,
    )


@app.get("/api/sessions")
def processing_sessions():
    return get_processing_sessions()


@app.get("/outputs/{filename}")
def download_output(filename: str):
    output_path = OUTPUT_DIR / filename
    if not output_path.is_file():
        raise HTTPException(status_code=404, detail="Processed video not found.")
    return FileResponse(output_path, media_type="video/mp4")
