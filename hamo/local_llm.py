"""Bundled local model: llama.cpp running a quantised GGUF on the user's PC.

This is what makes the app self-contained: no Ollama, no server, no terminal.
The model file is downloaded once on first run (see hamo/setup_models.py) and
then everything works offline.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path


class LocalModelError(RuntimeError):
    pass


class LocalModel:
    """Thin wrapper around llama_cpp.Llama with lazy loading."""

    _instance: "LocalModel | None" = None

    def __init__(self, cfg):
        self.cfg = cfg
        self._llm = None
        self._lock = threading.Lock()

    @classmethod
    def get(cls, cfg) -> "LocalModel":
        if cls._instance is None:
            cls._instance = cls(cfg)
        return cls._instance

    # ------------------------------------------------------------------
    @property
    def model_path(self) -> Path:
        from .setup_models import model_dir

        return model_dir() / str(self.cfg.get_path("llm.local.model_file",
                                                   "qwen2.5-3b-instruct-q4_k_m.gguf"))

    def is_ready(self) -> bool:
        try:
            return self.model_path.exists() and self.model_path.stat().st_size > 100_000_000
        except Exception:
            return False

    # ------------------------------------------------------------------
    def _load(self):
        if self._llm is not None:
            return self._llm
        try:
            from llama_cpp import Llama
        except Exception as exc:  # noqa: BLE001
            raise LocalModelError(f"llama.cpp مش متاح في النسخة دي ({exc})") from exc
        path = self.model_path
        if not path.exists():
            raise LocalModelError("موديل المخ لسه ما نزّلش")
        threads = int(self.cfg.get_path("llm.local.threads", 0) or 0) or (os.cpu_count() or 4)
        try:
            self._llm = Llama(
                model_path=str(path),
                n_ctx=int(self.cfg.get_path("llm.local.context", 4096)),
                n_threads=max(2, threads - 1),
                n_batch=256,
                verbose=False,
                chat_format=str(self.cfg.get_path("llm.local.chat_format", "") or None) or None,
            )
        except Exception as exc:  # noqa: BLE001
            raise LocalModelError(f"مقدرتش أحمل الموديل: {exc}") from exc
        return self._llm

    # ------------------------------------------------------------------
    def complete(self, messages: list[dict], temperature: float = 0.6) -> str:
        with self._lock:
            llm = self._load()
            try:
                result = llm.create_chat_completion(
                    messages=messages,
                    temperature=temperature,
                    max_tokens=int(self.cfg.get_path("llm.local.max_tokens", 512)),
                    top_p=0.9,
                )
            except Exception as exc:  # noqa: BLE001
                raise LocalModelError(f"الموديل وقع: {exc}") from exc
        try:
            return (result["choices"][0]["message"]["content"] or "").strip()
        except Exception:
            return ""
