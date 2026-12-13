"""Unit and integration tests for Auto Typer Suite."""

from __future__ import annotations

import ctypes
import json
from pathlib import Path
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch

from autotyper_suite.dpi import enable_dpi_awareness
from autotyper_suite.engine import AutomationEngine, InputBackend
from autotyper_suite.macro_parser import (
    SPECIAL_KEY_VKS,
    VK_CONTROL,
    VK_MENU,
    VK_SHIFT,
    KeyAction,
    TextAction,
    apply_casing_to_text,
    parse_macro,
)
from autotyper_suite.models import (
    AutoKeyboardConfig,
    AutoReplierConfig,
    AutoReplierRule,
    AutoTalkerConfig,
    AutoTalkerMessage,
    AutoTyperRecord,
)
from autotyper_suite.ocr_watcher import extract_new_lines, match_rule
from autotyper_suite.storage import SuiteStorage
from autotyper_suite.ui.app import AutoTyperSuiteApp
from autotyper_suite.updater import check_for_update, is_newer_version, parse_version
from autotyper_suite.version import resource_path
from autotyper_suite import win32_input


class TestMacroParser(unittest.TestCase):
    def test_modifiers_and_grouped_alt(self) -> None:
        actions = parse_macro("+{ENTER}^C%{TAB}%({TAB}{TAB})+{F10}")
        self.assertEqual(
            actions,
            [
                KeyAction(SPECIAL_KEY_VKS["ENTER"], (VK_SHIFT,)),
                TextAction("C", (VK_CONTROL,)),
                KeyAction(SPECIAL_KEY_VKS["TAB"], (VK_MENU,)),
                KeyAction(SPECIAL_KEY_VKS["TAB"], (VK_MENU,)),
                KeyAction(SPECIAL_KEY_VKS["TAB"], (VK_MENU,)),
                KeyAction(SPECIAL_KEY_VKS["F10"], (VK_SHIFT,)),
            ],
        )

    def test_escaped_literals(self) -> None:
        actions = parse_macro("A{+}B 50{%} 2{^}3 {~} {{}test{}}")
        chars = "".join(a.char for a in actions if isinstance(a, TextAction))
        self.assertEqual(chars, "A+B 50% 2^3 ~ {test}")

    def test_no_special_key_processing(self) -> None:
        actions = parse_macro("+{ENTER}%^~", no_special_keys=True)
        chars = "".join(a.char for a in actions if isinstance(a, TextAction))
        self.assertEqual(chars, "+{ENTER}%^~")

    def test_all_named_special_keys(self) -> None:
        tokens = (
            "{BACKSPACE}{BS}{BKSP}{BREAK}{CAPSLOCK}{DELETE}{DEL}"
            "{DOWN}{LEFT}{RIGHT}{UP}{END}{HOME}{PGDN}{PGUP}"
            "{PRTSC}{TAB}{ESC}{ENTER}~{F1}{F16}"
        )
        actions = parse_macro(tokens)
        self.assertTrue(all(isinstance(a, KeyAction) for a in actions))
        self.assertEqual(len(actions), 22)
        self.assertEqual(actions[-2], KeyAction(0x70))
        self.assertEqual(actions[-1], KeyAction(0x7F))

    def test_casing_modes_preserve_special_keys(self) -> None:
        self.assertEqual(apply_casing_to_text("hello. world!", "sentence"), "Hello. World!")
        actions = parse_macro("hello world{ENTER}next.", case_mode="upper")
        self.assertEqual(actions[-6], KeyAction(SPECIAL_KEY_VKS["ENTER"]))
        chars = "".join(a.char for a in actions if isinstance(a, TextAction))
        self.assertEqual(chars, "HELLO WORLDNEXT.")

        actions_lower = parse_macro("HELLO{TAB}WORLD", case_mode="lower")
        self.assertEqual(actions_lower[5], KeyAction(SPECIAL_KEY_VKS["TAB"]))
        chars_lower = "".join(a.char for a in actions_lower if isinstance(a, TextAction))
        self.assertEqual(chars_lower, "helloworld")

    def test_newline_as_shift_enter(self) -> None:
        actions = parse_macro("Line1\nLine2~", newline_as_shift_enter=True)
        self.assertEqual(actions[5], KeyAction(SPECIAL_KEY_VKS["ENTER"], (VK_SHIFT,)))
        self.assertEqual(actions[-1], KeyAction(SPECIAL_KEY_VKS["ENTER"], ()))


