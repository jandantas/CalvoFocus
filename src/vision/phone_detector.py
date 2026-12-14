"""YOLOv8n smartphone detector with 640px inference for accurate handheld phone detection."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from src.core.paths import get_asset_path, get_user_config_dir

# Ensure Ultralytics stores runtime settings in a writable per-user directory.
os.environ.setdefault("YOLO_CONFIG_DIR", str(get_user_config_dir() / "ultralytics"))

from ultralytics import YOLO  # noqa: E402

CELL_PHONE_CLASS_ID = 67


@dataclass
class PhoneDetectionResult:
    """Outputs of a smartphone detection pass."""

    detected: bool = False
    max_confidence: float = 0.0
    boxes: list[tuple[int, int, int, int, float]] = field(default_factory=list)


class PhoneDetector:
    """Lightweight YOLOv8n detector filtering exclusively for COCO class 67 (cell phone)."""

    def __init__(
        self,
        model_path: Path | None = None,
        conf_threshold: float = 0.22,
        frame_interval: int = 3,
    ) -> None:
        resolved = model_path or get_asset_path("models", "yolov8n.pt")
        if not resolved.is_file():
            raise FileNotFoundError(
                f"Modelo YOLOv8n nao encontrado em: {resolved}. "
                "Execute scripts/download_models.py primeiro."
            )
        self._model = YOLO(str(resolved))
        self.conf_threshold = float(conf_threshold)
        self.frame_interval = max(1, int(frame_interval))
        self._frame_counter = 0
        self._cached_result = PhoneDetectionResult()

    def configure(self, conf_threshold: float, frame_interval: int) -> None:
        self.conf_threshold = max(0.10, min(0.95, float(conf_threshold)))
        self.frame_interval = max(1, int(frame_interval))

    def detect(self, frame_bgr: np.ndarray, force: bool = False) -> PhoneDetectionResult:
        """Run or reuse cached YOLOv8n smartphone detection at 640px resolution."""
        if frame_bgr is None or frame_bgr.size == 0:
            return PhoneDetectionResult()

        should_run = force or (self._frame_counter % self.frame_interval == 0)
        self._frame_counter += 1
        if not should_run:
            return self._cached_result

        results = self._model.predict(
            source=frame_bgr,
            classes=[CELL_PHONE_CLASS_ID],
            conf=self.conf_threshold,
            imgsz=640,
            verbose=False,
        )

        boxes_out: list[tuple[int, int, int, int, float]] = []
        max_conf = 0.0

        for res in results:
            if res.boxes is None:
                continue
            for box in res.boxes:
                conf = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                if (x2 - x1) < 18 or (y2 - y1) < 18:
                    continue
                boxes_out.append((x1, y1, x2, y2, conf))
                if conf > max_conf:
                    max_conf = conf

        self._cached_result = PhoneDetectionResult(
            detected=len(boxes_out) > 0,
            max_confidence=max_conf,
            boxes=boxes_out,
        )
        return self._cached_result
