"""History & Reports Tab: minimalist pure-black KPIs, 7-day bar chart, and session log."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.i18n import DEFAULT_LANGUAGE, tr
from src.core.session_tracker import format_duration
from src.database.repository import StudyRepository


def _short_duration(seconds: float) -> str:
    mins = int(round(max(0.0, seconds) / 60.0))
    if mins <= 0:
        return "0m"
    hours, rem_m = divmod(mins, 60)
    if hours > 0:
        return f"{hours}h{rem_m:02d}m" if rem_m else f"{hours}h"
    return f"{rem_m}m"


class WeeklyBarChart(QWidget):
    """Minimalist 7-day vertical rounded bar chart painted cleanly with QPainter."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._days: list[tuple[str, float, bool]] = []
        self.setMinimumHeight(148)
        self.setMaximumHeight(165)

    def set_data(self, daily_breakdown: list[tuple[str, float, float, int]], today: date | None = None) -> None:
        ref = today or date.today()
        by_day = {d: net_s for d, net_s, _gross_s, _cnt in daily_breakdown}
        items: list[tuple[str, float, bool]] = []
        for offset in range(6, -1, -1):
            d_obj = ref - timedelta(days=offset)
            iso = d_obj.isoformat()
            items.append((d_obj.strftime("%d/%m"), float(by_day.get(iso, 0.0)), offset == 0))
        self._days = items
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not self._days:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        top_pad = 24.0
        bottom_pad = 26.0
        chart_h = max(24.0, h - top_pad - bottom_pad)
        n = len(self._days)
        slot_w = w / n
        bar_w = min(44.0, max(20.0, slot_w * 0.36))

        max_net = max((val for _lbl, val, _is_today in self._days), default=0.0)
        scale_max = max(max_net, 1800.0)  # At least 30 min scale so short tests look proportional

        label_font = QFont("JetBrains Mono", 9)
        label_font.setStyleHint(QFont.StyleHint.Monospace)
        caption_font = QFont("Inter", 10)

        for idx, (day_label, net_s, is_today) in enumerate(self._days):
            cx = idx * slot_w + slot_w / 2.0
            bx = cx - bar_w / 2.0

            # Ghost track
            track_rect = QRectF(bx, top_pad, bar_w, chart_h)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#141418"))
            painter.drawRoundedRect(track_rect, 6.0, 6.0)

            # Filled bar
            if net_s > 0.0:
                fill_h = max(6.0, (net_s / scale_max) * chart_h)
                fill_rect = QRectF(bx, top_pad + chart_h - fill_h, bar_w, fill_h)
                painter.setBrush(QColor("#2dd4bf" if is_today else "#e4e4e7"))
                painter.drawRoundedRect(fill_rect, 6.0, 6.0)

            # Value label above bar
            painter.setFont(label_font)
            painter.setPen(QColor("#a1a1aa" if net_s > 0.0 else "#52525b"))
            val_rect = QRectF(idx * slot_w, 2.0, slot_w, 18.0)
            painter.drawText(val_rect, Qt.AlignmentFlag.AlignCenter, _short_duration(net_s))

            # Date caption below bar
            painter.setFont(caption_font)
            painter.setPen(QColor("#ffffff" if is_today else "#71717a"))
            cap_rect = QRectF(idx * slot_w, top_pad + chart_h + 6.0, slot_w, 18.0)
            painter.drawText(cap_rect, Qt.AlignmentFlag.AlignCenter, day_label)

        painter.end()