class TestModelsAndStorage(unittest.TestCase):
    def test_storage_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = SuiteStorage(Path(tmp))
            rec = AutoTyperRecord(shortcut_key="F7", comment="Email", text="hi@example.com", delay_ms=15)
            storage.save_typer_records([rec])
            loaded_recs = storage.load_typer_records()
            self.assertEqual(len(loaded_recs), 1)
            self.assertEqual(loaded_recs[0].shortcut_key, "F7")

            talker_cfg = AutoTalkerConfig(
                messages=[AutoTalkerMessage(message="Hello", delay_ms=500, enter_before=True)],
                random_order=True,
                hotkey="F8",
                repeat_count=3,
            )
            storage.save_talker_config(talker_cfg)
            loaded_talker = storage.load_talker_config()
            self.assertEqual(loaded_talker.hotkey, "F8")
            self.assertTrue(loaded_talker.random_order)
            self.assertEqual(loaded_talker.messages[0].enter_before, True)

            kb_cfg = AutoKeyboardConfig(delay_minutes=1, delay_seconds=2, delay_ms=34)
            self.assertEqual(kb_cfg.total_delay_ms(), 62034)
            storage.save_keyboard_config(kb_cfg)
            loaded_kb = storage.load_keyboard_config()
            self.assertEqual(loaded_kb.total_delay_ms(), 62034)


class TestWin32Helpers(unittest.TestCase):
    def test_hotkey_parser_and_input_struct(self) -> None:
        self.assertEqual(
            win32_input.parse_hotkey_string("Ctrl+Alt+T"),
            (win32_input.MOD_CONTROL | win32_input.MOD_ALT, ord("T")),
        )
        self.assertEqual(win32_input.parse_hotkey_string("F6"), (0, 0x75))
        self.assertIsNone(win32_input.parse_hotkey_string("Invalid+Key+Name"))
        if win32_input.IS_WINDOWS and ctypes.sizeof(ctypes.c_void_p) == 8:
            self.assertEqual(ctypes.sizeof(win32_input.INPUT), 40)


