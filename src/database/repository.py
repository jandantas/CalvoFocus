"""SQLite repository for study sessions and daily/weekly focus summaries."""

from __future__ import annotations

import csv
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Iterator

from src.core.models import SessionRecord, StudySummary
from src.core.paths import get_user_data_dir

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS study_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    ended_at TEXT NOT NULL,
    session_date TEXT NOT NULL,
    gross_seconds REAL NOT NULL,
    net_seconds REAL NOT NULL,
    focus_percent REAL NOT NULL,
    drowsy_count INTEGER NOT NULL DEFAULT 0,
    phone_count INTEGER NOT NULL DEFAULT 0,
    look_away_count INTEGER NOT NULL DEFAULT 0,
    absent_count INTEGER NOT NULL DEFAULT 0,
    notes TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_study_sessions_date
    ON study_sessions (session_date DESC);
"""


class StudyRepository:
    """Thread-safe lightweight SQLite repository for study sessions."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or (get_user_data_dir() / "calvofocus.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def save_session(self, record: SessionRecord) -> int:
        """Insert a completed study session and return its row ID."""
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO study_sessions (
                    started_at, ended_at, session_date,
                    gross_seconds, net_seconds, focus_percent,
                    drowsy_count, phone_count, look_away_count, absent_count, notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.started_at,
                    record.ended_at,
                    record.session_date,
                    float(record.gross_seconds),
                    float(record.net_seconds),
                    float(record.focus_percent),
                    int(record.drowsy_count),
                    int(record.phone_count),
                    int(record.look_away_count),
                    int(record.absent_count),
                    record.notes,
                ),
            )
            return int(cursor.lastrowid)

    def list_sessions(self, limit: int = 200) -> list[SessionRecord]:
        """Return recent sessions ordered newest-first."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, started_at, ended_at, session_date,
                       gross_seconds, net_seconds, focus_percent,
                       drowsy_count, phone_count, look_away_count, absent_count, notes
                FROM study_sessions
                ORDER BY started_at DESC, id DESC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()

        return [
            SessionRecord(
                id=int(r["id"]),
                started_at=str(r["started_at"]),
                ended_at=str(r["ended_at"]),
                session_date=str(r["session_date"]),
                gross_seconds=float(r["gross_seconds"]),
                net_seconds=float(r["net_seconds"]),
                focus_percent=float(r["focus_percent"]),
                drowsy_count=int(r["drowsy_count"]),
                phone_count=int(r["phone_count"]),
                look_away_count=int(r["look_away_count"]),
                absent_count=int(r["absent_count"]),
                notes=str(r["notes"] or ""),
            )
            for r in rows
        ]

    def delete_session(self, session_id: int) -> bool:
        """Delete a session by ID. Returns True if a row was removed."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM study_sessions WHERE id = ?", (int(session_id),))
            return cur.rowcount > 0

    def get_summary_stats(self, today: date | None = None) -> StudySummary:
        """Compute daily, 7-day rolling, and all-time study focus summaries."""
        ref_today = today or date.today()
        today_str = ref_today.isoformat()
        week_start_str = (ref_today - timedelta(days=6)).isoformat()

        with self._connect() as conn:
            today_row = conn.execute(
                """
                SELECT COALESCE(SUM(net_seconds), 0.0) AS net_s,
                       COALESCE(SUM(gross_seconds), 0.0) AS gross_s,
                       COUNT(*) AS cnt
                FROM study_sessions
                WHERE session_date = ?
                """,
                (today_str,),
            ).fetchone()

            week_row = conn.execute(
                """
                SELECT COALESCE(SUM(net_seconds), 0.0) AS net_s,
                       COALESCE(SUM(gross_seconds), 0.0) AS gross_s,
                       COUNT(*) AS cnt
                FROM study_sessions
                WHERE session_date >= ? AND session_date <= ?
                """,
                (week_start_str, today_str),
            ).fetchone()

            all_row = conn.execute(
                """
                SELECT COALESCE(SUM(net_seconds), 0.0) AS net_s,
                       COALESCE(SUM(gross_seconds), 0.0) AS gross_s,
                       COUNT(*) AS cnt
                FROM study_sessions
                """
            ).fetchone()

            daily_rows = conn.execute(
                """
                SELECT session_date,
                       COALESCE(SUM(net_seconds), 0.0) AS net_s,
                       COALESCE(SUM(gross_seconds), 0.0) AS gross_s,
                       COUNT(*) AS cnt
                FROM study_sessions
                WHERE session_date >= ? AND session_date <= ?
                GROUP BY session_date
                ORDER BY session_date DESC
                """,
                (week_start_str, today_str),
            ).fetchall()

        all_net = float(all_row["net_s"])
        all_gross = float(all_row["gross_s"])
        avg_focus = (all_net / all_gross * 100.0) if all_gross > 0 else 0.0

        daily_breakdown = [
            (str(r["session_date"]), float(r["net_s"]), float(r["gross_s"]), int(r["cnt"]))
            for r in daily_rows
        ]

        return StudySummary(
            today_net_seconds=float(today_row["net_s"]),
            today_gross_seconds=float(today_row["gross_s"]),
            today_sessions=int(today_row["cnt"]),
            week_net_seconds=float(week_row["net_s"]),
            week_gross_seconds=float(week_row["gross_s"]),
            week_sessions=int(week_row["cnt"]),
            all_time_net_seconds=all_net,
            all_time_sessions=int(all_row["cnt"]),
            avg_focus_percent=round(avg_focus, 1),
            daily_breakdown=daily_breakdown,
        )

    def export_csv(self, output_path: Path) -> int:
        """Export all stored sessions to a CSV file and return row count."""
        sessions = self.list_sessions(limit=100_000)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "id",
                    "session_date",
                    "started_at",
                    "ended_at",
                    "gross_seconds",
                    "net_seconds",
                    "focus_percent",
                    "drowsy_count",
                    "phone_count",
                    "look_away_count",
                    "absent_count",
                    "notes",
                ]
            )
            for s in sessions:
                writer.writerow(
                    [
                        s.id,
                        s.session_date,
                        s.started_at,
                        s.ended_at,
                        s.gross_seconds,
                        s.net_seconds,
                        s.focus_percent,
                        s.drowsy_count,
                        s.phone_count,
                        s.look_away_count,
                        s.absent_count,
                        s.notes,
                    ]
                )
        return len(sessions)
