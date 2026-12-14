"""Download or copy required MediaPipe and YOLOv8 model weights."""

from __future__ import annotations

import shutil
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "assets" / "models"

FACE_MODEL_NAME = "face_landmarker.task"
FACE_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/1/face_landmarker.task"
)
FACE_MODEL_MIN_BYTES = 1_000_000

YOLO_MODEL_NAME = "yolov8n.pt"
YOLO_MODEL_URL = (
    "https://github.com/ultralytics/assets/releases/download/v8.2.0/yolov8n.pt"
)
YOLO_MODEL_MIN_BYTES = 1_000_000

REF_REPO_FACE_MODEL = Path("/tmp/ref-smart-study-monitor") / FACE_MODEL_NAME


def _download_file(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_dest = dest.with_suffix(dest.suffix + ".part")
    print(f"Downloading {url} -> {dest} ...")
    urllib.request.urlretrieve(url, tmp_dest)
    tmp_dest.replace(dest)


def ensure_models() -> None:
    """Ensure both face_landmarker.task and yolov8n.pt exist and are valid binaries."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    face_dest = MODELS_DIR / FACE_MODEL_NAME
    if not face_dest.exists() or face_dest.stat().st_size < FACE_MODEL_MIN_BYTES:
        if REF_REPO_FACE_MODEL.exists() and REF_REPO_FACE_MODEL.stat().st_size >= FACE_MODEL_MIN_BYTES:
            print(f"Copying {REF_REPO_FACE_MODEL} -> {face_dest}")
            shutil.copy2(REF_REPO_FACE_MODEL, face_dest)
        else:
            _download_file(FACE_MODEL_URL, face_dest)
    print(f"OK: {face_dest} ({face_dest.stat().st_size} bytes)")

    yolo_dest = MODELS_DIR / YOLO_MODEL_NAME
    if not yolo_dest.exists() or yolo_dest.stat().st_size < YOLO_MODEL_MIN_BYTES:
        _download_file(YOLO_MODEL_URL, yolo_dest)
    print(f"OK: {yolo_dest} ({yolo_dest.stat().st_size} bytes)")


if __name__ == "__main__":
    ensure_models()
