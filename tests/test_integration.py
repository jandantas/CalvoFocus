"""Integration tests covering MediaPipe, YOLOv8n, AudioManager (3 simultaneous tracks), and MainWindow."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.core.audio_manager import AudioManager
from src.core.config import AppConfig
from src.core.i18n import SUPPORTED_LANGUAGES, tr
from src.core.models import SessionState
from src.vision.face_analyzer import FaceAnalyzer
from src.vision.phone_detector import PhoneDetector


class TestIntegration(unittest.TestCase):
    def test_face_analyzer_loads_and_runs(self) -> None:
        analyzer = FaceAnalyzer()
        try:
            blank = np.zeros((480, 640, 3), dtype=np.uint8)
            res = analyzer.analyze(blank)
            self.assertFalse(res.face_detected)
            self.assertEqual(res.gaze_score, 0.0)
        finally:
            analyzer.close()

    def test_monitor_engine_detects_eye_gaze_look_away(self) -> None:
        import time
        from unittest.mock import patch
        from src.core.models import FocusStatus
        from src.vision.face_analyzer import FaceAnalysisResult
        from src.vision.monitor_engine import MonitorEngine
        from src.vision.phone_detector import PhoneDetectionResult

        cfg = AppConfig(look_away_seconds=1.0, gaze_threshold=0.48, max_yaw_deg=18.0)
        engine = MonitorEngine(cfg)
        try:
            side_gaze = FaceAnalysisResult(
                face_detected=True,
                avg_ear=0.32,
                yaw=10.0,
                pitch=0.0,
                gaze_score=0.88,
                blink_score=0.04,
            )
            blank = np.zeros((480, 640, 3), dtype=np.uint8)
            with (
                patch.object(engine.face_analyzer, "analyze", return_value=side_gaze),
                patch.object(engine.phone_detector, "detect", return_value=PhoneDetectionResult()),
            ):
                engine.process_frame(blank, draw_overlay=False, render_frame=False)
                time.sleep(1.05)
                _, tel = engine.process_frame(blank, draw_overlay=False, render_frame=False)
                self.assertEqual(tel.status, FocusStatus.LOOKING_AWAY)
                self.assertAlmostEqual(tel.gaze_score, 0.88)
        finally:
            engine.close()

    def test_phone_detector_loads_and_runs(self) -> None:
        detector = PhoneDetector(conf_threshold=0.45, frame_interval=1)
        blank = np.zeros((480, 640, 3), dtype=np.uint8)
        res = detector.detect(blank, force=True)
        self.assertFalse(res.detected)
        self.assertEqual(res.boxes, [])

    def test_audio_manager_alerts_and_three_simultaneous_music_layers(self) -> None:
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        audio = AudioManager()
        try:
            audio.configure(AppConfig())
            for alert_type in ("drowsy", "phone", "focus"):
                path = audio.resolve_sound_path(alert_type)
                self.assertTrue(path.is_file(), f"Missing alert sound file: {path}")

            for track_id in ("lofi", "brown_noise", "binaural"):
                m_path = audio.resolve_music_path(track_id)
                self.assertTrue(m_path.is_file(), f"Missing music sound file: {m_path}")

            # Enable all 3 focus audio layers simultaneously
            self.assertTrue(audio.set_music_track("lofi", True, 0.5))
            self.assertTrue(audio.set_music_track("brown_noise", True, 0.4))
            self.assertTrue(audio.set_music_track("binaural", True, 0.35))

            if audio.is_available:
                self.assertTrue(audio.is_music_playing("lofi"))
                self.assertTrue(audio.is_music_playing("brown_noise"))
                self.assertTrue(audio.is_music_playing("binaural"))
                # Alert plays on dedicated channel 0 without stopping any music layer
                self.assertTrue(audio.play_alert("phone", force=True))
                self.assertTrue(audio.is_music_playing("lofi"))
                self.assertTrue(audio.is_music_playing("brown_noise"))
                self.assertTrue(audio.is_music_playing("binaural"))
        finally:
            audio.cleanup()

    def test_main_window_languages_music_and_sessions(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        with tempfile.TemporaryDirectory() as tmpdir:
            old_xdg_cfg = os.environ.get("XDG_CONFIG_HOME")
            old_xdg_data = os.environ.get("XDG_DATA_HOME")
            os.environ["XDG_CONFIG_HOME"] = str(Path(tmpdir) / "cfg")
            os.environ["XDG_DATA_HOME"] = str(Path(tmpdir) / "data")
            try:
                from PySide6.QtWidgets import QApplication

                from src.ui.main_window import MainWindow

                app = QApplication.instance() or QApplication([])
                window = MainWindow(start_worker=False)
                try:
                    self.assertEqual(window.pages.count(), 3)

                    # Switch through all 5 languages live
                    for lang in SUPPORTED_LANGUAGES:
                        window.set_language(lang)
                        self.assertEqual(window.nav_buttons[0].text(), tr(lang, "tab_monitor"))
                        self.assertEqual(window.nav_buttons[1].text(), tr(lang, "tab_history"))
                        self.assertEqual(window.nav_buttons[2].text(), tr(lang, "tab_settings"))

                    # Activate all 3 music layers simultaneously from UI buttons
                    for tid in ("lofi", "brown_noise", "binaural"):
                        window.monitor_tab._music_buttons[tid].setChecked(True)
                    self.assertTrue(window.config.music_lofi_enabled)
                    self.assertTrue(window.config.music_brown_enabled)
                    self.assertTrue(window.config.music_binaural_enabled)

                    window._on_start_session()
                    self.assertEqual(window.tracker.state, SessionState.RUNNING)

                    window._on_toggle_pause()
                    self.assertEqual(window.tracker.state, SessionState.PAUSED)

                    window.tracker.reset()
                    app.processEvents()
                finally:
                    window.close()
            finally:
                if old_xdg_cfg is None:
                    os.environ.pop("XDG_CONFIG_HOME", None)
                else:
                    os.environ["XDG_CONFIG_HOME"] = old_xdg_cfg
                if old_xdg_data is None:
                    os.environ.pop("XDG_DATA_HOME", None)
                else:
                    os.environ["XDG_DATA_HOME"] = old_xdg_data
