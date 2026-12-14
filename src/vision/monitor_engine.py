"""Orchestrator combining FaceAnalyzer, PhoneDetector, tolerance timers, and HUD overlay."""

from __future__ import annotations

import time

import cv2
import numpy as np

from src.core.config import AppConfig
from src.core.models import FocusStatus, FrameTelemetry
from src.vision.face_analyzer import FaceAnalysisResult, FaceAnalyzer
from src.vision.geometry import LEFT_EYE_IDX, RIGHT_EYE_IDX
from src.vision.phone_detector import PhoneDetectionResult, PhoneDetector

STATUS_LABELS = {
    FocusStatus.IDLE: "Aguardando inicio",
    FocusStatus.PAUSED: "Sessao pausada",
    FocusStatus.FOCUSED: "Focado nos estudos",
    FocusStatus.LOOKING_AWAY: "Desvio de olhar detectado!",
    FocusStatus.ABSENT: "Usuario ausente da camera!",
    FocusStatus.DROWSY: "Alerta de sonolencia!",
    FocusStatus.PHONE: "Celular detectado!",
}

STATUS_COLORS_BGR = {
    FocusStatus.IDLE: (148, 163, 184),
    FocusStatus.PAUSED: (245, 158, 11),
    FocusStatus.FOCUSED: (94, 197, 34),
    FocusStatus.LOOKING_AWAY: (11, 158, 245),
    FocusStatus.ABSENT: (11, 158, 245),
    FocusStatus.DROWSY: (68, 68, 239),
    FocusStatus.PHONE: (68, 68, 239),
}


def list_available_cameras(max_index: int = 6) -> list[int]:
    """Probe OpenCV camera indices safely and return indices that actually yield frames."""
    available: list[int] = []
    for idx in range(max_index):
        cap = cv2.VideoCapture(idx)
        try:
            if cap.isOpened():
                ok, frame = cap.read()
                if ok and frame is not None:
                    available.append(idx)
        finally:
            cap.release()
    return available or [0]


