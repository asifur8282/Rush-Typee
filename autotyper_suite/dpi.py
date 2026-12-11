"""DPI awareness and scaling helpers for crisp Windows Tkinter rendering."""

from __future__ import annotations

import ctypes
import sys
import tkinter as tk


def enable_dpi_awareness() -> None:
    """Declare Per-Monitor DPI Awareness V2 before creating any Tk root window."""
    if sys.platform != "win32":
        return

    # 1. Try SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4)
    try:
        user32 = ctypes.windll.user32
        if hasattr(user32, "SetProcessDpiAwarenessContext"):
            if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
                return
    except Exception:
        pass

    # 2. Fallback: SetProcessDpiAwareness(PROCESS_PER_MONITOR_DPI_AWARE = 2)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass

    # 3. Legacy fallback: SetProcessDPIAware()
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def get_dpi_scale(root: tk.Misc) -> float:
    """Return the current display scale factor (e.g., 1.0, 1.25, 1.5, 2.0)."""
    try:
        dpi = float(root.winfo_fpixels("1i"))
        scale = dpi / 96.0
        return max(1.0, scale)
    except Exception:
        return 1.0


def scale_px(value: int | float, scale: float) -> int:
    """Scale a logical pixel dimension by the active DPI scale factor."""
    return max(1, int(round(value * scale)))
