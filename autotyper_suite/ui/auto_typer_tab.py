"""Auto Typer tab and Add/Edit Record modal dialog."""

from __future__ import annotations

import time
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from ..dpi import scale_px
from ..engine import AutomationEngine
from ..models import CASE_MODE_LABELS, CASE_MODES, AutoTyperRecord
from ..storage import SuiteStorage
from ..win32_input import HotkeyManager
from .widgets import ShortcutCaptureFrame, SpecialKeysDialog


class AutoTyperDialog(tk.Toplevel):
    """Add / Edit Record modal dialog for Auto Typer."""

    def __init__(
        self,
        parent: tk.Misc,
        record: AutoTyperRecord | None = None,
        scale: float = 1.0,
    ) -> None:
        super().__init__(parent)
        self.title("Edit Auto Typer Record" if record else "Add Auto Typer Record")
        self.transient(parent)
        self.grab_set()
        self.result: AutoTyperRecord | None = None
        self._existing_id = record.id if record else None
        self._scale = scale

        self.geometry(f"{scale_px(650, scale)}x{scale_px(610, scale)}")
        self.minsize(scale_px(540, scale), scale_px(520, scale))

        pad = scale_px(12, scale)
        root = ttk.Frame(self, padding=pad)
        root.pack(fill="both", expand=True)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(2, weight=1)

        # Row 0: Shortcut key
        ttk.Label(root, text="Shortcut Key:").grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.shortcut_capture = ShortcutCaptureFrame(
            root, initial_value=record.shortcut_key if record else ""
        )
        self.shortcut_capture.grid(row=0, column=1, sticky="ew", pady=(0, 6), padx=(8, 0))

        # Row 1: Comments
        ttk.Label(root, text="Comments:").grid(row=1, column=0, sticky="w", pady=(0, 6))
        self.comment_var = tk.StringVar(value=record.comment if record else "")
        ttk.Entry(root, textvariable=self.comment_var).grid(
            row=1, column=1, sticky="ew", pady=(0, 6), padx=(8, 0)
        )

        # Row 2: Text multi-line scrollable
        ttk.Label(root, text="Text:").grid(row=2, column=0, sticky="nw", pady=(4, 6))
        text_frame = ttk.Frame(root)
        text_frame.grid(row=2, column=1, sticky="nsew", pady=(0, 6), padx=(8, 0))
        text_frame.columnconfigure(0, weight=1)
        text_frame.rowconfigure(0, weight=1)

        self.text_widget = tk.Text(text_frame, wrap="word", height=8, font=("Segoe UI", 9))
        text_vsb = ttk.Scrollbar(text_frame, orient="vertical", command=self.text_widget.yview)
        self.text_widget.configure(yscrollcommand=text_vsb.set)
        self.text_widget.grid(row=0, column=0, sticky="nsew")
        text_vsb.grid(row=0, column=1, sticky="ns")
        if record:
            self.text_widget.insert("1.0", record.text)

        # Row 3: Clipboard override
        self.clipboard_var = tk.BooleanVar(value=record.use_clipboard if record else False)
        ttk.Checkbutton(
            root,
            text="Use Clipboard Text instead of Above Text",
            variable=self.clipboard_var,
        ).grid(row=3, column=1, sticky="w", pady=(0, 6), padx=(8, 0))

        # Row 4: Delay
        ttk.Label(root, text="Time Delay For Every Character Typing (ms):").grid(
            row=4, column=0, sticky="w", pady=(0, 6)
        )
        delay_frame = ttk.Frame(root)
        delay_frame.grid(row=4, column=1, sticky="w", pady=(0, 6), padx=(8, 0))
        self.delay_var = tk.StringVar(value=str(record.delay_ms if record else 20))
        ttk.Spinbox(delay_frame, from_=0, to=60000, textvariable=self.delay_var, width=10).pack(
            side="left"
        )
        ttk.Label(delay_frame, text="Milliseconds (0 = instantaneous)").pack(
            side="left", padx=(8, 0)
        )

        # Row 5: Repeat Count & Delay Between Repeats
        ttk.Label(root, text="Repeat Count:").grid(row=5, column=0, sticky="w", pady=(0, 6))
        repeat_frame = ttk.Frame(root)
        repeat_frame.grid(row=5, column=1, sticky="w", pady=(0, 6), padx=(8, 0))
        self.repeat_var = tk.StringVar(value=str(record.repeat_count if record else 1))
        ttk.Spinbox(repeat_frame, from_=0, to=1000000, textvariable=self.repeat_var, width=8).pack(
            side="left"
        )
        ttk.Label(repeat_frame, text="(1 = once, 0 = Infinite)").pack(side="left", padx=(6, 12))
        ttk.Label(repeat_frame, text="Gap (ms):").pack(side="left")
        self.repeat_delay_var = tk.StringVar(
            value=str(record.repeat_delay_ms if record else 50)
        )
        ttk.Spinbox(
            repeat_frame, from_=0, to=60000, textvariable=self.repeat_delay_var, width=7
        ).pack(side="left", padx=(4, 0))

        # Row 6: Casing radio group
        ttk.Label(root, text="Caps Lock On :").grid(row=6, column=0, sticky="nw", pady=(4, 6))
        case_frame = ttk.LabelFrame(root, text="Casing Transformation", padding=scale_px(8, scale))
        case_frame.grid(row=6, column=1, sticky="ew", pady=(0, 6), padx=(8, 0))
        self.case_var = tk.StringVar(value=record.case_mode if record else "as_is")
        for idx, mode in enumerate(CASE_MODES):
            ttk.Radiobutton(
                case_frame,
                text=CASE_MODE_LABELS[mode],
                value=mode,
                variable=self.case_var,
            ).grid(row=idx // 2, column=idx % 2, sticky="w", padx=(0, 16), pady=2)

        # Row 7: No special key processing + Special Keys reference + Shift+Enter newline option
        special_frame = ttk.Frame(root)
        special_frame.grid(row=7, column=1, sticky="ew", pady=(0, 4), padx=(8, 0))
        self.no_special_var = tk.BooleanVar(value=record.no_special_keys if record else False)
        ttk.Checkbutton(
            special_frame,
            text="No Special Key Processing",
            variable=self.no_special_var,
        ).pack(side="left")
        ttk.Button(
            special_frame,
            text="Special Keys",
            command=lambda: SpecialKeysDialog(self, scale=self._scale),
        ).pack(side="right")

        self.shift_nl_var = tk.BooleanVar(
            value=record.newline_as_shift_enter if record else False
        )
        ttk.Checkbutton(
            root,
            text="Use Shift+Enter for New Lines (for chat apps)",
            variable=self.shift_nl_var,
        ).grid(row=8, column=1, sticky="w", pady=(0, 8), padx=(8, 0))

        # Row 9: OK / Cancel
        btn_frame = ttk.Frame(root)
        btn_frame.grid(row=9, column=0, columnspan=2, sticky="e", pady=(6, 0))
        ttk.Button(btn_frame, text="OK", command=self._on_ok, width=10).pack(side="left", padx=(0, 8))
        ttk.Button(btn_frame, text="Cancel", command=self.destroy, width=10).pack(side="left")

    def _on_ok(self) -> None:
        try:
            delay_ms = int(self.delay_var.get().strip())
            if delay_ms < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid Delay",
                "Time Delay For Every Character Typing must be a non-negative integer.",
                parent=self,
            )
            return

        try:
            repeat_count = int(self.repeat_var.get().strip())
            if repeat_count < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid Repeat Count",
                "Repeat Count must be a non-negative integer (0 = infinite).",
                parent=self,
            )
            return

        try:
            repeat_delay_ms = int(self.repeat_delay_var.get().strip())
            if repeat_delay_ms < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid Repeat Gap",
                "Gap (ms) between repeats must be a non-negative integer.",
                parent=self,
            )
            return

        text_val = self.text_widget.get("1.0", "end-1c")
        kwargs = {
            "shortcut_key": self.shortcut_capture.get(),
            "comment": self.comment_var.get().strip(),
            "text": text_val,
            "use_clipboard": self.clipboard_var.get(),
            "delay_ms": delay_ms,
            "case_mode": self.case_var.get(),
            "no_special_keys": self.no_special_var.get(),
            "repeat_count": repeat_count,
            "repeat_delay_ms": repeat_delay_ms,
            "newline_as_shift_enter": self.shift_nl_var.get(),
        }
        if self._existing_id:
            kwargs["id"] = self._existing_id
        self.result = AutoTyperRecord(**kwargs)
        self.destroy()


