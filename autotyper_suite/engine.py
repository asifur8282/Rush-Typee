"""Background execution engine for Auto Typer, Auto Talker, and Auto Keyboard."""

from __future__ import annotations

from dataclasses import dataclass
import random
import threading
import time
from typing import Callable

from .macro_parser import KeyAction, MacroAction, TextAction, parse_macro
from .models import (
    AutoKeyboardConfig,
    AutoReplierConfig,
    AutoTalkerConfig,
    AutoTyperRecord,
)
from . import ocr_watcher
from . import win32_input


@dataclass
class InputBackend:
    """Injectable input backend for production Win32 calls and deterministic tests."""

    send_key_chord: Callable[..., None] = win32_input.send_key_chord
    send_vk_to_hwnd: Callable[..., None] = win32_input.send_vk_to_hwnd
    release_all_modifiers: Callable[[], None] = win32_input.release_all_modifiers
    get_clipboard_text: Callable[[], str] = win32_input.get_clipboard_text


class AutomationEngine:
    """Coordinates non-blocking background threads for all three automation modules."""

    def __init__(self, backend: InputBackend | None = None) -> None:
        self.backend = backend or InputBackend()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._active_thread: threading.Thread | None = None
        self._active_kind: str | None = None
        self._esc_monitor = win32_input.EscAbortMonitor(self.stop_all)

    @property
    def is_running(self) -> bool:
        t = self._active_thread
        return t is not None and t.is_alive()

    @property
    def active_kind(self) -> str | None:
        return self._active_kind if self.is_running else None

    def stop_all(self) -> None:
        """Immediately signal all running automation to stop and release held modifiers."""
        self._stop_event.set()
        self.backend.release_all_modifiers()

    def wait_until_idle(self, timeout: float = 2.0) -> bool:
        t = self._active_thread
        if t and t.is_alive():
            t.join(timeout=timeout)
        return not self.is_running

    def _start_worker(self, kind: str, target: Callable[[], None]) -> bool:
        with self._lock:
            if self.is_running:
                return False
            self._stop_event.clear()
            self._active_kind = kind
            win32_input.set_high_res_timer(True)
            self._esc_monitor.start()
            self._active_thread = threading.Thread(target=target, daemon=True, name=f"Worker-{kind}")
            self._active_thread.start()
            return True

    def _finish_worker(self) -> None:
        try:
            self.backend.release_all_modifiers()
        finally:
            self._esc_monitor.stop()
            win32_input.set_high_res_timer(False)
            self._active_kind = None

    def _wait_precise(self, delay_sec: float) -> bool:
        """Sleep for `delay_sec` with ~1ms accuracy on Windows; returns True if stopped early."""
        if delay_sec <= 0:
            return self._stop_event.is_set()
        deadline = time.perf_counter() + delay_sec
        if delay_sec > 0.002:
            if self._stop_event.wait(delay_sec - 0.002):
                return True
        while time.perf_counter() < deadline:
            if self._stop_event.is_set():
                return True
            time.sleep(0)
        return self._stop_event.is_set()

    def _execute_actions(self, actions: list[MacroAction], delay_ms: int) -> None:
        delay_sec = max(0, delay_ms) / 1000.0
        for idx, action in enumerate(actions):
            if self._stop_event.is_set():
                break
            if isinstance(action, KeyAction):
                self.backend.send_key_chord(action.modifiers, vk=action.vk)
            elif isinstance(action, TextAction):
                self.backend.send_key_chord(action.modifiers, char=action.char)
            if delay_sec > 0 and idx + 1 < len(actions):
                if self._wait_precise(delay_sec):
                    break

    # ---- Module 1: Auto Typer ----
    def run_auto_typer(
        self,
        record: AutoTyperRecord,
        on_done: Callable[[str], None] | None = None,
    ) -> bool:
        if self.active_kind == "auto_typer":
            self.stop_all()
            return False

        def worker() -> None:
            status = "Completed"
            try:
                win32_input.wait_for_modifiers_release(self._stop_event, timeout=0.5)
                if self._stop_event.is_set():
                    status = "Stopped"
                    return
                raw_text = (
                    self.backend.get_clipboard_text()
                    if record.use_clipboard
                    else record.text
                )
                actions = parse_macro(
                    raw_text,
                    no_special_keys=record.no_special_keys,
                    case_mode=record.case_mode,
                    newline_as_shift_enter=record.newline_as_shift_enter,
                )
                loops = record.repeat_count
                between_ms = max(record.delay_ms, record.repeat_delay_ms)
                loop_idx = 0
                while not self._stop_event.is_set():
                    if loops > 0 and loop_idx >= loops:
                        break
                    loop_idx += 1
                    self._execute_actions(actions, record.delay_ms)
                    if between_ms > 0 and (loops == 0 or loop_idx < loops):
                        if self._wait_precise(between_ms / 1000.0):
                            break
                if self._stop_event.is_set():
                    status = "Stopped"
            finally:
                self._finish_worker()
                if on_done:
                    on_done(status)

        return self._start_worker("auto_typer", worker)

    # ---- Module 2: Auto Talker ----
    def toggle_auto_talker(
        self,
        config: AutoTalkerConfig,
        on_status: Callable[[str], None] | None = None,
    ) -> bool:
        if self.active_kind == "auto_talker":
            self.stop_all()
            return False
        if not config.messages:
            if on_status:
                on_status("Idle (No messages in list)")
            return False

        def worker() -> None:
            try:
                loops = config.repeat_count
                loop_idx = 0
                while not self._stop_event.is_set():
                    if loops > 0 and loop_idx >= loops:
                        break
                    loop_idx += 1
                    count = len(config.messages)
                    for step in range(count):
                        if self._stop_event.is_set():
                            break
                        msg = (
                            random.choice(config.messages)
                            if config.random_order
                            else config.messages[step]
                        )
                        if on_status:
                            total_lbl = "Infinite" if loops == 0 else str(loops)
                            on_status(f"Running - Loop {loop_idx}/{total_lbl}")

                        if msg.enter_before:
                            self.backend.send_key_chord((), vk=win32_input.VK_RETURN)
                            if self._stop_event.wait(0.01):
                                break

                        actions = parse_macro(msg.message, no_special_keys=False, case_mode="as_is")
                        self._execute_actions(actions, delay_ms=5)
                        if self._stop_event.is_set():
                            break

                        if msg.enter_after:
                            self.backend.send_key_chord((), vk=win32_input.VK_RETURN)

                        if msg.delay_ms > 0:
                            if self._stop_event.wait(msg.delay_ms / 1000.0):
                                break
            finally:
                self._finish_worker()
                if on_status:
                    on_status("Stopped" if self._stop_event.is_set() else "Idle")

        return self._start_worker("auto_talker", worker)

    # ---- Module 3: Auto Keyboard ----
    def start_auto_keyboard(
        self,
        config: AutoKeyboardConfig,
        target_hwnd: int | None = None,
        on_status: Callable[[str], None] | None = None,
        on_finished: Callable[[], None] | None = None,
    ) -> bool:
        target_vk = win32_input.resolve_key_name(config.target_key)
        if target_vk <= 0:
            if on_status:
                on_status("Invalid target key")
            return False

        mod_vk = win32_input.resolve_key_name(config.modifier)
        modifiers = (mod_vk,) if mod_vk > 0 else ()

        def worker() -> None:
            try:
                if config.hold_key:
                    if on_status:
                        on_status(f"Running - Holding {config.target_key}")
                    self.backend.send_vk_to_hwnd(
                        target_hwnd, target_vk, modifiers, hold_only=True
                    )
                    self._stop_event.wait()
                    self.backend.send_vk_to_hwnd(
                        target_hwnd, target_vk, modifiers, release_only=True
                    )
                else:
                    total = config.repeat_count
                    base_ms = config.total_delay_ms()
                    sent = 0
                    while not self._stop_event.is_set():
                        if total > 0 and sent >= total:
                            break
                        self.backend.send_vk_to_hwnd(target_hwnd, target_vk, modifiers)
                        sent += 1
                        if on_status:
                            if total > 0:
                                on_status(f"Running - {sent}/{total} keys sent")
                            else:
                                on_status(f"Running - {sent} keys sent (Infinite)")
                        if total > 0 and sent >= total:
                            break

                        delay_ms = base_ms
                        if config.random_delay_enabled:
                            lo = min(config.random_delay_min_ms, config.random_delay_max_ms)
                            hi = max(config.random_delay_min_ms, config.random_delay_max_ms)
                            jitter = random.randint(lo, hi)
                            delay_ms = max(1, base_ms + jitter)

                        if delay_ms > 0:
                            if self._wait_precise(delay_ms / 1000.0):
                                break
            finally:
                self._finish_worker()
                if on_status:
                    on_status("Stopped" if self._stop_event.is_set() else "Idle")
                if on_finished:
                    on_finished()

        return self._start_worker("auto_keyboard", worker)

    # ---- Module 4: Auto Replier ----
    def toggle_auto_replier(
        self,
        config: AutoReplierConfig,
        *,
        target_hwnd: int | None = None,
        capture_fn: Callable[[list[int]], object] | None = None,
        ocr_fn: Callable[[object], str] | None = None,
        focus_fn: Callable[[int | None], bool] | None = None,
        on_status: Callable[[str], None] | None = None,
        on_log: Callable[[str], None] | None = None,
        on_finished: Callable[[], None] | None = None,
    ) -> bool:
        if self.active_kind == "auto_replier":
            self.stop_all()
            return False
        if not config.watch_region or len(config.watch_region) != 4:
            if on_status:
                on_status("Set a Watch Region first")
            return False
        if not any(r.enabled for r in config.rules):
            if on_status:
                on_status("Add or enable at least one rule")
            return False

        cap = capture_fn or ocr_watcher.capture_region
        recog = ocr_fn or ocr_watcher.recognize_image_text
        foc = focus_fn or win32_input.focus_window
        region = list(config.watch_region)

        def worker() -> None:
            try:
                if on_status:
                    on_status("Watching (capturing baseline)...")
                prev_text = recog(cap(region))
                recent_lines = [ln.strip() for ln in prev_text.splitlines() if ln.strip()][-40:]
                last_triggered: dict[str, float] = {}
                recent_replies: list[str] = []
                poll_sec = max(0.3, config.poll_interval_ms / 1000.0)

                if on_status:
                    on_status("Watching for incoming messages...")

                while not self._stop_event.wait(poll_sec):
                    curr_text = recog(cap(region))
                    new_lines = ocr_watcher.extract_new_lines(
                        prev_text, curr_text, recent_lines=recent_lines
                    )
                    prev_text = curr_text
                    for ln in curr_text.splitlines():
                        s = ln.strip()
                        if s and s not in recent_lines:
                            recent_lines.append(s)
                    recent_lines = recent_lines[-60:]
                    if not new_lines:
                        continue

                    now = time.monotonic()
                    matched = ocr_watcher.match_rule(
                        new_lines,
                        config.rules,
                        recent_replies=recent_replies,
                        last_triggered=last_triggered,
                        now=now,
                    )
                    if not matched:
                        continue

                    rule, matched_line = matched
                    last_triggered[rule.id] = now
                    if target_hwnd:
                        foc(target_hwnd)
                        if self._stop_event.wait(0.08):
                            break

                    actions = parse_macro(rule.reply_text, no_special_keys=False, case_mode="as_is")
                    self._execute_actions(actions, config.delay_ms)
                    if rule.enter_after and not self._stop_event.is_set():
                        self.backend.send_key_chord((), vk=win32_input.VK_RETURN)

                    sent_clean = rule.reply_text.replace("~", "").replace("{ENTER}", "").strip()
                    if sent_clean:
                        recent_replies.append(sent_clean)
                        recent_replies = recent_replies[-10:]
                    if on_log:
                        on_log(f"Matched '{matched_line[:36]}' -> Replied ({rule.keyword or '*'})")
                    if on_status:
                        on_status(f"Replied to '{rule.keyword or '*'}' — Watching...")
                    # Wait for chat send/scroll animation to settle before refreshing baseline
                    if not self._stop_event.wait(0.6):
                        prev_text = recog(cap(region))
                        for ln in prev_text.splitlines():
                            s = ln.strip()
                            if s and s not in recent_lines:
                                recent_lines.append(s)
                        recent_lines = recent_lines[-60:]
            finally:
                self._finish_worker()
                if on_status:
                    on_status("Stopped" if self._stop_event.is_set() else "Idle")
                if on_finished:
                    on_finished()

        return self._start_worker("auto_replier", worker)
