# Architecture Overview

This document provides a comprehensive overview of **Rush Typee**'s codebase architecture, enabling rapid navigation and effective contribution. Update this document as the codebase evolves.

## 1. Project Structure

```text
Auto Typer/
├── main.py                         # Entry point (enables DPI awareness before Tk init)
├── app.manifest                    # Per-Monitor V2 DPI manifest embedded in PyInstaller .exe
├── assets/
│   ├── logo.ico                    # Multi-resolution Windows icon (16..256 px)
│   └── logo.png                    # 256x256 PNG logo for UI, system tray, & README
├── autotyper_suite/
│   ├── __init__.py
│   ├── dpi.py                      # Per-Monitor DPI V2 setup & scale_px() helper
│   ├── version.py                  # APP_NAME, APP_VERSION, GITHUB_REPO, resource_path()
│   ├── models.py                   # Dataclasses: AutoTyperRecord, AutoTalkerConfig, AutoKeyboardConfig
│   ├── storage.py                  # Atomic JSON persistence in %AppData%\RushTypee\
│   ├── macro_parser.py             # Macro tokenizer, special keys, & casing transformer
│   ├── win32_input.py              # Win32 SendInput, clipboard, hotkeys, Esc hook, HWND targeting
│   ├── engine.py                   # Non-blocking worker threads & 1ms precision timer
│   ├── updater.py                  # GitHub Releases API check & Windows self-updater
│   └── ui/
│       ├── __init__.py
│       ├── app.py                  # Main Tk window, Notebook tabs, & update prompt UI
│       ├── widgets.py              # ShortcutCaptureFrame, SpecialKeysDialog, TrayController, icon helper
│       ├── auto_typer_tab.py       # Module 1 UI, Add/Edit modal, & PauseShortcutDialog
│       ├── auto_talker_tab.py      # Module 2 UI, message queue modal, & list import/export
│       └── auto_keyboard_tab.py    # Module 3 UI & WindowPickerOverlay crosshair
├── tests/
│   └── test_suite.py               # Unit & UI smoke tests (unittest)
├── releases/                       # Prebuilt standalone RushTypee.exe releases (v1.0.0 .. v1.0.8)
├── docs/
│   └── ARCHITECTURE.md             # This document
├── .github/
│   └── workflows/
│       └── release.yml             # Tag-triggered Windows PyInstaller build & GitHub Release
├── .gitignore
├── CHANGELOG.md                    # Release history
├── LICENSE                         # GPL-3.0
└── README.md                       # User guide, features, screenshots, & disclaimer
```

---

## 2. High-Level System Diagram

```text
[User] <--> [Tkinter / ttk UI (app.py + 3 Tabs + TrayController)]
                |                    |
                |                    +--> [SuiteStorage (storage.py)] <--> [%AppData%\RushTypee\*.json]
                |                    |
                |                    +--> [Updater (updater.py)] <--> [GitHub Releases API]
                v
     [HotkeyManager (RegisterHotKey)] ---> [AutomationEngine (engine.py)]
                                                  |          |
                                                  v          v
                                      [macro_parser.py]   [win32_input.py (SendInput / PostMessageW)]
                                                                 |
                                                                 v
                                                   [Target Windows Application / HWND]
```

---

## 3. Core Components

### 3.1. Desktop UI & System Tray (`autotyper_suite/ui/`)

- **Name:** Rush Typee Desktop GUI (`AutoTyperSuiteApp`)
- **Description:** Unified three-tab Windows desktop interface (**Auto Typer**, **Auto Talker**, **Auto Keyboard**) with modal editors, shortcut key capture (`ShortcutCaptureFrame`), timed shortcut pause/resume (`PauseShortcutDialog`), interactive crosshair window targeting (`WindowPickerOverlay`), update prompts, and system tray minimization (`TrayController`).
- **Technologies:** Python `tkinter` / `ttk`, `Pillow`, `pystray`, Win32 Per-Monitor DPI Awareness V2 (`dpi.py`, `app.manifest`).
- **Deployment:** Local Windows executable (`RushTypee.exe` via PyInstaller `--noconsole --onefile`) or Python script (`python main.py`).

### 3.2. Core Engine & Input Services

#### 3.2.1. Automation Engine (`autotyper_suite/engine.py`)
- **Name:** `AutomationEngine`
- **Description:** Executes Auto Typer macros, Auto Talker message queues, and Auto Keyboard repeat/hold loops on non-blocking daemon threads (`threading.Thread` + `threading.Event`). Requests 1 ms Windows timer resolution (`winmm.timeBeginPeriod(1)`) during active runs and uses `_wait_precise()` (`Event.wait` + `time.perf_counter()`) for accurate sub-15 ms delays. Supports injectable `InputBackend` for deterministic testing.
- **Technologies:** Python `threading`, `time`, `random`.

#### 3.2.2. Macro Parser (`autotyper_suite/macro_parser.py`)
- **Name:** `parse_macro` / `apply_casing_to_text`
- **Description:** Pure-Python tokenizer converting macro text into `TextAction` and `KeyAction` sequences. Handles `+`/`^`/`%` modifiers, grouped modifiers `%(...)`, escaped literals (`{+}`, `{%}`, `{^}`, `{~}`, `{{}`, `{}}`), named virtual keys (`{ENTER}`/`~`, `{TAB}`, `{F1}`–`{F16}`, etc.), `no_special_keys`, `newline_as_shift_enter`, and all four casing modes (`as_is`, `upper`, `sentence`, `lower`).
- **Technologies:** Python standard library.

