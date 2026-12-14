"""Application entry point for CalvoFocus."""

from __future__ import annotations

import logging
import os
import signal
import sys
from pathlib import Path

# Add project root to sys.path when executed directly.
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.core.paths import get_asset_path, get_user_config_dir  # noqa: E402

# Prevent OpenCV's bundled Qt plugins (if present) from conflicting with PySide6 on Linux.
_qt_plugin_path = os.environ.get("QT_QPA_PLATFORM_PLUGIN_PATH", "")
if "cv2" in _qt_plugin_path:
    os.environ.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)

# Ensure Ultralytics writes config inside a writable per-user folder (crucial for /opt installs).
os.environ.setdefault("YOLO_CONFIG_DIR", str(get_user_config_dir() / "ultralytics"))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from src.app_info import APP_NAME  # noqa: E402
from src.ui.main_window import MainWindow  # noqa: E402
from src.ui.styles import build_stylesheet  # noqa: E402


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setStyleSheet(build_stylesheet())

    icon_path = get_asset_path("icons", "app_icon.png")
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MainWindow()

    def _graceful_exit(_signum, _frame) -> None:
        window.close()
        app.quit()

    signal.signal(signal.SIGINT, _graceful_exit)
    signal.signal(signal.SIGTERM, _graceful_exit)

    # Allow Python to process SIGINT/SIGTERM promptly while Qt's C++ event loop runs.
    sig_timer = QTimer()
    sig_timer.setInterval(250)
    sig_timer.timeout.connect(lambda: None)
    sig_timer.start()

    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
