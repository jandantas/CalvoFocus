"""Cross-platform path helpers supporting source runs and PyInstaller bundles."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def get_bundle_dir() -> Path:
    """Return the root directory for bundled read-only assets."""
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        return Path(meipass)
    return Path(__file__).resolve().parents[2]


def get_asset_path(*parts: str) -> Path:
    """Resolve a path inside the bundled assets directory."""
    return get_bundle_dir() / "assets" / Path(*parts)


def get_user_data_dir() -> Path:
    """Return writable per-user data directory (SQLite DB, exports)."""
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    target = base / "CalvoFocus"
    target.mkdir(parents=True, exist_ok=True)
    return target


def get_user_config_dir() -> Path:
    """Return writable per-user configuration directory (settings.json, caches)."""
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    target = base / "CalvoFocus"
    target.mkdir(parents=True, exist_ok=True)
    return target
