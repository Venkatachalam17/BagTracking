from pathlib import Path

import cv2
import math


# COCO class IDs used by pretrained YOLO models.
BAGGAGE_CLASS_IDS = {24, 26, 28}
BAGGAGE_CLASS_NAMES = {
    24: "backpack",
    26: "handbag",
    28: "suitcase",
}


def process_video(video_path, output_path=None, model_name="yolov8n.pt",
                  show_window=True, confidence_threshold=0.15):
    """Detect baggage in a video and save the annotated result."""
    try:
        from ultralytics import YOLO
    except ImportError:
        raise RuntimeError(
            "Ultralytics is not installed. Run: pip install -r requirements.txt"
        )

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

    model = YOLO(model_name)
    maximum_baggage_count = 0
    next_track_id = 1
    active_tracks = {}
    seen_track_ids = set()
    frame_count = 0

    try:
        while True:
            success, frame = capture.read()
            if not success:
                break

            frame_count += 1
            results = model(
                frame,
                conf=confidence_threshold,
                classes=[24, 26, 28],
                verbose=False,
            )
            baggage_count = 0
            unmatched_tracks = set(active_tracks)
            frame_track_ids = set()

            for box in results[0].boxes:
                class_id = int(box.cls[0])
                if class_id not in BAGGAGE_CLASS_IDS:
                    continue

                confidence = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                class_name = BAGGAGE_CLASS_NAMES[class_id]
                center_x = (x1 + x2) // 2
                center_y = (y1 + y2) // 2

                # Match this box to a nearby box from the previous frame.
                # This keeps the same bag from being counted repeatedly.
                track_id = None
                nearest_distance = max(width, height) * 0.12
                for existing_id in unmatched_tracks:
                    previous_x, previous_y, missed_frames = active_tracks[existing_id]
                    distance = math.hypot(
                        center_x - previous_x,
                        center_y - previous_y,
                    )
                    if distance < nearest_distance:
                        nearest_distance = distance
                        track_id = existing_id

                if track_id is None:
                    track_id = next_track_id
                    next_track_id += 1

                unmatched_tracks.discard(track_id)
                active_tracks[track_id] = (center_x, center_y, 0)
                seen_track_ids.add(track_id)
                frame_track_ids.add(track_id)
                baggage_count = len(frame_track_ids)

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

            # A track can disappear briefly, so allow several missed frames.
            for track_id in list(active_tracks):
                if track_id not in frame_track_ids:
                    previous_x, previous_y, missed_frames = active_tracks[track_id]
                    missed_frames += 1
                    if missed_frames > 10:
                        del active_tracks[track_id]
                    else:
                        active_tracks[track_id] = (
                            previous_x,
                            previous_y,
                            missed_frames,
                        )

            cv2.putText(
                frame,
                f"Baggage count: {len(seen_track_ids)}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2,
            )
            maximum_baggage_count = max(
                maximum_baggage_count,
                baggage_count,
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
        "baggage_count": len(seen_track_ids) if seen_track_ids else maximum_baggage_count,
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
