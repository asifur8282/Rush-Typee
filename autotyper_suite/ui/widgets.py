"""Shared DPI-aware Tkinter widgets, shortcut capture, cheat sheet, and system tray."""

from __future__ import annotations

import ctypes
import sys
import threading
import tkinter as tk
from tkinter import ttk
from typing import Callable

from PIL import Image, ImageDraw
import pystray

from ..dpi import scale_px
from ..macro_parser import SPECIAL_KEYS_REFERENCE
from ..version import APP_NAME, resource_path


_MODIFIER_KEYSYMS = {
    "Shift_L",
    "Shift_R",
    "Control_L",
    "Control_R",
    "Alt_L",
    "Alt_R",
    "Win_L",
    "Win_R",
    "Super_L",
    "Super_R",
}

_KEYSYM_ALIASES = {
    "space": "Spacebar",
    "Return": "Enter",
    "BackSpace": "Backspace",
    "Escape": "Esc",
    "Delete": "Delete",
    "Prior": "PgUp",
    "Next": "PgDn",
    "Left": "Left",
    "Right": "Right",
    "Up": "Up",
    "Down": "Down",
    "Home": "Home",
    "End": "End",
    "Insert": "Insert",
    "Tab": "Tab",
}


class ShortcutCaptureFrame(ttk.Frame):
    """Read-only shortcut key capture box with an optional Clear button."""

    def __init__(
        self,
        parent: tk.Misc,
        initial_value: str = "",
        *,
        show_clear: bool = True,
        width: int = 20,
    ) -> None:
        super().__init__(parent)
        self.var = tk.StringVar(value=initial_value)
        self.entry = ttk.Entry(self, textvariable=self.var, state="readonly", width=width)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<KeyPress>", self._on_key_press)

        if show_clear:
            self.clear_btn = ttk.Button(self, text="Clear", command=self.clear)
            self.clear_btn.pack(side="left", padx=(6, 0))

    def get(self) -> str:
        return self.var.get().strip()

    def set(self, value: str) -> None:
        self.var.set(value.strip())

    def clear(self) -> None:
        self.var.set("")

    def _on_key_press(self, event: tk.Event) -> str:
        keysym = event.keysym
        if keysym in _MODIFIER_KEYSYMS:
            return "break"

        mods: list[str] = []
        if sys.platform == "win32":
            u32 = ctypes.windll.user32
            if u32.GetKeyState(0x11) & 0x8000:
                mods.append("Ctrl")
            if u32.GetKeyState(0x12) & 0x8000:
                mods.append("Alt")
            if u32.GetKeyState(0x10) & 0x8000:
                mods.append("Shift")
        else:
            state = int(event.state)
            if state & 0x0004:
                mods.append("Ctrl")
            if state & 0x20000:
                mods.append("Alt")
            if state & 0x0001:
                mods.append("Shift")

        key_name = _KEYSYM_ALIASES.get(keysym)
        if key_name is None:
            if keysym.startswith("F") and keysym[1:].isdigit():
                key_name = keysym
            elif len(keysym) == 1 and keysym.isalnum():
                key_name = keysym.upper()
            else:
                key_name = keysym.capitalize()

        self.var.set("+".join([*mods, key_name]))
        return "break"


class SpecialKeysDialog(tk.Toplevel):
    """Quick-reference modal listing all supported special key tokens and modifiers."""

    def __init__(self, parent: tk.Misc, scale: float = 1.0) -> None:
        super().__init__(parent)
        self.title("Special Keys Reference")
        self.transient(parent)
        self.grab_set()
        self.geometry(f"{scale_px(560, scale)}x{scale_px(440, scale)}")
        self.minsize(scale_px(440, scale), scale_px(320, scale))

        frame = ttk.Frame(self, padding=scale_px(12, scale))
        frame.pack(fill="both", expand=True)

        ttk.Label(
            frame,
            text="Supported Special Key Tokens & Modifier Prefixes",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, scale_px(8, scale)))

        cols = ("action", "tokens")
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        tree.heading("action", text="Key / Feature")
        tree.heading("tokens", text="Token(s) / Syntax")
        tree.column("action", width=scale_px(180, scale), anchor="w")
        tree.column("tokens", width=scale_px(320, scale), anchor="w")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)

        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        for action, tokens in SPECIAL_KEYS_REFERENCE:
            tree.insert("", "end", values=(action, tokens))

        btn_bar = ttk.Frame(self, padding=(scale_px(12, scale), 0, scale_px(12, scale), scale_px(12, scale)))
        btn_bar.pack(fill="x")
        ttk.Button(btn_bar, text="Close", command=self.destroy).pack(side="right")


def apply_window_icon(window: tk.Wm) -> None:
    """Apply the Rush Typee icon to a Tk root or Toplevel window."""
    ico = resource_path("assets/logo.ico")
    if ico.exists():
        try:
            window.iconbitmap(default=str(ico))
            return
        except Exception:
            pass
    png = resource_path("assets/logo.png")
    if png.exists():
        try:
            photo = tk.PhotoImage(file=str(png))
            window.iconphoto(True, photo)
            setattr(window, "_icon_ref", photo)
        except Exception:
            pass


def _create_tray_image() -> Image.Image:
    """Load the Rush Typee PNG logo or create a crisp fallback icon."""
    png = resource_path("assets/logo.png")
    if png.exists():
        try:
            return Image.open(png).convert("RGBA")
        except Exception:
            pass
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([4, 4, 60, 60], radius=12, fill=(30, 64, 175, 255), outline=(147, 197, 253, 255), width=3)
    draw.rounded_rectangle([12, 12, 52, 48], radius=6, fill=(59, 130, 246, 255))
    draw.text((22, 18), "RT", fill=(255, 255, 255, 255))
    return img


class TrayController:
    """Manages the Windows notification area (system tray) icon."""

    def __init__(self, on_show: Callable[[], None], on_exit: Callable[[], None]) -> None:
        self._on_show = on_show
        self._on_exit = on_exit
        self._icon: pystray.Icon | None = None
        self._thread: threading.Thread | None = None

    def show_tray(self) -> None:
        if self._icon is not None:
            return
        menu = pystray.Menu(
            pystray.MenuItem("Show", lambda _icon, _item: self._on_show(), default=True),
            pystray.MenuItem("Exit", lambda _icon, _item: self._on_exit()),
        )
        self._icon = pystray.Icon("RushTypee", _create_tray_image(), "Rush Typee", menu)
        self._thread = threading.Thread(target=self._icon.run, daemon=True, name="SystemTray")
        self._thread.start()

    def stop(self) -> None:
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None
