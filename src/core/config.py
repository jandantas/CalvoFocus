"""Persistent application configuration backed by JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from src.core.i18n import DEFAULT_LANGUAGE, normalize_language
from src.core.paths import get_user_config_dir

CONFIG_FILENAME = "settings.json"
CURRENT_CONFIG_VERSION = 2


@dataclass
class AppConfig:
    """User-configurable monitoring thresholds, tolerances, camera, language, and audio options."""

    config_version: int = CURRENT_CONFIG_VERSION
    language: str = DEFAULT_LANGUAGE
    camera_index: int = 0
    drowsy_seconds: float = 2.0
    phone_seconds: float = 1.0
    look_away_seconds: float = 2.0
    absent_seconds: float = 3.0
    ear_threshold: float = 0.21
    gaze_threshold: float = 0.48
    max_yaw_deg: float = 18.0
    max_pitch_deg: float = 18.0
    phone_confidence: float = 0.22
    yolo_frame_interval: int = 3
    mute_alerts: bool = False
    alert_volume: float = 0.8
    alert_cooldown_seconds: float = 4.0
    sound_drowsy: str = ""
    sound_phone: str = ""
    sound_focus: str = ""
    show_overlay: bool = True
    music_lofi_enabled: bool = False
    music_lofi_volume: float = 0.45
    music_brown_enabled: bool = False
    music_brown_volume: float = 0.40
    music_binaural_enabled: bool = False
    music_binaural_volume: float = 0.35

    def sanitized(self) -> AppConfig:
        """Clamp numerical fields to safe operational bounds."""
        return AppConfig(
            config_version=max(1, int(self.config_version)),
            language=normalize_language(self.language),
            camera_index=max(0, int(self.camera_index)),
            drowsy_seconds=max(0.3, min(30.0, float(self.drowsy_seconds))),
            phone_seconds=max(0.2, min(30.0, float(self.phone_seconds))),
            look_away_seconds=max(0.5, min(60.0, float(self.look_away_seconds))),
            absent_seconds=max(0.5, min(60.0, float(self.absent_seconds))),
            ear_threshold=max(0.10, min(0.40, float(self.ear_threshold))),
            gaze_threshold=max(0.20, min(0.85, float(self.gaze_threshold))),
            max_yaw_deg=max(10.0, min(65.0, float(self.max_yaw_deg))),
            max_pitch_deg=max(10.0, min(65.0, float(self.max_pitch_deg))),
            phone_confidence=max(0.15, min(0.95, float(self.phone_confidence))),
            yolo_frame_interval=max(1, min(30, int(self.yolo_frame_interval))),
            mute_alerts=bool(self.mute_alerts),
            alert_volume=max(0.0, min(1.0, float(self.alert_volume))),
            alert_cooldown_seconds=max(1.0, min(60.0, float(self.alert_cooldown_seconds))),
            sound_drowsy=str(self.sound_drowsy or "").strip(),
            sound_phone=str(self.sound_phone or "").strip(),
            sound_focus=str(self.sound_focus or "").strip(),
            show_overlay=bool(self.show_overlay),
            music_lofi_enabled=bool(self.music_lofi_enabled),
            music_lofi_volume=max(0.0, min(1.0, float(self.music_lofi_volume))),
            music_brown_enabled=bool(self.music_brown_enabled),
            music_brown_volume=max(0.0, min(1.0, float(self.music_brown_volume))),
            music_binaural_enabled=bool(self.music_binaural_enabled),
            music_binaural_volume=max(0.0, min(1.0, float(self.music_binaural_volume))),
        )


def get_default_config_path() -> Path:
    return get_user_config_dir() / CONFIG_FILENAME


def _migrate_v1_to_v2(filtered: dict[str, object]) -> dict[str, object]:
    """Upgrade legacy v1 default CV thresholds to calibrated v2 values while preserving user prefs."""
    defaults_v2 = AppConfig()
    v1_legacy_defaults = {
        "phone_seconds": 1.5,
        "look_away_seconds": 3.0,
        "max_yaw_deg": 25.0,
        "max_pitch_deg": 22.0,
        "phone_confidence": 0.45,
        "yolo_frame_interval": 5,
    }
    migrated = dict(filtered)
    for key, old_default in v1_legacy_defaults.items():
        if key not in migrated or migrated[key] == old_default:
            migrated[key] = getattr(defaults_v2, key)
    migrated.setdefault("gaze_threshold", defaults_v2.gaze_threshold)
    migrated["config_version"] = CURRENT_CONFIG_VERSION
    return migrated


def load_config(path: Path | None = None) -> AppConfig:
    """Load config from disk, migrating v1 CV defaults cleanly when needed."""
    target = path or get_default_config_path()
    if not target.exists():
        return AppConfig()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return AppConfig()
        valid_keys = {f.name for f in fields(AppConfig)}
        filtered = {k: v for k, v in raw.items() if k in valid_keys}
        version = int(filtered.get("config_version", 1))
        if version < CURRENT_CONFIG_VERSION:
            filtered = _migrate_v1_to_v2(filtered)
            cfg = AppConfig(**filtered).sanitized()
            save_config(cfg, target)
            return cfg
        return AppConfig(**filtered).sanitized()
    except (OSError, ValueError, TypeError):
        return AppConfig()


def save_config(cfg: AppConfig, path: Path | None = None) -> None:
    """Persist sanitized configuration as formatted JSON."""
    target = path or get_default_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    clean = cfg.sanitized()
    target.write_text(json.dumps(asdict(clean), indent=2), encoding="utf-8")
