# Changelog

All notable changes to **Rush Typee** are documented in this file.

## [v1.0.8] - 2026-12-12
### Fixed
- **Hotkey modifier bleed:** Added `wait_for_modifiers_release()` so Auto Typer waits until physically held hotkey modifiers (`Ctrl`, `Alt`, `Shift`, `Win`) are released before typing starts.
- **Telegram / chat app repeat reliability:** Added **Gap (ms)** (`repeat_delay_ms`, default `50 ms`) between repeats so chat apps have time to submit and clear the input box before the next repeat begins.

## [v1.0.7] - 2026-12-12
### Fixed
- **Telegram Desktop `Enter` handling:** Separated `KEYEVENTF_KEYDOWN` and `KEYEVENTF_KEYUP` by `12 ms` in `send_key_chord` so Qt/Telegram Desktop reliably registers `Enter` (`{ENTER}` / `~`) and other virtual keys.

## [v1.0.6] - 2026-12-12
### Added
- **Timed Pause / Resume Shortcut:** Added **Pause Shortcut...** / **Resume Shortcut** in Auto Typer with quick presets (`30 sec`, `1 min`, `5 min`, `15 min`, `30 min`), custom `min`/`sec` input, a live `[PAUSED MM:SS]` countdown in the `Info` column, and automatic hotkey re-registration when the timer expires.

## [v1.0.5] - 2026-12-12
### Added
- **Custom Logo:** Added `assets/logo.ico` and `assets/logo.png` across the window titlebar/taskbar, system tray icon, and PyInstaller `.exe`.
- **Auto-Updater:** Added background startup check and **Check for Updates** button querying GitHub Releases, with one-click download, self-replacement, and automatic relaunch.

## [v1.0.4] - 2026-12-12
### Fixed
- **Sub-15 ms typing timer precision:** Requested 1 ms Windows timer resolution (`winmm.timeBeginPeriod(1)`) while workers run and added `_wait_precise()` using `time.perf_counter()`, reducing 20 × 3 ms intervals from ~303 ms to ~62.5 ms.
- **Hook overhead:** Filtered out injected synthetic keystrokes (`LLKHF_INJECTED`) in `EscAbortMonitor`.

## [v1.0.3] - 2026-12-12
### Fixed
- **False `Alt+` capture on Windows:** Fixed `ShortcutCaptureFrame` reading NumLock bit `0x0008` in Tkinter `event.state` as `Alt` by using Win32 `GetKeyState`.
- **Editor hotkey guard:** Added runtime `_suspended` guard in `AutoTyperTab._trigger_from_hotkey`.

## [v1.0.2] - 2026-12-12
### Added
- **Chat App Newline Mode:** Added **Use Shift+Enter for New Lines** option in Auto Typer so multi-line messages stay in a single chat message while `~` / `{ENTER}` submits.
- **Editor Hotkey Suspension:** Automatically suspends global hotkeys while Add/Edit dialogs are open or shortcut capture boxes have focus.

## [v1.0.1] - 2026-12-12
### Added
- **Repeat Count:** Added `repeat_count` to Auto Typer (`1` = once, `N` = N times, `0` = infinite until `Esc` or pressing the shortcut again).

## [v1.0.0] - 2026-12-12
### Added
- Initial release of **Rush Typee** with **Auto Typer**, **Auto Talker**, and **Auto Keyboard** modules.
- Per-Monitor DPI Awareness V2 (`SetProcessDpiAwarenessContext(-4)` + `app.manifest`).
- Win32 `SendInput` Unicode & scan-code engine, `RegisterHotKey` global shortcuts, `WH_KEYBOARD_LL` `Esc` abort hook, `PostMessageW` window targeting, JSON persistence in `%AppData%\RushTypee\`, and `pystray` system tray integration.
