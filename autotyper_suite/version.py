"""Application version and resource path helpers."""

from __future__ import annotations

from pathlib import Path
import sys


APP_NAME = "Rush Typee"
APP_VERSION = "1.1.0"
GITHUB_REPO = "asifur8282/Rush-Typee"


def resource_path(relative_path: str) -> Path:
    """Resolve resource path both in source checkout and PyInstaller --onefile bundle."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative_path
    return Path(__file__).resolve().parent.parent / relative_path
