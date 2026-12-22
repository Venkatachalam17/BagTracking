# Airport Baggage Detection

A beginner-friendly Python project that detects suitcases, backpacks, and handbags in videos.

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

The displayed baggage count is the maximum number of baggage detections in any one frame. This module does not track objects or add duplicate counts for the same bag across frames.
