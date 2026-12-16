"""Frozen-app entry point (PyInstaller looks for this file)."""
from hamo.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
