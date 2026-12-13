<div align="center">

<h1>
  <img src="assets/logo.png" width="38" align="absmiddle" alt="Rush Typee Logo" />
  Rush Typee
</h1>

**High-DPI Desktop Keyboard Automation Suite for Windows**

[![License: GPLv3](https://img.shields.io/badge/License-GPLv3-blue.svg?style=flat-square)](LICENSE)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011%20(x64)-0078D4?style=flat-square&logo=windows)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Engine](https://img.shields.io/badge/Engine-Win32%20SendInput-16A34A?style=flat-square)
![DPI](https://img.shields.io/badge/DPI-Per--Monitor%20V2-2563EB?style=flat-square)
[![Release](https://img.shields.io/github/v/release/asifur8282/Rush-Typee?style=flat-square&label=Latest%20Release&color=22C55E)](https://github.com/asifur8282/Rush-Typee/releases/latest)

*A crisp, Per-Monitor DPI-aware Windows automation suite featuring Auto Typer macros, an Auto Talker message queue, and an Auto Keyboard repeater/holder with built-in GitHub auto-updates.*

<br />

<img src="Main%20Screen%20andExample.png" width="780" alt="Rush Typee Main Screen" />

</div>

---

**Rush Typee** is a lightweight, high-DPI-aware Windows desktop keyboard automation suite built with Python, Tkinter, and native Win32 APIs (`SendInput`, `RegisterHotKey`, `WH_KEYBOARD_LL`, and `PostMessageW`).

It combines three utilities in a single tabbed interface with **System Tray** minimization, **Unicode** typing support, **Per-Monitor DPI V2** crisp rendering, and an instant **`Esc` Emergency Abort** that stops any active sequence and releases all held modifier keys.

> See [CHANGELOG.md](CHANGELOG.md) for release history and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the developer/architecture guide.

---

## Download & Installation

### Option 1: Run the Prebuilt Executable (Windows)
1. Download `RushTypee.exe` from the [releases](releases/v1.0.8/RushTypee.exe) folder (or the GitHub Releases page).
2. Double-click `RushTypee.exe` to launch—no Python installation required.

### Option 2: Run from Source
Requires **Python 3.10+** on Windows with `pillow` and `pystray`:

```powershell
pip install pillow pystray
python main.py
```

### Option 3: Build Standalone `.exe` Yourself
```powershell
pip install pillow pystray pyinstaller
python -m PyInstaller --noconsole --onefile --manifest=app.manifest --icon=assets/logo.ico --add-data "assets;assets" --name RushTypee main.py
```
> Embedding `app.manifest` alongside the startup `SetProcessDpiAwarenessContext(-4)` call ensures crisp, non-hazy text on 125%, 150%, and 200%+ Windows display scaling.

### Run Unit Tests
```powershell
python -m unittest discover -s tests -v
```

---

## Configuration & Persistence
All records, queues, and settings are automatically saved as JSON in:
```text
%AppData%\RushTypee\
├── auto_typer.json
├── auto_talker.json
└── auto_keyboard.json
```

---

## Features & How to Use

### 1. Auto Typer (Macro & Snippet Injector)
Type saved text snippets, form entries, or multi-step keystroke macros anywhere using global hotkeys.

**How to use:**
1. Open the **Auto Typer** tab and click **Add New** (or double-click an existing row to edit).
2. **Shortcut Key:** Click inside the box and press your desired hotkey (e.g., `F7`, `Ctrl+Alt+T`, `Shift+S`). Click **Clear** to remove it.
3. **Comments:** Optional label describing the macro.
4. **Text:** Enter the text or macro script to type.
5. **Use Clipboard Text instead of Above Text:** When checked, pressing the hotkey reads your current Windows clipboard text and types it instead of the static text box.
6. **Time Delay For Every Character Typing (ms):** Delay between characters in milliseconds (default `20` ms; `0` = fastest/instantaneous).
7. **Repeat Count & Gap (ms):** Number of times to type the macro (`1` = once, `N` = `N` times, `0` = infinite until you press `Esc` or press the same shortcut key again), plus **Gap (ms)** between repeats (default `50` ms) so chat apps can submit & clear cleanly.
8. **Caps Lock On (Casing Transformation):**
   - `Type As it Is` (default)
   - `Type All Capital`
   - `Type Sentence Case`
   - `Type Lower Case`
9. **No Special Key Processing:** Check this to type characters like `{`, `}`, `+`, `^`, `%`, `~` literally as plain text. Leave unchecked to use special key tokens (click **Special Keys** for the built-in cheat sheet).
10. **Use Shift+Enter for New Lines:** Check this for chat apps (WhatsApp, Discord, Slack, Telegram) where `Enter` sends the message and `Shift+Enter` inserts a line break. Put `~` or `{ENTER}` at the very end to submit:
    ```text
    First line of the message
    Second line of the message~
    ```
11. **Pause Shortcut...:** Temporarily pause a selected shortcut for 30s, 1m, 5m, 15m, 30m, or a custom duration (with a live `[PAUSED MM:SS]` countdown and automatic resume).
12. Click **OK** to save, focus any target app, and press your assigned **Shortcut Key** (or select a row and click **Test Selected**). Press **`Esc`** at any time to abort immediately.

<p align="center">
  <img src="Edit%20Auto%20Typer%20Screen.png" width="620" alt="Edit Auto Typer Record Dialog" />
</p>

---

### 2. Auto Talker (Sequential Message Queue Typer)
Send a queue of multiple messages in sequence or in random order with configurable delays and automatic `Enter` framing.

**How to use:**
1. Open the **Auto Talker** tab and click **Add New (Enter)** to add a message.
2. Set the **Message**, **Delay (ms)** after typing, and check **Press Enter Before Typing Message** and/or **Press Enter After Typing Message** as needed.
3. Optional: Check **Random Order** to pick messages randomly from the list instead of top-to-bottom.
4. **Start / Stop Hotkey:** Click the hotkey box, press a key combination, and click **Assign** (or **Clear** to remove).
5. **Number of Times Text Must be Typed:** Set how many full loops to run (default `5`; `0` = infinite until stopped).
6. Use **Menu** to **Save List**, **Load List**, **Clear List**, or **Exit**.
7. Press your assigned hotkey (or click **Start / Stop**) to toggle playback.

---

### 3. Auto Keyboard (Single-Key Auto Presser & Holder)
Repeatedly press—or continuously hold down—a single key or modifier+key combination at millisecond precision, either in the active window or a targeted background window.

**How to use:**
1. Open the **Auto Keyboard** tab.
2. **Key to Automate:** Choose a **Modifier** (`None`, `Ctrl`, `Alt`, `Shift`, `Win`) and a **Target Key** (`a-z`, `0-9`, `Spacebar`, `Enter`, `Tab`, `Esc`, `Backspace`, `Delete`, Arrow keys, `F1`–`F12`).
3. **Start/Stop Hotkey:** Press your desired toggle key (default `F6`) and click **Save Shortcut Key**.
4. **Delay between Keys:** Set **Minutes**, **Seconds**, and **Milli Seconds** (default `10` ms).
5. **Random Delay:** Check **Random Delay** and set **Jitter Min (ms)** / **Max (ms)** to randomize intervals.
6. **Number of Keys to Automate:** Set how many presses to send (default `10`; `0` = infinite until stopped).
7. **Hold Key:** Check this to hold the key down continuously until stopped instead of tapping it repeatedly.
8. **Window Targeting (`Target...`):** Click **Target...** and click any open window to bind keystrokes to that specific window handle (`HWND`) via `PostMessageW`, or click **Clear Target** to type into the active foreground window.
9. Click **Start KeyPressing** / **Stop KeyPressing** or press your Start/Stop hotkey. The **Current Status** label updates live.

---

### 4. Global Controls & Auto-Update
- **Hide to System Tray:** Minimizes Rush Typee to the Windows notification area. Right-click the tray icon to **Show** or **Exit**.
- **Emergency Abort (`Esc`):** Pressing `Esc` at any time immediately halts active automation and releases all modifier keys (`Shift`, `Ctrl`, `Alt`, `Win`) so keys never get stuck.
- **Auto-Update:** On startup (or anytime via **Check for Updates** in the bottom-right footer), Rush Typee checks GitHub Releases for a newer version. If an update is available, you can choose to download and apply it automatically—Rush Typee replaces its executable and relaunches into the new version.

---

## Special Keys & Macro Syntax (Auto Typer & Auto Talker)

| Syntax | Meaning | Example |
|---|---|---|
| `+` | `Shift` | `+{ENTER}` (Shift + Enter) |
| `^` | `Ctrl` | `^C` / `^V` (Copy / Paste) |
| `%` | `Alt` | `%{TAB}` (Alt + Tab) |
| `%(...)` | Grouped `Alt` | `%({TAB}{TAB})` |
| `{+}` `{%}` `{^}` `{~}` `{{}` `{}}` | Literal `+`, `%`, `^`, `~`, `{`, `}` | `50{%}` → `50%` |
| `{ENTER}` or `~` | Enter (`VK_RETURN`) | `Hello~` |
| `{TAB}` | Tab | `user{TAB}pass` |
| `{BACKSPACE}`, `{BS}`, `{BKSP}` | Backspace | |
| `{DELETE}`, `{DEL}` | Delete | |
| `{ESC}` | Escape | |
| `{UP}` `{DOWN}` `{LEFT}` `{RIGHT}` | Arrow keys | |
| `{HOME}` `{END}` `{PGUP}` `{PGDN}` | Navigation keys | |
| `{CAPSLOCK}` `{PRTSC}` `{BREAK}` | System keys | |
| `{F1}` – `{F16}` | Function keys | `+{F10}` (Context Menu) |

---

## Disclaimer

> **Important Notice:**
> **Rush Typee** is developed and provided strictly for legitimate productivity, software testing, accessibility, and personal workflow automation purposes. It is **not** intended for malicious, abusive, harassing, spamming, or unauthorized activities, nor for violating the terms of service of any website, application, or game.
>
> **No Liability:** This software is provided *"as is"*, without warranty of any kind. **The author/developer is not liable for any misuse, damages, data loss, account bans/penalties, or any other consequences resulting from the wrong or unlawful use of this software.** You are solely responsible for how you use this tool.
