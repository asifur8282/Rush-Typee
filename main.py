"""Entry point for Auto Typer Suite.

Declares Per-Monitor DPI Awareness V2 at the very top before initializing Tkinter
so the GUI renders sharply on high-DPI Windows displays.
"""

from __future__ import annotations

from autotyper_suite.dpi import enable_dpi_awareness

enable_dpi_awareness()

import tkinter as tk  # noqa: E402
from autotyper_suite.ui.app import AutoTyperSuiteApp  # noqa: E402


def main() -> None:
    root = tk.Tk()
    AutoTyperSuiteApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
