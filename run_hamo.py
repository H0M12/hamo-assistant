"""Frozen-app entry point (PyInstaller looks for this file).

Run with `--selftest` to check that every dependency made it into the bundle:
the build workflow uses that as its gate before publishing the release.
"""
from __future__ import annotations

import importlib
import sys

MODULES = [
    "PySide6.QtWidgets",
    "PySide6.QtMultimedia",
    "PySide6.QtNetwork",
    "faster_whisper",
    "llama_cpp",
    "edge_tts",
    "sounddevice",
    "numpy",
    "requests",
    "PIL.Image",
]


def _log(lines: list[str]) -> None:
    try:
        import os
        import tempfile

        with open(os.path.join(tempfile.gettempdir(), "hamo_selftest.log"), "w",
                  encoding="utf-8") as handle:
            handle.write("\n".join(lines))
    except Exception:
        pass


def selftest() -> int:
    problems: list[str] = []
    for name in MODULES:
        try:
            importlib.import_module(name)
        except Exception as exc:  # noqa: BLE001
            problems.append(f"{name}: {exc}")

    try:
        from hamo import app, config, llm, local_llm, setup_models, tools  # noqa: F401
        from hamo.speech import stt, tts  # noqa: F401
        from hamo.ui import avatar, character, chat, setup  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        import traceback

        problems.append("hamo package: " + traceback.format_exc().replace("\n", " | "))

    try:
        from PySide6.QtWidgets import QApplication

        from hamo.ui.character import draw_character

        app = QApplication([])
        from PySide6.QtGui import QColor, QImage, QPainter

        image = QImage(64, 64, QImage.Format_ARGB32_Premultiplied)
        image.fill(QColor(0, 0, 0, 0))
        painter = QPainter(image)
        draw_character(painter, 64.0, "idle", 1.0, 0.0, 0.0, 0.0)
        painter.end()
        app.quit()
    except Exception as exc:  # noqa: BLE001
        import traceback

        problems.append("Qt runtime: " + traceback.format_exc().replace("\n", " | "))

    if problems:
        lines = ["SELFTEST FAILED"] + [f" - {item}" for item in problems]
        print("\n".join(lines))
        _log(lines)
        return 1
    print("SELFTEST OK")
    _log(["SELFTEST OK"])
    return 0


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    from hamo.__main__ import main as app_main

    return app_main()


if __name__ == "__main__":
    raise SystemExit(main())
