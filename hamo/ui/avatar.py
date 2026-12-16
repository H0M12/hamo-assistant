"""The always-on-top character window."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QCursor, QGuiApplication, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .character import draw_character


class AvatarWindow(QWidget):
    """Frameless, transparent, draggable window that paints Hamo."""

    clicked = Signal()
    menu_requested = Signal()

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.state = "idle"
        self.level = 0.0
        self._phase = 0.0
        self._mouth = 0.0
        self._blink = 0.0
        self._next_blink = 3.0
        self._drag_origin: QPoint | None = None
        self._moved = False

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setToolTip("هامو — كلمني بالصوت")
        self._apply_scale()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    # ------------------------------------------------------------------
    def _apply_scale(self) -> None:
        scale = float(self.cfg.get_path("ui.scale", 1.0) or 1.0)
        self._size = int(260 * scale)
        self.setFixedSize(self._size, int(self._size * 1.06))

    def set_state(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self.update()

    def set_level(self, level: float) -> None:
        self.level = max(0.0, min(1.0, level))

    # ------------------------------------------------------------------
    def _tick(self) -> None:
        self._phase += 0.016
        if self.state == "speaking":
            self._mouth = 0.35 + 0.5 * abs(math.sin(self._phase * 8.4)) + random.uniform(-0.08, 0.08)
            self._mouth = max(0.0, min(1.0, self._mouth))
        else:
            self._mouth = max(0.0, self._mouth - 0.12)

        if self._blink > 0:
            self._blink = max(0.0, self._blink - 0.11)
        else:
            self._next_blink -= 0.016
            if self._next_blink <= 0:
                self._blink = 1.0
                self._next_blink = random.uniform(2.6, 6.0)
        self.update()

    # ------------------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        opacity = float(self.cfg.get_path("ui.opacity", 1.0) or 1.0)
        painter.setOpacity(opacity)
        draw_character(painter, float(self._size), self.state, self._phase,
                       self.level, self._blink, self._mouth)
        painter.end()

    # ------------------------------------------------------------------
    def place_default(self) -> None:
        pos = self.cfg.get_path("ui.pos")
        screen = QGuiApplication.primaryScreen().availableGeometry()
        if isinstance(pos, list) and len(pos) == 2:
            self.move(int(pos[0]), int(pos[1]))
        else:
            self.move(screen.right() - self.width() - 24,
                      screen.bottom() - self.height() - 12)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._moved = False
        elif event.button() == Qt.RightButton:
            self._show_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
            self._moved = True

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._drag_origin is not None:
            self.cfg.set_path("ui.pos", [self.x(), self.y()])
            self.cfg.save()
        self._drag_origin = None
        if not self._moved and event.button() == Qt.LeftButton:
            self.clicked.emit()

    def _show_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        open_chat = QAction("افتح الشات", self)
        open_chat.triggered.connect(self.clicked.emit)
        menu.addAction(open_chat)
        menu.addSeparator()
        settings = QAction("ملف الإعدادات", self)
        settings.triggered.connect(self.menu_requested.emit)
        menu.addAction(settings)
        menu.exec(global_pos)