class HistoryTab(QWidget):
    """Displays daily, weekly, and per-session study history stored in SQLite."""

    def __init__(
        self,
        repository: StudyRepository,
        lang: str = DEFAULT_LANGUAGE,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.repository = repository
        self._lang = lang
        self._build_ui()
        self.retranslate_ui(self._lang)
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 22)
        root.setSpacing(16)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)
        self.lbl_today_title, self.lbl_today_net = self._make_kpi_card(kpi_row, "#2dd4bf")
        self.lbl_week_title, self.lbl_week_net = self._make_kpi_card(kpi_row, "#ffffff")
        self.lbl_all_title, self.lbl_all_net = self._make_kpi_card(kpi_row, "#ffffff")
        self.lbl_avg_title, self.lbl_avg_focus = self._make_kpi_card(kpi_row, "#e4e4e7")
        root.addLayout(kpi_row)

        # 7-Day Minimalist Bar Chart Card
        weekly_card = QFrame()
        weekly_card.setObjectName("Card")
        weekly_layout = QVBoxLayout(weekly_card)
        weekly_layout.setContentsMargins(18, 14, 18, 12)
        weekly_layout.setSpacing(8)

        self.lbl_wk_title = QLabel()
        self.lbl_wk_title.setObjectName("SectionTitle")
        weekly_layout.addWidget(self.lbl_wk_title)

        self.weekly_chart = WeeklyBarChart()
        weekly_layout.addWidget(self.weekly_chart)
        root.addWidget(weekly_card)

        # Sessions History Card
        sessions_card = QFrame()
        sessions_card.setObjectName("Card")
        sessions_layout = QVBoxLayout(sessions_card)
        sessions_layout.setContentsMargins(18, 14, 18, 14)
        sessions_layout.setSpacing(10)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.lbl_hist_title = QLabel()
        self.lbl_hist_title.setObjectName("SectionTitle")
        toolbar.addWidget(self.lbl_hist_title)
        toolbar.addStretch()

        self.btn_refresh = QPushButton()
        self.btn_refresh.setObjectName("CompactBtn")
        self.btn_refresh.clicked.connect(self.refresh)
        toolbar.addWidget(self.btn_refresh)

        self.btn_export = QPushButton()
        self.btn_export.setObjectName("CompactBtn")
        self.btn_export.clicked.connect(self._export_csv)
        toolbar.addWidget(self.btn_export)

        self.btn_delete = QPushButton()
        self.btn_delete.setObjectName("CompactDangerBtn")
        self.btn_delete.clicked.connect(self._delete_selected)
        toolbar.addWidget(self.btn_delete)

        sessions_layout.addLayout(toolbar)

        self.sessions_stack = QStackedWidget()
        self.sessions_stack.setStyleSheet("background-color: transparent;")

        # Empty state page
        empty_page = QWidget()
        empty_page.setStyleSheet("background-color: transparent;")
        empty_layout = QVBoxLayout(empty_page)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.setSpacing(6)

        self.lbl_empty_title = QLabel()
        self.lbl_empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty_title.setStyleSheet("color: #a1a1aa; font-size: 14px; font-weight: 600;")
        self.lbl_empty_subtitle = QLabel()
        self.lbl_empty_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty_subtitle.setStyleSheet("color: #52525b; font-size: 12px;")
        empty_layout.addWidget(self.lbl_empty_title)
        empty_layout.addWidget(self.lbl_empty_subtitle)
        self.sessions_stack.addWidget(empty_page)

        # Populated table page
        self.sessions_table = QTableWidget(0, 10)
        self.sessions_table.setShowGrid(False)
        self.sessions_table.setAlternatingRowColors(True)
        self.sessions_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sessions_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sessions_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.sessions_table.verticalHeader().setVisible(False)
        self.sessions_table.verticalHeader().setDefaultSectionSize(36)
        self.sessions_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.sessions_stack.addWidget(self.sessions_table)

        sessions_layout.addWidget(self.sessions_stack, stretch=1)
        root.addWidget(sessions_card, stretch=1)

    def _make_kpi_card(
        self,
        parent_layout: QHBoxLayout,
        color_hex: str,
    ) -> tuple[QLabel, QLabel]:
        card = QFrame()
        card.setObjectName("Card")
        vbox = QVBoxLayout(card)
        vbox.setContentsMargins(18, 14, 18, 14)
        vbox.setSpacing(6)

        lbl_t = QLabel()
        lbl_t.setObjectName("SectionTitle")
        lbl_v = QLabel("00:00:00")
        lbl_v.setStyleSheet(
            f"font-size: 25px; font-weight: 600; color: {color_hex}; "
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        )
        vbox.addWidget(lbl_t)
        vbox.addWidget(lbl_v)
        parent_layout.addWidget(card, stretch=1)
        return lbl_t, lbl_v

    def retranslate_ui(self, lang: str) -> None:
        self._lang = lang
        self.lbl_today_title.setText(tr(lang, "kpi_today"))
        self.lbl_week_title.setText(tr(lang, "kpi_week"))
        self.lbl_all_title.setText(tr(lang, "kpi_all"))
        self.lbl_avg_title.setText(tr(lang, "kpi_avg"))
        self.lbl_wk_title.setText(tr(lang, "weekly_summary_title"))
        self.lbl_hist_title.setText(tr(lang, "sessions_history_title"))
        self.lbl_empty_title.setText(tr(lang, "history_empty_title"))
        self.lbl_empty_subtitle.setText(tr(lang, "history_empty_subtitle"))
        self.btn_refresh.setText(tr(lang, "btn_refresh"))
        self.btn_export.setText(tr(lang, "btn_export_csv"))
        self.btn_delete.setText(tr(lang, "btn_delete_session"))

        self.sessions_table.setHorizontalHeaderLabels(
            [
                tr(lang, "col_date"),
                tr(lang, "col_start"),
                tr(lang, "col_end"),
                tr(lang, "col_gross_short"),
                tr(lang, "col_net_short"),
                tr(lang, "col_focus_pct"),
                tr(lang, "col_drowsy"),
                tr(lang, "col_phone"),
                tr(lang, "col_look"),
                tr(lang, "col_absent"),
            ]
        )

    def refresh(self) -> None:
        summary = self.repository.get_summary_stats()
        self.lbl_today_net.setText(format_duration(summary.today_net_seconds))
        self.lbl_week_net.setText(format_duration(summary.week_net_seconds))
        self.lbl_all_net.setText(format_duration(summary.all_time_net_seconds))
        self.lbl_avg_focus.setText(f"{summary.avg_focus_percent:.1f}%")

        self.weekly_chart.set_data(summary.daily_breakdown)

        sessions = self.repository.list_sessions(limit=250)
        if not sessions:
            self.sessions_table.setRowCount(0)
            self.sessions_stack.setCurrentIndex(0)
            return

        self.sessions_stack.setCurrentIndex(1)
        self.sessions_table.setRowCount(len(sessions))
        for row_idx, rec in enumerate(sessions):
            start_time = rec.started_at[11:19] if len(rec.started_at) >= 19 else rec.started_at
            end_time = rec.ended_at[11:19] if len(rec.ended_at) >= 19 else rec.ended_at
            cols = [
                rec.session_date,
                start_time,
                end_time,
                format_duration(rec.gross_seconds),
                format_duration(rec.net_seconds),
                f"{rec.focus_percent:.1f}%",
                str(rec.drowsy_count),
                str(rec.phone_count),
                str(rec.look_away_count),
                str(rec.absent_count),
            ]
            for col_idx, text in enumerate(cols):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col_idx == 0 and rec.id is not None:
                    item.setData(Qt.ItemDataRole.UserRole, rec.id)
                elif col_idx == 5:
                    if rec.focus_percent >= 85.0:
                        item.setForeground(QColor("#2dd4bf"))
                    elif rec.focus_percent >= 65.0:
                        item.setForeground(QColor("#ffffff"))
                    else:
                        item.setForeground(QColor("#fbbf24"))
                elif col_idx in (6, 7):
                    cnt = rec.drowsy_count if col_idx == 6 else rec.phone_count
                    item.setForeground(QColor("#f87171" if cnt > 0 else "#52525b"))
                elif col_idx in (8, 9):
                    cnt = rec.look_away_count if col_idx == 8 else rec.absent_count
                    item.setForeground(QColor("#fbbf24" if cnt > 0 else "#52525b"))
                self.sessions_table.setItem(row_idx, col_idx, item)

    def _delete_selected(self) -> None:
        selected = self.sessions_table.selectedItems()
        if not selected:
            QMessageBox.information(
                self,
                tr(self._lang, "dlg_warn_title"),
                tr(self._lang, "dlg_select_del"),
            )
            return
        row = selected[0].row()
        first_item = self.sessions_table.item(row, 0)
        session_id = first_item.data(Qt.ItemDataRole.UserRole) if first_item else None
        if session_id is None:
            return

        reply = QMessageBox.question(
            self,
            tr(self._lang, "dlg_confirm_del_title"),
            tr(self._lang, "dlg_confirm_del_body"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.repository.delete_session(int(session_id))
            self.refresh()

    def _export_csv(self) -> None:
        default_path = str(Path.home() / "calvofocus_historico.csv")
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            tr(self._lang, "dlg_export_dialog"),
            default_path,
            "CSV (*.csv)",
        )
        if not file_path:
            return
        count = self.repository.export_csv(Path(file_path))
        QMessageBox.information(
            self,
            tr(self._lang, "dlg_export_title"),
            tr(self._lang, "dlg_export_body", count=count, path=file_path),
        )
