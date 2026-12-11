"""Main tabbed application window for Auto Typer Suite."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..dpi import get_dpi_scale, scale_px
from ..engine import AutomationEngine
from ..storage import SuiteStorage
from ..win32_input import HotkeyManager
from .auto_keyboard_tab import AutoKeyboardTab
from .auto_talker_tab import AutoTalkerTab
from .auto_typer_tab import AutoTyperTab
from .widgets import TrayController


class AutoTyperSuiteApp:
    """Unified multi-tabbed desktop keyboard automation suite."""

    def __init__(self, root: tk.Tk, storage: SuiteStorage | None = None) -> None:
        self.root = root
        self.scale = get_dpi_scale(root)
        self.storage = storage or SuiteStorage()
        self.engine = AutomationEngine()
        self.hotkeys = HotkeyManager()
        self.hotkeys.start()
        self.tray = TrayController(
            on_show=lambda: self.root.after(0, self.show_from_tray),
            on_exit=lambda: self.root.after(0, self.exit_app),
        )

        self._configure_window()
        self._configure_styles()
        self._build_ui()

        self.root.protocol("WM_DELETE_WINDOW", self.exit_app)

    def _configure_window(self) -> None:
        self.root.title("Rush Typee")
        w = scale_px(860, self.scale)
        h = scale_px(580, self.scale)
        self.root.geometry(f"{w}x{h}")
        self.root.minsize(scale_px(720, self.scale), scale_px(480, self.scale))

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        for theme in ("vista", "xpnative", "clam"):
            if theme in style.theme_names():
                style.theme_use(theme)
                break
        style.configure(".", font=("Segoe UI", 9))
        style.configure("TNotebook.Tab", padding=(scale_px(12, self.scale), scale_px(6, self.scale)))
        style.configure("Treeview", rowheight=scale_px(24, self.scale), font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=scale_px(8, self.scale))
        container.pack(fill="both", expand=True)

        self.notebook = ttk.Notebook(container)
        self.notebook.pack(fill="both", expand=True)

        self.typer_tab = AutoTyperTab(
            self.notebook,
            storage=self.storage,
            engine=self.engine,
            hotkeys=self.hotkeys,
            on_hide_tray=self.hide_to_tray,
            scale=self.scale,
        )
        self.talker_tab = AutoTalkerTab(
            self.notebook,
            storage=self.storage,
            engine=self.engine,
            hotkeys=self.hotkeys,
            on_hide_tray=self.hide_to_tray,
            on_exit=self.exit_app,
            scale=self.scale,
        )
        self.keyboard_tab = AutoKeyboardTab(
            self.notebook,
            storage=self.storage,
            engine=self.engine,
            hotkeys=self.hotkeys,
            on_hide_tray=self.hide_to_tray,
            on_exit=self.exit_app,
            scale=self.scale,
        )

        self.notebook.add(self.typer_tab, text="  Auto Typer  ")
        self.notebook.add(self.talker_tab, text="  Auto Talker  ")
        self.notebook.add(self.keyboard_tab, text="  Auto Keyboard  ")

    def hide_to_tray(self) -> None:
        self.root.withdraw()
        self.tray.show_tray()

    def show_from_tray(self) -> None:
        self.tray.stop()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def exit_app(self) -> None:
        self.engine.stop_all()
        self.hotkeys.stop()
        self.tray.stop()
        self.root.destroy()
