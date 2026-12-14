"""Domain models, enums, and telemetry dataclasses."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class FocusStatus(str, Enum):
    """Real-time attention status detected by computer vision or session state."""

    IDLE = "idle"
    PAUSED = "paused"
    FOCUSED = "focused"
    LOOKING_AWAY = "looking_away"
    ABSENT = "absent"
    DROWSY = "drowsy"
    PHONE = "phone"


class SessionState(str, Enum):
    """Lifecycle state of a study session."""

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"


@dataclass
class FrameTelemetry:
    """Per-frame CV metrics and status snapshot."""

    status: FocusStatus
    face_detected: bool
    ear: float
    yaw: float
    pitch: float
    phone_detected: bool
    phone_confidence: float
    fps: float
    active_alert: str | None
    status_message: str
    gaze_score: float = 0.0


@dataclass
class SessionRecord:
    """Persisted study session record stored in SQLite."""

    id: int | None
    started_at: str
    ended_at: str
    session_date: str
    gross_seconds: float
    net_seconds: float
    focus_percent: float
    drowsy_count: int
    phone_count: int
    look_away_count: int
    absent_count: int
    notes: str = ""


@dataclass
class StudySummary:
    """Aggregated study statistics for reports and dashboard cards."""

    today_net_seconds: float
    today_gross_seconds: float
    today_sessions: int
    week_net_seconds: float
    week_gross_seconds: float
    week_sessions: int
    all_time_net_seconds: float
    all_time_sessions: int
    avg_focus_percent: float
    daily_breakdown: list[tuple[str, float, float, int]]
