"""The on-screen character: a small floating robot called Hamo.

Everything is painted with QPainter in a fixed 200x200 coordinate space, so the
same drawing code renders the desktop window, the app icon and the README art
at any size.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QLinearGradient, QPainter, QPainterPath,
                           QPen, QRadialGradient)

STATE_COLORS = {
    "idle": QColor(34, 211, 238),       # cyan
    "listening": QColor(52, 211, 153),  # green
    "thinking": QColor(251, 191, 36),   # amber
    "speaking": QColor(167, 139, 250),  # violet
    "error": QColor(248, 113, 113),     # red
}


def _accent(state: str) -> QColor:
    return STATE_COLORS.get(state, STATE_COLORS["idle"])


def draw_character(painter: QPainter, size: float, state: str = "idle",
                   phase: float = 0.0, level: float = 0.0,
                   blink: float = 0.0, mouth: float = 0.0) -> None:
    """Paint Hamo into a `size` x `size` square at the painter's origin."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.scale(size / 200.0, size / 200.0)

    accent = _accent(state)
    bob = math.sin(phase * 1.5) * 3.4
    sway = math.sin(phase * 0.7) * 1.6
    cx, cy = 100.0, 106.0 + bob

    # ---------------------------------------------------------------- aura
    aura_r = 92.0 + math.sin(phase * 1.9) * 3.0
    aura = QRadialGradient(QPointF(cx, cy), aura_r)
    glow = QColor(accent)
    glow.setAlpha(58 if state != "idle" else 34)
    aura.setColorAt(0.0, glow)
    glow2 = QColor(accent)
    glow2.setAlpha(0)
    aura.setColorAt(1.0, glow2)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(aura))
    painter.drawEllipse(QPointF(cx, cy), aura_r, aura_r)

    # ------------------------------------------------------------- shadow
    painter.save()
    painter.translate(cx, 181)
    painter.scale(1.0, 0.18)
    shadow = QRadialGradient(QPointF(0, 0), 46)
    shadow.setColorAt(0.0, QColor(0, 0, 0, 110))
    shadow.setColorAt(1.0, QColor(0, 0, 0, 0))
    painter.setBrush(QBrush(shadow))
    painter.drawEllipse(QPointF(0, 0), 46, 46)
    painter.restore()

    # ----------------------------------------------------------- particles
    for i in range(9):
        angle = phase * (0.5 + 0.09 * i) + i * 0.7
        radius = 70 + (i % 3) * 12 + math.sin(phase + i) * 3
        px = cx + math.cos(angle) * radius
        py = cy + math.sin(angle) * radius * 0.85
        dot = QColor(accent)
        dot.setAlpha(90 + int(60 * (0.5 + 0.5 * math.sin(phase * 2 + i))))
        painter.setBrush(QBrush(dot))
        painter.drawEllipse(QPointF(px, py), 1.7 + (i % 3) * 0.5, 1.7 + (i % 3) * 0.5)

    # --------------------------------------------------------- state ring
    if state in ("listening", "thinking", "speaking"):
        ring = QPen(QColor(accent.red(), accent.green(), accent.blue(),
                           120 if state != "thinking" else 190), 1.4)
        ring.setCapStyle(Qt.RoundCap)
        painter.setPen(ring)
        painter.setBrush(Qt.NoBrush)
        span = 70 if state == "thinking" else 300
        start = int(phase * 120) % 5760 if state == "thinking" else int(-40 + 40 * math.sin(phase * 2))
        painter.drawArc(QRectF(cx - 84, cy - 84, 168, 168), start * 16, span * 16)

    # -------------------------------------------------------------- body
    painter.save()
    painter.translate(cx, cy)
    painter.rotate(sway)

    body_w, body_h = 104.0, 122.0
    body_rect = QRectF(-body_w / 2, -body_h / 2, body_w, body_h)
    body = QPainterPath()
    body.addRoundedRect(body_rect, body_w / 2, body_w / 2)

    for dx in (-26, 26):
        pod = QPainterPath()
        pod.addRoundedRect(QRectF(dx - 15, body_h / 2 - 16, 30, 22), 10, 10)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(accent.red() // 3 + 20, accent.green() // 3 + 25,
                                accent.blue() // 3 + 60, 235))
        painter.drawPath(pod)

    body_fill = QLinearGradient(0, -body_h / 2, 0, body_h / 2)
    body_fill.setColorAt(0.0, QColor(226, 254, 255))
    body_fill.setColorAt(0.18, QColor(accent.red() // 2 + 90, accent.green() // 2 + 120,
                                      accent.blue() // 2 + 110))
    body_fill.setColorAt(0.62, QColor(56, 82, 168))
    body_fill.setColorAt(1.0, QColor(28, 32, 78))
    painter.setBrush(QBrush(body_fill))
    painter.setPen(QPen(QColor(255, 255, 255, 70), 1.4))
    painter.drawPath(body)

    painter.save()
    painter.setClipPath(body)
    hi = QRadialGradient(QPointF(-18, -body_h / 2 + 16), 44)
    hi.setColorAt(0.0, QColor(255, 255, 255, 95))
    hi.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(hi))
    painter.drawEllipse(QPointF(-18, -body_h / 2 + 16), 36, 28)
    bounce = QRadialGradient(QPointF(0, body_h / 2 - 6), 56)
    bounce.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 70))
    bounce.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
    painter.setBrush(QBrush(bounce))
    painter.drawEllipse(QPointF(0, body_h / 2 - 4), 56, 34)
    painter.restore()

    for dx in (-body_w / 2 - 4, body_w / 2 - 4):
        ear = QRectF(dx, -14, 8, 30)
        painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 190))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(ear, 4, 4)

    # ------------------------------------------------------------ antenna
    painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 200), 2.2))
    painter.drawLine(QPointF(0, -body_h / 2 + 2), QPointF(0, -body_h / 2 - 12))
    bulb_r = 4.2 + 1.4 * math.sin(phase * 3.2)
    bulb_glow = QRadialGradient(QPointF(0, -body_h / 2 - 14), bulb_r * 3)
    bulb_glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 200))
    bulb_glow.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
    painter.setBrush(QBrush(bulb_glow))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(QPointF(0, -body_h / 2 - 14), bulb_r * 3, bulb_r * 3)
    painter.setBrush(QColor(255, 255, 255, 235))
    painter.drawEllipse(QPointF(0, -body_h / 2 - 14), bulb_r, bulb_r)

    # ---------------------------------------------------------- face plate
    plate = QRectF(-40, -36, 80, 62)
    plate_grad = QLinearGradient(0, -36, 0, 26)
    plate_grad.setColorAt(0.0, QColor(6, 12, 26, 240))
    plate_grad.setColorAt(1.0, QColor(12, 24, 48, 240))
    painter.setBrush(QBrush(plate_grad))
    painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 110), 1.1))
    painter.drawRoundedRect(plate, 20, 20)

    # --------------------------------------------------------------- eyes
    eye_y = -8.0
    eye_open = max(0.06, 1.0 - blink)
    for dx in (-17.0, 17.0):
        look_x = 1.4 * math.sin(phase * 0.6)
        look_y = 0.9 * math.cos(phase * 0.45)
        eye_glow = QRadialGradient(QPointF(dx, eye_y), 15)
        eye_glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 150))
        eye_glow.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
        painter.setBrush(QBrush(eye_glow))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(dx, eye_y), 15, 15)

        eye = QRectF(dx - 6.4, eye_y - 9.6 * eye_open, 12.8, 19.2 * eye_open)
        painter.setBrush(QColor(235, 254, 255))
        painter.drawRoundedRect(eye, 6, 6)

        pupil = QRectF(dx - 3.0 + look_x, eye_y - 4.2 * eye_open + look_y, 6.0, 8.4 * eye_open)
        painter.setBrush(QColor(8, 20, 38))
        painter.drawRoundedRect(pupil, 3, 3)

        sparkle = QRectF(dx - 4.2 + look_x, eye_y - 6.0 * eye_open + look_y, 2.6, 2.6)
        painter.setBrush(QColor(255, 255, 255, 220))
        painter.drawEllipse(sparkle)

    # --------------------------------------------------------------- mouth
    mouth_y = 16.0
    if mouth > 0.04:
        h = 3.0 + mouth * 13.0
        w = 14.0 + mouth * 7.0
        painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 235))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(QRectF(-w / 2, mouth_y - h / 2, w, h), h / 2, h / 2)
    else:
        smile = QPainterPath()
        smile.moveTo(-8, mouth_y - 2)
        smile.quadTo(0, mouth_y + 6, 8, mouth_y - 2)
        pen = QPen(QColor(accent.red(), accent.green(), accent.blue(), 220), 2.2)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(smile)

    painter.restore()

    # ------------------------------------------------------- voice bars
    if state in ("listening", "speaking"):
        bars = 7
        width = 5.0
        gap = 3.0
        total = bars * width + (bars - 1) * gap
        painter.setPen(Qt.NoPen)
        for i in range(bars):
            amp = 0.25 + 0.75 * abs(math.sin(phase * 4.5 + i * 0.9))
            amp *= (0.35 + level)
            height = 3 + amp * 10
            x = cx - total / 2 + i * (width + gap)
            painter.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 200))
            painter.drawRoundedRect(QRectF(x, 188 - height / 2, width, height), 2.5, 2.5)

    painter.restore()
