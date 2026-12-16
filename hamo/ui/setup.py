"""First-run window: shows model downloads with a progress bar."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)


class SetupWindow(QWidget):
    finished = Signal(bool)  # True when everything the app needs is in place
    progress = Signal(str, int, int)  # (status, done bytes, total bytes)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(460, 210)

        root = QVBoxLayout(self)
        root.setContentsMargins(26, 24, 26, 22)
        root.setSpacing(12)

        title = QLabel("هامو بيجهّز نفسه")
        title.setStyleSheet("color:#e8f6ff;font:600 16px 'Segoe UI';")
        root.addWidget(title)

        self.detail = QLabel("أول مرة بس: بنزّل موديل الكلام وموديل المخ.")
        self.detail.setWordWrap(True)
        self.detail.setStyleSheet("color:#8aa4c8;font:400 12px 'Segoe UI';")
        root.addWidget(self.detail)

        self.bar = QProgressBar()
        self.bar.setTextVisible(True)
        self.bar.setStyleSheet(
            "QProgressBar{background:#0f1a2b;border:1px solid #22314d;border-radius:8px;"
            "height:16px;color:#cfe9ff;font:400 10px 'Segoe UI';text-align:center;}"
            "QProgressBar::chunk{background:#22d3ee;border-radius:7px;}")
        root.addWidget(self.bar)

        row = QHBoxLayout()
        row.addStretch(1)
        self.skip = QPushButton("شغّلني من غير الموديل")
        self.skip.setCursor(Qt.PointingHandCursor)
        self.skip.setStyleSheet(
            "QPushButton{background:transparent;border:1px solid #22314d;border-radius:8px;"
            "color:#8aa4c8;padding:6px 12px;font:400 12px 'Segoe UI';}"
            "QPushButton:hover{color:#e8f6ff;border-color:#22d3ee;}")
        self.skip.clicked.connect(lambda: self.finished.emit(False))
        row.addWidget(self.skip)
        root.addLayout(row)

        self.progress.connect(self.set_progress)
        self.failed.connect(self.set_error)
        self.set_progress("بنجهّز…", 0, 0)

    # ------------------------------------------------------------------
    def set_progress(self, text: str, done: int, total: int) -> None:
        self.detail.setText(text)
        if total > 0:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total))
            self.bar.setFormat(f"{done / 1e6:.0f} / {total / 1e6:.0f} MB")
        else:
            self.bar.setRange(0, 0)
            self.bar.setFormat("")

    def set_error(self, message: str) -> None:
        self.detail.setText(f"حصلت مشكلة: {message}")
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.skip.setText("شغّلني من غير الموديل")

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(1, 1, -1, -1), 18, 18)
        painter.fillPath(path, QColor(10, 15, 26, 248))
        painter.end()
