"""Chat panel: the written half of the conversation, plus a text box for when
typing is easier than talking."""
from __future__ import annotations

import html
import time

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QTextBrowser, QVBoxLayout, QWidget)


class ChatWindow(QWidget):
    submitted = Signal(str)
    close_requested = Signal()
    mic_toggled = Signal(bool)
    developer_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(430, 560)
        self._listening = False
        self._drag_origin = None

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("هامو")
        title.setStyleSheet("color:#e8f6ff;font:600 15px 'Segoe UI';")
        self._status = QLabel("جاهز")
        self._status.setStyleSheet("color:#5eead4;font:400 12px 'Segoe UI';")
        close = QPushButton("✕")
        close.setFixedSize(24, 24)
        close.setCursor(Qt.PointingHandCursor)
        close.setStyleSheet(
            "QPushButton{background:transparent;color:#8aa4c8;border:none;font:600 13px 'Segoe UI';}"
            "QPushButton:hover{color:#ffffff;}")
        close.clicked.connect(self.close_requested.emit)
        header.addWidget(title)
        header.addSpacing(8)
        header.addWidget(self._status)
        header.addStretch(1)
        header.addWidget(close)
        root.addLayout(header)

        self.transcript = QTextBrowser()
        self.transcript.setOpenExternalLinks(True)
        option = self.transcript.document().defaultTextOption()
        option.setTextDirection(Qt.RightToLeft)
        option.setAlignment(Qt.AlignRight)
        self.transcript.document().setDefaultTextOption(option)
        self.transcript.setStyleSheet(
            "QTextBrowser{background:transparent;border:none;color:#dbeafe;"
            "font:400 13px 'Segoe UI';}"
            "QScrollBar:vertical{background:transparent;width:6px;}"
            "QScrollBar::handle:vertical{background:#22314d;border-radius:3px;}")
        root.addWidget(self.transcript, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.mic = QPushButton("🎙")
        self.mic.setCheckable(True)
        self.mic.setFixedSize(38, 38)
        self.mic.setCursor(Qt.PointingHandCursor)
        self.mic.setStyleSheet(
            "QPushButton{background:#132033;border:1px solid #22314d;border-radius:19px;"
            "color:#7dd3fc;font:400 15px 'Segoe UI';}"
            "QPushButton:checked{background:#0f3d33;border-color:#34d399;color:#6ee7b7;}")
        self.mic.toggled.connect(self._on_mic)
        row.addWidget(self.mic)

        self.input = QLineEdit()
        self.input.setPlaceholderText("اكتب رسالة أو اسأل حاجة…")
        self.input.setStyleSheet(
            "QLineEdit{background:#0f1a2b;border:1px solid #22314d;border-radius:18px;"
            "padding:8px 14px;color:#e6f1ff;font:400 13px 'Segoe UI';}"
            "QLineEdit:focus{border-color:#22d3ee;}")
        self.input.returnPressed.connect(self._send)
        row.addWidget(self.input, 1)

        self.send = QPushButton("↑")
        self.send.setFixedSize(38, 38)
        self.send.setCursor(Qt.PointingHandCursor)
        self.send.setStyleSheet(
            "QPushButton{background:#22d3ee;border:none;border-radius:19px;"
            "color:#04121b;font:700 16px 'Segoe UI';}"
            "QPushButton:hover{background:#67e8f9;}")
        self.send.clicked.connect(self._send)
        row.addWidget(self.send)
        root.addLayout(row)

        footer = QHBoxLayout()
        footer.setContentsMargins(2, 0, 2, 0)
        self.dev_link = QPushButton("تواصل مع المطور ↗")
        self.dev_link.setCursor(Qt.PointingHandCursor)
        self.dev_link.setToolTip("h0m12.github.io")
        self.dev_link.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:#7dd3fc;"
            "font:400 12px 'Segoe UI';text-align:right;padding:0;}"
            "QPushButton:hover{color:#22d3ee;text-decoration:underline;}")
        self.dev_link.clicked.connect(self.developer_clicked.emit)
        footer.addStretch(1)
        footer.addWidget(self.dev_link)
        root.addLayout(footer)

    # ------------------------------------------------------------------
    def _on_mic(self, checked: bool) -> None:
        self._listening = checked
        self.set_status("بسمعك…" if checked else "جاهز")
        self.mic_toggled.emit(checked)

    def _send(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.add_message("user", text)
        self.submitted.emit(text)

    # ------------------------------------------------------------------
    def set_status(self, text: str) -> None:
        self._status.setText(text)

    def add_message(self, role: str, text: str) -> None:
        stamp = time.strftime("%H:%M")
        safe = html.escape(text).replace("\n", "<br>")
        if role == "user":
            block = (f'<div dir="rtl" style="margin:6px 0 10px 40px;padding:9px 12px;'
                     f'background:#14263f;border-radius:12px;color:#e8f4ff;text-align:right;">'
                     f'{safe}<br><span style="color:#5b7291;font-size:10px;">{stamp}</span></div>')
        elif role == "tool":
            block = (f'<div dir="rtl" style="margin:2px 0 8px 6px;color:#64748b;font-size:11px;">'
                     f'⚙ {safe}</div>')
        elif role == "system":
            block = (f'<div dir="rtl" style="margin:2px 0 8px 6px;color:#fbbf24;font-size:11px;">'
                     f'{safe}</div>')
        else:
            block = (f'<div dir="rtl" style="margin:6px 40px 10px 0;padding:9px 12px;'
                     f'background:#0d2a2b;border:1px solid #124e4a;border-radius:12px;'
                     f'color:#dcfff9;text-align:right;">{safe}<br>'
                     f'<span style="color:#4f7d78;font-size:10px;">{stamp}</span></div>')
        self.transcript.append(block)
        bar = self.transcript.verticalScrollBar()
        bar.setValue(bar.maximum())

    def toggle(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show_panel()

    def show_panel(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    # ------------------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 20, 20)
        painter.fillPath(path, QColor(10, 15, 26, 246))
        painter.setPen(QPen(QColor(34, 211, 238, 70), 1.2))
        painter.drawPath(path)
        painter.end()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and event.position().y() < 50:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_origin = None
