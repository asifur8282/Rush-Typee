"""Data models for Auto Typer, Auto Talker, and Auto Keyboard."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
import uuid


CASE_MODES = ("as_is", "upper", "sentence", "lower")
CASE_MODE_LABELS = {
    "as_is": "Type As it Is",
    "upper": "Type All Capital",
    "sentence": "Type Sentence Case",
    "lower": "Type Lower Case",
}


def _new_id() -> str:
    return uuid.uuid4().hex[:10]


@dataclass
class AutoTyperRecord:
    id: str = field(default_factory=_new_id)
    shortcut_key: str = ""
    comment: str = ""
    text: str = ""
    use_clipboard: bool = False
    delay_ms: int = 20
    case_mode: str = "as_is"
    no_special_keys: bool = False
    repeat_count: int = 1
    repeat_delay_ms: int = 50
    newline_as_shift_enter: bool = False

    def info_summary(self) -> str:
        parts = [f"{self.delay_ms} Ms Per Character"]
        if self.repeat_count == 0:
            parts.append("Repeat: Infinite")
        elif self.repeat_count > 1:
            parts.append(f"Repeat: {self.repeat_count}x")
        if self.use_clipboard:
            parts.append("Clipboard")
        if self.case_mode != "as_is":
            parts.append(CASE_MODE_LABELS.get(self.case_mode, self.case_mode))
        if self.no_special_keys:
            parts.append("Plain Text")
        return " | ".join(parts)

    def preview_text(self, limit: int = 60) -> str:
        if self.use_clipboard:
            return "[Clipboard Text]"
        single_line = self.text.replace("\r\n", " ").replace("\n", " ")
        if len(single_line) > limit:
            return single_line[: limit - 3] + "..."
        return single_line

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoTyperRecord":
        case_mode = data.get("case_mode", "as_is")
        if case_mode not in CASE_MODES:
            case_mode = "as_is"
        return cls(
            id=str(data.get("id") or _new_id()),
            shortcut_key=str(data.get("shortcut_key", "")),
            comment=str(data.get("comment", "")),
            text=str(data.get("text", "")),
            use_clipboard=bool(data.get("use_clipboard", False)),
            delay_ms=max(0, int(data.get("delay_ms", 20))),
            case_mode=case_mode,
            no_special_keys=bool(data.get("no_special_keys", False)),
            repeat_count=max(0, int(data.get("repeat_count", 1))),
            repeat_delay_ms=max(0, int(data.get("repeat_delay_ms", 50))),
            newline_as_shift_enter=bool(data.get("newline_as_shift_enter", False)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


REPLIE_MATCH_MODES = ("contains", "exact", "regex", "any")


@dataclass
class AutoReplierRule:
    id: str = field(default_factory=_new_id)
    keyword: str = ""
    match_mode: str = "contains"
    reply_text: str = ""
    enter_after: bool = True
    cooldown_sec: int = 30
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoReplierRule":
        mode = str(data.get("match_mode", "contains"))
        if mode not in REPLIE_MATCH_MODES:
            mode = "contains"
        return cls(
            id=str(data.get("id") or _new_id()),
            keyword=str(data.get("keyword", "")),
            match_mode=mode,
            reply_text=str(data.get("reply_text", "")),
            enter_after=bool(data.get("enter_after", True)),
            cooldown_sec=max(0, int(data.get("cooldown_sec", 30))),
            enabled=bool(data.get("enabled", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AutoReplierConfig:
    rules: list[AutoReplierRule] = field(default_factory=list)
    watch_region: list[int] | None = None
    poll_interval_ms: int = 1500
    delay_ms: int = 10
    hotkey: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoReplierConfig":
        raw_rules = data.get("rules", [])
        rules = [AutoReplierRule.from_dict(r) for r in raw_rules if isinstance(r, dict)]
        region = data.get("watch_region")
        valid_region: list[int] | None = None
        if isinstance(region, list) and len(region) == 4:
            try:
                valid_region = [int(v) for v in region]
            except (TypeError, ValueError):
                valid_region = None
        return cls(
            rules=rules,
            watch_region=valid_region,
            poll_interval_ms=max(300, int(data.get("poll_interval_ms", 1500))),
            delay_ms=max(0, int(data.get("delay_ms", 10))),
            hotkey=str(data.get("hotkey", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "rules": [r.to_dict() for r in self.rules],
            "watch_region": self.watch_region,
            "poll_interval_ms": self.poll_interval_ms,
            "delay_ms": self.delay_ms,
            "hotkey": self.hotkey,
        }


@dataclass
class AutoTalkerMessage:
    id: str = field(default_factory=_new_id)
    message: str = ""
    delay_ms: int = 1000
    enter_before: bool = False
    enter_after: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoTalkerMessage":
        return cls(
            id=str(data.get("id") or _new_id()),
            message=str(data.get("message", "")),
            delay_ms=max(0, int(data.get("delay_ms", 1000))),
            enter_before=bool(data.get("enter_before", False)),
            enter_after=bool(data.get("enter_after", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


REPLIE_MATCH_MODES = ("contains", "exact", "regex", "any")


@dataclass
class AutoReplierRule:
    id: str = field(default_factory=_new_id)
    keyword: str = ""
    match_mode: str = "contains"
    reply_text: str = ""
    enter_after: bool = True
    cooldown_sec: int = 30
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoReplierRule":
        mode = str(data.get("match_mode", "contains"))
        if mode not in REPLIE_MATCH_MODES:
            mode = "contains"
        return cls(
            id=str(data.get("id") or _new_id()),
            keyword=str(data.get("keyword", "")),
            match_mode=mode,
            reply_text=str(data.get("reply_text", "")),
            enter_after=bool(data.get("enter_after", True)),
            cooldown_sec=max(0, int(data.get("cooldown_sec", 30))),
            enabled=bool(data.get("enabled", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AutoReplierConfig:
    rules: list[AutoReplierRule] = field(default_factory=list)
    watch_region: list[int] | None = None
    poll_interval_ms: int = 1500
    delay_ms: int = 10
    hotkey: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoReplierConfig":
        raw_rules = data.get("rules", [])
        rules = [AutoReplierRule.from_dict(r) for r in raw_rules if isinstance(r, dict)]
        region = data.get("watch_region")
        valid_region: list[int] | None = None
        if isinstance(region, list) and len(region) == 4:
            try:
                valid_region = [int(v) for v in region]
            except (TypeError, ValueError):
                valid_region = None
        return cls(
            rules=rules,
            watch_region=valid_region,
            poll_interval_ms=max(300, int(data.get("poll_interval_ms", 1500))),
            delay_ms=max(0, int(data.get("delay_ms", 10))),
            hotkey=str(data.get("hotkey", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "rules": [r.to_dict() for r in self.rules],
            "watch_region": self.watch_region,
            "poll_interval_ms": self.poll_interval_ms,
            "delay_ms": self.delay_ms,
            "hotkey": self.hotkey,
        }


@dataclass
class AutoTalkerConfig:
    messages: list[AutoTalkerMessage] = field(default_factory=list)
    random_order: bool = False
    hotkey: str = ""
    repeat_count: int = 5

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoTalkerConfig":
        raw_msgs = data.get("messages", [])
        messages = [AutoTalkerMessage.from_dict(m) for m in raw_msgs if isinstance(m, dict)]
        return cls(
            messages=messages,
            random_order=bool(data.get("random_order", False)),
            hotkey=str(data.get("hotkey", "")),
            repeat_count=max(0, int(data.get("repeat_count", 5))),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "messages": [m.to_dict() for m in self.messages],
            "random_order": self.random_order,
            "hotkey": self.hotkey,
            "repeat_count": self.repeat_count,
        }


@dataclass
class AutoKeyboardConfig:
    modifier: str = "None"
    target_key: str = "a"
    hotkey: str = "F6"
    delay_minutes: int = 0
    delay_seconds: int = 0
    delay_ms: int = 10
    random_delay_enabled: bool = False
    random_delay_min_ms: int = 0
    random_delay_max_ms: int = 50
    repeat_count: int = 10
    hold_key: bool = False

    def total_delay_ms(self) -> int:
        return (
            max(0, self.delay_minutes) * 60000
            + max(0, self.delay_seconds) * 1000
            + max(0, self.delay_ms)
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoKeyboardConfig":
        return cls(
            modifier=str(data.get("modifier", "None")),
            target_key=str(data.get("target_key", "a")),
            hotkey=str(data.get("hotkey", "F6")),
            delay_minutes=max(0, int(data.get("delay_minutes", 0))),
            delay_seconds=max(0, int(data.get("delay_seconds", 0))),
            delay_ms=max(0, int(data.get("delay_ms", 10))),
            random_delay_enabled=bool(data.get("random_delay_enabled", False)),
            random_delay_min_ms=max(0, int(data.get("random_delay_min_ms", 0))),
            random_delay_max_ms=max(0, int(data.get("random_delay_max_ms", 50))),
            repeat_count=max(0, int(data.get("repeat_count", 10))),
            hold_key=bool(data.get("hold_key", False)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


REPLIE_MATCH_MODES = ("contains", "exact", "regex", "any")


@dataclass
class AutoReplierRule:
    id: str = field(default_factory=_new_id)
    keyword: str = ""
    match_mode: str = "contains"
    reply_text: str = ""
    enter_after: bool = True
    cooldown_sec: int = 30
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoReplierRule":
        mode = str(data.get("match_mode", "contains"))
        if mode not in REPLIE_MATCH_MODES:
            mode = "contains"
        return cls(
            id=str(data.get("id") or _new_id()),
            keyword=str(data.get("keyword", "")),
            match_mode=mode,
            reply_text=str(data.get("reply_text", "")),
            enter_after=bool(data.get("enter_after", True)),
            cooldown_sec=max(0, int(data.get("cooldown_sec", 30))),
            enabled=bool(data.get("enabled", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AutoReplierConfig:
    rules: list[AutoReplierRule] = field(default_factory=list)
    watch_region: list[int] | None = None
    poll_interval_ms: int = 1500
    delay_ms: int = 10
    hotkey: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutoReplierConfig":
        raw_rules = data.get("rules", [])
        rules = [AutoReplierRule.from_dict(r) for r in raw_rules if isinstance(r, dict)]
        region = data.get("watch_region")
        valid_region: list[int] | None = None
        if isinstance(region, list) and len(region) == 4:
            try:
                valid_region = [int(v) for v in region]
            except (TypeError, ValueError):
                valid_region = None
        return cls(
            rules=rules,
            watch_region=valid_region,
            poll_interval_ms=max(300, int(data.get("poll_interval_ms", 1500))),
            delay_ms=max(0, int(data.get("delay_ms", 10))),
            hotkey=str(data.get("hotkey", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "rules": [r.to_dict() for r in self.rules],
            "watch_region": self.watch_region,
            "poll_interval_ms": self.poll_interval_ms,
            "delay_ms": self.delay_ms,
            "hotkey": self.hotkey,
        }
