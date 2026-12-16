"""Text to speech.

Default engine is Microsoft Edge's neural voices (edge-tts): free, no API key,
and the Egyptian Arabic voices sound natural. If there is no internet the app
falls back to the Windows SAPI voice through pyttsx3.
"""
from __future__ import annotations

import asyncio
import os
import re
import tempfile
import threading

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

_EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\u2190-\u21FF]+"
)


def clean_for_speech(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text or "", flags=re.S)
    text = re.sub(r"[*_`#>|]", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = _EMOJI.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


class Speaker(QObject):
    started = Signal(str)
    finished = Signal()
    failed = Signal(str)

    _synthesised = Signal(str, str)  # (path, text)

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._player = QMediaPlayer(self)
        self._output = QAudioOutput(self)
        self._output.setVolume(1.0)
        self._player.setAudioOutput(self._output)
        self._player.mediaStatusChanged.connect(self._on_status)
        self._player.errorOccurred.connect(self._on_error)
        self._synthesised.connect(self._play)
        self._temp_files: list[str] = []
        self._speaking = False

    # ------------------------------------------------------------------
    @property
    def is_speaking(self) -> bool:
        return self._speaking

    def stop(self) -> None:
        self._player.stop()
        self._speaking = False

    # ------------------------------------------------------------------
    def say(self, text: str) -> None:
        spoken = clean_for_speech(text)
        if not spoken:
            return
        engine = str(self.cfg.get_path("tts.engine", "edge")).lower()
        if engine == "edge":
            threading.Thread(target=self._edge_worker, args=(spoken,), daemon=True).start()
        else:
            threading.Thread(target=self._sapi_worker, args=(spoken,), daemon=True).start()

    # ------------------------------------------------------------------
    def _edge_worker(self, text: str) -> None:
        try:
            import edge_tts

            voice = str(self.cfg.get_path("tts.voice", "ar-EG-SalmaNeural"))
            rate = str(self.cfg.get_path("tts.rate", "-6%"))
            pitch = str(self.cfg.get_path("tts.pitch", "-2Hz"))
            volume = str(self.cfg.get_path("tts.volume", "+0%"))
            handle, path = tempfile.mkstemp(prefix="hamo_", suffix=".mp3")
            os.close(handle)

            async def run() -> None:
                communicate = edge_tts.Communicate(text, voice, rate=rate,
                                                   volume=volume, pitch=pitch)
                await communicate.save(path)

            asyncio.run(run())
            if os.path.getsize(path) < 512:
                raise RuntimeError("empty audio")
            self._temp_files.append(path)
            self._synthesised.emit(path, text)
        except Exception:
            self._sapi_worker(text)

    def _sapi_worker(self, text: str) -> None:
        try:
            import pyttsx3

            engine = pyttsx3.init()
            engine.setProperty("rate", 175)
            self._speaking = True
            self.started.emit(text)
            engine.say(text)
            engine.runAndWait()
            self._speaking = False
            self.finished.emit()
        except Exception as exc:  # noqa: BLE001
            self._speaking = False
            self.failed.emit(f"الصوت مش شغال: {exc}")

    # ------------------------------------------------------------------
    def _play(self, path: str, text: str) -> None:
        self._speaking = True
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()
        self.started.emit(text)

    def _on_status(self, status) -> None:
        if status in (QMediaPlayer.MediaStatus.EndOfMedia,
                      QMediaPlayer.MediaStatus.InvalidMedia):
            self._speaking = False
            self.finished.emit()

    def _on_error(self, *_args) -> None:
        self._speaking = False
        self.failed.emit("مقدرتش أشغّل الصوت.")

    def cleanup(self) -> None:
        for path in self._temp_files:
            try:
                os.remove(path)
            except Exception:
                pass
        self._temp_files.clear()
