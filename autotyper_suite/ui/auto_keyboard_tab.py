"""Auto Keyboard tab (Single-Key Auto Presser & Holder)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from ..dpi import scale_px
from ..engine import AutomationEngine
from ..models import AutoKeyboardConfig
from ..storage import SuiteStorage
from ..win32_input import (
    AUTO_KEYBOARD_KEYS,
    AUTO_KEYBOARD_MODIFIERS,
    HotkeyManager,
    get_window_at_point,
    get_window_title,
)
from .widgets import ShortcutCaptureFrame


class WindowPickerOverlay(tk.Toplevel):
    """Full-screen translucent overlay for picking a target window (HWND) with a crosshair."""

    def __init__(self, parent: tk.Misc, on_pick: Callable[[int, str], None]) -> None:
        super().__init__(parent)
        self._on_pick = on_pick
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.18)
        self.configure(bg="#1d4ed8", cursor="crosshair")
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{sw}x{sh}+0+0")

        self.bind("<ButtonRelease-1>", self._on_click)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.focus_force()

    def _on_click(self, event: tk.Event) -> None:
        x_root, y_root = int(event.x_root), int(event.y_root)
        self.withdraw()
        self.update_idletasks()
        hwnd = get_window_at_point(x_root, y_root)
        title = get_window_title(hwnd) if hwnd else ""
        self.destroy()
        self._on_pick(hwnd, title)


class AutoKeyboardTab(ttk.Frame):
    """Module 3: Auto Keyboard (Single-Key Auto Presser)."""

    def __init__(
        self,
        parent: tk.Misc,
        storage: SuiteStorage,
        engine: AutomationEngine,
        hotkeys: HotkeyManager,
        on_hide_tray: Callable[[], None],
        on_exit: Callable[[], None],
        scale: float = 1.0,
    ) -> None:
        super().__init__(parent, padding=scale_px(10, scale))
        self.storage = storage
        self.engine = engine
        self.hotkeys = hotkeys
        self.on_hide_tray = on_hide_tray
        self.on_exit = on_exit
        self.scale = scale
        self.config_data: AutoKeyboardConfig = self.storage.load_keyboard_config()
        self._registered_hotkey: str = ""
        self._target_hwnd: int | None = None

        self.columnconfigure(0, weight=1)

        # Header + Menu
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, scale_px(6, scale)))
        ttk.Label(
            header,
            text="Single-Key Auto Presser & Holder",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        menu_btn = ttk.Menubutton(header, text="Menu")
        menu = tk.Menu(menu_btn, tearoff=0)
        menu.add_command(label="Reset Defaults", command=self._reset_defaults)
        menu.add_separator()
        menu.add_command(label="Exit", command=self.on_exit)
        menu_btn["menu"] = menu
        menu_btn.pack(side="right")

        # 1. Key to Automate
        key_frame = ttk.LabelFrame(self, text="Key to Automate", padding=scale_px(8, scale))
        key_frame.grid(row=1, column=0, sticky="ew", pady=(0, scale_px(8, scale)))
        key_frame.columnconfigure(1, weight=1)
        key_frame.columnconfigure(3, weight=1)

        ttk.Label(key_frame, text="Modifier:").grid(row=0, column=0, sticky="w")
        self.mod_var = tk.StringVar(value=self.config_data.modifier)
        mod_cb = ttk.Combobox(
            key_frame, textvariable=self.mod_var, values=AUTO_KEYBOARD_MODIFIERS, state="readonly"
        )
        mod_cb.grid(row=0, column=1, sticky="ew", padx=(6, 14))
        mod_cb.bind("<<ComboboxSelected>>", lambda _e: self._save_config())

        ttk.Label(key_frame, text="Target Key:").grid(row=0, column=2, sticky="w")
        self.key_var = tk.StringVar(value=self.config_data.target_key)
        key_cb = ttk.Combobox(
            key_frame, textvariable=self.key_var, values=AUTO_KEYBOARD_KEYS, state="readonly"
        )
        key_cb.grid(row=0, column=3, sticky="ew", padx=(6, 0))
        key_cb.bind("<<ComboboxSelected>>", lambda _e: self._save_config())

        # 2. Start/Stop Hotkey
        hk_frame = ttk.LabelFrame(self, text="Start/Stop Hotkey", padding=scale_px(8, scale))
        hk_frame.grid(row=2, column=0, sticky="ew", pady=(0, scale_px(8, scale)))
        hk_frame.columnconfigure(0, weight=1)

        self.hotkey_capture = ShortcutCaptureFrame(
            hk_frame, initial_value=self.config_data.hotkey, show_clear=False, width=22
        )
        self.hotkey_capture.grid(row=0, column=0, sticky="ew")
        self.hotkey_capture.entry.bind("<FocusIn>", lambda _e: self.hotkeys.set_suspended(True))
        self.hotkey_capture.entry.bind("<FocusOut>", lambda _e: self.hotkeys.set_suspended(False))
        ttk.Button(hk_frame, text="Save Shortcut Key", command=self.save_hotkey).grid(
            row=0, column=1, padx=(8, 0)
        )
        ttk.Button(hk_frame, text="Clear", command=self.clear_hotkey).grid(
            row=0, column=2, padx=(6, 0)
        )

        # 3. Timing, Repeat & Hold Modes
        timing_frame = ttk.LabelFrame(self, text="Delay between Keys :", padding=scale_px(8, scale))
        timing_frame.grid(row=3, column=0, sticky="ew", pady=(0, scale_px(8, scale)))

        self.min_var = tk.StringVar(value=str(self.config_data.delay_minutes))
        self.sec_var = tk.StringVar(value=str(self.config_data.delay_seconds))
        self.ms_var = tk.StringVar(value=str(self.config_data.delay_ms))

        for col, (lbl, var, max_v) in enumerate(
            [("Minutes", self.min_var, 1440), ("Seconds", self.sec_var, 59), ("Milli Seconds", self.ms_var, 99999)]
        ):
            ttk.Label(timing_frame, text=lbl).grid(row=0, column=col * 2, sticky="w")
            sp = ttk.Spinbox(timing_frame, from_=0, to=max_v, textvariable=var, width=8)
            sp.grid(row=0, column=col * 2 + 1, sticky="w", padx=(4, 14))
            sp.bind("<FocusOut>", lambda _e: self._save_config())

        # Random Delay
        rand_row = ttk.Frame(timing_frame)
        rand_row.grid(row=1, column=0, columnspan=6, sticky="ew", pady=(8, 0))
        self.rand_var = tk.BooleanVar(value=self.config_data.random_delay_enabled)
        ttk.Checkbutton(
            rand_row, text="Random Delay", variable=self.rand_var, command=self._save_config
        ).pack(side="left")
        ttk.Label(rand_row, text="Jitter Min (ms):").pack(side="left", padx=(14, 4))
        self.rand_min_var = tk.StringVar(value=str(self.config_data.random_delay_min_ms))
        ttk.Spinbox(rand_row, from_=-5000, to=60000, textvariable=self.rand_min_var, width=7).pack(
            side="left"
        )
        ttk.Label(rand_row, text="Max (ms):").pack(side="left", padx=(10, 4))
        self.rand_max_var = tk.StringVar(value=str(self.config_data.random_delay_max_ms))
        ttk.Spinbox(rand_row, from_=0, to=60000, textvariable=self.rand_max_var, width=7).pack(
            side="left"
        )

        # Repeat & Hold
        rep_frame = ttk.LabelFrame(self, text="Repeat & Hold Mode", padding=scale_px(8, scale))
        rep_frame.grid(row=4, column=0, sticky="ew", pady=(0, scale_px(8, scale)))

        ttk.Label(rep_frame, text="Number of Keys to Automate:").grid(row=0, column=0, sticky="w")
        self.repeat_var = tk.StringVar(value=str(self.config_data.repeat_count))
        rep_sp = ttk.Spinbox(rep_frame, from_=0, to=10000000, textvariable=self.repeat_var, width=10)
        rep_sp.grid(row=0, column=1, sticky="w", padx=(8, 8))
        rep_sp.bind("<FocusOut>", lambda _e: self._save_config())
        ttk.Label(rep_frame, text="(0 = Infinite until Stopped)").grid(row=0, column=2, sticky="w")

        self.hold_var = tk.BooleanVar(value=self.config_data.hold_key)
        ttk.Checkbutton(
            rep_frame,
            text="Hold Key (keep key held down continuously until stopped)",
            variable=self.hold_var,
            command=self._save_config,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))

        # 4. Window Targeting
        tgt_frame = ttk.LabelFrame(self, text="Window Targeting", padding=scale_px(8, scale))
        tgt_frame.grid(row=5, column=0, sticky="ew", pady=(0, scale_px(8, scale)))
        tgt_frame.columnconfigure(1, weight=1)

        ttk.Button(tgt_frame, text="Target...", command=self._pick_target_window).grid(
            row=0, column=0, sticky="w"
        )
        self.target_var = tk.StringVar(value="Active Foreground Window")
        ttk.Label(tgt_frame, textvariable=self.target_var).grid(
            row=0, column=1, sticky="w", padx=(10, 10)
        )
        ttk.Button(tgt_frame, text="Clear Target", command=self._clear_target_window).grid(
            row=0, column=2, sticky="e"
        )

        # 5. Manual Controls & Status
        ctrl_bar = ttk.Frame(self)
        ctrl_bar.grid(row=6, column=0, sticky="ew", pady=(scale_px(4, scale), 0))
        self.start_btn = ttk.Button(ctrl_bar, text="Start KeyPressing", command=self.start_pressing)
        self.start_btn.pack(side="left", padx=(0, 6))
        self.stop_btn = ttk.Button(
            ctrl_bar, text="Stop KeyPressing", command=self.stop_pressing, state="disabled"
        )
        self.stop_btn.pack(side="left")
        ttk.Button(ctrl_bar, text="Hide to System Tray", command=self.on_hide_tray).pack(side="right")

        self.status_var = tk.StringVar(value="Current Status: Idle")
        ttk.Label(self, textvariable=self.status_var, font=("Segoe UI", 9, "bold")).grid(
            row=7, column=0, sticky="w", pady=(scale_px(8, scale), 0)
        )

        if self.config_data.hotkey:
            self._register_current_hotkey(warn=False)

    def _safe_int(self, var: tk.StringVar, default: int = 0) -> int:
        try:
            return int(var.get().strip())
        except ValueError:
            var.set(str(default))
            return default

    def _save_config(self) -> AutoKeyboardConfig:
        self.config_data = AutoKeyboardConfig(
            modifier=self.mod_var.get(),
            target_key=self.key_var.get(),
            hotkey=self.hotkey_capture.get(),
            delay_minutes=max(0, self._safe_int(self.min_var, 0)),
            delay_seconds=max(0, self._safe_int(self.sec_var, 0)),
            delay_ms=max(0, self._safe_int(self.ms_var, 10)),
            random_delay_enabled=self.rand_var.get(),
            random_delay_min_ms=self._safe_int(self.rand_min_var, 0),
            random_delay_max_ms=max(0, self._safe_int(self.rand_max_var, 50)),
            repeat_count=max(0, self._safe_int(self.repeat_var, 10)),
            hold_key=self.hold_var.get(),
        )
        self.storage.save_keyboard_config(self.config_data)
        return self.config_data

    def _reset_defaults(self) -> None:
        self.config_data = AutoKeyboardConfig()
        self.mod_var.set(self.config_data.modifier)
        self.key_var.set(self.config_data.target_key)
        self.hotkey_capture.set(self.config_data.hotkey)
        self.min_var.set(str(self.config_data.delay_minutes))
        self.sec_var.set(str(self.config_data.delay_seconds))
        self.ms_var.set(str(self.config_data.delay_ms))
        self.rand_var.set(self.config_data.random_delay_enabled)
        self.rand_min_var.set(str(self.config_data.random_delay_min_ms))
        self.rand_max_var.set(str(self.config_data.random_delay_max_ms))
        self.repeat_var.set(str(self.config_data.repeat_count))
        self.hold_var.set(self.config_data.hold_key)
        self._clear_target_window()
        self._save_config()
        self._register_current_hotkey(warn=True)

    def _register_current_hotkey(self, *, warn: bool = True) -> bool:
        if self._registered_hotkey:
            self.hotkeys.unregister(self._registered_hotkey)
            self._registered_hotkey = ""
        key = self.config_data.hotkey.strip()
        if not key:
            return True
        ok, err = self.hotkeys.register(key, lambda: self.after(0, self._toggle_from_hotkey))
        if ok:
            self._registered_hotkey = key
            return True
        if warn:
            messagebox.showwarning("Hotkey Conflict", err, parent=self)
        return False

    def save_hotkey(self) -> None:
        self._save_config()
        self._register_current_hotkey(warn=True)

    def clear_hotkey(self) -> None:
        self.hotkey_capture.clear()
        if self._registered_hotkey:
            self.hotkeys.unregister(self._registered_hotkey)
            self._registered_hotkey = ""
        self._save_config()

    def _pick_target_window(self) -> None:
        WindowPickerOverlay(self, on_pick=self._on_window_picked)

    def _on_window_picked(self, hwnd: int, title: str) -> None:
        if not hwnd:
            self._clear_target_window()
            return
        self._target_hwnd = hwnd
        label = f"{title or 'Untitled Window'} (HWND: 0x{hwnd:X})"
        self.target_var.set(label)

    def _clear_target_window(self) -> None:
        self._target_hwnd = None
        self.target_var.set("Active Foreground Window")

    def _toggle_from_hotkey(self) -> None:
        if self.engine.active_kind == "auto_keyboard":
            self.stop_pressing()
        else:
            self.start_pressing()

    def _set_running_buttons(self, running: bool) -> None:
        self.start_btn.configure(state="disabled" if running else "normal")
        self.stop_btn.configure(state="normal" if running else "disabled")

    def start_pressing(self) -> None:
        cfg = self._save_config()
        started = self.engine.start_auto_keyboard(
            cfg,
            target_hwnd=self._target_hwnd,
            on_status=lambda text: self.after(0, lambda: self.status_var.set(f"Current Status: {text}")),
            on_finished=lambda: self.after(0, lambda: self._set_running_buttons(False)),
        )
        if started:
            self._set_running_buttons(True)

    def stop_pressing(self) -> None:
        self.engine.stop_all()
        self._set_running_buttons(False)