class MonitorEngine:
    """Processes webcam frames with time-based tolerance hysteresis and priority rules."""

    PHONE_GRACE_SECONDS = 1.6

    def __init__(self, config: AppConfig) -> None:
        self.config = config.sanitized()
        self.face_analyzer = FaceAnalyzer()
        self.phone_detector = PhoneDetector(
            conf_threshold=self.config.phone_confidence,
            frame_interval=self.config.yolo_frame_interval,
        )
        self._drowsy_since: float | None = None
        self._phone_since: float | None = None
        self._phone_last_seen: float | None = None
        self._look_away_since: float | None = None
        self._absent_since: float | None = None
        self._prev_frame_ts: float | None = None
        self._fps_ema: float = 0.0

    def update_config(self, config: AppConfig) -> None:
        self.config = config.sanitized()
        self.phone_detector.configure(
            conf_threshold=self.config.phone_confidence,
            frame_interval=self.config.yolo_frame_interval,
        )

    def reset_timers(self) -> None:
        self._drowsy_since = None
        self._phone_since = None
        self._phone_last_seen = None
        self._look_away_since = None
        self._absent_since = None

    def process_frame(
        self,
        frame_bgr: np.ndarray,
        draw_overlay: bool = True,
        render_frame: bool = True,
    ) -> tuple[np.ndarray | None, FrameTelemetry]:
        """Run CV analysis on one frame and return (annotated_frame_or_None, FrameTelemetry)."""
        now = time.monotonic()
        if self._prev_frame_ts is not None:
            dt = max(1e-4, now - self._prev_frame_ts)
            inst_fps = 1.0 / dt
            self._fps_ema = inst_fps if self._fps_ema == 0.0 else (0.85 * self._fps_ema + 0.15 * inst_fps)
        self._prev_frame_ts = now

        face_res: FaceAnalysisResult = self.face_analyzer.analyze(frame_bgr)
        phone_res: PhoneDetectionResult = self.phone_detector.detect(frame_bgr)

        # Phone hysteresis (bridges skipped YOLO frames)
        if phone_res.detected:
            self._phone_last_seen = now
            if self._phone_since is None:
                self._phone_since = now
        elif self._phone_last_seen is not None and (now - self._phone_last_seen) <= self.PHONE_GRACE_SECONDS:
            pass
        else:
            self._phone_since = None
            self._phone_last_seen = None

        is_phone_alert = (
            self._phone_since is not None
            and (now - self._phone_since) >= self.config.phone_seconds
        )

        # Face presence, drowsiness (EAR), and gaze/head-pose timers
        is_drowsy_alert = False
        is_absent_alert = False
        is_look_away_alert = False

        if face_res.face_detected:
            self._absent_since = None

            is_eyes_closed = (
                face_res.avg_ear < self.config.ear_threshold
                or face_res.blink_score > 0.65
            )
            if is_eyes_closed:
                if self._drowsy_since is None:
                    self._drowsy_since = now
                if (now - self._drowsy_since) >= self.config.drowsy_seconds:
                    is_drowsy_alert = True
            else:
                self._drowsy_since = None

            is_gaze_off = (
                abs(face_res.yaw) > self.config.max_yaw_deg
                or abs(face_res.pitch) > self.config.max_pitch_deg
                or face_res.gaze_score > self.config.gaze_threshold
            )
            if is_gaze_off:
                if self._look_away_since is None:
                    self._look_away_since = now
                if (now - self._look_away_since) >= self.config.look_away_seconds:
                    is_look_away_alert = True
            else:
                self._look_away_since = None
        else:
            self._drowsy_since = None
            self._look_away_since = None
            if self._absent_since is None:
                self._absent_since = now
            if (now - self._absent_since) >= self.config.absent_seconds:
                is_absent_alert = True

        # Priority: DROWSY > PHONE > ABSENT > LOOKING_AWAY > FOCUSED
        active_alert: str | None = None
        if is_drowsy_alert:
            status = FocusStatus.DROWSY
            active_alert = "drowsy"
        elif is_phone_alert:
            status = FocusStatus.PHONE
            active_alert = "phone"
        elif is_absent_alert:
            status = FocusStatus.ABSENT
            active_alert = "focus"
        elif is_look_away_alert:
            status = FocusStatus.LOOKING_AWAY
            active_alert = "focus"
        else:
            status = FocusStatus.FOCUSED

        telemetry = FrameTelemetry(
            status=status,
            face_detected=face_res.face_detected,
            ear=face_res.avg_ear,
            yaw=face_res.yaw,
            pitch=face_res.pitch,
            phone_detected=phone_res.detected,
            phone_confidence=phone_res.max_confidence,
            fps=self._fps_ema,
            active_alert=active_alert,
            status_message=STATUS_LABELS[status],
            gaze_score=face_res.gaze_score,
        )

        if not render_frame:
            return None, telemetry

        out_frame = frame_bgr.copy() if draw_overlay else frame_bgr
        if draw_overlay:
            self._draw_hud(out_frame, face_res, phone_res, telemetry)
        return out_frame, telemetry

    def _draw_hud(
        self,
        img: np.ndarray,
        face_res: FaceAnalysisResult,
        phone_res: PhoneDetectionResult,
        telemetry: FrameTelemetry,
    ) -> None:
        color = STATUS_COLORS_BGR.get(telemetry.status, (255, 255, 255))

        # Draw eye contour landmarks if face present
        if face_res.face_detected and face_res.landmarks_px is not None:
            for idx in LEFT_EYE_IDX + RIGHT_EYE_IDX:
                x, y = int(face_res.landmarks_px[idx][0]), int(face_res.landmarks_px[idx][1])
                cv2.circle(img, (x, y), 2, (94, 197, 34), -1)

        # Draw smartphone bounding boxes
        for x1, y1, x2, y2, conf in phone_res.boxes:
            cv2.rectangle(img, (x1, y1), (x2, y2), (68, 68, 239), 2)
            label = f"Celular {int(conf * 100)}%"
            cv2.putText(
                img,
                label,
                (x1, max(20, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (68, 68, 239),
                2,
                cv2.LINE_AA,
            )

        # Top minimalist translucent pure-black HUD pill
        x2 = min(img.shape[1] - 12, 390)
        roi = img[12:66, 12:x2]
        if roi.size > 0:
            dark_box = np.zeros_like(roi)
            cv2.addWeighted(dark_box, 0.72, roi, 0.28, 0, roi)
        cv2.rectangle(img, (12, 12), (x2, 66), (38, 38, 38), 1)
        cv2.circle(img, (26, 31), 5, color, -1, cv2.LINE_AA)
        cv2.putText(
            img,
            telemetry.status_message,
            (38, 36),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.54,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
        metrics_txt = (
            f"EAR {telemetry.ear:.2f} | Gaze {int(telemetry.gaze_score * 100)}% | "
            f"Yaw {telemetry.yaw:+.0f} | Pitch {telemetry.pitch:+.0f} | {telemetry.fps:.0f} FPS"
        )
        cv2.putText(
            img,
            metrics_txt,
            (22, 56),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (161, 161, 170),
            1,
            cv2.LINE_AA,
        )

    def close(self) -> None:
        self.face_analyzer.close()
