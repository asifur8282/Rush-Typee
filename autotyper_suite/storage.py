"""JSON persistence layer for Rush Typee in %AppData%\\RushTypee."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .models import (
    AutoKeyboardConfig,
    AutoReplierConfig,
    AutoTalkerConfig,
    AutoTyperRecord,
)


def default_data_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "RushTypee"
    return Path.home() / ".config" / "RushTypee"


class SuiteStorage:
    """Manages reading and writing JSON config files for all three modules."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = Path(base_dir) if base_dir is not None else default_data_dir()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.typer_path = self.base_dir / "auto_typer.json"
        self.talker_path = self.base_dir / "auto_talker.json"
        self.keyboard_path = self.base_dir / "auto_keyboard.json"
        self.replier_path = self.base_dir / "auto_replier.json"

    def _read_json(self, path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default

    def _write_json(self, path: Path, payload: Any) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp_path.replace(path)

    def load_typer_records(self) -> list[AutoTyperRecord]:
        data = self._read_json(self.typer_path, [])
        if not isinstance(data, list):
            return []
        return [AutoTyperRecord.from_dict(item) for item in data if isinstance(item, dict)]

    def save_typer_records(self, records: list[AutoTyperRecord]) -> None:
        self._write_json(self.typer_path, [r.to_dict() for r in records])

    def load_talker_config(self) -> AutoTalkerConfig:
        data = self._read_json(self.talker_path, {})
        if not isinstance(data, dict):
            return AutoTalkerConfig()
        return AutoTalkerConfig.from_dict(data)

    def save_talker_config(self, config: AutoTalkerConfig) -> None:
        self._write_json(self.talker_path, config.to_dict())

    def export_talker_list(self, path: Path, config: AutoTalkerConfig) -> None:
        Path(path).write_text(
            json.dumps(config.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def import_talker_list(self, path: Path) -> AutoTalkerConfig:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(data, list):
            return AutoTalkerConfig.from_dict({"messages": data})
        if isinstance(data, dict):
            return AutoTalkerConfig.from_dict(data)
        raise ValueError("Invalid Auto Talker list JSON format.")

    def load_keyboard_config(self) -> AutoKeyboardConfig:
        data = self._read_json(self.keyboard_path, {})
        if not isinstance(data, dict):
            return AutoKeyboardConfig()
        return AutoKeyboardConfig.from_dict(data)

    def save_keyboard_config(self, config: AutoKeyboardConfig) -> None:
        self._write_json(self.keyboard_path, config.to_dict())

    def load_replier_config(self) -> AutoReplierConfig:
        data = self._read_json(self.replier_path, {})
        if not isinstance(data, dict):
            return AutoReplierConfig()
        return AutoReplierConfig.from_dict(data)

    def save_replier_config(self, config: AutoReplierConfig) -> None:
        self._write_json(self.replier_path, config.to_dict())
