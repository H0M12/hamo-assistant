"""Entry point: `python -m hamo` (or Hamo.exe)."""
from __future__ import annotations

import sys


def _single_instance() -> bool:
    """True when this process is the only copy of Hamo running."""
    from PySide6.QtNetwork import QLocalServer, QLocalSocket

    socket = QLocalSocket()
    socket.connectToServer("HamoAssistantInstance")
    if socket.waitForConnected(200):
        socket.write(b"show")
        socket.flush()
        socket.waitForBytesWritten(200)
        socket.disconnectFromServer()
        return False
    QLocalServer.removeServer("HamoAssistantInstance")
    server = QLocalServer()
    server.listen("HamoAssistantInstance")
    globals()["_SERVER"] = server  # keep the listener alive
    return True


def main() -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    QGuiApplication.setApplicationName("Hamo")
    QGuiApplication.setApplicationDisplayName("Hamo")
    QGuiApplication.setOrganizationName("Hamo")

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    if not _single_instance():
        return 0

    from .config import Config
    from .setup_models import SetupTask
    from .ui.setup import SetupWindow

    cfg = Config()
    cfg.save()

    # First run: fetch the models so the app is self-contained afterwards.
    if SetupTask(cfg, None, None, None).needed():
        window = SetupWindow()
        task = SetupTask(cfg, window.progress.emit,
                         lambda: window.finished.emit(True), window.failed.emit)
        window.finished.connect(lambda _ready: app.quit())
        window.show()
        task.start()
        app.exec()
        window.close()

    from .app import Hamo

    hamo = Hamo(app, cfg)
    hamo.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
