"""Main application window with minimalist pure-black header segmented navigation."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent, QIcon, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.app_info import APP_NAME, APP_VERSION
from src.core.audio_manager import AudioManager
from src.core.config import AppConfig, load_config, save_config
from src.core.i18n import SUPPORTED_LANGUAGES, normalize_language, tr
from src.core.models import FrameTelemetry, SessionState
from src.core.paths import get_asset_path
from src.core.session_tracker import SessionTracker, format_duration
from src.database.repository import StudyRepository
from src.ui.history_tab import HistoryTab
from src.ui.monitor_tab import MonitorTab
from src.ui.settings_tab import SettingsTab
from src.ui.worker import MonitorWorker


class MainWindow(QMainWindow):
    """Top-level desktop window for CalvoFocus."""

    def __init__(self, start_worker: bool = True, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.resize(1180, 780)
        self.setMinimumSize(960, 660)

        icon_path = get_asset_path("icons", "app_icon.png")
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.config: AppConfig = load_config()
        self.repository = StudyRepository()
        self.tracker = SessionTracker()
        self.audio_manager = AudioManager()
        self.audio_manager.configure(self.config)
        self.audio_manager.apply_music_config(self.config)

        central = QWidget()
        root_vbox = QVBoxLayout(central)
        root_vbox.setContentsMargins(0, 0, 0, 0)
        root_vbox.setSpacing(0)

        # Minimalist Top Header Bar
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar.setFixedHeight(60)
        bar_layout = QHBoxLayout(top_bar)
        bar_layout.setContentsMargins(24, 0, 24, 0)
        bar_layout.setSpacing(12)
        bar_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        # Left wordmark + custom app icon
        brand_logo = QLabel()
        brand_logo.setFixedSize(30, 30)
        if icon_path.is_file():
            pix = QPixmap(str(icon_path)).scaled(
                28,
                28,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            brand_logo.setPixmap(pix)
        else:
            brand_logo.setText("●")
            brand_logo.setStyleSheet("color: #2dd4bf; font-size: 12px;")
        brand_title = QLabel(APP_NAME)
        brand_title.setObjectName("BrandTitle")
        bar_layout.addWidget(brand_logo)
        bar_layout.addWidget(brand_title)
        bar_layout.addStretch()

        # Center segmented navigation pills inside subtle track
        nav_container = QFrame()
        nav_container.setObjectName("NavContainer")
        nav_container.setFixedHeight(40)
        nav_layout = QHBoxLayout(nav_container)
        nav_layout.setContentsMargins(3, 3, 3, 3)
        nav_layout.setSpacing(4)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for idx in range(3):
            btn = QPushButton()
            btn.setObjectName("NavPill")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked, i=idx: self.set_page(i))
            self._nav_group.addButton(btn, idx)
            self.nav_buttons.append(btn)
            nav_layout.addWidget(btn)
        self.nav_buttons[0].setChecked(True)
        bar_layout.addWidget(nav_container)

        bar_layout.addStretch()

        # Right compact language selector
        self.cmb_corner_lang = QComboBox()
        self.cmb_corner_lang.setMinimumWidth(148)
        for code, label in SUPPORTED_LANGUAGES.items():
            self.cmb_corner_lang.addItem(label, code)
        self.cmb_corner_lang.currentIndexChanged.connect(self._on_corner_lang_changed)
        bar_layout.addWidget(self.cmb_corner_lang)

        root_vbox.addWidget(top_bar)

        # Pages
        self.pages = QStackedWidget()
        self.monitor_tab = MonitorTab(lang=self.config.language)
        self.history_tab = HistoryTab(self.repository, lang=self.config.language)
        self.settings_tab = SettingsTab(self.config, self.audio_manager)

        self.pages.addWidget(self.monitor_tab)
        self.pages.addWidget(self.history_tab)
        self.pages.addWidget(self.settings_tab)
        root_vbox.addWidget(self.pages, stretch=1)

        self.setCentralWidget(central)

        # Sync initial UI controls from config
        self.monitor_tab.sync_mute_button(self.config.mute_alerts)
        self.monitor_tab.sync_overlay_checkbox(self.config.show_overlay)
        self.monitor_tab.sync_music_controls(self.config)
        self.retranslate_ui(self.config.language)

        # Wire UI signals
        self.monitor_tab.start_requested.connect(self._on_start_session)
        self.monitor_tab.pause_toggled.connect(self._on_toggle_pause)
        self.monitor_tab.finish_requested.connect(self._on_finish_session)
        self.monitor_tab.overlay_toggled.connect(self._on_overlay_toggled)
        self.monitor_tab.mute_toggled.connect(self._on_mute_toggled)
        self.monitor_tab.music_toggled.connect(self._on_music_toggled)
        self.monitor_tab.music_volume_changed.connect(self._on_music_volume_changed)
        self.settings_tab.config_saved.connect(self._on_config_saved)
        self.settings_tab.language_changed.connect(self.set_language)
        self.pages.currentChanged.connect(self._on_page_changed)

        # Smooth 200ms timer refresh
        self._ui_timer = QTimer(self)
        self._ui_timer.setInterval(200)
        self._ui_timer.timeout.connect(self._on_ui_tick)
        self._ui_timer.start()

        # Background CV worker
        self.worker: MonitorWorker | None = None
        if start_worker:
            self.worker = MonitorWorker(self.config)
            self.monitor_tab.preview_toggled.connect(self.worker.set_preview_enabled)
            self.worker.frame_ready.connect(self.monitor_tab.update_frame)
            self.worker.telemetry_ready.connect(self._on_telemetry)
            self.worker.camera_error.connect(self.monitor_tab.show_camera_message)
            self.worker.model_error.connect(self._on_model_error)
            self.worker.start()

    def set_page(self, index: int) -> None:
        if 0 <= index < self.pages.count():
            self.pages.setCurrentIndex(index)
            self.nav_buttons[index].setChecked(True)

    def _on_corner_lang_changed(self) -> None:
        code = self.cmb_corner_lang.currentData()
        if isinstance(code, str) and code != self.config.language:
            self.set_language(code)

    def set_language(self, lang_code: str) -> None:
        """Switch UI language live across all views and persist preference."""
        clean_lang = normalize_language(lang_code)
        self.config.language = clean_lang
        save_config(self.config)
        self.retranslate_ui(clean_lang)

    def retranslate_ui(self, lang_code: str) -> None:
        lang = normalize_language(lang_code)
        self.nav_buttons[0].setText(tr(lang, "tab_monitor"))
        self.nav_buttons[1].setText(tr(lang, "tab_history"))
        self.nav_buttons[2].setText(tr(lang, "tab_settings"))

        self.cmb_corner_lang.blockSignals(True)
        pos = self.cmb_corner_lang.findData(lang)
        if pos >= 0:
            self.cmb_corner_lang.setCurrentIndex(pos)
        self.cmb_corner_lang.blockSignals(False)

        self.monitor_tab.retranslate_ui(lang)
        self.history_tab.retranslate_ui(lang)
        self.settings_tab.retranslate_ui(lang)

    def _on_start_session(self) -> None:
        self.tracker.start()
        if self.worker is not None:
            self.worker.set_monitoring_active(True)
            self.worker.set_paused(False)
        self.monitor_tab.sync_session_ui(self.tracker)

    def _on_toggle_pause(self) -> None:
        if self.tracker.state == SessionState.RUNNING:
            self.tracker.pause()
            if self.worker is not None:
                self.worker.set_paused(True)
        elif self.tracker.state == SessionState.PAUSED:
            self.tracker.resume()
            if self.worker is not None:
                self.worker.set_paused(False)
        self.monitor_tab.sync_session_ui(self.tracker)

    def _on_finish_session(self) -> None:
        record = self.tracker.finish()
        if self.worker is not None:
            self.worker.set_monitoring_active(False)
        self.audio_manager.stop_all()
        self.monitor_tab.sync_session_ui(self.tracker)

        if record is None:
            return

        self.repository.save_session(record)
        self.history_tab.refresh()
        QMessageBox.information(
            self,
            tr(self.config.language, "dlg_saved_title"),
            tr(
                self.config.language,
                "dlg_saved_body",
                gross=format_duration(record.gross_seconds),
                net=format_duration(record.net_seconds),
                pct=record.focus_percent,
            ),
        )

    def _on_telemetry(self, telemetry: FrameTelemetry) -> None:
        self.monitor_tab.update_telemetry(telemetry)
        if self.tracker.state != SessionState.RUNNING:
            return
        self.tracker.update(telemetry.status)
        if telemetry.active_alert:
            self.audio_manager.play_alert(telemetry.active_alert)
        self.monitor_tab.sync_session_ui(self.tracker)

    def _on_ui_tick(self) -> None:
        if self.tracker.state == SessionState.RUNNING:
            self.tracker.tick()
            self.monitor_tab.sync_session_ui(self.tracker)

    def _on_overlay_toggled(self, show_overlay: bool) -> None:
        self.config.show_overlay = show_overlay
        save_config(self.config)
        if self.worker is not None:
            self.worker.set_show_overlay(show_overlay)

    def _on_mute_toggled(self, muted: bool) -> None:
        self.config.mute_alerts = muted
        save_config(self.config)
        self.audio_manager.configure(self.config)
        self.settings_tab.load_from_config(self.config)

    def _on_music_toggled(self, track_id: str, enabled: bool) -> None:
        if track_id == "lofi":
            self.config.music_lofi_enabled = enabled
            vol = self.config.music_lofi_volume
        elif track_id == "brown_noise":
            self.config.music_brown_enabled = enabled
            vol = self.config.music_brown_volume
        elif track_id == "binaural":
            self.config.music_binaural_enabled = enabled
            vol = self.config.music_binaural_volume
        else:
            return

        save_config(self.config)
        self.audio_manager.set_music_track(track_id, enabled, vol)

    def _on_music_volume_changed(self, track_id: str, volume: float) -> None:
        if track_id == "lofi":
            self.config.music_lofi_volume = volume
        elif track_id == "brown_noise":
            self.config.music_brown_volume = volume
        elif track_id == "binaural":
            self.config.music_binaural_volume = volume
        else:
            return

        save_config(self.config)
        self.audio_manager.set_music_volume(track_id, volume)

    def _on_config_saved(self, new_cfg: AppConfig) -> None:
        new_cfg.show_overlay = self.config.show_overlay
        new_cfg.music_lofi_enabled = self.config.music_lofi_enabled
        new_cfg.music_lofi_volume = self.config.music_lofi_volume
        new_cfg.music_brown_enabled = self.config.music_brown_enabled
        new_cfg.music_brown_volume = self.config.music_brown_volume
        new_cfg.music_binaural_enabled = self.config.music_binaural_enabled
        new_cfg.music_binaural_volume = self.config.music_binaural_volume

        self.config = new_cfg.sanitized()
        save_config(self.config)
        self.audio_manager.configure(self.config)
        self.monitor_tab.sync_mute_button(self.config.mute_alerts)
        self.retranslate_ui(self.config.language)
        if self.worker is not None:
            self.worker.update_config(self.config)

    def _on_page_changed(self, index: int) -> None:
        if self.pages.widget(index) is self.history_tab:
            self.history_tab.refresh()

    def _on_model_error(self, message: str) -> None:
        QMessageBox.critical(
            self,
            tr(self.config.language, "dlg_model_err_title"),
            tr(self.config.language, "dlg_model_err_body", msg=message),
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.tracker.state != SessionState.IDLE:
            reply = QMessageBox.question(
                self,
                tr(self.config.language, "dlg_close_title"),
                tr(self.config.language, "dlg_close_body"),
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No
                | QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if reply == QMessageBox.StandardButton.Yes:
                record = self.tracker.finish()
                if record is not None:
                    self.repository.save_session(record)
            else:
                self.tracker.reset()

        self._ui_timer.stop()
        if self.worker is not None:
            self.worker.stop()
            self.worker.wait(3000)
        self.audio_manager.cleanup()
        event.accept()
