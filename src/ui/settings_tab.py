"""Settings Tab: editorial centered pure-black cards with tailored spinbox alignment."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.core.audio_manager import AudioManager
from src.core.config import AppConfig
from src.core.i18n import SUPPORTED_LANGUAGES, tr
from src.vision.monitor_engine import list_available_cameras


class SettingsTab(QWidget):
    """Configuration editor emitting updated AppConfig on save."""

    config_saved = Signal(object)
    language_changed = Signal(str)

    def __init__(self, config: AppConfig, audio_manager: AudioManager, parent=None) -> None:
        super().__init__(parent)
        self._config = config.sanitized()
        self._lang = self._config.language
        self._audio_manager = audio_manager
        self._sound_widgets: list[tuple[QLabel, QLineEdit, QPushButton, QPushButton, QPushButton]] = []
        self._build_ui()
        self.load_from_config(self._config)
        self.retranslate_ui(self._lang)

    def _make_section_card(self) -> tuple[QFrame, QLabel, QFormLayout]:
        card = QFrame()
        card.setObjectName("Card")
        vbox = QVBoxLayout(card)
        vbox.setContentsMargins(20, 16, 20, 18)
        vbox.setSpacing(12)

        heading = QLabel()
        heading.setObjectName("CardHeading")
        vbox.addWidget(heading)

        div = QFrame()
        div.setObjectName("Divider")
        vbox.addWidget(div)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        vbox.addLayout(form)
        return card, heading, form

    def _prep_label(self) -> QLabel:
        lbl = QLabel()
        lbl.setMinimumWidth(260)
        lbl.setStyleSheet("color: #d4d4d8;")
        return lbl

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)

        scroll_container = QWidget()
        scroll_container.setStyleSheet("background-color: #000000;")
        center_row = QHBoxLayout(scroll_container)
        center_row.setContentsMargins(24, 20, 24, 20)
        center_row.addStretch()

        column = QWidget()
        column.setMaximumWidth(780)
        column.setMinimumWidth(640)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(14)

        # 0. Language card
        lang_card, self.lbl_grp_language, lang_form = self._make_section_card()
        self.lbl_language = self._prep_label()
        self.cmb_language = QComboBox()
        self.cmb_language.setMinimumWidth(210)
        for code, display_name in SUPPORTED_LANGUAGES.items():
            self.cmb_language.addItem(display_name, code)
        self.cmb_language.currentIndexChanged.connect(self._on_language_combo_changed)
        lang_form.addRow(self.lbl_language, self.cmb_language)
        layout.addWidget(lang_card)

        # 1. Camera card
        cam_card, self.lbl_grp_camera, cam_form = self._make_section_card()
        self.lbl_device = self._prep_label()
        cam_row = QHBoxLayout()
        cam_row.setSpacing(8)
        self.cmb_camera = QComboBox()
        self.cmb_camera.addItem("Camera 0", 0)
        cam_row.addWidget(self.cmb_camera, stretch=1)
        self.btn_detect_cam = QPushButton()
        self.btn_detect_cam.setObjectName("CompactBtn")
        self.btn_detect_cam.clicked.connect(self._detect_cameras)
        cam_row.addWidget(self.btn_detect_cam)
        cam_form.addRow(self.lbl_device, cam_row)
        layout.addWidget(cam_card)

        # 2. Tolerance durations card
        tol_card, self.lbl_grp_tolerances, tol_form = self._make_section_card()
        self.lbl_tol_drowsy = self._prep_label()
        self.lbl_tol_phone = self._prep_label()
        self.lbl_tol_look = self._prep_label()
        self.lbl_tol_absent = self._prep_label()
        self.spin_drowsy_s = self._make_double_spin(0.3, 30.0, 0.5, 1, suffix=" s")
        self.spin_phone_s = self._make_double_spin(0.2, 30.0, 0.5, 1, suffix=" s")
        self.spin_look_s = self._make_double_spin(0.5, 60.0, 0.5, 1, suffix=" s")
        self.spin_absent_s = self._make_double_spin(0.5, 60.0, 0.5, 1, suffix=" s")
        tol_form.addRow(self.lbl_tol_drowsy, self.spin_drowsy_s)
        tol_form.addRow(self.lbl_tol_phone, self.spin_phone_s)
        tol_form.addRow(self.lbl_tol_look, self.spin_look_s)
        tol_form.addRow(self.lbl_tol_absent, self.spin_absent_s)
        layout.addWidget(tol_card)

        # 3. CV Sensitivity card
        cv_card, self.lbl_grp_cv, cv_form = self._make_section_card()
        self.lbl_ear = self._prep_label()
        self.lbl_gaze = self._prep_label()
        self.lbl_yaw = self._prep_label()
        self.lbl_pitch = self._prep_label()
        self.lbl_phone_conf = self._prep_label()
        self.lbl_yolo_int = self._prep_label()
        self.spin_ear = self._make_double_spin(0.10, 0.40, 0.01, 2)
        self.spin_gaze = self._make_double_spin(0.20, 0.85, 0.02, 2)
        self.spin_yaw = self._make_double_spin(10.0, 65.0, 1.0, 0, suffix="°")
        self.spin_pitch = self._make_double_spin(10.0, 65.0, 1.0, 0, suffix="°")
        self.spin_phone_conf = self._make_double_spin(0.15, 0.95, 0.05, 2)
        self.spin_yolo_interval = QSpinBox()
        self.spin_yolo_interval.setRange(1, 30)
        self.spin_yolo_interval.setSuffix(" fr")
        self.spin_yolo_interval.setFixedWidth(136)
        self.spin_yolo_interval.setAlignment(Qt.AlignmentFlag.AlignRight)
        cv_form.addRow(self.lbl_ear, self.spin_ear)
        cv_form.addRow(self.lbl_gaze, self.spin_gaze)
        cv_form.addRow(self.lbl_yaw, self.spin_yaw)
        cv_form.addRow(self.lbl_pitch, self.spin_pitch)
        cv_form.addRow(self.lbl_phone_conf, self.spin_phone_conf)
        cv_form.addRow(self.lbl_yolo_int, self.spin_yolo_interval)
        layout.addWidget(cv_card)

        # 4. Audio Alerts card
        audio_card, self.lbl_grp_audio, audio_form = self._make_section_card()
        self.chk_mute = QCheckBox()
        audio_form.addRow(self.chk_mute)

        self.lbl_vol_title = self._prep_label()
        vol_row = QHBoxLayout()
        vol_row.setSpacing(10)
        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.lbl_volume = QLabel("80%")
        self.lbl_volume.setMinimumWidth(42)
        self.lbl_volume.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_volume.setStyleSheet("color: #a1a1aa; font-family: 'JetBrains Mono', monospace;")
        self.slider_volume.valueChanged.connect(lambda v: self.lbl_volume.setText(f"{v}%"))
        vol_row.addWidget(self.slider_volume, stretch=1)
        vol_row.addWidget(self.lbl_volume)
        audio_form.addRow(self.lbl_vol_title, vol_row)

        self.lbl_cooldown = self._prep_label()
        self.spin_cooldown = self._make_double_spin(1.0, 60.0, 0.5, 1, suffix=" s")
        audio_form.addRow(self.lbl_cooldown, self.spin_cooldown)

        self.edit_sound_drowsy = self._add_sound_row(audio_form, "drowsy")
        self.edit_sound_phone = self._add_sound_row(audio_form, "phone")
        self.edit_sound_focus = self._add_sound_row(audio_form, "focus")
        layout.addWidget(audio_card)
        layout.addStretch()

        center_row.addWidget(column, stretch=1)
        center_row.addStretch()

        self.scroll.setWidget(scroll_container)
        outer.addWidget(self.scroll, stretch=1)

        # Clean top-bordered footer bar
        footer = QFrame()
        footer.setObjectName("FooterBar")
        footer_outer = QHBoxLayout(footer)
        footer_outer.setContentsMargins(24, 12, 24, 14)
        footer_outer.addStretch()

        action_box = QWidget()
        action_box.setMaximumWidth(780)
        action_box.setMinimumWidth(640)
        action_bar = QHBoxLayout(action_box)
        action_bar.setContentsMargins(0, 0, 6, 0)
        action_bar.setSpacing(10)
        action_bar.addStretch()

        self.btn_defaults = QPushButton()
        self.btn_defaults.setObjectName("SecondaryBtn")
        self.btn_defaults.clicked.connect(self._restore_defaults)
        action_bar.addWidget(self.btn_defaults)

        self.btn_save = QPushButton()
        self.btn_save.setObjectName("PrimaryBtn")
        self.btn_save.clicked.connect(self._save)
        action_bar.addWidget(self.btn_save)

        footer_outer.addWidget(action_box, stretch=1)
        footer_outer.addStretch()
        outer.addWidget(footer)

    def _make_double_spin(
        self,
        minimum: float,
        maximum: float,
        step: float,
        decimals: int,
        suffix: str = "",
    ) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setSingleStep(step)
        spin.setDecimals(decimals)
        if suffix:
            spin.setSuffix(suffix)
        spin.setFixedWidth(136)
        spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        return spin

    def _add_sound_row(self, form: QFormLayout, alert_type: str) -> QLineEdit:
        row = QHBoxLayout()
        row.setSpacing(6)
        lbl = self._prep_label()
        edit = QLineEdit()
        btn_browse = QPushButton()
        btn_browse.setObjectName("CompactBtn")
        btn_browse.clicked.connect(lambda: self._pick_sound_file(edit))
        btn_test = QPushButton()
        btn_test.setObjectName("CompactBtn")
        btn_test.clicked.connect(
            lambda: self._audio_manager.test_sound(
                alert_type,
                edit.text().strip(),
                volume=self.slider_volume.value() / 100.0,
            )
        )
        btn_clear = QPushButton()
        btn_clear.setObjectName("CompactBtn")
        btn_clear.clicked.connect(lambda: edit.setText(""))
        row.addWidget(edit, stretch=1)
        row.addWidget(btn_browse)
        row.addWidget(btn_test)
        row.addWidget(btn_clear)
        form.addRow(lbl, row)
        self._sound_widgets.append((lbl, edit, btn_browse, btn_test, btn_clear))
        return edit

    def _on_language_combo_changed(self) -> None:
        code = self.cmb_language.currentData()
        if isinstance(code, str) and code != self._lang:
            self.language_changed.emit(code)

    def _pick_sound_file(self, target_edit: QLineEdit) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            tr(self._lang, "dlg_pick_sound"),
            "",
            "Audio (*.wav *.mp3 *.ogg)",
        )
        if file_path:
            target_edit.setText(file_path)

    def _detect_cameras(self) -> None:
        indices = list_available_cameras(6)
        current_idx = self.cmb_camera.currentData()
        self.cmb_camera.clear()
        for idx in indices:
            self.cmb_camera.addItem(tr(self._lang, "cam_item", idx=idx), idx)
        pos = self.cmb_camera.findData(current_idx)
        if pos >= 0:
            self.cmb_camera.setCurrentIndex(pos)

    def load_from_config(self, cfg: AppConfig) -> None:
        clean = cfg.sanitized()
        self._config = clean
        self._lang = clean.language

        self.cmb_language.blockSignals(True)
        lang_pos = self.cmb_language.findData(clean.language)
        if lang_pos >= 0:
            self.cmb_language.setCurrentIndex(lang_pos)
        self.cmb_language.blockSignals(False)

        if self.cmb_camera.findData(clean.camera_index) < 0:
            self.cmb_camera.addItem(
                tr(self._lang, "cam_item", idx=clean.camera_index),
                clean.camera_index,
            )
        self.cmb_camera.setCurrentIndex(self.cmb_camera.findData(clean.camera_index))

        self.spin_drowsy_s.setValue(clean.drowsy_seconds)
        self.spin_phone_s.setValue(clean.phone_seconds)
        self.spin_look_s.setValue(clean.look_away_seconds)
        self.spin_absent_s.setValue(clean.absent_seconds)

        self.spin_ear.setValue(clean.ear_threshold)
        self.spin_gaze.setValue(clean.gaze_threshold)
        self.spin_yaw.setValue(clean.max_yaw_deg)
        self.spin_pitch.setValue(clean.max_pitch_deg)
        self.spin_phone_conf.setValue(clean.phone_confidence)
        self.spin_yolo_interval.setValue(clean.yolo_frame_interval)

        self.chk_mute.setChecked(clean.mute_alerts)
        self.slider_volume.setValue(int(round(clean.alert_volume * 100)))
        self.spin_cooldown.setValue(clean.alert_cooldown_seconds)
        self.edit_sound_drowsy.setText(clean.sound_drowsy)
        self.edit_sound_phone.setText(clean.sound_phone)
        self.edit_sound_focus.setText(clean.sound_focus)

    def build_config(self) -> AppConfig:
        cam_data = self.cmb_camera.currentData()
        cam_idx = int(cam_data) if cam_data is not None else 0
        lang_data = self.cmb_language.currentData()
        lang_code = str(lang_data) if lang_data is not None else self._lang
        return AppConfig(
            language=lang_code,
            camera_index=cam_idx,
            drowsy_seconds=self.spin_drowsy_s.value(),
            phone_seconds=self.spin_phone_s.value(),
            look_away_seconds=self.spin_look_s.value(),
            absent_seconds=self.spin_absent_s.value(),
            ear_threshold=self.spin_ear.value(),
            gaze_threshold=self.spin_gaze.value(),
            max_yaw_deg=self.spin_yaw.value(),
            max_pitch_deg=self.spin_pitch.value(),
            phone_confidence=self.spin_phone_conf.value(),
            yolo_frame_interval=self.spin_yolo_interval.value(),
            mute_alerts=self.chk_mute.isChecked(),
            alert_volume=self.slider_volume.value() / 100.0,
            alert_cooldown_seconds=self.spin_cooldown.value(),
            sound_drowsy=self.edit_sound_drowsy.text().strip(),
            sound_phone=self.edit_sound_phone.text().strip(),
            sound_focus=self.edit_sound_focus.text().strip(),
            show_overlay=self._config.show_overlay,
            music_lofi_enabled=self._config.music_lofi_enabled,
            music_lofi_volume=self._config.music_lofi_volume,
            music_brown_enabled=self._config.music_brown_enabled,
            music_brown_volume=self._config.music_brown_volume,
            music_binaural_enabled=self._config.music_binaural_enabled,
            music_binaural_volume=self._config.music_binaural_volume,
        ).sanitized()

    def retranslate_ui(self, lang: str) -> None:
        self._lang = lang
        self.cmb_language.blockSignals(True)
        pos = self.cmb_language.findData(lang)
        if pos >= 0:
            self.cmb_language.setCurrentIndex(pos)
        self.cmb_language.blockSignals(False)

        self.lbl_grp_language.setText(tr(lang, "grp_language"))
        self.lbl_language.setText(tr(lang, "lbl_language"))
        self.lbl_grp_camera.setText(tr(lang, "grp_camera"))
        self.lbl_device.setText(tr(lang, "lbl_device"))
        self.btn_detect_cam.setText(tr(lang, "btn_detect_cam"))

        for i in range(self.cmb_camera.count()):
            cam_idx = self.cmb_camera.itemData(i)
            self.cmb_camera.setItemText(i, tr(lang, "cam_item", idx=cam_idx))

        self.lbl_grp_tolerances.setText(tr(lang, "grp_tolerances"))
        self.lbl_tol_drowsy.setText(tr(lang, "lbl_tol_drowsy"))
        self.lbl_tol_phone.setText(tr(lang, "lbl_tol_phone"))
        self.lbl_tol_look.setText(tr(lang, "lbl_tol_look"))
        self.lbl_tol_absent.setText(tr(lang, "lbl_tol_absent"))

        self.lbl_grp_cv.setText(tr(lang, "grp_cv"))
        self.lbl_ear.setText(tr(lang, "lbl_ear"))
        self.lbl_gaze.setText(tr(lang, "lbl_gaze"))
        self.lbl_yaw.setText(tr(lang, "lbl_yaw"))
        self.lbl_pitch.setText(tr(lang, "lbl_pitch"))
        self.lbl_phone_conf.setText(tr(lang, "lbl_phone_conf"))
        self.lbl_yolo_int.setText(tr(lang, "lbl_yolo_int"))

        self.lbl_grp_audio.setText(tr(lang, "grp_audio"))
        self.chk_mute.setText(tr(lang, "chk_mute"))
        self.lbl_vol_title.setText(tr(lang, "lbl_volume"))
        self.lbl_cooldown.setText(tr(lang, "lbl_cooldown"))

        sound_label_keys = ("lbl_sound_drowsy", "lbl_sound_phone", "lbl_sound_focus")
        for key, (lbl, edit, btn_browse, btn_test, btn_clear) in zip(
            sound_label_keys, self._sound_widgets
        ):
            lbl.setText(tr(lang, key))
            edit.setPlaceholderText(tr(lang, "placeholder_sound"))
            btn_browse.setText(tr(lang, "btn_choose"))
            btn_test.setText(tr(lang, "btn_test"))
            btn_clear.setText(tr(lang, "btn_default"))

        self.btn_defaults.setText(tr(lang, "btn_restore_defaults"))
        self.btn_save.setText(tr(lang, "btn_save_settings"))

    def _restore_defaults(self) -> None:
        self.load_from_config(AppConfig(language=self._lang))

    def _save(self) -> None:
        new_cfg = self.build_config()
        self._config = new_cfg
        self.config_saved.emit(new_cfg)
        QMessageBox.information(
            self,
            tr(self._lang, "dlg_settings_title"),
            tr(self._lang, "dlg_settings_body"),
        )
