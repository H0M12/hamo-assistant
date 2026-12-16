# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Hamo.exe (single file, no console)."""
import os

from PyInstaller.utils.hooks import (collect_all, collect_data_files,
                                     collect_dynamic_libs)

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))  # noqa: F821

datas = [(os.path.join(ROOT, "assets", "icon.ico"), "assets")]
binaries = []
hiddenimports = []

for package in ("faster_whisper", "ctranslate2", "av", "onnxruntime", "tokenizers",
                "huggingface_hub", "pycaw", "comtypes", "edge_tts", "pyttsx3",
                "sounddevice", "numpy", "_sounddevice_data", "llama_cpp"):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
        datas += pkg_datas
        binaries += pkg_binaries
        hiddenimports += pkg_hidden
    except Exception:
        pass

for package in ("_sounddevice_data", "sounddevice"):
    try:
        datas += collect_data_files(package)
        binaries += collect_dynamic_libs(package)
    except Exception:
        pass

hiddenimports += ["PySide6.QtMultimedia", "PySide6.QtNetwork", "_sounddevice_data",
                  "onnxruntime.capi._pybind_state"]

a = Analysis(  # noqa: F821
    [os.path.join(ROOT, "run_hamo.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pandas", "scipy", "PySide6.QtWebEngineCore"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Hamo",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=os.path.join(ROOT, "assets", "icon.ico"),
)
