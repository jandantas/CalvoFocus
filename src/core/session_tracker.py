"""Session timer tracking Gross Time vs Net Focus Time and distraction counts."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime

from src.core.models import FocusStatus, SessionRecord, SessionState

DISTRACTION_STATUSES = {
    FocusStatus.DROWSY,
    FocusStatus.PHONE,
    FocusStatus.LOOKING_AWAY,
    FocusStatus.ABSENT,
}


def format_duration(seconds: float) -> str:
    """Format seconds as HH:MM:SS."""
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


class SessionTracker:
    """Tracks gross elapsed time, net focused time, and rising-edge distraction counts."""

    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.monotonic
        self.reset()

    def reset(self) -> None:
        """Reset all counters and return to IDLE state."""
        self.state: SessionState = SessionState.IDLE
        self.current_status: FocusStatus = FocusStatus.IDLE
        self.gross_seconds: float = 0.0
        self.net_seconds: float = 0.0
        self.drowsy_count: int = 0
        self.phone_count: int = 0
        self.look_away_count: int = 0
        self.absent_count: int = 0
        self.started_at_dt: datetime | None = None
        self._last_tick: float | None = None
        self._prev_distraction_status: FocusStatus | None = None

    @property
    def focus_percent(self) -> float:
        """Return net/gross ratio as a percentage in [0.0, 100.0]."""
        if self.gross_seconds <= 0.0:
            return 0.0
        return min(100.0, max(0.0, (self.net_seconds / self.gross_seconds) * 100.0))

    def start(self) -> None:
        """Start a fresh study session."""
        self.reset()
        self.state = SessionState.RUNNING
        self.current_status = FocusStatus.FOCUSED
        self.started_at_dt = datetime.now()
        self._last_tick = self._clock()

    def pause(self) -> None:
        """Pause an active session after flushing elapsed time up to now."""
        if self.state != SessionState.RUNNING:
            return
        self._accumulate_until_now()
        self.state = SessionState.PAUSED
        self.current_status = FocusStatus.PAUSED
        self._last_tick = None
        self._prev_distraction_status = None

    def resume(self) -> None:
        """Resume a paused session."""
        if self.state != SessionState.PAUSED:
            return
        self.state = SessionState.RUNNING
        self.current_status = FocusStatus.FOCUSED
        self._last_tick = self._clock()

    def tick(self) -> None:
        """Advance elapsed timers using the most recent focus status."""
        if self.state != SessionState.RUNNING:
            return
        self._accumulate_until_now()

    def update(self, focus_status: FocusStatus) -> None:
        """Advance timers up to now, then apply the newly observed FocusStatus."""
        if self.state != SessionState.RUNNING:
            return
        self._accumulate_until_now()
        self.current_status = focus_status

        if focus_status in DISTRACTION_STATUSES:
            if focus_status != self._prev_distraction_status:
                if focus_status == FocusStatus.DROWSY:
                    self.drowsy_count += 1
                elif focus_status == FocusStatus.PHONE:
                    self.phone_count += 1
                elif focus_status == FocusStatus.LOOKING_AWAY:
                    self.look_away_count += 1
                elif focus_status == FocusStatus.ABSENT:
                    self.absent_count += 1
                self._prev_distraction_status = focus_status
        else:
            self._prev_distraction_status = None

    def finish(self, notes: str = "") -> SessionRecord | None:
        """Finalize the current session and return a SessionRecord ready to persist."""
        if self.state == SessionState.IDLE or self.started_at_dt is None:
            return None
        if self.state == SessionState.RUNNING:
            self._accumulate_until_now()

        ended_at_dt = datetime.now()
        record = SessionRecord(
            id=None,
            started_at=self.started_at_dt.isoformat(timespec="seconds"),
            ended_at=ended_at_dt.isoformat(timespec="seconds"),
            session_date=self.started_at_dt.date().isoformat(),
            gross_seconds=round(self.gross_seconds, 2),
            net_seconds=round(self.net_seconds, 2),
            focus_percent=round(self.focus_percent, 1),
            drowsy_count=self.drowsy_count,
            phone_count=self.phone_count,
            look_away_count=self.look_away_count,
            absent_count=self.absent_count,
            notes=notes.strip(),
        )
        self.reset()
        return record

    def _accumulate_until_now(self) -> None:
        now = self._clock()
        if self._last_tick is None:
            self._last_tick = now
            return
        dt = max(0.0, now - self._last_tick)
        self._last_tick = now
        self.gross_seconds += dt
        if self.current_status == FocusStatus.FOCUSED:
            self.net_seconds += dt
