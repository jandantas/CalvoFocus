"""Primary Monitoring Tab: editorial pure-black webcam preview, focus audio, and clocks."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.config import AppConfig
from src.core.i18n import DEFAULT_LANGUAGE, tr
from src.core.models import FocusStatus, FrameTelemetry, SessionState
from src.core.paths import get_asset_path
from src.core.session_tracker import SessionTracker, format_duration

# (i18n_key, dot_hex, border_hex, text_hex)
STATUS_PALETTE = {
    FocusStatus.IDLE: ("status_idle", "#52525b", "#18181b", "#a1a1aa"),
    FocusStatus.PAUSED: ("status_paused", "#f59e0b", "#451a03", "#fde68a"),
    FocusStatus.FOCUSED: ("status_focused", "#2dd4bf", "#134e4a", "#ffffff"),
    FocusStatus.LOOKING_AWAY: ("status_looking_away", "#f59e0b", "#451a03", "#fde68a"),
    FocusStatus.ABSENT: ("status_absent", "#f59e0b", "#451a03", "#fde68a"),
    FocusStatus.DROWSY: ("status_drowsy", "#ef4444", "#450a0a", "#fecaca"),
    FocusStatus.PHONE: ("status_phone", "#ef4444", "#450a0a", "#fecaca"),
}


class MonitorTab(QWidget):
    """Main study monitoring view in editorial pure-black OLED Noir."""

    start_requested = Signal()
    pause_toggled = Signal()
    finish_requested = Signal()
    preview_toggled = Signal(bool)
    overlay_toggled = Signal(bool)
    mute_toggled = Signal(bool)
    music_toggled = Signal(str, bool)
    music_volume_changed = Signal(str, float)

    def __init__(self, lang: str = DEFAULT_LANGUAGE, parent=None) -> None:
        super().__init__(parent)
        self._lang = lang
        self._preview_visible = True
        self._has_camera_error = False
        self._last_status = FocusStatus.IDLE
        self._last_session_state = SessionState.IDLE
        self._music_buttons: dict[str, QPushButton] = {}
        self._music_labels: dict[str, QLabel] = {}
        self._music_sliders: dict[str, QSlider] = {}
        self._music_pct_labels: dict[str, QLabel] = {}
        self._build_ui()
        self.retranslate_ui(self._lang)

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 22)
        root.setSpacing(20)

        # ---------------- Left Column (60%): Webcam + Audio Mixer ----------------
        left_col = QVBoxLayout()
        left_col.setSpacing(14)

        left_card = QFrame()
        left_card.setObjectName("Card")
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(16, 14, 16, 14)
        left_layout.setSpacing(10)

        preview_header = QHBoxLayout()
        preview_header.setSpacing(8)
        self.lbl_cam_title = QLabel()
        self.lbl_cam_title.setObjectName("SectionTitle")
        preview_header.addWidget(self.lbl_cam_title)
        preview_header.addStretch()

        self.btn_overlay = QPushButton()
        self.btn_overlay.setObjectName("CompactBtn")
        self.btn_overlay.setCheckable(True)
        self.btn_overlay.setChecked(True)
        self.btn_overlay.toggled.connect(self._on_overlay_clicked)
        preview_header.addWidget(self.btn_overlay)

        self.btn_mute = QPushButton()
        self.btn_mute.setObjectName("CompactBtn")
        self.btn_mute.setCheckable(True)
        self.btn_mute.toggled.connect(self._on_mute_clicked)
        preview_header.addWidget(self.btn_mute)

        self.btn_preview = QPushButton()
        self.btn_preview.setObjectName("CompactBtn")
        self.btn_preview.clicked.connect(self._on_preview_clicked)
        preview_header.addWidget(self.btn_preview)

        left_layout.addLayout(preview_header)

        self.video_container = QFrame()
        self.video_container.setMinimumSize(520, 360)
        self.video_container.setStyleSheet(
            "background-color: #000000; border: 1px solid #161618; border-radius: 10px;"
        )
        vc_layout = QVBoxLayout(self.video_container)
        vc_layout.setContentsMargins(6, 6, 6, 6)

        self.video_stack = QStackedWidget()
        self.video_stack.setStyleSheet("background-color: transparent; border: none;")

        placeholder_page = QWidget()
        placeholder_page.setStyleSheet("background-color: transparent; border: none;")
        ph_layout = QVBoxLayout(placeholder_page)
        ph_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ph_layout.setSpacing(14)

        self.lbl_mascot = QLabel()
        self.lbl_mascot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_mascot.setStyleSheet("background-color: transparent; border: none;")
        icon_path = get_asset_path("icons", "app_icon.png")
        if icon_path.is_file():
            mascot_pix = QPixmap(str(icon_path)).scaled(
                128,
                128,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.lbl_mascot.setPixmap(mascot_pix)

        self.lbl_placeholder_msg = QLabel()
        self.lbl_placeholder_msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_placeholder_msg.setWordWrap(True)
        self.lbl_placeholder_msg.setStyleSheet(
            "color: #71717a; font-size: 13px; background-color: transparent; border: none;"
        )

        ph_layout.addWidget(self.lbl_mascot)
        ph_layout.addWidget(self.lbl_placeholder_msg)
        self.video_stack.addWidget(placeholder_page)

        self.video_label = QLabel()
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setStyleSheet("background-color: transparent; border: none;")
        self.video_stack.addWidget(self.video_label)

        self.video_stack.setCurrentIndex(0)
        vc_layout.addWidget(self.video_stack)
        left_layout.addWidget(self.video_container, stretch=1)

        self.lbl_telemetry = QLabel()
        self.lbl_telemetry.setStyleSheet(
            "color: #52525b; font-size: 11px; "
            "font-family: 'JetBrains Mono', 'Consolas', 'DejaVu Sans Mono', monospace;"
        )
        left_layout.addWidget(self.lbl_telemetry)

        left_col.addWidget(left_card, stretch=1)

        # Compact Focus Audio Mixer Card
        music_card = QFrame()
        music_card.setObjectName("Card")
        music_layout = QVBoxLayout(music_card)
        music_layout.setContentsMargins(16, 13, 16, 14)
        music_layout.setSpacing(10)

        music_hdr = QHBoxLayout()
        self.lbl_music_title = QLabel()
        self.lbl_music_title.setObjectName("SectionTitle")
        self.lbl_music_subtitle = QLabel()
        self.lbl_music_subtitle.setObjectName("MutedCaption")
        music_hdr.addWidget(self.lbl_music_title)
        music_hdr.addStretch()
        music_hdr.addWidget(self.lbl_music_subtitle)
        music_layout.addLayout(music_hdr)

        music_grid = QGridLayout()
        music_grid.setHorizontalSpacing(12)
        music_grid.setVerticalSpacing(8)

        self._add_music_row(music_grid, 0, "lofi", 45)
        self._add_music_row(music_grid, 1, "brown_noise", 40)
        self._add_music_row(music_grid, 2, "binaural", 35)
        music_layout.addLayout(music_grid)

        left_col.addWidget(music_card)
        root.addLayout(left_col, stretch=3)

        # ---------------- Right Column (40%): Balanced Vertically ----------------
        right_col = QVBoxLayout()
        right_col.setSpacing(14)

        self.status_pill = QFrame()
        self.status_pill.setMinimumHeight(46)
        pill_layout = QHBoxLayout(self.status_pill)
        pill_layout.setContentsMargins(16, 8, 16, 8)
        pill_layout.setSpacing(10)
        pill_layout.addStretch()
        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("font-size: 11px; border: none;")
        self.status_text = QLabel()
        self.status_text.setStyleSheet(
            "font-size: 12px; font-weight: 700; letter-spacing: 0.7px; border: none;"
        )
        pill_layout.addWidget(self.status_dot)
        pill_layout.addWidget(self.status_text)
        pill_layout.addStretch()
        right_col.addWidget(self.status_pill)
        self.set_status_badge(FocusStatus.IDLE)

        # Hero Focus Clock Card (stretches gracefully like a flagship timepiece)
        timers_card = QFrame()
        timers_card.setObjectName("Card")
        timers_layout = QVBoxLayout(timers_card)
        timers_layout.setContentsMargins(20, 20, 20, 20)
        timers_layout.setSpacing(12)

        self.lbl_net_title = QLabel()
        self.lbl_net_title.setObjectName("SectionTitle")
        timers_layout.addWidget(self.lbl_net_title)

        timers_layout.addStretch(1)

        self.lbl_net_timer = QLabel("00:00:00")
        self.lbl_net_timer.setObjectName("NetTimer")
        timers_layout.addWidget(self.lbl_net_timer)

        timers_layout.addStretch(1)

        divider = QFrame()
        divider.setObjectName("Divider")
        timers_layout.addWidget(divider)

        gross_row = QHBoxLayout()
        gross_row.setSpacing(16)
        gross_col = QVBoxLayout()
        gross_col.setSpacing(3)
        self.lbl_gross_title = QLabel()
        self.lbl_gross_title.setObjectName("SectionTitle")
        self.lbl_gross_timer = QLabel("00:00:00")
        self.lbl_gross_timer.setObjectName("GrossTimer")
        gross_col.addWidget(self.lbl_gross_title)
        gross_col.addWidget(self.lbl_gross_timer)
        gross_row.addLayout(gross_col)

        pct_col = QVBoxLayout()
        pct_col.setSpacing(3)
        self.lbl_pct_title = QLabel()
        self.lbl_pct_title.setObjectName("SectionTitle")
        self.lbl_focus_pct = QLabel("0.0%")
        self.lbl_focus_pct.setObjectName("FocusPctValue")
        pct_col.addWidget(self.lbl_pct_title)
        pct_col.addWidget(self.lbl_focus_pct)
        gross_row.addLayout(pct_col)

        timers_layout.addLayout(gross_row)

        self.focus_bar = QProgressBar()
        self.focus_bar.setRange(0, 100)
        self.focus_bar.setValue(0)
        self.focus_bar.setTextVisible(False)
        timers_layout.addWidget(self.focus_bar)

        right_col.addWidget(timers_card, stretch=1)

        # Unified Inline Distractions Strip
        counters_card = QFrame()
        counters_card.setObjectName("Card")
        counters_layout = QVBoxLayout(counters_card)
        counters_layout.setContentsMargins(18, 15, 18, 15)
        counters_layout.setSpacing(12)

        self.lbl_dist_title = QLabel()
        self.lbl_dist_title.setObjectName("SectionTitle")
        counters_layout.addWidget(self.lbl_dist_title)

        strip = QHBoxLayout()
        strip.setSpacing(0)
        self.lbl_drowsy_title, self.lbl_drowsy_cnt = self._make_strip_col(strip, add_sep=True)
        self.lbl_phone_title, self.lbl_phone_cnt = self._make_strip_col(strip, add_sep=True)
        self.lbl_look_title, self.lbl_look_cnt = self._make_strip_col(strip, add_sep=True)
        self.lbl_absent_title, self.lbl_absent_cnt = self._make_strip_col(strip, add_sep=False)
        counters_layout.addLayout(strip)

        right_col.addWidget(counters_card)

        # Action Controls anchored cleanly to bottom of Right Column
        controls_layout = QVBoxLayout()
        controls_layout.setSpacing(10)

        self.btn_start = QPushButton()
        self.btn_start.setObjectName("PrimaryBtn")
        self.btn_start.setMinimumHeight(46)
        self.btn_start.clicked.connect(self.start_requested.emit)
        controls_layout.addWidget(self.btn_start)

        secondary_btns = QHBoxLayout()
        secondary_btns.setSpacing(10)

        self.btn_pause = QPushButton()
        self.btn_pause.setObjectName("SecondaryBtn")
        self.btn_pause.setMinimumHeight(42)
        self.btn_pause.setEnabled(False)
        self.btn_pause.clicked.connect(self.pause_toggled.emit)
        secondary_btns.addWidget(self.btn_pause)

        self.btn_finish = QPushButton()
        self.btn_finish.setObjectName("DangerBtn")
        self.btn_finish.setMinimumHeight(42)
        self.btn_finish.setEnabled(False)
        self.btn_finish.clicked.connect(self.finish_requested.emit)
        secondary_btns.addWidget(self.btn_finish)

        controls_layout.addLayout(secondary_btns)
        right_col.addLayout(controls_layout)

        root.addLayout(right_col, stretch=2)

    def _add_music_row(
        self,
        grid: QGridLayout,
        row: int,
        track_id: str,
        default_pct: int,
    ) -> None:
        lbl = QLabel()
        lbl.setMinimumWidth(134)
        lbl.setStyleSheet("font-weight: 600; color: #a1a1aa; font-size: 12px;")

        btn = QPushButton()
        btn.setObjectName("MusicToggle")
        btn.setCheckable(True)
        btn.toggled.connect(lambda checked, tid=track_id: self._on_music_btn_toggled(tid, checked))

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(default_pct)
        slider.setProperty("activeTrack", "false")
        slider.valueChanged.connect(
            lambda val, tid=track_id: self._on_music_slider_changed(tid, val)
        )

        pct_lbl = QLabel(f"{default_pct}%")
        pct_lbl.setMinimumWidth(36)
        pct_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        pct_lbl.setStyleSheet(
            "color: #52525b; font-size: 11px; "
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        )

        grid.addWidget(lbl, row, 0)
        grid.addWidget(btn, row, 1)
        grid.addWidget(slider, row, 2)
        grid.addWidget(pct_lbl, row, 3)

        self._music_labels[track_id] = lbl
        self._music_buttons[track_id] = btn
        self._music_sliders[track_id] = slider
        self._music_pct_labels[track_id] = pct_lbl

    def _set_music_row_visual(self, track_id: str, active: bool) -> None:
        lbl = self._music_labels[track_id]
        slider = self._music_sliders[track_id]
        pct_lbl = self._music_pct_labels[track_id]

        lbl.setStyleSheet(
            f"font-weight: 600; color: {'#ffffff' if active else '#a1a1aa'}; font-size: 12px;"
        )
        pct_lbl.setStyleSheet(
            f"color: {'#e4e4e7' if active else '#52525b'}; font-size: 11px; "
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        )
        slider.setProperty("activeTrack", "true" if active else "false")
        slider.style().unpolish(slider)
        slider.style().polish(slider)

    def _make_strip_col(
        self,
        strip: QHBoxLayout,
        add_sep: bool,
    ) -> tuple[QLabel, QLabel]:
        col_widget = QWidget()
        col_widget.setStyleSheet("background-color: transparent;")
        vbox = QVBoxLayout(col_widget)
        vbox.setContentsMargins(6, 2, 6, 2)
        vbox.setSpacing(4)

        lbl_v = QLabel("0")
        lbl_v.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_v.setStyleSheet(
            "color: #52525b; font-size: 22px; font-weight: 700; "
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        )
        lbl_t = QLabel()
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_t.setWordWrap(True)
        lbl_t.setStyleSheet("color: #71717a; font-size: 11px; font-weight: 600;")

        vbox.addWidget(lbl_v)
        vbox.addWidget(lbl_t)
        strip.addWidget(col_widget, stretch=1)

        if add_sep:
            vdiv = QFrame()
            vdiv.setObjectName("VDivider")
            strip.addWidget(vdiv)

        return lbl_t, lbl_v

    def _set_counter_value(self, label: QLabel, value: int, active_hex: str) -> None:
        label.setText(str(value))
        color = active_hex if value > 0 else "#52525b"
        label.setStyleSheet(
            f"color: {color}; font-size: 22px; font-weight: 700; "
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
        )

    def _on_music_btn_toggled(self, track_id: str, checked: bool) -> None:
        btn = self._music_buttons[track_id]
        btn.setText(tr(self._lang, "music_on" if checked else "music_off"))
        self._set_music_row_visual(track_id, checked)
        self.music_toggled.emit(track_id, checked)

    def _on_music_slider_changed(self, track_id: str, value: int) -> None:
        self._music_pct_labels[track_id].setText(f"{value}%")
        self.music_volume_changed.emit(track_id, value / 100.0)

    def sync_music_controls(self, cfg: AppConfig) -> None:
        states = {
            "lofi": (cfg.music_lofi_enabled, int(round(cfg.music_lofi_volume * 100))),
            "brown_noise": (cfg.music_brown_enabled, int(round(cfg.music_brown_volume * 100))),
            "binaural": (cfg.music_binaural_enabled, int(round(cfg.music_binaural_volume * 100))),
        }
        for track_id, (enabled, vol_pct) in states.items():
            btn = self._music_buttons[track_id]
            slider = self._music_sliders[track_id]
            btn.blockSignals(True)
            slider.blockSignals(True)
            btn.setChecked(enabled)
            btn.setText(tr(self._lang, "music_on" if enabled else "music_off"))
            slider.setValue(vol_pct)
            self._music_pct_labels[track_id].setText(f"{vol_pct}%")
            self._set_music_row_visual(track_id, enabled)
            btn.blockSignals(False)
            slider.blockSignals(False)

    def _on_preview_clicked(self) -> None:
        self._preview_visible = not self._preview_visible
        if self._preview_visible:
            self.btn_preview.setText(tr(self._lang, "preview_hide"))
            self.lbl_placeholder_msg.setText(tr(self._lang, "preview_resuming"))
            self.video_stack.setCurrentIndex(0)
        else:
            self.btn_preview.setText(tr(self._lang, "preview_show"))
            self.video_label.setPixmap(QPixmap())
            self.lbl_placeholder_msg.setText(tr(self._lang, "preview_hidden_msg"))
            self.video_stack.setCurrentIndex(0)
        self.preview_toggled.emit(self._preview_visible)

    def _update_overlay_button_text(self) -> None:
        prefix = "● " if self.btn_overlay.isChecked() else "○ "
        self.btn_overlay.setText(prefix + tr(self._lang, "chk_overlay"))

    def _on_overlay_clicked(self, checked: bool) -> None:
        self._update_overlay_button_text()
        self.overlay_toggled.emit(checked)

    def _on_mute_clicked(self, checked: bool) -> None:
        self.btn_mute.setText(tr(self._lang, "mute_off" if checked else "mute_on"))
        self.mute_toggled.emit(checked)

    def sync_mute_button(self, muted: bool) -> None:
        self.btn_mute.blockSignals(True)
        self.btn_mute.setChecked(muted)
        self.btn_mute.setText(tr(self._lang, "mute_off" if muted else "mute_on"))
        self.btn_mute.blockSignals(False)

    def sync_overlay_checkbox(self, show_overlay: bool) -> None:
        self.btn_overlay.blockSignals(True)
        self.btn_overlay.setChecked(show_overlay)
        self._update_overlay_button_text()
        self.btn_overlay.blockSignals(False)

    def update_frame(self, image: QImage) -> None:
        if not self._preview_visible:
            return
        self._has_camera_error = False
        pix = QPixmap.fromImage(image)
        scaled = pix.scaled(
            self.video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.video_label.setPixmap(scaled)
        if self.video_stack.currentIndex() != 1:
            self.video_stack.setCurrentIndex(1)

    def show_camera_message(self, msg: str) -> None:
        self._has_camera_error = True
        self.video_label.setPixmap(QPixmap())
        self.lbl_placeholder_msg.setText(msg)
        self.video_stack.setCurrentIndex(0)

    def set_status_badge(self, status: FocusStatus) -> None:
        self._last_status = status
        key, dot_hex, border_hex, text_hex = STATUS_PALETTE.get(
            status,
            STATUS_PALETTE[FocusStatus.IDLE],
        )
        self.status_pill.setStyleSheet(
            f"background-color: #09090b; border: 1px solid {border_hex}; border-radius: 23px;"
        )
        self.status_dot.setStyleSheet(f"color: {dot_hex}; font-size: 11px; border: none;")
        self.status_text.setText(tr(self._lang, key))
        self.status_text.setStyleSheet(
            f"color: {text_hex}; font-size: 12px; font-weight: 700; letter-spacing: 0.7px; border: none;"
        )

    def update_telemetry(self, telemetry: FrameTelemetry) -> None:
        self.lbl_telemetry.setText(
            f"EAR {telemetry.ear:.2f}  ·  Gaze {int(telemetry.gaze_score * 100)}%  ·  "
            f"Yaw {telemetry.yaw:+.1f}°  ·  Pitch {telemetry.pitch:+.1f}°  ·  {telemetry.fps:.0f} FPS"
        )

    def sync_session_ui(self, tracker: SessionTracker) -> None:
        self._last_session_state = tracker.state
        self.lbl_net_timer.setText(format_duration(tracker.net_seconds))
        self.lbl_gross_timer.setText(format_duration(tracker.gross_seconds))
        pct = tracker.focus_percent
        self.lbl_focus_pct.setText(f"{pct:.1f}%")
        self.focus_bar.setValue(int(round(pct)))

        self._set_counter_value(self.lbl_drowsy_cnt, tracker.drowsy_count, "#f87171")
        self._set_counter_value(self.lbl_phone_cnt, tracker.phone_count, "#f87171")
        self._set_counter_value(self.lbl_look_cnt, tracker.look_away_count, "#fbbf24")
        self._set_counter_value(self.lbl_absent_cnt, tracker.absent_count, "#fbbf24")

        if tracker.state == SessionState.IDLE:
            self.btn_start.setEnabled(True)
            self.btn_pause.setEnabled(False)
            self.btn_pause.setText(tr(self._lang, "btn_pause"))
            self.btn_finish.setEnabled(False)
            self.set_status_badge(FocusStatus.IDLE)
        elif tracker.state == SessionState.PAUSED:
            self.btn_start.setEnabled(False)
            self.btn_pause.setEnabled(True)
            self.btn_pause.setText(tr(self._lang, "btn_resume"))
            self.btn_finish.setEnabled(True)
            self.set_status_badge(FocusStatus.PAUSED)
        else:
            self.btn_start.setEnabled(False)
            self.btn_pause.setEnabled(True)
            self.btn_pause.setText(tr(self._lang, "btn_pause"))
            self.btn_finish.setEnabled(True)
            self.set_status_badge(tracker.current_status)

    def retranslate_ui(self, lang: str) -> None:
        self._lang = lang
        self.lbl_cam_title.setText(tr(lang, "webcam_title"))
        self._update_overlay_button_text()
        self.btn_mute.setText(tr(lang, "mute_off" if self.btn_mute.isChecked() else "mute_on"))
        self.btn_preview.setText(
            tr(lang, "preview_hide" if self._preview_visible else "preview_show")
        )
        if not self._preview_visible:
            self.lbl_placeholder_msg.setText(tr(lang, "preview_hidden_msg"))
            self.video_stack.setCurrentIndex(0)
        elif not self._has_camera_error and self.video_label.pixmap().isNull():
            self.lbl_placeholder_msg.setText(tr(lang, "preview_init"))
            self.video_stack.setCurrentIndex(0)

        if self.lbl_telemetry.text().startswith("EAR") or not self.lbl_telemetry.text():
            self.lbl_telemetry.setText(tr(lang, "telemetry_placeholder"))

        self.lbl_music_title.setText(tr(lang, "music_title"))
        self.lbl_music_subtitle.setText(tr(lang, "music_subtitle"))
        music_name_keys = {
            "lofi": "music_lofi",
            "brown_noise": "music_brown",
            "binaural": "music_binaural",
        }
        for track_id, key in music_name_keys.items():
            self._music_labels[track_id].setText(tr(lang, key))
            btn = self._music_buttons[track_id]
            btn.setText(tr(lang, "music_on" if btn.isChecked() else "music_off"))

        self.lbl_net_title.setText(tr(lang, "net_timer_title"))
        self.lbl_gross_title.setText(tr(lang, "gross_timer_title"))
        self.lbl_pct_title.setText(tr(lang, "focus_pct_title"))
        self.lbl_dist_title.setText(tr(lang, "distractions_title"))

        self.lbl_drowsy_title.setText(tr(lang, "cnt_drowsy"))
        self.lbl_phone_title.setText(tr(lang, "cnt_phone"))
        self.lbl_look_title.setText(tr(lang, "cnt_look_away"))
        self.lbl_absent_title.setText(tr(lang, "cnt_absent"))

        self.btn_start.setText(tr(lang, "btn_start"))
        self.btn_pause.setText(
            tr(lang, "btn_resume" if self._last_session_state == SessionState.PAUSED else "btn_pause")
        )
        self.btn_finish.setText(tr(lang, "btn_finish"))
        self.set_status_badge(self._last_status)
