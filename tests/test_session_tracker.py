"""Unit tests for SessionTracker (Gross vs Net focus hours & distraction counters)."""

from __future__ import annotations

import unittest

from src.core.models import FocusStatus, SessionState
from src.core.session_tracker import SessionTracker, format_duration


class FakeClock:
    def __init__(self, initial: float = 100.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class TestSessionTracker(unittest.TestCase):
    def test_net_time_pauses_on_distractions_and_resumes_on_focus(self) -> None:
        clock = FakeClock()
        tracker = SessionTracker(clock=clock)

        tracker.start()
        self.assertEqual(tracker.state, SessionState.RUNNING)

        # 10s focused
        clock.advance(10.0)
        tracker.update(FocusStatus.FOCUSED)
        self.assertAlmostEqual(tracker.gross_seconds, 10.0)
        self.assertAlmostEqual(tracker.net_seconds, 10.0)

        # Phone detected: enters PHONE (dt=2s prior was still FOCUSED), then stays PHONE 5s
        clock.advance(2.0)
        tracker.update(FocusStatus.PHONE)
        self.assertEqual(tracker.phone_count, 1)
        self.assertAlmostEqual(tracker.gross_seconds, 12.0)
        self.assertAlmostEqual(tracker.net_seconds, 12.0)

        clock.advance(5.0)
        tracker.update(FocusStatus.PHONE)  # should NOT double-count phone_count
        self.assertEqual(tracker.phone_count, 1)
        self.assertAlmostEqual(tracker.gross_seconds, 17.0)
        self.assertAlmostEqual(tracker.net_seconds, 12.0)  # net stayed paused!

        # Recover focus, then remain focused 8s
        clock.advance(1.0)
        tracker.update(FocusStatus.FOCUSED)
        self.assertAlmostEqual(tracker.gross_seconds, 18.0)
        self.assertAlmostEqual(tracker.net_seconds, 12.0)

        clock.advance(8.0)
        tracker.update(FocusStatus.FOCUSED)
        self.assertAlmostEqual(tracker.gross_seconds, 26.0)
        self.assertAlmostEqual(tracker.net_seconds, 20.0)

        # Drowsy + Looking Away + Absent rising-edge counters
        clock.advance(1.0)
        tracker.update(FocusStatus.DROWSY)
        clock.advance(2.0)
        tracker.update(FocusStatus.LOOKING_AWAY)
        clock.advance(2.0)
        tracker.update(FocusStatus.ABSENT)

        record = tracker.finish(notes="Sessao teste")
        self.assertIsNotNone(record)
        assert record is not None
        self.assertAlmostEqual(record.gross_seconds, 31.0)
        self.assertAlmostEqual(record.net_seconds, 21.0)
        self.assertEqual(record.phone_count, 1)
        self.assertEqual(record.drowsy_count, 1)
        self.assertEqual(record.look_away_count, 1)
        self.assertEqual(record.absent_count, 1)
        self.assertEqual(tracker.state, SessionState.IDLE)

    def test_manual_pause_and_resume(self) -> None:
        clock = FakeClock()
        tracker = SessionTracker(clock=clock)
        tracker.start()

        clock.advance(6.0)
        tracker.pause()
        self.assertEqual(tracker.state, SessionState.PAUSED)
        self.assertAlmostEqual(tracker.gross_seconds, 6.0)
        self.assertAlmostEqual(tracker.net_seconds, 6.0)

        # Time passing while manually paused must not increase gross or net
        clock.advance(30.0)
        tracker.tick()
        self.assertAlmostEqual(tracker.gross_seconds, 6.0)
        self.assertAlmostEqual(tracker.net_seconds, 6.0)

        tracker.resume()
        clock.advance(4.0)
        tracker.update(FocusStatus.FOCUSED)
        self.assertAlmostEqual(tracker.gross_seconds, 10.0)
        self.assertAlmostEqual(tracker.net_seconds, 10.0)

    def test_format_duration(self) -> None:
        self.assertEqual(format_duration(0), "00:00:00")
        self.assertEqual(format_duration(3665), "01:01:05")
