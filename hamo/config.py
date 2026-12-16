"""Configuration for Hamo.

Everything the app needs is kept in one JSON file so the user can open it in
Notepad and change the model, the voice or the wake word without touching code.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

APP_NAME = "Hamo"

DEFAULTS: dict = {
    "user_name": "Hamdi",
    "language": "ar",
    "llm": {
        "provider": "local",
        "base_url": "http://localhost:11434",
        "model": "qwen2.5:7b-instruct",
        "api_key": "",
        "temperature": 0.6,
        "timeout": 120,
        "max_tool_rounds": 4,
        "local": {
            "model_url": "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf",
            "model_file": "qwen2.5-3b-instruct-q4_k_m.gguf",
            "context": 4096,
            "max_tokens": 512,
            "threads": 0,
            "chat_format": "",
        },
    },
    "stt": {
        "model": "small",
        "device": "auto",
        "compute_type": "int8",
        "language": "ar",
        "beam_size": 5,
    },
    "tts": {
        "engine": "edge",
        "voice": "ar-EG-SalmaNeural",
        "rate": "-6%",
        "pitch": "-2Hz",
        "volume": "+0%",
    },
    "audio": {
        "input_device": None,
        "sample_rate": 16000,
        "vad_multiplier": 3.0,
        "silence_ms": 800,
        "min_speech_ms": 350,
        "max_utterance_s": 20,
    },
    "wake": {
        "always_listening": True,
        "words": ["هامو", "hamo", "هيمو", "يا هامو", "يا هيمو"],
        "followup_window_s": 45,
    },
    "permissions": {
        "allow_shutdown": False,
        "allow_close_app": True,
        "allow_typing": True,
    },
    "ui": {
        "always_on_top": True,
        "opacity": 1.0,
        "scale": 1.0,
        "accent": "#22d3ee",
        "start_hidden": False,
        "developer_url": "https://h0m12.github.io",
        "pos": None,
    },
}


def data_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


class Config(dict):
    """Dict-like config backed by a JSON file."""

    def __init__(self, path: str | os.PathLike | None = None):
        super().__init__(copy.deepcopy(DEFAULTS))
        self.path = Path(path) if path else data_dir() / "config.json"
        self.load()

    def load(self) -> None:
        try:
            if self.path.exists():
                raw = json.loads(self.path.read_text("utf-8"))
                self.update(_merge(DEFAULTS, raw))
        except Exception:
            pass

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self, indent=2, ensure_ascii=False), "utf-8")
        except Exception:
            pass

    def get_path(self, dotted: str, default=None):
        node = self
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set_path(self, dotted: str, value) -> None:
        parts = dotted.split(".")
        node = self
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
