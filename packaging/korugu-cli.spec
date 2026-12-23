# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Korugu CLI (single-file executable)."""
import importlib.util
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).resolve().parent
APP_NAME = "korugu"

datas = []
hiddenimports = []

# mido + python-rtmidi are optional on Linux/Windows (fallback) and required on macOS.
if importlib.util.find_spec("mido") is not None:
    hiddenimports += collect_submodules("mido")
    try:
        datas += collect_data_files("mido")
    except Exception:
        pass
    try:
        datas += copy_metadata("mido")
    except Exception:
        pass
    if importlib.util.find_spec("rtmidi") is not None:
        hiddenimports += ["rtmidi"]
        try:
            hiddenimports += collect_submodules("rtmidi")
        except Exception:
            pass

a = Analysis(
    [str(ROOT / "packaging" / "entry_cli.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PySide6"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