class PauseShortcutDialog(tk.Toplevel):
    """Modal dialog to choose how long to pause a shortcut."""

    def __init__(self, parent: tk.Misc, shortcut_label: str, scale: float = 1.0) -> None:
        super().__init__(parent)
        self.title("Pause Shortcut")
        self.transient(parent)
        self.grab_set()
        self.result_seconds: int | None = None

        self.geometry(f"{scale_px(380, scale)}x{scale_px(210, scale)}")
        self.minsize(scale_px(340, scale), scale_px(190, scale))

        frame = ttk.Frame(self, padding=scale_px(12, scale))
        frame.pack(fill="both", expand=True)

        ttk.Label(
            frame,
            text=f"Pause '{shortcut_label}' for:",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        presets = ttk.Frame(frame)
        presets.pack(fill="x", pady=(0, 10))
        for label, secs in [("30 sec", 30), ("1 min", 60), ("5 min", 300), ("15 min", 900), ("30 min", 1800)]:
            ttk.Button(
                presets,
                text=label,
                command=lambda s=secs: self._finish(s),
                width=7,
            ).pack(side="left", padx=(0, 4))

        custom = ttk.Frame(frame)
        custom.pack(fill="x", pady=(0, 12))
        ttk.Label(custom, text="Custom:").pack(side="left", padx=(0, 8))
        self.min_var = tk.StringVar(value="5")
        ttk.Spinbox(custom, from_=0, to=1440, textvariable=self.min_var, width=6).pack(side="left")
        ttk.Label(custom, text="min").pack(side="left", padx=(4, 10))
        self.sec_var = tk.StringVar(value="0")
        ttk.Spinbox(custom, from_=0, to=59, textvariable=self.sec_var, width=6).pack(side="left")
        ttk.Label(custom, text="sec").pack(side="left", padx=(4, 0))

        btns = ttk.Frame(frame)
        btns.pack(fill="x")
        ttk.Button(btns, text="Cancel", command=self.destroy, width=9).pack(side="right")
        ttk.Button(btns, text="Pause", command=self._on_custom_ok, width=9).pack(side="right", padx=(0, 6))

    def _finish(self, seconds: int) -> None:
        self.result_seconds = seconds
        self.destroy()

    def _on_custom_ok(self) -> None:
        try:
            mins = max(0, int(self.min_var.get().strip()))
            secs = max(0, int(self.sec_var.get().strip()))
        except ValueError:
            messagebox.showerror("Invalid Duration", "Minutes and seconds must be numbers.", parent=self)
            return
        total = mins * 60 + secs
        if total <= 0:
            messagebox.showerror("Invalid Duration", "Please enter a duration greater than 0 seconds.", parent=self)
            return
        self._finish(total)


class AutoTyperTab(ttk.Frame):
    """Module 1: Auto Typer (Macro & Snippet Injector)."""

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
        self.records: list[AutoTyperRecord] = self.storage.load_typer_records()
        self._registered_keys: list[str] = []
        self._paused_until: dict[str, float] = {}
        self._pause_timer_job: str | None = None

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        # Treeview
        tree_frame = ttk.Frame(self)
        tree_frame.grid(row=0, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        cols = ("sr", "shortcut", "comment", "text", "info")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("sr", text="Sr No")
        self.tree.heading("shortcut", text="Shortcut Key")
        self.tree.heading("comment", text="Comment")
        self.tree.heading("text", text="Text")
        self.tree.heading("info", text="Info")

        self.tree.column("sr", width=scale_px(55, scale), anchor="center", stretch=False)
        self.tree.column("shortcut", width=scale_px(120, scale), anchor="w")
        self.tree.column("comment", width=scale_px(160, scale), anchor="w")
        self.tree.column("text", width=scale_px(260, scale), anchor="w")
        self.tree.column("info", width=scale_px(200, scale), anchor="w")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<Double-1>", lambda _e: self.edit_selected())
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_pause_button_label())

        # Controls bar
        btn_bar = ttk.Frame(self)
        btn_bar.grid(row=1, column=0, sticky="ew", pady=(scale_px(10, scale), 0))
        ttk.Button(btn_bar, text="Add New", command=self.add_new).pack(side="left", padx=(0, 6))
        ttk.Button(btn_bar, text="Edit Selected", command=self.edit_selected).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(btn_bar, text="Delete Selected", command=self.delete_selected).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(btn_bar, text="Test Selected", command=self.test_selected).pack(
            side="left", padx=(0, 6)
        )
        self.pause_btn = ttk.Button(
            btn_bar, text="Pause Shortcut...", command=self.toggle_pause_selected
        )
        self.pause_btn.pack(side="left", padx=(0, 6))
        ttk.Button(btn_bar, text="Hide to System Tray", command=self.on_hide_tray).pack(
            side="right"
        )

        self.status_var = tk.StringVar(value="Ready (Press Esc anytime to abort macro playback)")
        ttk.Label(self, textvariable=self.status_var).grid(
            row=2, column=0, sticky="w", pady=(scale_px(6, scale), 0)
        )

        self._refresh_tree()
        self.sync_hotkeys(warn_on_conflict=False)

    def _format_remaining(self, rec_id: str) -> str | None:
        deadline = self._paused_until.get(rec_id)
        if deadline is None:
            return None
        rem = int(round(deadline - time.monotonic()))
        if rem <= 0:
            return None
        mins, secs = divmod(rem, 60)
        return f"{mins:02d}:{secs:02d}"

    def _refresh_tree(self) -> None:
        selected = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for idx, rec in enumerate(self.records, start=1):
            rem = self._format_remaining(rec.id)
            info = f"[PAUSED {rem}] {rec.info_summary()}" if rem else rec.info_summary()
            self.tree.insert(
                "",
                "end",
                iid=rec.id,
                values=(
                    idx,
                    rec.shortcut_key or "(None)",
                    rec.comment,
                    rec.preview_text(),
                    info,
                ),
            )
        if selected and self.tree.exists(selected[0]):
            self.tree.selection_set(selected[0])
        self._update_pause_button_label()

    def _update_pause_button_label(self) -> None:
        idx = self._selected_index()
        if idx is not None and self.records[idx].id in self._paused_until:
            self.pause_btn.configure(text="Resume Shortcut")
        else:
            self.pause_btn.configure(text="Pause Shortcut...")

    def _selected_index(self) -> int | None:
        sel = self.tree.selection()
        if not sel:
            return None
        target_id = sel[0]
        for idx, rec in enumerate(self.records):
            if rec.id == target_id:
                return idx
        return None

    def sync_hotkeys(self, *, warn_on_conflict: bool = True) -> None:
        for key in self._registered_keys:
            self.hotkeys.unregister(key)
        self._registered_keys.clear()

        conflicts: list[str] = []
        now = time.monotonic()
        for rec in self.records:
            if not rec.shortcut_key:
                continue
            deadline = self._paused_until.get(rec.id)
            if deadline is not None and now < deadline:
                continue
            ok, err = self.hotkeys.register(
                rec.shortcut_key,
                lambda r=rec: self._trigger_from_hotkey(r),
            )
            if ok:
                self._registered_keys.append(rec.shortcut_key)
            else:
                conflicts.append(err)

        if conflicts and warn_on_conflict:
            messagebox.showwarning(
                "Hotkey Conflict",
                "\n".join(conflicts),
                parent=self,
            )

    def _trigger_from_hotkey(self, record: AutoTyperRecord) -> None:
        if self.hotkeys._suspended:
            return
        deadline = self._paused_until.get(record.id)
        if deadline is not None and time.monotonic() < deadline:
            return
        self.after(0, lambda: self.status_var.set(f"Typing '{record.comment or record.shortcut_key}'... (Esc to abort)"))
        self.engine.run_auto_typer(
            record,
            on_done=lambda status: self.after(
                0, lambda: self.status_var.set(f"{status}: {record.comment or record.shortcut_key}")
            ),
        )

    def add_new(self) -> None:
        self.hotkeys.set_suspended(True)
        try:
            dlg = AutoTyperDialog(self, scale=self.scale)
            self.wait_window(dlg)
        finally:
            self.hotkeys.set_suspended(False)
        if dlg.result is None:
            return
        self.records.append(dlg.result)
        self.storage.save_typer_records(self.records)
        self._refresh_tree()
        self.sync_hotkeys(warn_on_conflict=True)

    def edit_selected(self) -> None:
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Select Record", "Please select a record to edit.", parent=self)
            return
        self.hotkeys.set_suspended(True)
        try:
            dlg = AutoTyperDialog(self, record=self.records[idx], scale=self.scale)
            self.wait_window(dlg)
        finally:
            self.hotkeys.set_suspended(False)
        if dlg.result is None:
            return
        self.records[idx] = dlg.result
        self.storage.save_typer_records(self.records)
        self._refresh_tree()
        self.sync_hotkeys(warn_on_conflict=True)

    def delete_selected(self) -> None:
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Select Record", "Please select a record to delete.", parent=self)
            return
        del self.records[idx]
        self.storage.save_typer_records(self.records)
        self._refresh_tree()
        self.sync_hotkeys(warn_on_conflict=False)

    def test_selected(self) -> None:
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Select Record", "Please select a record to test.", parent=self)
            return
        rec = self.records[idx]
        self.status_var.set("Running selected macro in 1.5s... Focus target window!")
        self.after(1500, lambda: self._trigger_from_hotkey(rec))

    def pause_record(self, rec_id: str, duration_seconds: int) -> None:
        """Pause a record's shortcut for `duration_seconds` and schedule automatic resume."""
        self._paused_until[rec_id] = time.monotonic() + max(1, duration_seconds)
        self.sync_hotkeys(warn_on_conflict=False)
        self._refresh_tree()
        if self._pause_timer_job is None:
            self._pause_timer_job = self.after(1000, self._tick_pause_timers)

    def resume_record(self, rec_id: str) -> None:
        """Resume a paused record immediately."""
        if rec_id in self._paused_until:
            self._paused_until.pop(rec_id, None)
            self.sync_hotkeys(warn_on_conflict=False)
            self._refresh_tree()

    def _tick_pause_timers(self) -> None:
        self._pause_timer_job = None
        now = time.monotonic()
        expired = [rid for rid, dl in self._paused_until.items() if now >= dl]
        if expired:
            for rid in expired:
                self._paused_until.pop(rid, None)
            self.sync_hotkeys(warn_on_conflict=False)
            self.status_var.set("Paused shortcut resumed automatically.")
        if self._paused_until:
            self._refresh_tree()
            self._pause_timer_job = self.after(1000, self._tick_pause_timers)
        elif expired:
            self._refresh_tree()

    def toggle_pause_selected(self) -> None:
        idx = self._selected_index()
        if idx is None:
            messagebox.showinfo("Select Record", "Please select a record to pause.", parent=self)
            return
        rec = self.records[idx]
        if not rec.shortcut_key:
            messagebox.showinfo("No Shortcut", "This record has no shortcut key assigned.", parent=self)
            return
        if rec.id in self._paused_until:
            self.resume_record(rec.id)
            self.status_var.set(f"Resumed shortcut '{rec.shortcut_key}'.")
            return
        dlg = PauseShortcutDialog(self, rec.shortcut_key, scale=self.scale)
        self.wait_window(dlg)
        if dlg.result_seconds is None:
            return
        self.pause_record(rec.id, dlg.result_seconds)
        self.status_var.set(f"Paused '{rec.shortcut_key}' for {dlg.result_seconds}s.")
