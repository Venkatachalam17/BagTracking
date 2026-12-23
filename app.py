import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from baggage_detector import process_video


BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app = FastAPI(title="Airport Baggage Detection")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.get("/")
def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.post("/process")
async def process_upload(
    video: UploadFile = File(...),
    line_orientation: str = Form("horizontal"),
    line_position: float = Form(0.55),
):
    if not video.filename:
        return {"error": "Please choose a video file."}

    if not video.filename.lower().endswith((".mp4", ".avi", ".mov", ".mkv")):
        return {"error": "Please upload an MP4, AVI, MOV, or MKV video."}

    unique_name = f"{uuid.uuid4().hex}_{video.filename}"
    upload_path = UPLOAD_DIR / unique_name

    try:
        with upload_path.open("wb") as output_file:
            shutil.copyfileobj(video.file, output_file)

        output_name = f"annotated_{Path(unique_name).stem}.mp4"
        output_path = OUTPUT_DIR / output_name
        result = process_video(
            upload_path,
            output_path=output_path,
            show_window=False,
            confidence_threshold=0.35,
            line_position=line_position,
            line_orientation=line_orientation,
        )
        return {
            "frame_count": result["frame_count"],
            "video_url": f"/outputs/{output_name}",
            "total_count": result["total_count"],
            "category_counts": result["category_counts"],
        }
    except (FileNotFoundError, RuntimeError, ValueError) as error:
        return {"error": str(error)}
    finally:
        video.file.close()
        if upload_path.exists():
            upload_path.unlink()


@app.get("/outputs/{filename}")
def download_output(filename: str):
    output_path = OUTPUT_DIR / filename
    if not output_path.is_file():
        return {"error": "Processed video not found."}
    return FileResponse(output_path, media_type="video/mp4")