class TestAutomationEngine(unittest.TestCase):
    def test_auto_typer_clipboard_and_modifier_release(self) -> None:
        events: list[tuple] = []
        released = threading.Event()
        backend = InputBackend(
            send_key_chord=lambda mods, vk=None, char=None: events.append((mods, vk, char)),
            send_vk_to_hwnd=lambda *a, **kw: None,
            release_all_modifiers=lambda: released.set(),
            get_clipboard_text=lambda: "clip!",
        )
        engine = AutomationEngine(backend=backend)
        rec = AutoTyperRecord(
            use_clipboard=True, delay_ms=0, case_mode="upper", repeat_count=3, repeat_delay_ms=0
        )
        self.assertTrue(engine.run_auto_typer(rec))
        self.assertTrue(engine.wait_until_idle(timeout=2.0))
        self.assertTrue(released.is_set())
        self.assertEqual([e[2] for e in events], ["C", "L", "I", "P", "!"] * 3)

    def test_auto_talker_queue_and_enter_framing(self) -> None:
        events: list[tuple] = []
        backend = InputBackend(
            send_key_chord=lambda mods, vk=None, char=None: events.append((mods, vk, char)),
            send_vk_to_hwnd=lambda *a, **kw: None,
            release_all_modifiers=lambda: None,
            get_clipboard_text=lambda: "",
        )
        engine = AutomationEngine(backend=backend)
        cfg = AutoTalkerConfig(
            messages=[AutoTalkerMessage(message="Hi", delay_ms=0, enter_before=True, enter_after=True)],
            repeat_count=2,
        )
        self.assertTrue(engine.toggle_auto_talker(cfg))
        self.assertTrue(engine.wait_until_idle(timeout=2.0))
        # Each loop: Enter, 'H', 'i', Enter -> 4 events * 2 loops = 8
        self.assertEqual(len(events), 8)
        self.assertEqual(events[0][1], win32_input.VK_RETURN)
        self.assertEqual(events[3][1], win32_input.VK_RETURN)

    def test_auto_keyboard_hold_and_stop(self) -> None:
        calls: list[dict] = []
        backend = InputBackend(
            send_key_chord=lambda *a, **kw: None,
            send_vk_to_hwnd=lambda hwnd, vk, mods=(), **kw: calls.append(
                {"hwnd": hwnd, "vk": vk, "mods": mods, **kw}
            ),
            release_all_modifiers=lambda: None,
            get_clipboard_text=lambda: "",
        )
        engine = AutomationEngine(backend=backend)
        cfg = AutoKeyboardConfig(modifier="Shift", target_key="a", hold_key=True)
        self.assertTrue(engine.start_auto_keyboard(cfg, target_hwnd=12345))
        time.sleep(0.05)
        engine.stop_all()
        self.assertTrue(engine.wait_until_idle(timeout=2.0))
        self.assertEqual(calls[0]["hold_only"], True)
        self.assertEqual(calls[-1]["release_only"], True)
        self.assertEqual(calls[0]["hwnd"], 12345)


class TestUISmoke(unittest.TestCase):
    def test_ui_instantiation_and_tabs(self) -> None:
        enable_dpi_awareness()
        with tempfile.TemporaryDirectory() as tmp:
            root = tk.Tk()
            root.withdraw()
            app = AutoTyperSuiteApp(
                root, storage=SuiteStorage(Path(tmp)), auto_check_updates=False
            )
            root.update_idletasks()
            self.assertEqual(len(app.notebook.tabs()), 4)
            app.exit_app()

    def test_pause_and_resume_shortcut(self) -> None:
        enable_dpi_awareness()
        with tempfile.TemporaryDirectory() as tmp:
            storage = SuiteStorage(Path(tmp))
            rec = AutoTyperRecord(shortcut_key="Ctrl+Alt+F11", comment="Test", text="hi")
            storage.save_typer_records([rec])
            root = tk.Tk()
            root.withdraw()
            with patch("autotyper_suite.win32_input.HotkeyManager.register", return_value=(True, "")):
                app = AutoTyperSuiteApp(root, storage=storage, auto_check_updates=False)
                tab = app.typer_tab
                self.assertIn("Ctrl+Alt+F11", tab._registered_keys)
                tab.pause_record(rec.id, 60)
                self.assertNotIn("Ctrl+Alt+F11", tab._registered_keys)
                vals = tab.tree.item(rec.id, "values")
                self.assertIn("[PAUSED", vals[4])
                tab.resume_record(rec.id)
                self.assertIn("Ctrl+Alt+F11", tab._registered_keys)
                app.exit_app()


