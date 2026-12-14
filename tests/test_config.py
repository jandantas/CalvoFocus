"""Unit tests for AppConfig load/save and bounds sanitization."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.core.config import AppConfig, load_config, save_config


class TestConfig(unittest.TestCase):
    def test_defaults_and_sanitization(self) -> None:
        cfg = AppConfig(
            camera_index=-3,
            drowsy_seconds=0.05,
            ear_threshold=0.9,
            alert_volume=2.5,
            yolo_frame_interval=0,
        ).sanitized()
        self.assertEqual(cfg.camera_index, 0)
        self.assertGreaterEqual(cfg.drowsy_seconds, 0.3)
        self.assertLessEqual(cfg.ear_threshold, 0.40)
        self.assertEqual(cfg.alert_volume, 1.0)
        self.assertEqual(cfg.yolo_frame_interval, 1)

    def test_json_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = Path(tmpdir) / "settings.json"
            original = AppConfig(
                config_version=2,
                camera_index=1,
                drowsy_seconds=2.5,
                phone_seconds=1.0,
                look_away_seconds=4.0,
                absent_seconds=5.0,
                ear_threshold=0.22,
                gaze_threshold=0.50,
                max_yaw_deg=20.0,
                max_pitch_deg=18.0,
                phone_confidence=0.30,
                yolo_frame_interval=3,
                mute_alerts=True,
                alert_volume=0.65,
                alert_cooldown_seconds=6.0,
                sound_drowsy="/tmp/custom.wav",
                show_overlay=False,
            )
            save_config(original, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded, original)

    def test_v1_config_migrates_cv_defaults_preserving_user_prefs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = Path(tmpdir) / "settings.json"
            cfg_path.write_text(
                '{"language": "en", "phone_confidence": 0.45, "yolo_frame_interval": 5, '
                '"max_yaw_deg": 25.0, "look_away_seconds": 3.0, "mute_alerts": true}',
                encoding="utf-8",
            )
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.config_version, 2)
            self.assertEqual(loaded.language, "en")
            self.assertTrue(loaded.mute_alerts)
            self.assertAlmostEqual(loaded.phone_confidence, 0.22)
            self.assertEqual(loaded.yolo_frame_interval, 3)
            self.assertAlmostEqual(loaded.max_yaw_deg, 18.0)
            self.assertAlmostEqual(loaded.look_away_seconds, 2.0)

    def test_corrupt_json_falls_back_to_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = Path(tmpdir) / "bad.json"
            cfg_path.write_text("{invalid json", encoding="utf-8")
            loaded = load_config(cfg_path)
            self.assertEqual(loaded, AppConfig())