#### 3.2.3. Win32 Input & Hook Layer (`autotyper_suite/win32_input.py`)
- **Name:** Win32 Input, `HotkeyManager`, & `EscAbortMonitor`
- **Description:** Wraps Win32 `user32.dll`, `kernel32.dll`, and `winmm.dll` via `ctypes`:
  - `SendInput` with `KEYEVENTF_UNICODE` (UTF-16LE surrogate support), scan codes, `KEYEVENTF_EXTENDEDKEY`, and `12 ms` virtual-key hold timing.
  - `wait_for_modifiers_release()` and `release_all_modifiers()` to prevent hotkey modifier bleed and stuck keys.
  - `HotkeyManager` running `RegisterHotKey`/`UnregisterHotKey` on a dedicated message thread with `set_suspended(bool)` while editing.
  - `EscAbortMonitor` (`WH_KEYBOARD_LL` hook skipping `LLKHF_INJECTED`) for instant `Esc` abort.
  - `WindowFromPoint` + `GetAncestor` + `PostMessageW` for background `HWND` targeting.
- **Technologies:** Python `ctypes` (`user32`, `kernel32`, `winmm`).

---

## 4. Data Stores

### 4.1. Local JSON Configuration Store (`autotyper_suite/storage.py`)

- **Name:** `SuiteStorage`
- **Type:** Local JSON files on disk (`%AppData%\RushTypee\` on Windows, `~/.config/RushTypee/` fallback)
- **Purpose:** Persists Auto Typer records, Auto Talker message queues/settings, and Auto Keyboard configuration atomically via `.tmp` write + `replace()`.
- **Key Files / Schemas:**
  - `auto_typer.json` (`AutoTyperRecord` list)
  - `auto_talker.json` (`AutoTalkerConfig` + `AutoTalkerMessage` list)
  - `auto_keyboard.json` (`AutoKeyboardConfig`)

---

## 5. External Integrations / APIs

- **Service Name:** GitHub Releases API (`https://api.github.com/repos/asifur8282/Rush-Typee/releases/latest`)
- **Purpose:** Checks for newer Rush Typee releases on startup and via **Check for Updates**, and downloads the latest `RushTypee.exe` asset for self-replacement (`autotyper_suite/updater.py`).
- **Integration Method:** HTTPS REST API via Python `urllib.request` + temporary self-deleting `.bat` replacement script for frozen `.exe` builds.

---

## 6. Deployment & Infrastructure

- **Target Platform:** Windows 10 / Windows 11 (x64)
- **Packaging:** PyInstaller `--noconsole --onefile --manifest=app.manifest --icon=assets/logo.ico --add-data "assets;assets"`
- **CI/CD Pipeline:** GitHub Actions ([.github/workflows/release.yml](../.github/workflows/release.yml)) triggered on `v*` tag pushes; runs `unittest`, builds `RushTypee.exe`, and publishes a GitHub Release.
- **Monitoring & Logging:** Interactive status labels in each tab; non-blocking error dialogs for hotkey conflicts or update failures.

---

## 7. Security Considerations

- **Authentication / Authorization:** None (offline local desktop utility; GitHub update check uses unauthenticated public Releases API).
- **Data Storage:** Plaintext JSON in `%AppData%\RushTypee\`; users should avoid storing sensitive passwords in plain macro files.
- **Input & Safety Controls:**
  - Physical `Esc` emergency abort (`WH_KEYBOARD_LL`) halts active automation and explicitly releases all modifier keys.
  - Global hotkeys are suspended while editing records or capturing shortcuts to prevent unintended self-triggering.
  - Auto-updater only downloads `.exe` assets from the configured GitHub repository (`asifur8282/Rush-Typee`).

---

## 8. Development & Testing Environment

- **Local Setup:**
  ```powershell
  pip install pillow pystray pyinstaller
  python main.py
  ```
- **Testing Framework:** Python `unittest` (`python -m unittest discover -s tests -v`), covering macro parsing, casing, JSON storage, Win32 struct sizing/hotkey parsing, mocked-backend engine execution, UI smoke instantiation, timed pause/resume, and mocked update checks.
- **Build Command:**
  ```powershell
  python -m PyInstaller --noconsole --onefile --manifest=app.manifest --icon=assets/logo.ico --add-data "assets;assets" --name RushTypee main.py
  ```

---

## 9. Future Considerations / Roadmap

- Optional Windows code-signing certificate or release SHA-256 checksums in `release.yml` to reduce SmartScreen prompts.
- Optional Windows installer (e.g., Inno Setup) and "Start with Windows" toggle.
- Live E2E test harness against a dedicated test window.

---

## 10. Project Identification

- **Project Name:** Rush Typee
- **Repository URL:** `https://github.com/asifur8282/Rush-Typee`
- **Primary Contact / Maintainer:** `asifur8282`
- **Date of Last Update:** 2026-12-13

---

## 11. Glossary / Acronyms

- **DPI:** Dots Per Inch; Rush Typee uses Per-Monitor DPI Awareness V2 so UI text and widgets render sharply across 100%–200%+ Windows scaling.
- **HWND:** Windows Handle identifying a target application window for `PostMessageW` keystroke delivery.
- **SendInput:** Win32 `user32.dll` API used to inject synthetic Unicode and virtual-key events into the input stream.
- **VK_*:** Win32 Virtual-Key code constants (e.g., `VK_RETURN`, `VK_SHIFT`, `VK_ESCAPE`).
- **WH_KEYBOARD_LL:** Low-level Windows keyboard hook used to detect physical `Esc` key presses for emergency abort.