class TestUpdaterAndAssets(unittest.TestCase):
    def test_version_comparison_and_assets(self) -> None:
        self.assertEqual(parse_version("v1.0.5"), (1, 0, 5))
        self.assertTrue(is_newer_version("v1.0.6", "1.0.5"))
        self.assertTrue(is_newer_version("v2.0.0", "1.9.9"))
        self.assertFalse(is_newer_version("v1.0.5", "1.0.5"))
        self.assertFalse(is_newer_version("v1.0.4", "1.0.5"))
        self.assertTrue(resource_path("assets/logo.ico").exists())
        self.assertTrue(resource_path("assets/logo.png").exists())

    def test_check_for_update_mocked(self) -> None:
        payload = json.dumps(
            {
                "tag_name": "v9.9.9",
                "html_url": "https://github.com/asifur8282/Rush-Typee/releases/tag/v9.9.9",
                "assets": [
                    {
                        "name": "RushTypee.exe",
                        "browser_download_url": "https://example.com/RushTypee.exe",
                    }
                ],
                "body": "New release",
            }
        ).encode("utf-8")

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return payload

        with patch("autotyper_suite.updater.urllib.request.urlopen", return_value=FakeResp()):
            rel = check_for_update(current_version="1.0.5")
            self.assertIsNotNone(rel)
            assert rel is not None
            self.assertEqual(rel.version, "9.9.9")
            self.assertEqual(rel.exe_url, "https://example.com/RushTypee.exe")


class TestAutoReplier(unittest.TestCase):
    def test_extract_new_lines_and_rule_matching(self) -> None:
        prev = "Alice: hi\nBob: how are you"
        curr = "Bob: how are you\nAlice: what is the price?"
        new_lines = extract_new_lines(prev, curr)
        self.assertEqual(new_lines, ["Alice: what is the price?"])

        r1 = AutoReplierRule(id="r1", keyword="price", match_mode="contains", reply_text="It is $20", cooldown_sec=30)
        matched = match_rule(new_lines, [r1], last_reply_text="", last_triggered={}, now=100.0)
        self.assertIsNotNone(matched)
        assert matched is not None
        self.assertEqual(matched[0].id, "r1")

        # Cooldown prevents immediate re-trigger
        self.assertIsNone(match_rule(new_lines, [r1], last_reply_text="", last_triggered={"r1": 90.0}, now=100.0))
        # Ignores own reply text even with minor OCR typo + timestamp
        self.assertIsNone(match_rule(["It is $2O 15:38"], [r1], last_reply_text="It is $20", last_triggered={}, now=200.0))
        # Ignores old line with minor OCR jitter or timestamp change
        self.assertEqual(extract_new_lines("Hello 15:32", "HeIlo 15:33"), [])

    def test_replier_storage_and_engine_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = SuiteStorage(Path(tmp))
            cfg = AutoReplierConfig(
                rules=[AutoReplierRule(keyword="ping", reply_text="pong", enter_after=True, cooldown_sec=10)],
                watch_region=[0, 0, 200, 100],
                poll_interval_ms=300,
                delay_ms=0,
            )
            storage.save_replier_config(cfg)
            loaded = storage.load_replier_config()
            self.assertEqual(loaded.watch_region, [0, 0, 200, 100])
            self.assertEqual(loaded.rules[0].keyword, "ping")

            events: list[tuple] = []
            backend = InputBackend(
                send_key_chord=lambda mods, vk=None, char=None: events.append((mods, vk, char)),
                send_vk_to_hwnd=lambda *a, **kw: None,
                release_all_modifiers=lambda: None,
                get_clipboard_text=lambda: "",
            )
            engine = AutomationEngine(backend=backend)
            snapshots = iter(["old msg", "old msg\nUser: ping!", "old msg\nUser: ping!"])
            self.assertTrue(
                engine.toggle_auto_replier(
                    loaded,
                    capture_fn=lambda _reg: None,
                    ocr_fn=lambda _img: next(snapshots, "old msg\nUser: ping!"),
                    focus_fn=lambda _h: True,
                )
            )
            time.sleep(0.55)
            engine.stop_all()
            self.assertTrue(engine.wait_until_idle(timeout=2.0))
            chars = [e[2] for e in events if e[2] is not None]
            self.assertEqual("".join(chars), "pong")
            self.assertEqual(events[-1][1], win32_input.VK_RETURN)


if __name__ == "__main__":
    unittest.main(verbosity=2)
