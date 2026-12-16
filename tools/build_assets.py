"""Regenerate the icon, the README banner and the state strip.

Run from the repository root:  python tools/build_assets.py
Needs PySide6 and Pillow (both are already dependencies of the app).
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from PySide6.QtCore import QBuffer, QByteArray  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402

from hamo.ui.character import draw_character  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
DOCS = os.path.join(ROOT, "docs")

STATES = ["idle", "listening", "thinking", "speaking"]


def render(size: int, state: str = "idle", phase: float = 1.2,
           level: float = 0.55, mouth: float = 0.0) -> Image.Image:
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    draw_character(painter, float(size), state, phase, level, 0.0, mouth)
    painter.end()
    payload = QByteArray()
    buffer = QBuffer(payload)
    buffer.open(QBuffer.ReadWrite)
    image.save(buffer, "PNG")
    buffer.close()
    from io import BytesIO
    return Image.open(BytesIO(bytes(payload))).convert("RGBA")


def main() -> None:
    app = QGuiApplication(sys.argv)  # noqa: F841  (must outlive the painters)
    os.makedirs(ASSETS, exist_ok=True)
    os.makedirs(DOCS, exist_ok=True)

    big = render(1024)
    big.save(os.path.join(ASSETS, "icon.png"))
    render(512).save(os.path.join(ASSETS, "icon-512.png"))
    render(256).save(os.path.join(ASSETS, "icon.ico"),
                     sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                            (128, 128), (256, 256)])

    # state strip
    strip = Image.new("RGBA", (4 * 260, 260), (10, 14, 24, 255))
    for i, state in enumerate(STATES):
        art = render(260, state, 1.2, 0.55, 0.8 if state == "speaking" else 0.0)
        strip.alpha_composite(art, (i * 260, 0))
    strip.save(os.path.join(DOCS, "states.png"))

    # banner
    banner = Image.new("RGBA", (1280, 420), (7, 11, 20, 255))
    draw = ImageDraw.Draw(banner)
    for y in range(420):
        t = y / 420.0
        draw.line([(0, y), (1280, y)], fill=(int(7 + 12 * t), int(11 + 18 * t), int(20 + 34 * t), 255))
    art = render(360, "idle", 1.2)
    banner.alpha_composite(art, (70, 30))
    try:
        font_big = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 96)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
    except Exception:
        font_big = ImageFont.load_default()
        font_small = ImageFont.load_default()
    draw.text((470, 130), "HAMO", font=font_big, fill=(226, 254, 255, 255))
    draw.text((474, 245), "A voice assistant with a face, living on your desktop.",
              font=font_small, fill=(125, 211, 252, 255))
    banner.convert("RGB").save(os.path.join(DOCS, "banner.png"))
    print("assets written")


if __name__ == "__main__":
    main()
