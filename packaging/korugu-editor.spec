# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Korugu Kontrol Editor GUI (onedir bundle)."""
import importlib.util
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).resolve().parent
APP_NAME = "korugu-editor"

VERSION = "0.1.1"
try:
    m = re.search(r'^version\s*=\s*"([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)
    if m:
        VERSION = m.group(1)
except OSError:
    pass

datas = []
hiddenimports = []

# mido + python-rtmidi are optional on Linux/Windows (fallback) and required on macOS.
if importlib.util.find_spec("mido") is not None:
    hiddenimports += collect_submodules("mido")
    import os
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
    [str(ROOT / "packaging" / "entry_gui.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="KoruguKontrolEditor",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Korugu Kontrol Editor.app",
        icon=None,
        bundle_identifier="org.korugu.kontrol-editor",
        info_plist={
            "CFBundleDisplayName": "Korugu Kontrol Editor",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
        },
    )
