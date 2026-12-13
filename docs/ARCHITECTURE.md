# Rush Typee — Architecture & Developer Guide

## Overview
**Rush Typee** is a modular Windows desktop automation suite written in Python 3 with `tkinter`/`ttk`, `ctypes` Win32 bindings, `Pillow`, and `pystray`.

```text
e:\Auto Typer\
├── main.py                        # Entry point (enables DPI awareness before Tk init)
├── app.manifest                   # Per-Monitor V2 DPI manifest for PyInstaller .exe
├── assets/
│   ├── logo.ico                   # Multi-resolution Windows icon (16..256 px)
│   └── logo.png                   # 256x256 PNG logo for UI / tray / README
├── autotyper_suite/
│   ├── dpi.py                     # Per-Monitor DPI V2 setup & scale_px() helper
│   ├── version.py                 # APP_NAME, APP_VERSION, GITHUB_REPO, resource_path()
│   ├── models.py                  # Dataclasses for AutoTyper, AutoTalker, AutoKeyboard
│   ├── storage.py                 # Atomic JSON persistence in %AppData%\RushTypee\
│   ├── macro_parser.py            # Macro tokenizer, special keys, & casing transformer
│   ├── win32_input.py             # Win32 SendInput, clipboard, hotkeys, Esc hook, HWND
│   ├── engine.py                  # Non-blocking background worker & 1ms precision timer
│   ├── updater.py                 # GitHub Releases API check & Windows self-updater
│   └── ui/
│       ├── app.py                 # Main Tk window, Notebook tabs, & update prompt UI
│       ├── widgets.py             # ShortcutCaptureFrame, SpecialKeysDialog, TrayController
│       ├── auto_typer_tab.py      # Module 1 UI + Add/Edit + PauseShortcutDialog
│       ├── auto_talker_tab.py     # Module 2 UI + message queue dialogs + list I/O
│       └── auto_keyboard_tab.py   # Module 3 UI + WindowPickerOverlay crosshair
├── tests/
│   └── test_suite.py              # Unit & UI smoke tests (unittest)
└── .github/workflows/
    └── release.yml                # Tag-triggered Windows PyInstaller build & GH Release
```

---

## Key Subsystems

### 1. High-DPI Rendering (`dpi.py` & `app.manifest`)
- `enable_dpi_awareness()` is called at the very top of `main.py` before `tk.Tk()` is created, trying `SetProcessDpiAwarenessContext(-4)` (Per-Monitor V2), then `SetProcessDpiAwareness(2)`, then `SetProcessDPIAware()`.
- `get_dpi_scale(root)` reads `root.winfo_fpixels("1i") / 96.0` and `scale_px()` scales window geometry, padding, column widths, and `Treeview` `rowheight`.
- `app.manifest` embeds `<dpiAwareness>PerMonitorV2</dpiAwareness>` directly into compiled PyInstaller executables.

### 2. Macro Parser (`macro_parser.py`)
- Pure-Python tokenizer converting macro strings into flat lists of `TextAction(char, modifiers)` and `KeyAction(vk, modifiers)`.
- Supports `+` (Shift), `^` (Ctrl), `%` (Alt), grouped modifiers `%(...)`, escaped literals (`{+}`, `{%}`, `{^}`, `{~}`, `{{}`, `{}}`), named keys (`{ENTER}`/`~`, `{TAB}`, `{F1}`–`{F16}`, etc.), `no_special_keys`, `newline_as_shift_enter`, and all 4 casing modes (`as_is`, `upper`, `sentence`, `lower`).

### 3. Win32 Input & Hooks (`win32_input.py`)
- **`SendInput`**: Dispatches Unicode characters via `KEYEVENTF_UNICODE` (handling UTF-16LE surrogate pairs) and virtual keys via `MapVirtualKeyW` + `KEYEVENTF_EXTENDEDKEY`, holding virtual keys for `12 ms` so Qt/Electron apps (e.g., Telegram Desktop) register them reliably.
- **`HotkeyManager`**: Runs a dedicated Win32 message loop (`RegisterHotKey` / `UnregisterHotKey` + `GetMessageW`) and supports `set_suspended(bool)` so hotkeys are temporarily disabled while editing records or capturing shortcuts.
- **`EscAbortMonitor`**: Installs a `WH_KEYBOARD_LL` hook while automation runs, skipping `LLKHF_INJECTED` events and immediately aborting + releasing all modifiers on physical `VK_ESCAPE`.
- **Window Targeting**: Uses `WindowFromPoint` + `GetAncestor(..., GA_ROOT)` for picking an `HWND`, and `PostMessageW` (`WM_KEYDOWN` / `WM_KEYUP`) for background key automation.

### 4. Execution Engine (`engine.py`)
- Runs all automation in daemon worker threads coordinated by `threading.Event` (`_stop_event`).
- Requests `winmm.timeBeginPeriod(1)` for the duration of active automation and uses `_wait_precise()` (`Event.wait` + `time.perf_counter()`) for accurate sub-15 ms delays.
- `InputBackend` allows injecting fake input functions in unit tests without sending real OS keystrokes.

### 5. Auto-Updater (`updater.py`)
- Queries `https://api.github.com/repos/asifur8282/Rush-Typee/releases/latest` and compares semantic versions.
- When running as a frozen PyInstaller `.exe`, downloads the new `.exe` alongside the running binary, spawns a self-deleting `.bat` script in `%TEMP%` to replace the executable after exit, and relaunches.

---

## Running Tests
```powershell
python -m unittest discover -s tests -v
```
All tests use temporary directories for `SuiteStorage` and mocked `InputBackend` / `urlopen` / `HotkeyManager.register` where appropriate so they run deterministically without mutating user settings or sending live keystrokes.
