"""MediaPipe Face Landmarker wrapper for EAR, neural eye gaze, and head pose analysis."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

from src.core.paths import get_asset_path
from src.vision.geometry import compute_bilateral_ear, estimate_head_pose


@dataclass
class FaceAnalysisResult:
    """Outputs of a single-frame facial landmark and blendshape analysis."""

    face_detected: bool
    avg_ear: float = 0.0
    left_ear: float = 0.0
    right_ear: float = 0.0
    yaw: float = 0.0
    pitch: float = 0.0
    roll: float = 0.0
    gaze_score: float = 0.0
    blink_score: float = 0.0
    landmarks_px: np.ndarray | None = None


def _iris_fallback_gaze(landmarks_px: np.ndarray) -> float:
    """Estimate normalized off-center gaze [0..1] from iris landmarks 468/473 if available."""
    if landmarks_px.shape[0] < 478:
        return 0.0
    l_span = landmarks_px[133][0] - landmarks_px[33][0]
    r_span = landmarks_px[263][0] - landmarks_px[362][0]
    if abs(l_span) < 1e-4 or abs(r_span) < 1e-4:
        return 0.0
    l_ratio = (landmarks_px[468][0] - landmarks_px[33][0]) / l_span
    r_ratio = (landmarks_px[473][0] - landmarks_px[362][0]) / r_span
    avg_offset = abs(((l_ratio + r_ratio) * 0.5) - 0.5) * 2.5
    return float(min(1.0, max(0.0, avg_offset)))


class FaceAnalyzer:
    """Local face mesh + neural eye-gaze analyzer using MediaPipe Tasks FaceLandmarker."""

    def __init__(self, model_path: Path | None = None) -> None:
        resolved = model_path or get_asset_path("models", "face_landmarker.task")
        if not resolved.is_file():
            raise FileNotFoundError(
                f"Modelo MediaPipe nao encontrado em: {resolved}. "
                "Execute scripts/download_models.py primeiro."
            )

        # Read bytes via model_asset_buffer so Windows paths with non-ASCII chars always work.
        model_bytes = resolved.read_bytes()
        base_options = mp_python.BaseOptions(model_asset_buffer=model_bytes)
        options = mp_vision.FaceLandmarkerOptions(
            base_options=base_options,
            running_mode=mp_vision.RunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=0.45,
            min_face_presence_confidence=0.45,
            min_tracking_confidence=0.45,
            output_face_blendshapes=True,
            output_facial_transformation_matrixes=False,
        )
        self._landmarker = mp_vision.FaceLandmarker.create_from_options(options)

    def analyze(self, frame_bgr: np.ndarray) -> FaceAnalysisResult:
        """Analyze a BGR video frame and return EAR, eye gaze, blink, and head pose angles."""
        if frame_bgr is None or frame_bgr.size == 0:
            return FaceAnalysisResult(face_detected=False)

        img_h, img_w = frame_bgr.shape[:2]
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
        result = self._landmarker.detect(mp_image)

        if not result.face_landmarks:
            return FaceAnalysisResult(face_detected=False)

        raw_landmarks = result.face_landmarks[0]
        landmarks_px = np.array(
            [[lm.x * img_w, lm.y * img_h] for lm in raw_landmarks],
            dtype=np.float64,
        )

        avg_ear, left_ear, right_ear = compute_bilateral_ear(landmarks_px)
        yaw, pitch, roll = estimate_head_pose(landmarks_px, img_w, img_h)

        gaze_score = 0.0
        blink_score = 0.0
        if result.face_blendshapes:
            bs = {b.category_name: float(b.score) for b in result.face_blendshapes[0]}
            look_side_a = (bs.get("eyeLookOutLeft", 0.0) + bs.get("eyeLookInRight", 0.0)) / 2.0
            look_side_b = (bs.get("eyeLookInLeft", 0.0) + bs.get("eyeLookOutRight", 0.0)) / 2.0
            look_down = (bs.get("eyeLookDownLeft", 0.0) + bs.get("eyeLookDownRight", 0.0)) / 2.0
            look_up = (bs.get("eyeLookUpLeft", 0.0) + bs.get("eyeLookUpRight", 0.0)) / 2.0
            gaze_score = max(look_side_a, look_side_b, look_down, look_up)
            blink_score = (bs.get("eyeBlinkLeft", 0.0) + bs.get("eyeBlinkRight", 0.0)) / 2.0
        else:
            gaze_score = _iris_fallback_gaze(landmarks_px)

        return FaceAnalysisResult(
            face_detected=True,
            avg_ear=avg_ear,
            left_ear=left_ear,
            right_ear=right_ear,
            yaw=yaw,
            pitch=pitch,
            roll=roll,
            gaze_score=gaze_score,
            blink_score=blink_score,
            landmarks_px=landmarks_px,
        )

    def close(self) -> None:
        if getattr(self, "_landmarker", None) is not None:
            try:
                self._landmarker.close()
            except Exception:
                pass
            self._landmarker = None
