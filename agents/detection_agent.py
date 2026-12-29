from pathlib import Path
from typing import Any

# REFERENCE PATHS: local development paths (move to config / env vars in production)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = PROJECT_ROOT / "weights" / "best.pt"
OUTPUT_DIR = PROJECT_ROOT / "outputs"  # REFERENCE: local temp folder; replace with Supabase Storage later

# REFERENCE VIDEO: sample video used only for local testing (replace with webcam/upload input later)
REFERENCE_VIDEO_PATH = r"D:\Smart-Pothole-Reporting\13834838_1920_1080_30fps.mp4"

_model = None


def _get_model():
    global _model
    if _model is None:
        from ultralytics import YOLO

        _model = YOLO(str(MODEL_PATH))
    return _model


def detect_pothole(state: dict[str, Any]) -> dict[str, Any]:
    """Run YOLO11n-seg + OpenCV detection (deterministic)."""
    import cv2

    # REFERENCE fallbacks: defaults below are only for local testing, not final production values
    video_path = state.get("video_path", REFERENCE_VIDEO_PATH)
    conf_threshold = state.get("conf_threshold", 0.25)  # REFERENCE: tune on validation set
    frame_step = state.get("frame_step", 10)            # REFERENCE: 10 for quick test; use 1 for all frames

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return {
            "pothole_detected": False,
            "error": f"Could not open video: {video_path}",
            "error_node": "detect_pothole",
        }

    model = _get_model()
    best_conf = 0.0
    best_count = 0
    best_frame_idx = -1
    best_plot = None
    frame_idx = 0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx % frame_step == 0:
                result = model.predict(frame, conf=conf_threshold, verbose=False)[0]
                boxes = result.boxes
                count = 0 if boxes is None else len(boxes)

                if count > 0:
                    frame_conf = float(boxes.conf.max().item())
                    if frame_conf > best_conf:
                        best_conf = frame_conf
                        best_count = count
                        best_frame_idx = frame_idx
                        best_plot = result.plot()

            frame_idx += 1
    finally:
        cap.release()

    annotated_path = ""
    if best_plot is not None:
        OUTPUT_DIR.mkdir(exist_ok=True)
        annotated_path = str(OUTPUT_DIR / f"detected_{Path(video_path).stem}.jpg")
        cv2.imwrite(annotated_path, best_plot)

    return {
        "pothole_detected": best_count > 0,
        "pothole_count": best_count,
        "max_confidence": round(best_conf, 4),
        "best_frame_index": best_frame_idx,
        "annotated_image_path": annotated_path,
    }
