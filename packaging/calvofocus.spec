# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for CalvoFocus (Windows .exe and Linux .deb bundle)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

SPEC_DIR = Path(SPECPATH).resolve()
ROOT_DIR = SPEC_DIR.parent

onefile_mode = os.environ.get("CALVOFOCUS_ONEFILE", "0") == "1"

datas = [
    (str(ROOT_DIR / "assets" / "models" / "face_landmarker.task"), "assets/models"),
    (str(ROOT_DIR / "assets" / "models" / "yolov8n.pt"), "assets/models"),
    (str(ROOT_DIR / "assets" / "sounds"), "assets/sounds"),
    (str(ROOT_DIR / "assets" / "icons"), "assets/icons"),
]
binaries = []
hiddenimports = [
    "cv2",
    "pygame",
    "PIL",
    "sqlite3",
    "matplotlib",
]

mp_datas, mp_binaries, mp_hidden = collect_all("mediapipe")
datas += mp_datas
binaries += mp_binaries
hiddenimports += mp_hidden

datas += collect_data_files("ultralytics")

a = Analysis(
    [str(ROOT_DIR / "main.py")],
    pathex=[str(ROOT_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "PySide6.QtWebEngine",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtQuick",
        "PySide6.QtQml",
        "PySide6.Qt3DCore",
        "PySide6.QtPdf",
    ],
    noarchive=False,
    optimize=0,
)

# Strip any OpenCV Qt plugin files to prevent conflicts with PySide6 on Linux.
a.binaries = [b for b in a.binaries if "cv2/qt" not in b[0].replace("\\", "/")]
a.datas = [d for d in a.datas if "cv2/qt" not in d[0].replace("\\", "/")]

pyz = PYZ(a.pure)

icon_file = None
if sys.platform.startswith("win"):
    ico_candidate = ROOT_DIR / "assets" / "icons" / "app_icon.ico"
    if ico_candidate.is_file():
        icon_file = str(ico_candidate)

if onefile_mode:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name="CalvoFocus",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=icon_file,
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name="CalvoFocus",
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=True,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=icon_file,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=True,
        upx_exclude=[],
        name="CalvoFocus",
    )
