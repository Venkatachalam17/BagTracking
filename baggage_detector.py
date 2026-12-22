from pathlib import Path

import cv2
from functools import lru_cache


# COCO class IDs used by pretrained YOLO models.
BAGGAGE_CLASS_IDS = {24, 26, 28}
BAGGAGE_CLASS_NAMES = {
    24: "backpack",
    26: "handbag",
    28: "suitcase",
}


@lru_cache(maxsize=1)
def load_model(model_name):
    """Load the pretrained YOLO model once and reuse it for later videos."""
    try:
        from ultralytics import YOLO
    except ImportError:
        raise RuntimeError(
            "Ultralytics is not installed. Run: pip install -r requirements.txt"
        )
    return YOLO(model_name)


def process_video(video_path, output_path=None, model_name="yolov8n.pt",
                  show_window=True, confidence_threshold=0.35,
                  frame_stride=2):
    """Detect baggage in a video and save the annotated result."""
    video_path = Path(video_path)
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    if output_path is None:
        output_dir = Path("outputs")
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{video_path.stem}_detected.mp4"
    else:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        capture.release()
        raise RuntimeError(f"Could not open video: {video_path}")

    fps = capture.get(cv2.CAP_PROP_FPS)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if fps <= 0:
        fps = 30

    # H.264 is usually easier for browsers to play. MP4V is a safe fallback.
    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"avc1"),
        fps,
        (width, height),
    )
    if not writer.isOpened():
        writer = cv2.VideoWriter(
            str(output_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )
    if not writer.isOpened():
        capture.release()
        writer.release()
        raise RuntimeError("Could not create the output video.")

    model = load_model(model_name)
    track_seen_frames = {}
    frame_count = 0

    try:
        while True:
            success, frame = capture.read()
            if not success:
                break

            frame_count += 1
            if frame_count % frame_stride != 0:
                writer.write(frame)
                if show_window:
                    cv2.imshow("Airport Baggage Detection", frame)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
                continue

            results = model.track(
                frame,
                conf=confidence_threshold,
                classes=[24, 26, 28],
                imgsz=480,
                persist=True,
                tracker="bytetrack.yaml",
                verbose=False,
            )

            for box in results[0].boxes:
                class_id = int(box.cls[0])
                if class_id not in BAGGAGE_CLASS_IDS:
                    continue
                if box.id is None:
                    continue

                confidence = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                class_name = BAGGAGE_CLASS_NAMES[class_id]
                track_id = int(box.id[0])
                track_seen_frames[track_id] = track_seen_frames.get(track_id, 0) + 1

                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                label = f"{class_name} {confidence:.2f}"
                label = f"{label} ID:{track_id}"
                cv2.putText(
                    frame,
                    label,
                    (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2,
                )

            confirmed_count = sum(
                1 for seen_count in track_seen_frames.values()
                if seen_count >= 3
            )
            cv2.putText(
                frame,
                f"Baggage count: {confirmed_count}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2,
            )

            writer.write(frame)
            if show_window:
                cv2.imshow("Airport Baggage Detection", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        capture.release()
        writer.release()
        if show_window:
            cv2.destroyAllWindows()

    return {
        "frame_count": frame_count,
        "baggage_count": sum(
            1 for seen_count in track_seen_frames.values()
            if seen_count >= 3
        ),
        "output_video": str(output_path),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Detect baggage in a video.")
    parser.add_argument("video", help="Path to the input video")
    parser.add_argument("--output", help="Optional path for the annotated video")
    args = parser.parse_args()

    try:
        result = process_video(args.video, args.output)
        print(f"Maximum baggage count in one frame: {result['baggage_count']}")
        print(f"Saved video: {result['output_video']}")
    except (FileNotFoundError, RuntimeError) as error:
        print(f"Error: {error}")
