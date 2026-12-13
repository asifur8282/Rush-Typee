"""Auto Replier tab (Window/Region OCR Watcher + Keyword Auto-Reply)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from ..dpi import scale_px
from ..engine import AutomationEngine
from ..models import REPLIE_MATCH_MODES, AutoReplierConfig, AutoReplierRule
from ..ocr_watcher import capture_region, recognize_image_text
from ..storage import SuiteStorage
from ..win32_input import HotkeyManager
from .auto_keyboard_tab import WindowPickerOverlay
from .widgets import ShortcutCaptureFrame


class RegionPickerOverlay(tk.Toplevel):
    """Full-screen translucent overlay for drag-selecting a watch rectangle."""

    def __init__(
        self,
        parent: tk.Misc,
        on_pick: Callable[[tuple[int, int, int, int] | None], None],
    ) -> None:
        super().__init__(parent)
        self._on_pick = on_pick
        self._start_x = 0
        self._start_y = 0
        self._rect_id: int | None = None

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.25)
        self.configure(bg="#0f172a", cursor="crosshair")
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{sw}x{sh}+0+0")

        self.canvas = tk.Canvas(self, bg="#0f172a", highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_text(
            sw // 2,
            40,
            text="Drag to select the incoming message area (Esc to cancel)",
            fill="#ffffff",
            font=("Segoe UI", 14, "bold"),
        )

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Escape>", self._on_cancel)
        self.focus_force()

    def _on_press(self, event: tk.Event) -> None:
        self._start_x = int(event.x_root)
        self._start_y = int(event.y_root)
        if self._rect_id is not None:
            self.canvas.delete(self._rect_id)
        self._rect_id = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y, outline="#38bdf8", width=3, fill="#1d4ed8"
        )

    def _on_drag(self, event: tk.Event) -> None:
        if self._rect_id is not None:
            sx = self._start_x - self.winfo_rootx()
            sy = self._start_y - self.winfo_rooty()
            self.canvas.coords(self._rect_id, sx, sy, event.x, event.y)

    def _on_release(self, event: tk.Event) -> None:
        x1, y1 = self._start_x, self._start_y
        x2, y2 = int(event.x_root), int(event.y_root)
        self.destroy()
        if abs(x2 - x1) < 10 or abs(y2 - y1) < 10:
            self._on_pick(None)
        else:
            self._on_pick((min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)))

    def _on_cancel(self, _event: tk.Event) -> None:
        self.destroy()
        self._on_pick(None)


class AutoReplierRuleDialog(tk.Toplevel):
    """Add / Edit modal for an Auto Replier keyword rule."""

    def __init__(
        self,
        parent: tk.Misc,
        rule: AutoReplierRule | None = None,
        scale: float = 1.0,
    ) -> None:
        super().__init__(parent)
        self.title("Edit Auto Reply Rule" if rule else "Add Auto Reply Rule")
        self.transient(parent)
        self.grab_set()
        self.result: AutoReplierRule | None = None
        self._existing_id = rule.id if rule else None

        self.geometry(f"{scale_px(520, scale)}x{scale_px(360, scale)}")
        self.minsize(scale_px(440, scale), scale_px(310, scale))

        frame = ttk.Frame(self, padding=scale_px(12, scale))
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(2, weight=1)

        ttk.Label(frame, text="Keyword / Pattern:").grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.kw_var = tk.StringVar(value=rule.keyword if rule else "")
        kw_entry = ttk.Entry(frame, textvariable=self.kw_var)
        kw_entry.grid(row=0, column=1, sticky="ew", pady=(0, 6), padx=(8, 0))
        kw_entry.focus_set()

        ttk.Label(frame, text="Match Mode:").grid(row=1, column=0, sticky="w", pady=(0, 6))
        self.mode_var = tk.StringVar(value=rule.match_mode if rule else "contains")
        ttk.Combobox(
            frame,
            textvariable=self.mode_var,
            values=REPLIE_MATCH_MODES,
            state="readonly",
            width=16,
        ).grid(row=1, column=1, sticky="w", pady=(0, 6), padx=(8, 0))

        ttk.Label(frame, text="Reply Text:").grid(row=2, column=0, sticky="nw", pady=(4, 6))
        self.reply_text = tk.Text(frame, wrap="word", height=5, font=("Segoe UI", 9))
        self.reply_text.grid(row=2, column=1, sticky="nsew", pady=(0, 6), padx=(8, 0))
        if rule:
            self.reply_text.insert("1.0", rule.reply_text)

        opts = ttk.Frame(frame)
        opts.grid(row=3, column=1, sticky="ew", pady=(0, 6), padx=(8, 0))
        self.enter_var = tk.BooleanVar(value=rule.enter_after if rule else True)
        ttk.Checkbutton(opts, text="Press Enter After Reply", variable=self.enter_var).pack(
            side="left"
        )
        self.enabled_var = tk.BooleanVar(value=rule.enabled if rule else True)
        ttk.Checkbutton(opts, text="Enabled", variable=self.enabled_var).pack(
            side="left", padx=(14, 0)
        )

        cd_row = ttk.Frame(frame)
        cd_row.grid(row=4, column=1, sticky="w", pady=(0, 10), padx=(8, 0))
        ttk.Label(cd_row, text="Cooldown (sec):").pack(side="left")
        self.cd_var = tk.StringVar(value=str(rule.cooldown_sec if rule else 30))
        ttk.Spinbox(cd_row, from_=0, to=86400, textvariable=self.cd_var, width=8).pack(
            side="left", padx=(6, 0)
        )

        btns = ttk.Frame(frame)
        btns.grid(row=5, column=0, columnspan=2, sticky="e")
        ttk.Button(btns, text="OK", command=self._on_ok, width=10).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Cancel", command=self.destroy, width=10).pack(side="left")

    def _on_ok(self) -> None:
        try:
            cd = max(0, int(self.cd_var.get().strip()))
        except ValueError:
            messagebox.showerror("Invalid Cooldown", "Cooldown must be a non-negative integer.", parent=self)
            return
        kw = self.kw_var.get().strip()
        mode = self.mode_var.get()
        if mode != "any" and not kw:
            messagebox.showerror("Missing Keyword", "Please enter a keyword (or choose 'any' mode).", parent=self)
            return
        reply = self.reply_text.get("1.0", "end-1c")
        if not reply:
            messagebox.showerror("Missing Reply", "Please enter a reply message.", parent=self)
            return

        kwargs = {
            "keyword": kw or "*",
            "match_mode": mode,
            "reply_text": reply,
            "enter_after": self.enter_var.get(),
            "cooldown_sec": cd,
            "enabled": self.enabled_var.get(),
        }
        if self._existing_id:
            kwargs["id"] = self._existing_id
        self.result = AutoReplierRule(**kwargs)
        self.destroy()


class AutoReplierTab(ttk.Frame):
    """Module 4: Auto Replier (Region OCR + Keyword Auto-Reply)."""

    def __init__(
        self,
        parent: tk.Misc,
        storage: SuiteStorage,
        engine: AutomationEngine,
        hotkeys: HotkeyManager,
        on_hide_tray: Callable[[], None],
        scale: float = 1.0,
    ) -> None:
        super().__init__(parent, padding=scale_px(10, scale))
        self.storage = storage
        self.engine = engine
        self.hotkeys = hotkeys
        self.on_hide_tray = on_hide_tray
        self.scale = scale
        self.config_data: AutoReplierConfig = self.storage.load_replier_config()
        self._registered_hotkey: str = ""
        self._target_hwnd: int | None = None

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # 1. Watch Region & Target Window
        watch_frame = ttk.LabelFrame(
            self, text="Watch Area & Target Window", padding=scale_px(8, scale)
        )
        watch_frame.grid(row=0, column=0, sticky="ew", pady=(0, scale_px(8, scale)))
        watch_frame.columnconfigure(1, weight=1)

        ttk.Button(watch_frame, text="Select Watch Region...", command=self._pick_region).grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        self.region_var = tk.StringVar(value=self._format_region(self.config_data.watch_region))
        ttk.Label(watch_frame, textvariable=self.region_var).grid(
            row=0, column=1, sticky="w", padx=(10, 10), pady=(0, 4)
        )
        ttk.Button(watch_frame, text="Test OCR", command=self._test_ocr).grid(
            row=0, column=2, sticky="e", pady=(0, 4)
        )

        ttk.Button(watch_frame, text="Target Window...", command=self._pick_window).grid(
            row=1, column=0, sticky="w"
        )
        self.target_var = tk.StringVar(value="Active Foreground Window")
        ttk.Label(watch_frame, textvariable=self.target_var).grid(
            row=1, column=1, sticky="w", padx=(10, 10)
        )
        ttk.Button(watch_frame, text="Clear Target", command=self._clear_window).grid(
            row=1, column=2, sticky="e"
        )

        # 2. Rules Treeview
        tree_frame = ttk.Frame(self)
        tree_frame.grid(row=1, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        cols = ("sr", "enabled", "keyword", "mode", "reply", "cooldown")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("sr", text="Sr")
        self.tree.heading("enabled", text="Active")
        self.tree.heading("keyword", text="Keyword")
        self.tree.heading("mode", text="Mode")
        self.tree.heading("reply", text="Reply Message")
        self.tree.heading("cooldown", text="Cooldown (s)")

        self.tree.column("sr", width=scale_px(45, scale), anchor="center", stretch=False)
        self.tree.column("enabled", width=scale_px(60, scale), anchor="center", stretch=False)
        self.tree.column("keyword", width=scale_px(140, scale), anchor="w")
        self.tree.column("mode", width=scale_px(80, scale), anchor="center")
        self.tree.column("reply", width=scale_px(300, scale), anchor="w")
        self.tree.column("cooldown", width=scale_px(90, scale), anchor="center")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<Double-1>", lambda _e: self.edit_selected())

        # Rule buttons
        r_bar = ttk.Frame(self)
        r_bar.grid(row=2, column=0, sticky="ew", pady=(scale_px(8, scale), 0))
        ttk.Button(r_bar, text="Add Rule", command=self.add_rule).pack(side="left", padx=(0, 6))
        ttk.Button(r_bar, text="Edit Selected", command=self.edit_selected).pack(side="left", padx=(0, 6))
        ttk.Button(r_bar, text="Delete Selected", command=self.delete_selected).pack(side="left")

        # 3. Settings & Hotkey
        cfg_frame = ttk.LabelFrame(self, text="Watcher Settings", padding=scale_px(8, scale))
        cfg_frame.grid(row=3, column=0, sticky="ew", pady=(scale_px(8, scale), 0))
        cfg_frame.columnconfigure(5, weight=1)

        ttk.Label(cfg_frame, text="Poll (ms):").grid(row=0, column=0, sticky="w")
        self.poll_var = tk.StringVar(value=str(self.config_data.poll_interval_ms))
        ttk.Spinbox(cfg_frame, from_=300, to=60000, textvariable=self.poll_var, width=8).grid(
            row=0, column=1, sticky="w", padx=(4, 12)
        )

        ttk.Label(cfg_frame, text="Type Delay (ms):").grid(row=0, column=2, sticky="w")
        self.delay_var = tk.StringVar(value=str(self.config_data.delay_ms))
        ttk.Spinbox(cfg_frame, from_=0, to=5000, textvariable=self.delay_var, width=7).grid(
            row=0, column=3, sticky="w", padx=(4, 12)
        )

        ttk.Label(cfg_frame, text="Hotkey:").grid(row=0, column=4, sticky="w")
        hk_row = ttk.Frame(cfg_frame)
        hk_row.grid(row=0, column=5, sticky="ew", padx=(4, 0))
        self.hotkey_capture = ShortcutCaptureFrame(
            hk_row, initial_value=self.config_data.hotkey, show_clear=False, width=14
        )
        self.hotkey_capture.pack(side="left", fill="x", expand=True)
        self.hotkey_capture.entry.bind("<FocusIn>", lambda _e: self.hotkeys.set_suspended(True))
        self.hotkey_capture.entry.bind("<FocusOut>", lambda _e: self.hotkeys.set_suspended(False))
        ttk.Button(hk_row, text="Assign", command=self.assign_hotkey).pack(side="left", padx=(4, 0))
        ttk.Button(hk_row, text="Clear", command=self.clear_hotkey).pack(side="left", padx=(4, 0))

        # 4. Bottom Start/Stop + Status
        bottom = ttk.Frame(self)
        bottom.grid(row=4, column=0, sticky="ew", pady=(scale_px(8, scale), 0))
        self.start_btn = ttk.Button(bottom, text="Start Watching", command=self.toggle_watching)
        self.start_btn.pack(side="left")
        self.status_var = tk.StringVar(value="Idle")
        ttk.Label(bottom, textvariable=self.status_var, font=("Segoe UI", 9, "bold")).pack(
            side="left", padx=(12, 0)
        )
        ttk.Button(bottom, text="Hide to System Tray", command=self.on_hide_tray).pack(side="right")

        self._refresh_tree()
        if self.config_data.hotkey:
            self._register_current_hotkey(warn=False)

    @staticmethod
    def _format_region(region: list[int] | None) -> str:
        if not region or len(region) != 4:
            return "Not Set (Click 'Select Watch Region...')"
        return f"({region[0]}, {region[1]}) -> ({region[2]}, {region[3]})"

    def _save_settings(self) -> None:
        try:
            self.config_data.poll_interval_ms = max(300, int(self.poll_var.get().strip()))
        except ValueError:
            self.config_data.poll_interval_ms = 1500
            self.poll_var.set("1500")
        try:
            self.config_data.delay_ms = max(0, int(self.delay_var.get().strip()))
        except ValueError:
            self.config_data.delay_ms = 10
            self.delay_var.set("10")
        self.storage.save_replier_config(self.config_data)

    def _refresh_tree(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for idx, rule in enumerate(self.config_data.rules, start=1):
            self.tree.insert(
                "",
                "end",
                iid=rule.id,
                values=(
                    idx,
                    "Yes" if rule.enabled else "No",
                    rule.keyword,
                    rule.match_mode,
                    rule.reply_text.replace("\n", " "),
                    rule.cooldown_sec,
                ),
            )

    def _selected_index(self) -> int | None:
        sel = self.tree.selection()
        if not sel:
            return None
        tid = sel[0]
        for idx, r in enumerate(self.config_data.rules):
            if r.id == tid:
                return idx
        return None

    def _pick_region(self) -> None:
        RegionPickerOverlay(self, on_pick=self._on_region_picked)

    def _on_region_picked(self, rect: tuple[int, int, int, int] | None) -> None:
        if rect is None:
            return
        self.config_data.watch_region = list(rect)
        self.region_var.set(self._format_region(self.config_data.watch_region))
        self._save_settings()

    def _test_ocr(self) -> None:
        if not self.config_data.watch_region:
            messagebox.showinfo("No Region", "Please select a Watch Region first.", parent=self)
            return
        try:
            img = capture_region(self.config_data.watch_region)
            text = recognize_image_text(img)
        except Exception as exc:
            messagebox.showerror("OCR Error", f"OCR failed:\n{exc}", parent=self)
            return
        messagebox.showinfo(
            "OCR Preview",
            text if text else "(No text detected in the selected region)",
            parent=self,
        )

    def _pick_window(self) -> None:
        WindowPickerOverlay(self, on_pick=self._on_window_picked)

    def _on_window_picked(self, hwnd: int, title: str) -> None:
        if not hwnd:
            self._clear_window()
            return
        self._target_hwnd = hwnd
        self.target_var.set(f"{title or 'Untitled Window'} (HWND: 0x{hwnd:X})")

    def _clear_window(self) -> None:
        self._target_hwnd = None
        self.target_var.set("Active Foreground Window")

    def add_rule(self) -> None:
        self.hotkeys.set_suspended(True)
        try:
            dlg = AutoReplierRuleDialog(self, scale=self.scale)
            self.wait_window(dlg)
        finally:
            self.hotkeys.set_suspended(False)
        if dlg.result is None:
            return
        self.config_data.rules.append(dlg.result)
        self._save_settings()
        self._refresh_tree()

    def edit_selected(self) -> None:
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Select Rule", "Please select a rule to edit.", parent=self)
            return
        self.hotkeys.set_suspended(True)
        try:
            dlg = AutoReplierRuleDialog(self, rule=self.config_data.rules[idx], scale=self.scale)
            self.wait_window(dlg)
        finally:
            self.hotkeys.set_suspended(False)
        if dlg.result is None:
            return
        self.config_data.rules[idx] = dlg.result
        self._save_settings()
        self._refresh_tree()

    def delete_selected(self) -> None:
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Select Rule", "Please select a rule to delete.", parent=self)
            return
        del self.config_data.rules[idx]
        self._save_settings()
        self._refresh_tree()

    def _register_current_hotkey(self, *, warn: bool = True) -> bool:
        if self._registered_hotkey:
            self.hotkeys.unregister(self._registered_hotkey)
            self._registered_hotkey = ""
        key = self.config_data.hotkey.strip()
        if not key:
            return True
        ok, err = self.hotkeys.register(key, lambda: self.after(0, self.toggle_watching))
        if ok:
            self._registered_hotkey = key
            return True
        if warn:
            messagebox.showwarning("Hotkey Conflict", err, parent=self)
        return False

    def assign_hotkey(self) -> None:
        self.config_data.hotkey = self.hotkey_capture.get()
        self._save_settings()
        self._register_current_hotkey(warn=True)

    def clear_hotkey(self) -> None:
        self.hotkey_capture.clear()
        self.config_data.hotkey = ""
        if self._registered_hotkey:
            self.hotkeys.unregister(self._registered_hotkey)
            self._registered_hotkey = ""
        self._save_settings()

    def toggle_watching(self) -> None:
        self._save_settings()
        started = self.engine.toggle_auto_replier(
            self.config_data,
            target_hwnd=self._target_hwnd,
            on_status=lambda s: self.after(0, lambda text=s: self.status_var.set(text)),
            on_log=lambda msg: self.after(0, lambda m=msg: self.status_var.set(m)),
            on_finished=lambda: self.after(
                0, lambda: self.start_btn.configure(text="Start Watching")
            ),
        )
        if started:
            self.start_btn.configure(text="Stop Watching")
