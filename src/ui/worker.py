"""Background QThread worker capturing webcam frames with auto-reconnect and MonitorEngine."""

from __future__ import annotations

import logging
import sys
import threading
import time

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from src.core.config import AppConfig
from src.core.models import FocusStatus, FrameTelemetry
from src.vision.monitor_engine import MonitorEngine

logger = logging.getLogger(__name__)


class MonitorWorker(QThread):
    """Runs OpenCV capture + MediaPipe/YOLO inference off the Qt main thread."""

    frame_ready = Signal(QImage)
    telemetry_ready = Signal(object)
    camera_error = Signal(str)
    model_loaded = Signal()
    model_error = Signal(str)

    RETRY_INTERVAL_SECONDS = 2.0
    MAX_READ_FAILURES = 15

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._lock = threading.Lock()
        self._config = config.sanitized()
        self._running = False
        self._monitoring_active = False
        self._paused = False
        self._preview_enabled = True
        self._show_overlay = self._config.show_overlay
        self._pending_camera_index: int | None = None

    def set_monitoring_active(self, active: bool) -> None:
        with self._lock:
            self._monitoring_active = active
            if not active:
                self._paused = False

    def set_paused(self, paused: bool) -> None:
        with self._lock:
            self._paused = paused

    def set_preview_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._preview_enabled = enabled

    def set_show_overlay(self, show_overlay: bool) -> None:
        with self._lock:
            self._show_overlay = show_overlay

    def update_config(self, config: AppConfig) -> None:
        clean = config.sanitized()
        with self._lock:
            if clean.camera_index != self._config.camera_index:
                self._pending_camera_index = clean.camera_index
            self._config = clean
            self._show_overlay = clean.show_overlay

    def stop(self) -> None:
        with self._lock:
            self._running = False

    def _open_camera(self, index: int) -> cv2.VideoCapture | None:
        if sys.platform.startswith("linux"):
            backends = [cv2.CAP_V4L2, cv2.CAP_ANY]
        elif sys.platform.startswith("win"):
            backends = [cv2.CAP_DSHOW, cv2.CAP_ANY]
        else:
            backends = [cv2.CAP_ANY]

        for backend in backends:
            cap = cv2.VideoCapture(index, backend)
            if not cap.isOpened():
                cap.release()
                continue
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            ok, frame = cap.read()
            if ok and frame is not None:
                return cap
            cap.release()
        return None

    def run(self) -> None:
        with self._lock:
            self._running = True
            cam_idx = self._config.camera_index
            initial_cfg = self._config

        try:
            engine = MonitorEngine(initial_cfg)
            self.model_loaded.emit()
        except Exception as exc:
            logger.exception("Failed to initialize MonitorEngine")
            self.model_error.emit(str(exc))
            return

        cap = self._open_camera(cam_idx)
        error_emitted = False
        last_retry_ts = time.monotonic()
        consecutive_read_failures = 0

        if cap is None:
            self.camera_error.emit(
                f"Nao foi possivel abrir a camera {cam_idx}. "
                "Tentando reconectar automaticamente..."
            )
            error_emitted = True

        prev_active = False

        try:
            while True:
                with self._lock:
                    if not self._running:
                        break
                    cfg = self._config
                    active = self._monitoring_active
                    paused = self._paused
                    preview = self._preview_enabled
                    overlay = self._show_overlay
                    new_cam = self._pending_camera_index
                    self._pending_camera_index = None

                engine.update_config(cfg)

                if new_cam is not None:
                    cam_idx = new_cam
                    if cap is not None:
                        cap.release()
                    cap = self._open_camera(cam_idx)
                    consecutive_read_failures = 0
                    last_retry_ts = time.monotonic()
                    if cap is None:
                        self.camera_error.emit(
                            f"Nao foi possivel abrir a camera {cam_idx}. "
                            "Tentando reconectar automaticamente..."
                        )
                        error_emitted = True
                    else:
                        error_emitted = False

                if active and not prev_active:
                    engine.reset_timers()
                prev_active = active

                # Auto-reconnect every RETRY_INTERVAL_SECONDS if camera is missing/busy
                if cap is None or not cap.isOpened():
                    now = time.monotonic()
                    if now - last_retry_ts >= self.RETRY_INTERVAL_SECONDS:
                        last_retry_ts = now
                        cap = self._open_camera(cam_idx)
                        if cap is not None:
                            error_emitted = False
                            consecutive_read_failures = 0
                        elif not error_emitted:
                            self.camera_error.emit(
                                f"Nao foi possivel abrir a camera {cam_idx}. "
                                "Verifique se outro app esta usando a webcam."
                            )
                            error_emitted = True
                    time.sleep(0.15)
                    continue

                ok, frame = cap.read()
                if not ok or frame is None:
                    consecutive_read_failures += 1
                    if consecutive_read_failures >= self.MAX_READ_FAILURES:
                        cap.release()
                        cap = None
                        consecutive_read_failures = 0
                        last_retry_ts = time.monotonic()
                        if not error_emitted:
                            self.camera_error.emit(
                                f"Conexao perdida com a camera {cam_idx}. "
                                "Tentando reconectar..."
                            )
                            error_emitted = True
                    time.sleep(0.05)
                    continue

                consecutive_read_failures = 0
                error_emitted = False
                frame = cv2.flip(frame, 1)

                if active and not paused:
                    rendered, telemetry = engine.process_frame(
                        frame,
                        draw_overlay=overlay,
                        render_frame=preview,
                    )
                else:
                    status = FocusStatus.PAUSED if paused else FocusStatus.IDLE
                    msg = "Sessao pausada" if paused else "Preview ativo - clique em Iniciar"
                    telemetry = FrameTelemetry(
                        status=status,
                        face_detected=False,
                        ear=0.0,
                        yaw=0.0,
                        pitch=0.0,
                        phone_detected=False,
                        phone_confidence=0.0,
                        fps=0.0,
                        active_alert=None,
                        status_message=msg,
                    )
                    rendered = frame if preview else None

                self.telemetry_ready.emit(telemetry)

                if preview and rendered is not None:
                    rgb = cv2.cvtColor(rendered, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb.shape
                    qimg = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
                    self.frame_ready.emit(qimg)

                time.sleep(0.015)
        finally:
            if cap is not None:
                cap.release()
            engine.close()
