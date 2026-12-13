"""Main tabbed application window for Auto Typer Suite."""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk

from ..dpi import get_dpi_scale, scale_px
from ..engine import AutomationEngine
from ..storage import SuiteStorage
from ..updater import ReleaseInfo, check_for_update, download_and_apply_update
from ..version import APP_NAME, APP_VERSION
from ..win32_input import HotkeyManager
from .auto_keyboard_tab import AutoKeyboardTab
from .auto_replier_tab import AutoReplierTab
from .auto_talker_tab import AutoTalkerTab
from .auto_typer_tab import AutoTyperTab
from .widgets import TrayController, apply_window_icon


class AutoTyperSuiteApp:
    """Unified multi-tabbed desktop keyboard automation suite."""

    def __init__(
        self,
        root: tk.Tk,
        storage: SuiteStorage | None = None,
        *,
        auto_check_updates: bool = True,
    ) -> None:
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
        self._closing = False

        self._configure_window()
        self._configure_styles()
        self._build_ui()

        self.root.protocol("WM_DELETE_WINDOW", self.exit_app)
        if auto_check_updates:
            self.root.after(1200, lambda: self.check_updates(silent=True))

    def _configure_window(self) -> None:
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        apply_window_icon(self.root)
        w = scale_px(860, self.scale)
        h = scale_px(600, self.scale)
        self.root.geometry(f"{w}x{h}")
        self.root.minsize(scale_px(720, self.scale), scale_px(500, self.scale))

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
        self.replier_tab = AutoReplierTab(
            self.notebook,
            storage=self.storage,
            engine=self.engine,
            hotkeys=self.hotkeys,
            on_hide_tray=self.hide_to_tray,
            scale=self.scale,
        )

        self.notebook.add(self.typer_tab, text="  Auto Typer  ")
        self.notebook.add(self.talker_tab, text="  Auto Talker  ")
        self.notebook.add(self.keyboard_tab, text="  Auto Keyboard  ")
        self.notebook.add(self.replier_tab, text="  Auto Replier  ")

        footer = ttk.Frame(container)
        footer.pack(fill="x", pady=(scale_px(6, self.scale), 0))
        ttk.Label(footer, text=f"{APP_NAME} v{APP_VERSION}").pack(side="left")
        ttk.Button(
            footer,
            text="Check for Updates",
            command=lambda: self.check_updates(silent=False),
        ).pack(side="right")

    def check_updates(self, *, silent: bool = False) -> None:
        def worker() -> None:
            try:
                release = check_for_update()
            except Exception as exc:
                if not silent and not self._closing:
                    self.root.after(
                        0,
                        lambda: messagebox.showwarning(
                            "Update Check Failed",
                            f"Could not check for updates:\n{exc}",
                            parent=self.root,
                        ),
                    )
                return

            if self._closing:
                return
            if release is None:
                if not silent:
                    self.root.after(
                        0,
                        lambda: messagebox.showinfo(
                            "Up to Date",
                            f"You are already running the latest version ({APP_NAME} v{APP_VERSION}).",
                            parent=self.root,
                        ),
                    )
                return

            self.root.after(0, lambda r=release: self._prompt_update(r))

        threading.Thread(target=worker, daemon=True, name="UpdateChecker").start()

    def _prompt_update(self, release: ReleaseInfo) -> None:
        if self._closing:
            return
        msg = (
            f"A newer version of {APP_NAME} (v{release.version}) is available!\n"
            f"You are currently using v{APP_VERSION}.\n\n"
            "Would you like to download and auto-update now?"
        )
        if not messagebox.askyesno("Update Available", msg, parent=self.root):
            return

        prog_win = tk.Toplevel(self.root)
        prog_win.title("Updating...")
        prog_win.transient(self.root)
        prog_win.grab_set()
        prog_win.geometry(f"{scale_px(360, self.scale)}x{scale_px(110, self.scale)}")
        status_var = tk.StringVar(value=f"Downloading {APP_NAME} v{release.version}...")
        ttk.Label(prog_win, textvariable=status_var, padding=scale_px(16, self.scale)).pack(
            fill="both", expand=True
        )

        def dl_worker() -> None:
            try:
                restarting, info = download_and_apply_update(
                    release,
                    on_progress=lambda text: self.root.after(0, lambda t=text: status_var.set(t)),
                )
            except Exception as exc:
                self.root.after(0, prog_win.destroy)
                self.root.after(
                    0,
                    lambda: messagebox.showerror(
                        "Update Failed",
                        f"Could not download update:\n{exc}",
                        parent=self.root,
                    ),
                )
                return

            self.root.after(0, prog_win.destroy)
            if restarting:
                self.root.after(0, self.exit_app)
            else:
                self.root.after(
                    0,
                    lambda: messagebox.showinfo("Update", info, parent=self.root),
                )

        threading.Thread(target=dl_worker, daemon=True, name="UpdateDownloader").start()

    def hide_to_tray(self) -> None:
        self.root.withdraw()
        self.tray.show_tray()

    def show_from_tray(self) -> None:
        self.tray.stop()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def exit_app(self) -> None:
        self._closing = True
        self.engine.stop_all()
        self.hotkeys.stop()
        self.tray.stop()
        self.root.destroy()
