"""Editorial pure-black (OLED Noir) stylesheet for CalvoFocus."""

from __future__ import annotations

from src.core.paths import get_asset_path


def build_stylesheet() -> str:
    """Build QSS with resolved cross-platform paths to bundled SVG UI icons."""
    chevron_down = get_asset_path("icons", "chevron_down.svg").as_posix()
    chevron_up = get_asset_path("icons", "chevron_up.svg").as_posix()
    check_icon = get_asset_path("icons", "check.svg").as_posix()

    return f"""
QMainWindow, QWidget {{
    background-color: #000000;
    color: #ffffff;
    font-family: "Inter", "Segoe UI", "Ubuntu", "Noto Sans", "Noto Sans CJK SC", "Noto Sans Devanagari", sans-serif;
    font-size: 13px;
}}

/* Top Navigation Bar */
QFrame#TopBar {{
    background-color: #000000;
    border: none;
    border-bottom: 1px solid #161618;
}}

QLabel#BrandTitle {{
    font-size: 15px;
    font-weight: 700;
    color: #ffffff;
    letter-spacing: 0.3px;
    background-color: transparent;
}}

QFrame#NavContainer {{
    background-color: #09090b;
    border: 1px solid #18181b;
    border-radius: 10px;
}}

QPushButton#NavPill {{
    background-color: transparent;
    color: #71717a;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 4px 16px;
    font-size: 12px;
    font-weight: 600;
    min-height: 22px;
}}

QPushButton#NavPill:hover {{
    color: #d4d4d8;
    background-color: #111114;
}}

QPushButton#NavPill:checked {{
    background-color: #18181b;
    color: #ffffff;
    border: 1px solid #27272a;
}}

/* Cards & Dividers */
QFrame#Card {{
    background-color: #09090b;
    border: 1px solid #18181b;
    border-radius: 14px;
}}

QFrame#Divider {{
    background-color: #18181b;
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

QFrame#VDivider {{
    background-color: #18181b;
    border: none;
    max-width: 1px;
    min-width: 1px;
}}

QFrame#FooterBar {{
    background-color: #000000;
    border: none;
    border-top: 1px solid #161618;
}}

/* Typography */
QLabel {{
    background-color: transparent;
}}

QLabel#SectionTitle {{
    font-size: 11px;
    font-weight: 700;
    color: #71717a;
    letter-spacing: 1.0px;
}}

QLabel#MutedCaption {{
    font-size: 11px;
    font-weight: 500;
    color: #52525b;
}}

QLabel#CardHeading {{
    font-size: 13px;
    font-weight: 700;
    color: #ffffff;
}}

QLabel#NetTimer {{
    font-size: 54px;
    font-weight: 600;
    color: #ffffff;
    font-family: "JetBrains Mono", "Consolas", "DejaVu Sans Mono", monospace;
    letter-spacing: 1px;
}}

QLabel#GrossTimer {{
    font-size: 18px;
    font-weight: 600;
    color: #a1a1aa;
    font-family: "JetBrains Mono", "Consolas", "DejaVu Sans Mono", monospace;
}}

QLabel#FocusPctValue {{
    font-size: 18px;
    font-weight: 700;
    color: #ffffff;
    font-family: "JetBrains Mono", "Consolas", "DejaVu Sans Mono", monospace;
}}

/* Buttons */
QPushButton {{
    background-color: #111113;
    color: #e4e4e7;
    border: 1px solid #232329;
    border-radius: 9px;
    padding: 8px 14px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: #19191d;
    border-color: #3f3f46;
}}

QPushButton:pressed {{
    background-color: #0d0d0f;
}}

QPushButton:disabled {{
    background-color: #09090b;
    color: #3f3f46;
    border-color: #18181b;
}}

QPushButton#CompactBtn {{
    background-color: #111113;
    color: #a1a1aa;
    border: 1px solid #232329;
    border-radius: 8px;
    padding: 4px 12px;
    min-height: 20px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#CompactBtn:hover {{
    color: #ffffff;
    background-color: #19191d;
    border-color: #3f3f46;
}}

QPushButton#CompactBtn:checked {{
    background-color: #18181b;
    color: #ffffff;
    border-color: #3f3f46;
}}

QPushButton#CompactDangerBtn {{
    background-color: #111113;
    color: #f87171;
    border: 1px solid #2a1818;
    border-radius: 8px;
    padding: 4px 12px;
    min-height: 20px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#CompactDangerBtn:hover {{
    background-color: #1f1010;
    border-color: #7f1d1d;
    color: #fca5a5;
}}

QPushButton#PrimaryBtn {{
    background-color: #ffffff;
    color: #000000;
    border: 1px solid #ffffff;
    border-radius: 10px;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: 700;
}}

QPushButton#PrimaryBtn:hover {{
    background-color: #e4e4e7;
    border-color: #e4e4e7;
}}

QPushButton#PrimaryBtn:disabled {{
    background-color: #18181b;
    color: #52525b;
    border-color: #27272a;
}}

QPushButton#SecondaryBtn {{
    background-color: #111113;
    color: #e4e4e7;
    border: 1px solid #27272a;
    border-radius: 10px;
    padding: 9px 14px;
    font-weight: 600;
}}

QPushButton#SecondaryBtn:hover {{
    background-color: #1c1c20;
    border-color: #3f3f46;
}}

QPushButton#SecondaryBtn:disabled {{
    background-color: #09090b;
    color: #3f3f46;
    border-color: #18181b;
}}

QPushButton#DangerBtn {{
    background-color: #111113;
    color: #f87171;
    border: 1px solid #2a1818;
    border-radius: 10px;
    padding: 9px 14px;
    font-weight: 600;
}}

QPushButton#DangerBtn:hover {{
    background-color: #1f1010;
    border-color: #7f1d1d;
    color: #fca5a5;
}}

QPushButton#DangerBtn:disabled {{
    background-color: #09090b;
    color: #3f3f46;
    border-color: #18181b;
}}

QPushButton#MusicToggle {{
    background-color: #111113;
    color: #71717a;
    border: 1px solid #232329;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 700;
    min-width: 58px;
}}

QPushButton#MusicToggle:hover {{
    border-color: #3f3f46;
    color: #d4d4d8;
}}

QPushButton#MusicToggle:checked {{
    background-color: #ffffff;
    color: #000000;
    border-color: #ffffff;
}}

/* CheckBox with crisp SVG checkmark */
QCheckBox {{
    spacing: 8px;
    color: #d4d4d8;
    background-color: transparent;
}}

QCheckBox:hover {{
    color: #ffffff;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #3f3f46;
    background-color: #09090b;
}}

QCheckBox::indicator:checked {{
    background-color: #ffffff;
    border-color: #ffffff;
    image: url({check_icon});
}}

/* Sliders (standard + activeTrack property for Focus Audio Mixer) */
QSlider::groove:horizontal {{
    height: 3px;
    background: #1c1c21;
    border-radius: 1px;
}}

QSlider::sub-page:horizontal {{
    background: #ffffff;
    border-radius: 1px;
}}

QSlider::handle:horizontal {{
    background: #ffffff;
    border: none;
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 6px;
}}

QSlider::handle:horizontal:hover {{
    background: #e4e4e7;
}}

QSlider[activeTrack="true"]::sub-page:horizontal {{
    background: #2dd4bf;
}}

QSlider[activeTrack="true"]::handle:horizontal {{
    background: #ffffff;
}}

QSlider[activeTrack="false"]::sub-page:horizontal {{
    background: #27272a;
}}

QSlider[activeTrack="false"]::handle:horizontal {{
    background: #52525b;
}}

/* Progress Bar */
QProgressBar {{
    background-color: #18181b;
    border: none;
    border-radius: 2px;
    max-height: 4px;
    min-height: 4px;
    text-align: center;
}}

QProgressBar::chunk {{
    background-color: #2dd4bf;
    border-radius: 2px;
}}

/* Inputs, Combos, and SpinBoxes with crisp SVG arrows */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: #111113;
    border: 1px solid #232329;
    border-radius: 8px;
    padding: 6px 10px;
    color: #ffffff;
    min-height: 20px;
}}

QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: #52525b;
}}

QComboBox {{
    padding-right: 26px;
}}

QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
}}

QComboBox::down-arrow {{
    image: url({chevron_down});
    width: 12px;
    height: 12px;
}}

QComboBox QAbstractItemView {{
    background-color: #0d0d10;
    color: #ffffff;
    border: 1px solid #27272a;
    border-radius: 8px;
    padding: 4px;
    selection-background-color: #1f1f24;
    selection-color: #ffffff;
    outline: 0;
}}

QSpinBox, QDoubleSpinBox {{
    padding-right: 24px;
    font-family: "JetBrains Mono", "Consolas", monospace;
}}

QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 22px;
    border-left: 1px solid #1f1f24;
    border-top-right-radius: 8px;
    background-color: transparent;
}}

QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 22px;
    border-left: 1px solid #1f1f24;
    border-top: 1px solid #1f1f24;
    border-bottom-right-radius: 8px;
    background-color: transparent;
}}

QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background-color: #1b1b20;
}}

QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url({chevron_up});
    width: 10px;
    height: 10px;
}}

QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url({chevron_down});
    width: 10px;
    height: 10px;
}}

/* Tables */
QTableWidget {{
    background-color: #09090b;
    alternate-background-color: #0c0c0f;
    border: none;
    gridline-color: transparent;
    color: #e4e4e7;
    selection-background-color: #18181b;
    selection-color: #ffffff;
    outline: 0;
}}

QTableWidget::item {{
    padding: 6px 8px;
    border-bottom: 1px solid #141418;
}}

QHeaderView::section {{
    background-color: #09090b;
    color: #71717a;
    border: none;
    border-bottom: 1px solid #1f1f24;
    padding: 8px 6px;
    font-size: 11px;
    font-weight: 700;
}}

/* ScrollAreas & ScrollBars */
QScrollArea {{
    border: none;
    background-color: #000000;
}}

QScrollBar:vertical {{
    background: #000000;
    width: 6px;
    margin: 0;
}}

QScrollBar::handle:vertical {{
    background: #27272a;
    border-radius: 3px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background: #3f3f46;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0;
}}
"""


DARK_STYLESHEET = build_stylesheet()
