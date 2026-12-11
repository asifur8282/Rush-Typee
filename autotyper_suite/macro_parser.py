"""Macro tokenizer, special key mapping, and casing transformer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union


VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12  # Alt
VK_LWIN = 0x5B

MODIFIER_PREFIXES = {
    "+": VK_SHIFT,
    "^": VK_CONTROL,
    "%": VK_MENU,
}

SPECIAL_KEY_VKS: dict[str, int] = {
    "BACKSPACE": 0x08,
    "BS": 0x08,
    "BKSP": 0x08,
    "BREAK": 0x03,
    "CAPSLOCK": 0x14,
    "DELETE": 0x2E,
    "DEL": 0x2E,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
    "UP": 0x26,
    "END": 0x23,
    "HOME": 0x24,
    "PGDN": 0x22,
    "PGUP": 0x21,
    "PRTSC": 0x2C,
    "TAB": 0x09,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "SPACE": 0x20,
    "SPACEBAR": 0x20,
    **{f"F{i}": 0x6F + i for i in range(1, 17)},
}

ESCAPED_LITERALS: dict[str, str] = {
    "+": "+",
    "%": "%",
    "^": "^",
    "~": "~",
    "{": "{",
    "}": "}",
}

SPECIAL_KEYS_REFERENCE: list[tuple[str, str]] = [
    ("Backspace", "{BACKSPACE}, {BS}, {BKSP}"),
    ("Break", "{BREAK}"),
    ("Caps Lock", "{CAPSLOCK}"),
    ("Delete", "{DELETE}, {DEL}"),
    ("Down / Left / Right / Up", "{DOWN}, {LEFT}, {RIGHT}, {UP}"),
    ("End / Home", "{END}, {HOME}"),
    ("Page Down / Page Up", "{PGDN}, {PGUP}"),
    ("Print Screen", "{PRTSC}"),
    ("Tab", "{TAB}"),
    ("Escape", "{ESC}"),
    ("Enter", "{ENTER} or ~"),
    ("Function Keys", "{F1} through {F16}"),
    ("Context Menu", "+{F10}"),
    ("Modifiers", "+ (Shift), ^ (Ctrl), % (Alt), %(...) (Grouped Alt)"),
    ("Escaped Literals", "{+}, {%}, {^}, {~}, {{}, {}}"),
]


@dataclass(frozen=True)
class TextAction:
    char: str
    modifiers: tuple[int, ...] = ()


@dataclass(frozen=True)
class KeyAction:
    vk: int
    modifiers: tuple[int, ...] = ()


MacroAction = Union[TextAction, KeyAction]


def apply_casing_to_text(text: str, case_mode: str) -> str:
    """Apply casing rule to a plain text string."""
    if case_mode == "upper":
        return text.upper()
    if case_mode == "lower":
        return text.lower()
    if case_mode == "sentence":
        out: list[str] = []
        cap_next = True
        for ch in text:
            if cap_next and ch.isalpha():
                out.append(ch.upper())
                cap_next = False
            else:
                out.append(ch.lower() if ch.isalpha() else ch)
                if ch in ".!?\n":
                    cap_next = True
                elif not ch.isspace() and ch not in "\"')]}":
                    cap_next = False
        return "".join(out)
    return text


def _apply_casing_to_actions(actions: list[MacroAction], case_mode: str) -> list[MacroAction]:
    """Apply casing only to unmodified TextAction characters."""
    if case_mode == "as_is":
        return actions
    if case_mode == "upper":
        return [
            TextAction(a.char.upper(), a.modifiers)
            if isinstance(a, TextAction) and not a.modifiers
            else a
            for a in actions
        ]
    if case_mode == "lower":
        return [
            TextAction(a.char.lower(), a.modifiers)
            if isinstance(a, TextAction) and not a.modifiers
            else a
            for a in actions
        ]
    if case_mode == "sentence":
        out: list[MacroAction] = []
        cap_next = True
        for a in actions:
            if isinstance(a, TextAction) and not a.modifiers:
                ch = a.char
                if cap_next and ch.isalpha():
                    out.append(TextAction(ch.upper(), a.modifiers))
                    cap_next = False
                else:
                    out.append(TextAction(ch.lower() if ch.isalpha() else ch, a.modifiers))
                    if ch in ".!?\n":
                        cap_next = True
                    elif not ch.isspace() and ch not in "\"')]}":
                        cap_next = False
            else:
                out.append(a)
                if isinstance(a, KeyAction) and a.vk == 0x0D:  # Enter starts a new sentence
                    cap_next = True
        return out
    return actions


def _parse_brace_token(text: str, start: int) -> tuple[list[MacroAction], int]:
    """Parse a `{...}` token starting at index `start` (pointing at `{`)."""
    # Handle `{{}` or `{}}` explicitly
    if start + 2 < len(text) and text[start + 1] in ("{", "}") and text[start + 2] == "}":
        return [TextAction(text[start + 1])], start + 3

    end = text.find("}", start + 1)
    if end == -1:
        return [TextAction("{")], start + 1

    inner = text[start + 1 : end]
    if inner in ESCAPED_LITERALS:
        return [TextAction(ESCAPED_LITERALS[inner])], end + 1

    parts = inner.strip().split()
    if parts:
        key_name = parts[0].upper()
        repeat = 1
        if len(parts) == 2 and parts[1].isdigit():
            repeat = max(1, min(1000, int(parts[1])))
        if key_name in SPECIAL_KEY_VKS:
            vk = SPECIAL_KEY_VKS[key_name]
            return [KeyAction(vk) for _ in range(repeat)], end + 1
        if len(parts[0]) == 1 and parts[0] in ESCAPED_LITERALS:
            return [TextAction(ESCAPED_LITERALS[parts[0]]) for _ in range(repeat)], end + 1

    # Unknown `{...}` token: emit literally
    return [TextAction(ch) for ch in text[start : end + 1]], end + 1


def _find_matching_paren(text: str, start: int) -> int:
    """Find matching `)` for `(` at `start`, ignoring `{...}` groups."""
    depth = 1
    i = start + 1
    while i < len(text):
        ch = text[i]
        if ch == "{":
            end = text.find("}", i + 1)
            if end != -1:
                i = end + 1
                continue
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _parse_segment(
    text: str,
    start: int,
    end: int,
    inherited_mods: tuple[int, ...],
    *,
    newline_as_shift_enter: bool = False,
) -> list[MacroAction]:
    actions: list[MacroAction] = []
    i = start
    pending_mods: list[int] = []

    while i < end:
        ch = text[i]

        if ch in MODIFIER_PREFIXES:
            mod_vk = MODIFIER_PREFIXES[ch]
            if mod_vk not in pending_mods:
                pending_mods.append(mod_vk)
            i += 1
            continue

        active_mods = tuple(dict.fromkeys([*inherited_mods, *pending_mods]))

        if ch == "(" and pending_mods:
            close_idx = _find_matching_paren(text, i)
            if close_idx != -1 and close_idx < end:
                actions.extend(
                    _parse_segment(
                        text,
                        i + 1,
                        close_idx,
                        active_mods,
                        newline_as_shift_enter=newline_as_shift_enter,
                    )
                )
                pending_mods.clear()
                i = close_idx + 1
                continue

        pending_mods.clear()

        if ch == "{":
            parsed, next_i = _parse_brace_token(text, i)
            for act in parsed:
                if isinstance(act, KeyAction):
                    actions.append(KeyAction(act.vk, active_mods))
                else:
                    actions.append(TextAction(act.char, active_mods))
            i = next_i
            continue

        if ch == "~":
            actions.append(KeyAction(SPECIAL_KEY_VKS["ENTER"], active_mods))
            i += 1
            continue

        if ch == "\r":
            if i + 1 < end and text[i + 1] == "\n":
                i += 1
            nl_mods = tuple(dict.fromkeys([*active_mods, VK_SHIFT])) if newline_as_shift_enter else active_mods
            actions.append(KeyAction(SPECIAL_KEY_VKS["ENTER"], nl_mods))
            i += 1
            continue

        if ch == "\n":
            nl_mods = tuple(dict.fromkeys([*active_mods, VK_SHIFT])) if newline_as_shift_enter else active_mods
            actions.append(KeyAction(SPECIAL_KEY_VKS["ENTER"], nl_mods))
            i += 1
            continue

        actions.append(TextAction(ch, active_mods))
        i += 1

    return actions


def parse_macro(
    text: str,
    *,
    no_special_keys: bool = False,
    case_mode: str = "as_is",
    newline_as_shift_enter: bool = False,
) -> list[MacroAction]:
    """Parse macro text into a flat list of KeyAction / TextAction items."""
    if not text:
        return []

    if no_special_keys:
        transformed = apply_casing_to_text(text, case_mode)
        actions: list[MacroAction] = []
        i = 0
        nl_mods = (VK_SHIFT,) if newline_as_shift_enter else ()
        while i < len(transformed):
            ch = transformed[i]
            if ch == "\r":
                if i + 1 < len(transformed) and transformed[i + 1] == "\n":
                    i += 1
                actions.append(KeyAction(SPECIAL_KEY_VKS["ENTER"], nl_mods))
            elif ch == "\n":
                actions.append(KeyAction(SPECIAL_KEY_VKS["ENTER"], nl_mods))
            else:
                actions.append(TextAction(ch))
            i += 1
        return actions

    actions = _parse_segment(
        text, 0, len(text), (), newline_as_shift_enter=newline_as_shift_enter
    )
    return _apply_casing_to_actions(actions, case_mode)
