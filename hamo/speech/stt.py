"""Microphone capture + speech to text.

Whisper (via faster-whisper) runs locally on the machine, so nothing the user
says leaves the computer. Voice activity detection is a simple adaptive RMS
gate, which keeps the CPU quiet while he is not talking.
"""
from __future__ import annotations

import collections
import queue

import numpy as np
from PySide6.QtCore import QThread, Signal

BLOCK_S = 0.03  # 30 ms frames


class Listener(QThread):
    transcript = Signal(str)
    level = Signal(float)
    status = Signal(str)
    failed = Signal(str)

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._running = True
        self._paused = False
        self._model = None
        self._sample_rate = int(cfg.get_path("audio.sample_rate", 16000))

    # ------------------------------------------------------------------
    def stop(self) -> None:
        self._running = False

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    # ------------------------------------------------------------------
    def _load_model(self) -> None:
        self.status.emit("بجهّز موديل الكلام…")
        from faster_whisper import WhisperModel

        name = str(self.cfg.get_path("stt.model", "small"))
        device = str(self.cfg.get_path("stt.device", "auto"))
        compute = str(self.cfg.get_path("stt.compute_type", "int8"))
        attempts = [(device, compute)]
        if device == "auto":
            attempts = [("auto", compute), ("cpu", "int8")]
        last = None
        for dev, comp in attempts:
            try:
                self._model = WhisperModel(name, device=dev, compute_type=comp)
                self.status.emit("جاهز أسمع.")
                return
            except Exception as exc:  # noqa: BLE001
                last = exc
        raise RuntimeError(f"مقدرتش أحمل موديل الكلام: {last}")

    # ------------------------------------------------------------------
    def _transcribe(self, audio: np.ndarray) -> str:
        if self._model is None:
            return ""
        lang = str(self.cfg.get_path("stt.language", "ar")) or None
        try:
            segments, _info = self._model.transcribe(
                audio,
                language=lang,
                beam_size=int(self.cfg.get_path("stt.beam_size", 5)),
                vad_filter=True,
                condition_on_previous_text=False,
            )
            return " ".join(seg.text.strip() for seg in segments).strip()
        except Exception:
            return ""

    # ------------------------------------------------------------------
    def run(self) -> None:  # noqa: C901
        try:
            import sounddevice as sd
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"مش لاقي مكتبة المايك ({exc}).")
            return
        try:
            self._load_model()
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
            return

        audio_q: "queue.Queue[np.ndarray]" = queue.Queue()
        block = int(self._sample_rate * BLOCK_S)

        def callback(indata, frames, time_info, status):  # noqa: ANN001
            audio_q.put(indata.copy())

        mult = float(self.cfg.get_path("audio.vad_multiplier", 3.0))
        silence_needed = int(float(self.cfg.get_path("audio.silence_ms", 800)) / (BLOCK_S * 1000))
        min_speech = int(float(self.cfg.get_path("audio.min_speech_ms", 350)) / (BLOCK_S * 1000))
        max_blocks = int(float(self.cfg.get_path("audio.max_utterance_s", 20)) / BLOCK_S)

        device = self.cfg.get_path("audio.input_device", None)
        try:
            stream = sd.InputStream(samplerate=self._sample_rate, channels=1,
                                    dtype="float32", blocksize=block,
                                    device=device, callback=callback)
            stream.start()
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"المايك مش شغال: {exc}")
            return

        noise = 0.01
        pre_roll: collections.deque = collections.deque(maxlen=8)
        buffer: list = []
        speaking = False
        hot_blocks = 0
        silence_blocks = 0

        self.status.emit("جاهز أسمع.")
        try:
            while self._running:
                try:
                    chunk = audio_q.get(timeout=0.4)
                except queue.Empty:
                    continue
                if self._paused:
                    while not audio_q.empty():
                        audio_q.get()
                    continue

                rms = float(np.sqrt(np.mean(np.square(chunk)) + 1e-12))
                self.level.emit(min(1.0, rms * 12.0))
                threshold = max(0.010, noise * mult)

                if not speaking:
                    if rms < threshold:
                        noise = 0.97 * noise + 0.03 * rms
                    pre_roll.append(chunk)
                    if rms > threshold:
                        hot_blocks += 1
                        if hot_blocks >= 2:
                            speaking = True
                            silence_blocks = 0
                            buffer = list(pre_roll)
                    else:
                        hot_blocks = 0
                    continue

                buffer.append(chunk)
                silence_blocks = silence_blocks + 1 if rms < threshold * 0.85 else 0
                too_long = len(buffer) > max_blocks
                if silence_blocks < silence_needed and not too_long:
                    continue

                speaking = False
                hot_blocks = 0
                if len(buffer) < min_speech:
                    buffer = []
                    pre_roll.clear()
                    continue

                audio = np.concatenate(buffer).flatten()
                buffer = []
                pre_roll.clear()
                self.status.emit("بسمعك…")
                text = self._transcribe(audio)
                while not audio_q.empty():
                    try:
                        audio_q.get_nowait()
                    except queue.Empty:
                        break
                if text:
                    self.transcript.emit(text)
                self.status.emit("جاهز أسمع.")
        finally:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
