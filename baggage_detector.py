from functools import lru_cache
from pathlib import Path

import cv2

from src.model_config import (
    BAGGAGE_CATEGORIES,
    category_name,
    model_category_ids,
    resolve_model_weights,
)


@lru_cache(maxsize=1)
def load_model(model_name=None):
    """Load and reuse the YOLO model."""
    try:
        from ultralytics import YOLO
    except ImportError:
        raise RuntimeError("Ultralytics is not installed. Run: pip install -r requirements.txt")
    model = YOLO(resolve_model_weights(model_name))
    model.baggage_class_ids = model_category_ids(model)
    return model


def crossed_line(previous, current, line_position):
    """Return True when the object moves across the line in either direction."""
    return previous is not None and (previous - line_position) * (current - line_position) < 0


def create_writer(output_path, fps, width, height):
    """Create an MP4 writer, using MP4V if H.264 is unavailable."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    for codec in ("mp4v", "avc1"):
        writer = cv2.VideoWriter(
            str(output_path),
            cv2.VideoWriter_fourcc(*codec),
            fps,
            (width, height),
        )
        if writer.isOpened():
            return writer
    raise RuntimeError("Could not create the output video.")


def draw_annotations(frame, boxes, line_position, orientation,
                     display_ids, next_id, seen, previous, counted, counts,
                     event_callback=None, model=None):
    """Draw detections and update line-crossing counts."""
    height, width = frame.shape[:2]
    line_x = int(width * line_position)
    line_y = int(height * line_position)

    for box in boxes:
        class_id = int(box.cls[0])
        category = category_name(model, class_id)
        if category is None or box.id is None:
            continue

        track_id = int(box.id[0])
        seen[track_id] = seen.get(track_id, 0) + 1
        if seen[track_id] < 3:
            continue

        if track_id not in display_ids:
            display_ids[track_id] = next_id[0]
            next_id[0] += 1

        x1, y1, x2, y2 = map(int, box.xyxy[0])
        centre_x = (x1 + x2) // 2
        centre_y = (y1 + y2) // 2
        if orientation == "vertical":
            current, virtual_position = centre_x, line_x
        else:
            current, virtual_position = centre_y, line_y

        if crossed_line(previous.get(track_id), current, virtual_position):
            if track_id not in counted:
                counted.add(track_id)
                counts[category] += 1
                if event_callback is not None:
                    event_callback(
                        tracking_id=track_id,
                        category=category,
                        direction="In" if current > previous[track_id] else "Out",
                    )
        previous[track_id] = current

        label = f"{category} {float(box.conf[0]):.2f} ID:{display_ids[track_id]}"
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(frame, label, (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        cv2.circle(frame, (centre_x, centre_y), 4, (0, 255, 255), -1)

    if orientation == "vertical":
        cv2.line(frame, (line_x, 0), (line_x, height), (0, 0, 255), 3)
        label_position = (max(line_x - 70, 20), 70)
    else:
        cv2.line(frame, (0, line_y), (width, line_y), (0, 0, 255), 3)
        label_position = (20, max(line_y - 10, 30))
    cv2.putText(frame, "COUNTING LINE", label_position,
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)


def process_video(video_path, output_path=None, model_name=None,
                  show_window=True, confidence_threshold=0.25,
                  line_position=0.55, line_orientation="horizontal",
                  event_callback=None, frame_stride=2, inference_size=480):
    """Detect, track, and count baggage crossing a virtual line."""
    video_path = Path(video_path)
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")
    if not 0.05 <= line_position <= 0.95:
        raise ValueError("line_position must be between 0.05 and 0.95")
    if line_orientation not in ("horizontal", "vertical"):
        raise ValueError("line_orientation must be 'horizontal' or 'vertical'")

    output_path = Path(output_path) if output_path else (
        Path("outputs") / f"{video_path.stem}_detected.mp4"
    )
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        capture.release()
        raise RuntimeError(f"Could not open video: {video_path}")

    fps = capture.get(cv2.CAP_PROP_FPS) or 30
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    writer = create_writer(output_path, fps / frame_stride, width, height)

    model = load_model(model_name)
    baggage_class_ids = model_category_ids(model)
    if not baggage_class_ids:
        raise RuntimeError("The selected model does not contain supported baggage classes.")
    display_ids, seen, previous, counted = {}, {}, {}, set()
    next_id = [1]
    counts = {category: 0 for category in BAGGAGE_CATEGORIES}
    frame_count = 0

    try:
        source_frame = 0
        while capture.isOpened():
            success, frame = capture.read()
            if not success:
                break
            source_frame += 1
            if source_frame % frame_stride:
                continue
            frame_count += 1

            results = model.track(
                frame, conf=confidence_threshold, classes=baggage_class_ids,
                imgsz=inference_size, persist=True, tracker="bytetrack.yaml",
                verbose=False,
            )
            draw_annotations(
                frame, results[0].boxes, line_position, line_orientation,
                display_ids, next_id, seen, previous, counted, counts,
                event_callback=event_callback, model=model,
            )

            total = len(counted)
            text = (
                f"TOTAL:{total}  Suitcases:{counts['Suitcase']}  "
                f"Backpacks:{counts['Backpack']}  Handbags:{counts['Handbag']}"
            )
            box_width = min(width - 30, 620)
            cv2.rectangle(frame, (15, 15), (15 + box_width, 55), (0, 0, 0), -1)
            cv2.putText(frame, text, (25, 43), cv2.FONT_HERSHEY_SIMPLEX,
                        0.65, (255, 255, 255), 2)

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
        "output_video": str(output_path),
        "total_count": len(counted),
        "category_counts": counts,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Track and count airport baggage.")
    parser.add_argument("video")
    parser.add_argument("--output")
    parser.add_argument("--line-position", type=float, default=0.55)
    parser.add_argument("--line-orientation", choices=("horizontal", "vertical"),
                        default="horizontal")
    args = parser.parse_args()

    try:
        result = process_video(
            args.video, args.output, line_position=args.line_position,
            line_orientation=args.line_orientation,
        )
        print(f"Processed frames: {result['frame_count']}")
        print(f"Total baggage counted: {result['total_count']}")
        print(f"Suitcases: {result['category_counts']['Suitcase']}")
        print(f"Backpacks: {result['category_counts']['Backpack']}")
        print(f"Handbags: {result['category_counts']['Handbag']}")
        print(f"Saved video: {result['output_video']}")
    except (FileNotFoundError, RuntimeError, ValueError) as error:
        print(f"Error: {error}")
