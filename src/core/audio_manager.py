"""Stereo audio manager handling distraction alerts + 3 simultaneous focus audio layers."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from src.core.config import AppConfig
from src.core.paths import get_asset_path

logger = logging.getLogger(__name__)

ALERT_TYPES = ("drowsy", "phone", "focus")
MUSIC_TRACKS = ("lofi", "brown_noise", "binaural")

DEFAULT_SOUND_FILES = {
    "drowsy": "alert_drowsy.wav",
    "phone": "alert_phone.wav",
    "focus": "alert_focus.wav",
}

MUSIC_SOUND_FILES = {
    "lofi": "music_lofi.wav",
    "brown_noise": "music_brown_noise.wav",
    "binaural": "music_binaural.wav",
}

MUSIC_CHANNEL_INDEX = {
    "lofi": 1,
    "brown_noise": 2,
    "binaural": 3,
}


class AudioManager:
    """Manages distinct alert sounds and 3 simultaneous looping focus music/noise tracks."""

    def __init__(self) -> None:
        self._mixer = None
        self._available = False
        self._alert_channel = None
        self._music_channels: dict[str, object] = {}
        self._sounds: dict[str, object] = {}
        self._music_sounds: dict[str, object] = {}
        self._music_enabled: dict[str, bool] = {t: False for t in MUSIC_TRACKS}
        self._music_volumes: dict[str, float] = {
            "lofi": 0.45,
            "brown_noise": 0.40,
            "binaural": 0.35,
        }
        self._last_played: dict[str, float] = {}
        self._muted = False
        self._volume = 0.8
        self._cooldown_s = 4.0
        self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            import pygame

            if not pygame.mixer.get_init():
                # Stereo mixer so binaural beats deliver distinct L/R frequencies.
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=2048)
            pygame.mixer.set_num_channels(8)
            self._mixer = pygame.mixer
            self._alert_channel = pygame.mixer.Channel(0)
            self._music_channels = {
                track: pygame.mixer.Channel(ch_idx)
                for track, ch_idx in MUSIC_CHANNEL_INDEX.items()
            }
            self._available = True
        except Exception as exc:
            logger.warning("Audio mixer unavailable; running silently: %s", exc)
            self._available = False

    @property
    def is_available(self) -> bool:
        return self._available

    def resolve_sound_path(self, alert_type: str, custom_path: str = "") -> Path:
        """Return custom sound path if valid on disk, else bundled default WAV."""
        if custom_path:
            candidate = Path(custom_path).expanduser()
            if candidate.is_file():
                return candidate
        filename = DEFAULT_SOUND_FILES.get(alert_type, "alert_focus.wav")
        return get_asset_path("sounds", filename)

    def resolve_music_path(self, track_id: str) -> Path:
        filename = MUSIC_SOUND_FILES[track_id]
        return get_asset_path("sounds", filename)

    def _ensure_music_loaded(self) -> None:
        if not self._available or self._mixer is None:
            return
        for track_id in MUSIC_TRACKS:
            if track_id in self._music_sounds:
                continue
            path = self.resolve_music_path(track_id)
            try:
                if path.is_file():
                    self._music_sounds[track_id] = self._mixer.Sound(str(path))
            except Exception as exc:
                logger.warning("Failed to load music track %s (%s): %s", track_id, path, exc)

    def configure(self, config: AppConfig) -> None:
        """Reload alert sounds and apply volume, mute, and cooldown from AppConfig."""
        self._muted = bool(config.mute_alerts)
        self._volume = max(0.0, min(1.0, float(config.alert_volume)))
        self._cooldown_s = max(0.5, float(config.alert_cooldown_seconds))

        if not self._available or self._mixer is None:
            return

        custom_map = {
            "drowsy": config.sound_drowsy,
            "phone": config.sound_phone,
            "focus": config.sound_focus,
        }
        loaded: dict[str, object] = {}
        for alert_type in ALERT_TYPES:
            path = self.resolve_sound_path(alert_type, custom_map.get(alert_type, ""))
            try:
                if path.is_file():
                    snd = self._mixer.Sound(str(path))
                    snd.set_volume(self._volume)
                    loaded[alert_type] = snd
            except Exception as exc:
                logger.warning("Failed to load sound %s (%s): %s", alert_type, path, exc)
        self._sounds = loaded
        self._ensure_music_loaded()

    def apply_music_config(self, config: AppConfig) -> None:
        """Start/stop/adjust all 3 ambient focus tracks from AppConfig."""
        self.set_music_track("lofi", config.music_lofi_enabled, config.music_lofi_volume)
        self.set_music_track("brown_noise", config.music_brown_enabled, config.music_brown_volume)
        self.set_music_track("binaural", config.music_binaural_enabled, config.music_binaural_volume)

    def set_music_track(
        self,
        track_id: str,
        enabled: bool,
        volume: float | None = None,
    ) -> bool:
        """Enable or disable one of the 3 simultaneous ambient focus layers."""
        if track_id not in MUSIC_TRACKS:
            return False

        if volume is not None:
            self._music_volumes[track_id] = max(0.0, min(1.0, float(volume)))
        self._music_enabled[track_id] = bool(enabled)

        if not self._available or self._mixer is None:
            return False

        self._ensure_music_loaded()
        channel = self._music_channels.get(track_id)
        sound = self._music_sounds.get(track_id)
        if channel is None:
            return False

        if not enabled:
            try:
                channel.stop()
            except Exception:
                pass
            return True

        if sound is None:
            return False

        try:
            vol = self._music_volumes[track_id]
            sound.set_volume(vol)
            channel.set_volume(vol)
            if not channel.get_busy():
                channel.play(sound, loops=-1)
            return True
        except Exception as exc:
            logger.warning("Failed to start music track %s: %s", track_id, exc)
            return False

    def set_music_volume(self, track_id: str, volume: float) -> None:
        """Update volume for a single ambient track live without interrupting other tracks."""
        if track_id not in MUSIC_TRACKS:
            return
        clamped = max(0.0, min(1.0, float(volume)))
        self._music_volumes[track_id] = clamped
        if not self._available:
            return
        sound = self._music_sounds.get(track_id)
        channel = self._music_channels.get(track_id)
        if sound is not None:
            sound.set_volume(clamped)
        if channel is not None:
            channel.set_volume(clamped)

    def is_music_playing(self, track_id: str) -> bool:
        """Return whether a music track is actively playing (or enabled in mixer)."""
        if not self._available:
            return False
        channel = self._music_channels.get(track_id)
        if channel is None:
            return False
        return bool(channel.get_busy())

    def stop_all_music(self) -> None:
        if not self._available:
            return
        for track_id in MUSIC_TRACKS:
            self._music_enabled[track_id] = False
            ch = self._music_channels.get(track_id)
            if ch is not None:
                try:
                    ch.stop()
                except Exception:
                    pass

    def play_alert(self, alert_type: str, force: bool = False) -> bool:
        """Play alert on dedicated channel 0 without interrupting focus music."""
        if self._muted and not force:
            return False
        if not self._available or self._alert_channel is None:
            return False

        sound = self._sounds.get(alert_type)
        if sound is None:
            return False

        now = time.monotonic()
        if not force:
            last = self._last_played.get(alert_type, 0.0)
            if now - last < self._cooldown_s:
                return False
            if self._alert_channel.get_busy():
                return False

        try:
            sound.set_volume(self._volume)
            self._alert_channel.set_volume(self._volume)
            self._alert_channel.play(sound)
            self._last_played[alert_type] = now
            return True
        except Exception as exc:
            logger.warning("Failed to play alert %s: %s", alert_type, exc)
            return False

    def test_sound(self, alert_type: str, custom_path: str = "", volume: float | None = None) -> bool:
        """Preview an alert sound on channel 0 without stopping background music."""
        if not self._available or self._mixer is None or self._alert_channel is None:
            return False
        path = self.resolve_sound_path(alert_type, custom_path)
        if not path.is_file():
            return False
        try:
            self._alert_channel.stop()
            snd = self._mixer.Sound(str(path))
            vol = self._volume if volume is None else max(0.0, min(1.0, volume))
            snd.set_volume(vol)
            self._alert_channel.set_volume(vol)
            self._alert_channel.play(snd)
            return True
        except Exception as exc:
            logger.warning("Failed to preview sound %s: %s", path, exc)
            return False

    def stop_alerts(self) -> None:
        if self._available and self._alert_channel is not None:
            try:
                self._alert_channel.stop()
            except Exception:
                pass

    def stop_all(self) -> None:
        """Stop active alerts cleanly while preserving user's ambient focus music."""
        self.stop_alerts()

    def cleanup(self) -> None:
        self.stop_alerts()
        self.stop_all_music()
        if self._available and self._mixer is not None:
            try:
                self._mixer.quit()
            except Exception:
                pass
            self._available = False
