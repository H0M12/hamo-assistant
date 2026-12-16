"""First-run setup: fetch the model files the app needs, with progress.

Nothing here requires a terminal. The user double-clicks Hamo.exe, sees a small
progress window, and afterwards everything runs offline.
"""
from __future__ import annotations

import os
import shutil
import threading
import time
import urllib.request
from pathlib import Path


def model_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
    path = Path(base) / "Hamo" / "models"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _download(url: str, target: Path, on_progress=None) -> None:
    """Download with resume support; writes to .part first."""
    part = target.with_suffix(target.suffix + ".part")
    have = part.stat().st_size if part.exists() else 0
    request = urllib.request.Request(url, headers={"User-Agent": "Hamo/1.0"})
    if have:
        request.add_header("Range", f"bytes={have}-")
    with urllib.request.urlopen(request, timeout=60) as response:
        total = int(response.headers.get("Content-Length", 0)) + have
        mode = "ab" if have and response.status == 206 else "wb"
        if mode == "wb":
            have = 0
        with open(part, mode) as handle:
            downloaded = have
            last = 0.0
            while True:
                chunk = response.read(1024 * 256)
                if not chunk:
                    break
                handle.write(chunk)
                downloaded += len(chunk)
                now = time.time()
                if on_progress and now - last > 0.4:
                    last = now
                    on_progress(downloaded, total or downloaded)
    shutil.move(str(part), str(target))


def whisper_cache_present(model_name: str) -> bool:
    base = Path.home() / ".cache" / "huggingface" / "hub"
    if not base.exists():
        return False
    for child in base.iterdir():
        if model_name.replace("-", "").lower() in child.name.replace("-", "").lower():
            return any(child.rglob("model.bin"))
    return False


class SetupTask:
    """Runs the downloads on a worker thread and reports progress."""

    def __init__(self, cfg, on_progress, on_done, on_error):
        self.cfg = cfg
        self.on_progress = on_progress
        self.on_done = on_done
        self.on_error = on_error
        self._thread = None

    def needed(self) -> list:
        items = []
        if str(self.cfg.get_path("llm.provider", "local")).lower() == "local":
            brain = model_dir() / str(self.cfg.get_path("llm.local.model_file",
                                                        "qwen2.5-3b-instruct-q4_k_m.gguf"))
            if not (brain.exists() and brain.stat().st_size > 100_000_000):
                items.append("brain")
        if not whisper_cache_present(str(self.cfg.get_path("stt.model", "small"))):
            items.append("speech")
        return items

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            jobs = self.needed()
            if "speech" in jobs:
                self.on_progress("بنزّل موديل الكلام…", 0, 0)
                try:
                    from faster_whisper import WhisperModel

                    WhisperModel(str(self.cfg.get_path("stt.model", "small")),
                                 device="cpu", compute_type="int8")
                except Exception:
                    pass
            if "brain" in jobs:
                url = str(self.cfg.get_path("llm.local.model_url", ""))
                target = model_dir() / str(self.cfg.get_path("llm.local.model_file", ""))
                if url:
                    self.on_progress("بنزّل موديل المخ…", 0, 0)
                    _download(url, target,
                              lambda done, total: self.on_progress(
                                  "بنزّل موديل المخ…", done, total))
            self.on_done()
        except Exception as exc:  # noqa: BLE001
            self.on_error(str(exc))
