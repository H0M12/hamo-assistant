"""Wires the character, the microphone, the model and the tools together."""
from __future__ import annotations

import ctypes
import ctypes.wintypes
import os
import re
import sys
import threading
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import tools
from .config import Config
from .llm import Brain, BrainError, health_check
from .speech.stt import Listener
from .speech.tts import Speaker
from .ui.avatar import AvatarWindow
from .ui.chat import ChatWindow
from .ui.character import draw_character

_AR_DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u0640]")


def normalise_arabic(text: str) -> str:
    text = _AR_DIACRITICS.sub("", text or "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        text = text.replace(a, b)
    return text.lower()


def character_icon(size: int = 256) -> QIcon:
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    draw_character(painter, float(size), "idle", 1.1, 0.0, 0.0, 0.0)
    painter.end()
    return QIcon(QPixmap.fromImage(image))


class _HotkeyFilter:
    """Windows global hotkey (Ctrl+Alt+H) that toggles listening."""

    def __init__(self, callback):
        self.callback = callback
        self.ok = False
        if os.name != "nt":
            return
        try:
            from PySide6.QtCore import QAbstractNativeEventFilter

            outer = self

            class _Filter(QAbstractNativeEventFilter):
                def nativeEventFilter(self, event_type, message):  # noqa: N802
                    if event_type == b"windows_generic_MSG":
                        msg = ctypes.wintypes.MSG.from_address(int(message))
                        if msg.message == 0x0312:
                            outer.callback()
                            return True, 0
                    return False, 0

            self._filter = _Filter()
            QApplication.instance().installNativeEventFilter(self._filter)
            MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
            self.ok = bool(ctypes.windll.user32.RegisterHotKey(
                None, 1, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x48))
        except Exception:
            self.ok = False


class Hamo(QObject):
    reply_ready = Signal(str)
    tool_used = Signal(str, str)
    heard_text = Signal(str)
    status_text = Signal(str)

    def __init__(self, app: QApplication, cfg: Config):
        super().__init__()
        self.app = app
        self.cfg = cfg
        self.brain = Brain(cfg, cfg.get_path("user_name", "Hamdi"))
        self._busy = False
        self._last_interaction = 0.0

        self.avatar = AvatarWindow(cfg)
        self.chat = ChatWindow()
        self.speaker = Speaker(cfg)
        self.listener = Listener(cfg)

        self.chat.submitted.connect(self.handle_text)
        self.chat.close_requested.connect(self.chat.hide)
        self.chat.mic_toggled.connect(self._toggle_listening)
        self.chat.developer_clicked.connect(self.open_developer_site)
        self.avatar.clicked.connect(self.chat.toggle)

        self.listener.transcript.connect(self._on_transcript)
        self.listener.level.connect(self.avatar.set_level)
        self.listener.status.connect(self._on_listener_status)
        self.listener.failed.connect(self._on_listener_failed)

        self.speaker.started.connect(self._on_speak_start)
        self.speaker.finished.connect(self._on_speak_end)
        self.speaker.failed.connect(lambda msg: self.chat.add_message("system", msg))

        self.reply_ready.connect(self._on_reply)
        self.tool_used.connect(lambda name, out: self.chat.add_message("tool", f"{name}: {out}"))
        self.heard_text.connect(lambda text: self.chat.add_message("user", text))
        self.status_text.connect(self.chat.set_status)

        self._build_tray()
        self._hotkey = _HotkeyFilter(self._hotkey_pressed)

    # ------------------------------------------------------------------
    def start(self) -> None:
        self.avatar.place_default()
        self.avatar.show()
        if not self.cfg.get_path("ui.start_hidden", False):
            self.chat.show_panel()
        self.chat.add_message(
            "system",
            "أهلاً يا {}! أنا هامو. اتكلم عادي وأنا أنفذ، أو اكتب في الشات.".format(
                self.cfg.get_path("user_name", "Hamdi")))
        self.listener.start()
        threading.Thread(target=self._startup_check, daemon=True).start()

    def _startup_check(self) -> None:
        ok, info = health_check(self.cfg)
        if ok:
            self.chat.add_message("system", f"الموديل شغال: {info}")
        else:
            self.chat.add_message(
                "system",
                "مفيش موديل شغال دلوقتي، فهشتغل بالأوامر الجاهزة بس. "
                "سطّب Ollama وشغّل الموديل عشان أفهم أي كلام.")

    # ------------------------------------------------------------------
    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(character_icon(64), self.app)
        self.tray.setToolTip("هامو")
        menu = QMenu()
        act_chat = QAction("افتح الشات", menu)
        act_chat.triggered.connect(self.chat.toggle)
        menu.addAction(act_chat)
        act_listen = QAction("اسمعني دلوقتي", menu)
        act_listen.triggered.connect(self._hotkey_pressed)
        menu.addAction(act_listen)
        act_dev = QAction("تواصل مع المطور", menu)
        act_dev.triggered.connect(self.open_developer_site)
        menu.addAction(act_dev)
        act_settings = QAction("ملف الإعدادات", menu)
        act_settings.triggered.connect(self.open_settings)
        menu.addAction(act_settings)
        menu.addSeparator()
        act_quit = QAction("خروج", menu)
        act_quit.triggered.connect(self.quit)
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.show()
        self.avatar.menu_requested.connect(self.open_settings)

    def open_developer_site(self) -> None:
        url = str(self.cfg.get_path("ui.developer_url", "https://h0m12.github.io"))
        if tools.run("open_url", {"url": url}).startswith("فتحت"):
            self.chat.add_message("system", f"فتحت موقع المطور: {url}")
        else:
            self.chat.add_message("system", f"موقع المطور: {url}")

    def open_settings(self) -> None:
        path = str(self.cfg.path)
        try:
            if os.name == "nt":
                os.startfile(path)  # type: ignore[attr-defined]
            else:
                os.system(f'xdg-open "{path}"')
        except Exception:
            pass
        self.chat.add_message("system", f"ملف الإعدادات: {path}")

    # ------------------------------------------------------------------
    def _toggle_listening(self, on: bool) -> None:
        if on:
            self.listener.resume()
        else:
            self.listener.pause()

    def _hotkey_pressed(self) -> None:
        if self.listener.isRunning() and self.listener._paused:
            self.listener.resume()
            self.chat.add_message("system", "شغلت السماع.")
        else:
            self.chat.add_message("system", "كلمني، أنا سامع.")

    # ------------------------------------------------------------------
    def _on_listener_status(self, text: str) -> None:
        self.status_text.emit(text)

    def _on_listener_failed(self, text: str) -> None:
        self.chat.add_message("system", text)

    def _on_speak_start(self, _text: str) -> None:
        self.avatar.set_state("speaking")
        self.chat.set_status("بتكلم…")
        self.listener.pause()

    def _on_speak_end(self) -> None:
        self.avatar.set_state("idle")
        self.chat.set_status("جاهز")
        QTimer.singleShot(350, self.listener.resume)

    # ------------------------------------------------------------------
    def _on_transcript(self, text: str) -> None:
        now = time.time()
        wake_words = [normalise_arabic(w) for w in self.cfg.get_path("wake.words", [])]
        low = normalise_arabic(text)
        addressed = any(w and w in low for w in wake_words)
        window = float(self.cfg.get_path("wake.followup_window_s", 45))
        in_conversation = (now - self._last_interaction) < window

        if not (addressed or in_conversation):
            return
        for w in wake_words:
            low = low.replace(w, " ")
        cleaned = low.strip(" ،,.؟?!") if addressed else text.strip()
        if not cleaned:
            return
        self.heard_text.emit(cleaned)
        self._last_interaction = now
        self.handle_text(cleaned)

    # ------------------------------------------------------------------
    def handle_text(self, text: str) -> None:
        text = (text or "").strip()
        if not text or self._busy:
            return
        self._busy = True
        self._last_interaction = time.time()
        self.avatar.set_state("thinking")
        self.chat.set_status("بفكر…")
        threading.Thread(target=self._think, args=(text,), daemon=True).start()

    def _think(self, text: str) -> None:
        reply = ""
        try:
            reply = self.brain.ask(text, on_tool=self._on_tool)
        except BrainError as exc:
            intent = tools.builtin_intent(text)
            if intent:
                outcome = tools.run(intent[0], intent[1])
                reply = outcome
            else:
                reply = ("مش قادر أوصل للموديل دلوقتي، فالأوامر الجاهزة بس شغالة. "
                         "لو تحب أشرحلك إزاي تشغل الموديل قولي.")
                self.chat.add_message("system", str(exc))
        except Exception as exc:  # noqa: BLE001
            reply = "حصلت مشكلة عندي، جرب تاني."
            self.chat.add_message("system", f"خطأ: {exc}")
        self._busy = False
        self.reply_ready.emit(reply or "تم.")

    def _on_tool(self, name: str, args: dict, outcome: str) -> None:
        self.tool_used.emit(name, outcome)

    def _on_reply(self, reply: str) -> None:
        self.chat.add_message("assistant", reply)
        self.avatar.set_state("speaking")
        self.speaker.say(reply)

    # ------------------------------------------------------------------
    def quit(self) -> None:
        try:
            self.listener.stop()
            self.listener.wait(800)
        except Exception:
            pass
        self.speaker.stop()
        self.speaker.cleanup()
        self.tray.hide()
        self.app.quit()
