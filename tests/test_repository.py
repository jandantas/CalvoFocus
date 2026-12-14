"""Unit tests for SQLite StudyRepository."""

from __future__ import annotations

import csv
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from src.core.models import SessionRecord
from src.database.repository import StudyRepository


class TestStudyRepository(unittest.TestCase):
    def test_save_list_summary_delete_and_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "calvofocus_test.db"
            repo = StudyRepository(db_path=db_path)

            today = date(2026, 12, 14)
            yesterday = today - timedelta(days=1)
            old_day = today - timedelta(days=20)

            id1 = repo.save_session(
                SessionRecord(
                    id=None,
                    started_at=f"{today.isoformat()}T09:00:00",
                    ended_at=f"{today.isoformat()}T10:00:00",
                    session_date=today.isoformat(),
                    gross_seconds=3600.0,
                    net_seconds=3000.0,
                    focus_percent=83.3,
                    drowsy_count=1,
                    phone_count=2,
                    look_away_count=3,
                    absent_count=0,
                )
            )
            id2 = repo.save_session(
                SessionRecord(
                    id=None,
                    started_at=f"{yesterday.isoformat()}T14:00:00",
                    ended_at=f"{yesterday.isoformat()}T15:00:00",
                    session_date=yesterday.isoformat(),
                    gross_seconds=3600.0,
                    net_seconds=2700.0,
                    focus_percent=75.0,
                    drowsy_count=0,
                    phone_count=1,
                    look_away_count=1,
                    absent_count=1,
                )
            )
            id3 = repo.save_session(
                SessionRecord(
                    id=None,
                    started_at=f"{old_day.isoformat()}T08:00:00",
                    ended_at=f"{old_day.isoformat()}T09:00:00",
                    session_date=old_day.isoformat(),
                    gross_seconds=1800.0,
                    net_seconds=1800.0,
                    focus_percent=100.0,
                    drowsy_count=0,
                    phone_count=0,
                    look_away_count=0,
                    absent_count=0,
                )
            )

            sessions = repo.list_sessions()
            self.assertEqual([s.id for s in sessions], [id1, id2, id3])

            summary = repo.get_summary_stats(today=today)
            self.assertAlmostEqual(summary.today_net_seconds, 3000.0)
            self.assertEqual(summary.today_sessions, 1)
            self.assertAlmostEqual(summary.week_net_seconds, 5700.0)
            self.assertEqual(summary.week_sessions, 2)
            self.assertAlmostEqual(summary.all_time_net_seconds, 7500.0)
            self.assertEqual(summary.all_time_sessions, 3)

            csv_path = Path(tmpdir) / "export.csv"
            exported = repo.export_csv(csv_path)
            self.assertEqual(exported, 3)
            with csv_path.open("r", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            self.assertEqual(len(rows), 4)

            self.assertTrue(repo.delete_session(id2))
            self.assertFalse(repo.delete_session(99999))
            self.assertEqual(len(repo.list_sessions()), 2)
