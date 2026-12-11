"""Auto Talker tab (Sequential Message Queue Typer)."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable

from ..dpi import scale_px
from ..engine import AutomationEngine
from ..models import AutoTalkerConfig, AutoTalkerMessage
from ..storage import SuiteStorage
from ..win32_input import HotkeyManager
from .widgets import ShortcutCaptureFrame


class AutoTalkerMessageDialog(tk.Toplevel):
    """Add / Edit dialog for a single Auto Talker queue message."""

    def __init__(
        self,
        parent: tk.Misc,
        msg: AutoTalkerMessage | None = None,
        scale: float = 1.0,
    ) -> None:
        super().__init__(parent)
        self.title("Edit Message" if msg else "Add Message")
        self.transient(parent)
        self.grab_set()
        self.result: AutoTalkerMessage | None = None
        self._existing_id = msg.id if msg else None

        self.geometry(f"{scale_px(480, scale)}x{scale_px(260, scale)}")
        self.minsize(scale_px(400, scale), scale_px(220, scale))

        frame = ttk.Frame(self, padding=scale_px(12, scale))
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Message:").grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.msg_var = tk.StringVar(value=msg.message if msg else "")
        msg_entry = ttk.Entry(frame, textvariable=self.msg_var)
        msg_entry.grid(row=0, column=1, sticky="ew", pady=(0, 8), padx=(8, 0))
        msg_entry.focus_set()

        ttk.Label(frame, text="Delay (ms):").grid(row=1, column=0, sticky="w", pady=(0, 8))
        self.delay_var = tk.StringVar(value=str(msg.delay_ms if msg else 1000))
        ttk.Spinbox(frame, from_=0, to=3600000, textvariable=self.delay_var, width=12).grid(
            row=1, column=1, sticky="w", pady=(0, 8), padx=(8, 0)
        )

        self.enter_before_var = tk.BooleanVar(value=msg.enter_before if msg else False)
        ttk.Checkbutton(
            frame,
            text="Press Enter Before Typing Message",
            variable=self.enter_before_var,
        ).grid(row=2, column=1, sticky="w", pady=(0, 4), padx=(8, 0))

        self.enter_after_var = tk.BooleanVar(value=msg.enter_after if msg else True)
        ttk.Checkbutton(
            frame,
            text="Press Enter After Typing Message",
            variable=self.enter_after_var,
        ).grid(row=3, column=1, sticky="w", pady=(0, 12), padx=(8, 0))

        btns = ttk.Frame(frame)
        btns.grid(row=4, column=0, columnspan=2, sticky="e")
        ttk.Button(btns, text="OK", command=self._on_ok, width=10).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Cancel", command=self.destroy, width=10).pack(side="left")

        self.bind("<Return>", lambda _e: self._on_ok())

    def _on_ok(self) -> None:
        try:
            delay_ms = int(self.delay_var.get().strip())
            if delay_ms < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Delay", "Delay must be a non-negative integer.", parent=self)
            return

        kwargs = {
            "message": self.msg_var.get(),
            "delay_ms": delay_ms,
            "enter_before": self.enter_before_var.get(),
            "enter_after": self.enter_after_var.get(),
        }
        if self._existing_id:
            kwargs["id"] = self._existing_id
        self.result = AutoTalkerMessage(**kwargs)
        self.destroy()


class AutoTalkerTab(ttk.Frame):
    """Module 2: Auto Talker (Sequential Message Queue Typer)."""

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
        self.config_data: AutoTalkerConfig = self.storage.load_talker_config()
        self._registered_hotkey: str = ""

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # Header
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, scale_px(6, scale)))
        ttk.Label(
            header,
            text="List of Messages to be Typed onto Application with Focus",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        self.menu_btn = ttk.Menubutton(header, text="Menu")
        menu = tk.Menu(self.menu_btn, tearoff=0)
        menu.add_command(label="Save List", command=self.save_list)
        menu.add_command(label="Load List", command=self.load_list)
        menu.add_command(label="Clear List", command=self.clear_list)
        menu.add_separator()
        menu.add_command(label="Exit", command=self.on_exit)
        self.menu_btn["menu"] = menu
        self.menu_btn.pack(side="right")

        # Treeview
        tree_frame = ttk.Frame(self)
        tree_frame.grid(row=1, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        cols = ("sr", "message", "delay", "enter_before", "enter_after")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("sr", text="Sr")
        self.tree.heading("message", text="Message")
        self.tree.heading("delay", text="Delay (ms)")
        self.tree.heading("enter_before", text="Enter Before")
        self.tree.heading("enter_after", text="Enter After")

        self.tree.column("sr", width=scale_px(50, scale), anchor="center", stretch=False)
        self.tree.column("message", width=scale_px(380, scale), anchor="w")
        self.tree.column("delay", width=scale_px(95, scale), anchor="center")
        self.tree.column("enter_before", width=scale_px(95, scale), anchor="center")
        self.tree.column("enter_after", width=scale_px(95, scale), anchor="center")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<Double-1>", lambda _e: self.edit_selected())

        # Queue controls
        q_bar = ttk.Frame(self)
        q_bar.grid(row=2, column=0, sticky="ew", pady=(scale_px(8, scale), 0))
        ttk.Button(q_bar, text="Add New (Enter)", command=self.add_new).pack(side="left", padx=(0, 6))
        ttk.Button(q_bar, text="Edit Selected", command=self.edit_selected).pack(side="left", padx=(0, 6))
        ttk.Button(q_bar, text="Delete Selected", command=self.delete_selected).pack(side="left", padx=(0, 12))

        self.random_var = tk.BooleanVar(value=self.config_data.random_order)
        ttk.Checkbutton(
            q_bar,
            text="Random Order",
            variable=self.random_var,
            command=self._save_settings,
        ).pack(side="left")

        # Playback & loop controls
        play_frame = ttk.LabelFrame(self, text="Playback & Loop Controls", padding=scale_px(8, scale))
        play_frame.grid(row=3, column=0, sticky="ew", pady=(scale_px(8, scale), 0))
        play_frame.columnconfigure(1, weight=1)

        ttk.Label(play_frame, text="Start / Stop Hotkey:").grid(row=0, column=0, sticky="w", pady=(0, 6))
        hk_row = ttk.Frame(play_frame)
        hk_row.grid(row=0, column=1, sticky="ew", pady=(0, 6), padx=(8, 0))
        self.hotkey_capture = ShortcutCaptureFrame(
            hk_row, initial_value=self.config_data.hotkey, show_clear=False, width=18
        )
        self.hotkey_capture.pack(side="left", fill="x", expand=True)
        self.hotkey_capture.entry.bind("<FocusIn>", lambda _e: self.hotkeys.set_suspended(True))
        self.hotkey_capture.entry.bind("<FocusOut>", lambda _e: self.hotkeys.set_suspended(False))
        ttk.Button(hk_row, text="Assign", command=self.assign_hotkey).pack(side="left", padx=(6, 0))
        ttk.Button(hk_row, text="Clear", command=self.clear_hotkey).pack(side="left", padx=(6, 0))

        ttk.Label(play_frame, text="Number of Times Text Must be Typed:").grid(
            row=1, column=0, sticky="w"
        )
        loop_row = ttk.Frame(play_frame)
        loop_row.grid(row=1, column=1, sticky="w", padx=(8, 0))
        self.repeat_var = tk.StringVar(value=str(self.config_data.repeat_count))
        spin = ttk.Spinbox(
            loop_row,
            from_=0,
            to=1000000,
            textvariable=self.repeat_var,
            width=10,
            command=self._save_settings,
        )
        spin.pack(side="left")
        spin.bind("<FocusOut>", lambda _e: self._save_settings())
        ttk.Label(loop_row, text="(0 = Infinite until stopped)").pack(side="left", padx=(8, 0))

        # Bottom bar
        bottom = ttk.Frame(self)
        bottom.grid(row=4, column=0, sticky="ew", pady=(scale_px(8, scale), 0))
        ttk.Button(bottom, text="Start / Stop", command=self.toggle_playback).pack(side="left")
        self.status_var = tk.StringVar(value="Idle")
        ttk.Label(bottom, textvariable=self.status_var).pack(side="left", padx=(12, 0))
        ttk.Button(bottom, text="Hide to System Tray", command=self.on_hide_tray).pack(side="right")

        self._refresh_tree()
        if self.config_data.hotkey:
            self._register_current_hotkey(warn=False)

    def _refresh_tree(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for idx, msg in enumerate(self.config_data.messages, start=1):
            self.tree.insert(
                "",
                "end",
                iid=msg.id,
                values=(
                    idx,
                    msg.message,
                    msg.delay_ms,
                    "Yes" if msg.enter_before else "No",
                    "Yes" if msg.enter_after else "No",
                ),
            )

    def _selected_index(self) -> int | None:
        sel = self.tree.selection()
        if not sel:
            return None
        target_id = sel[0]
        for idx, msg in enumerate(self.config_data.messages):
            if msg.id == target_id:
                return idx
        return None

    def _save_settings(self) -> None:
        self.config_data.random_order = self.random_var.get()
        try:
            self.config_data.repeat_count = max(0, int(self.repeat_var.get().strip()))
        except ValueError:
            self.config_data.repeat_count = 5
            self.repeat_var.set("5")
        self.storage.save_talker_config(self.config_data)

    def _register_current_hotkey(self, *, warn: bool = True) -> bool:
        if self._registered_hotkey:
            self.hotkeys.unregister(self._registered_hotkey)
            self._registered_hotkey = ""
        key = self.config_data.hotkey.strip()
        if not key:
            return True
        ok, err = self.hotkeys.register(key, lambda: self.after(0, self.toggle_playback))
        if ok:
            self._registered_hotkey = key
            return True
        if warn:
            messagebox.showwarning("Hotkey Conflict", err, parent=self)
        return False

    def assign_hotkey(self) -> None:
        self.config_data.hotkey = self.hotkey_capture.get()
        self.storage.save_talker_config(self.config_data)
        self._register_current_hotkey(warn=True)

    def clear_hotkey(self) -> None:
        self.hotkey_capture.clear()
        self.config_data.hotkey = ""
        if self._registered_hotkey:
            self.hotkeys.unregister(self._registered_hotkey)
            self._registered_hotkey = ""
        self.storage.save_talker_config(self.config_data)

    def add_new(self) -> None:
        self.hotkeys.set_suspended(True)
        try:
            dlg = AutoTalkerMessageDialog(self, scale=self.scale)
            self.wait_window(dlg)
        finally:
            self.hotkeys.set_suspended(False)
        if dlg.result is None:
            return
        self.config_data.messages.append(dlg.result)
        self._save_settings()
        self._refresh_tree()

    def edit_selected(self) -> None:
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Select Message", "Please select a message to edit.", parent=self)
            return
        self.hotkeys.set_suspended(True)
        try:
            dlg = AutoTalkerMessageDialog(self, msg=self.config_data.messages[idx], scale=self.scale)
            self.wait_window(dlg)
        finally:
            self.hotkeys.set_suspended(False)
        if dlg.result is None:
            return
        self.config_data.messages[idx] = dlg.result
        self._save_settings()
        self._refresh_tree()

    def delete_selected(self) -> None:
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Select Message", "Please select a message to delete.", parent=self)
            return
        del self.config_data.messages[idx]
        self._save_settings()
        self._refresh_tree()

    def save_list(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Save Auto Talker List",
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return
        self._save_settings()
        self.storage.export_talker_list(Path(path), self.config_data)

    def load_list(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Load Auto Talker List",
            filetypes=[("JSON Files", "*.json"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            loaded = self.storage.import_talker_list(Path(path))
        except Exception as exc:
            messagebox.showerror("Load Failed", f"Could not load list: {exc}", parent=self)
            return
        self.config_data.messages = loaded.messages
        self._save_settings()
        self._refresh_tree()

    def clear_list(self) -> None:
        if messagebox.askyesno("Clear List", "Remove all messages from the queue?", parent=self):
            self.config_data.messages.clear()
            self._save_settings()
            self._refresh_tree()

    def toggle_playback(self) -> None:
        self._save_settings()
        self.engine.toggle_auto_talker(
            self.config_data,
            on_status=lambda text: self.after(0, lambda: self.status_var.set(text)),
        )
