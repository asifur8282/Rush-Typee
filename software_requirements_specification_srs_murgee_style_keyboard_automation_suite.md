# Software Requirements Specification (SRS)
## Project: Desktop Keyboard Automation Suite (Auto Typer, Auto Talker, & Auto Keyboard)

**Version:** 1.0  
**Target Platform:** Windows 10 / Windows 11 / Windows Server  
**Intended Use:** AI-Assisted Recreation (Antigravity IDE / Agentic Code Generation)

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) defines the functional, user interface, and technical requirements to recreate a lightweight Windows desktop keyboard automation suite modeled after **MurGee Auto Typer**, **MurGee Auto Talker**, and **MurGee Auto Keyboard**. This document is structured to serve as a complete blueprint for generating the application using an agentic coding environment like Antigravity.

### 1.2 Scope
The suite consists of three distinct desktop utilities (which may be built as a unified multi-tabbed desktop application or three standalone executables sharing a core keystroke-simulation engine):
1. **Auto Typer:** Hotkey-triggered text snippet and macro injector supporting special keys, modifier combinations, clipboard injection, casing rules, and per-character typing delays.
2. **Auto Talker:** Queue-based sequential sentence/message typer with per-message delays, automatic `Enter` key framing, loop counters, and random order playback.
3. **Auto Keyboard:** High-precision single-key repeater/holder capable of targeting specific windows, configuring millisecond-level intervals, and applying randomized delays.

### 1.3 Definitions & Acronyms
* **Hotkey / Global Shortcut:** A system-wide keyboard shortcut registered with the OS that triggers automation even when the automation utility is minimized or unfocused.
* **SendInput / Keystroke Simulation:** Low-level OS API calls (e.g., Win32 `SendInput`) that inject synthetic keyboard events into the active or targeted window's input stream.
* **System Tray:** The Windows notification area where background utilities reside when minimized.

---

## 2. System Architecture & Tech Stack Recommendations

To ensure maximum compatibility with Windows applications (including games, browsers, and legacy Win32 forms) and clean generation in Antigravity, the following architecture is recommended:

* **Recommended Stack Option A (Native C# / .NET 8 WPF or WinForms):**
  * **UI:** WinForms or WPF (matches the native Windows dialog aesthetic).
  * **Keystroke Engine:** Win32 `user32.dll` P/Invoke (`SendInput`, `RegisterHotKey`, `UnregisterHotKey`, `PostMessage`, `FindWindow`).
  * **Storage:** Local JSON or XML configuration files stored in `%AppData%\AutoTyperSuite\`.
* **Recommended Stack Option B (Python + PySide6/Tkinter + `pynput`/`ctypes`):**
  * Rapid prototyping with `ctypes.windll.user32.SendInput` for reliable low-level scan codes and virtual key codes.

---

## 3. Functional Requirements

### 3.1 Module 1: Auto Typer (Macro & Snippet Injector)

#### 3.1.1 Main Window & Record Management
* **FR-AT-01 (Auto-Text List View):** Display a tabular grid of saved text macros with columns:
  1. `Sr No` (Auto-incrementing index)
  2. `Shortcut Key` (Assigned global hotkey, e.g., `F7`)
  3. `Comment` (User description)
  4. `Text` (Preview of the text/macro string)
  5. `Info` (Summary metadata, e.g., `"20 Ms Per Character"`)
* **FR-AT-02 (CRUD Operations):** Provide buttons to **Add New**, **Edit Selected**, and **Delete Selected** records. Double-clicking a row shall open the Edit Record dialog.
* **FR-AT-03 (System Tray Integration):** Provide a **Hide to System Tray** button and tray icon context menu (Show, Exit).
* **FR-AT-04 (Persistence):** Automatically save all records to local disk upon clicking `OK` in the Add/Edit dialog and reload them on startup.

#### 3.1.2 Add / Edit Record Dialog
* **FR-AT-05 (Shortcut Key Capture):**
  * Provide a read-only input box that captures the user's pressed key combination (e.g., `F4`, `F7`, `Ctrl+Alt+T`).
  * Provide a **Clear** button to remove the assigned shortcut.
* **FR-AT-06 (Metadata & Payload):**
  * **Comments:** Single-line text input for labeling the macro.
  * **Text:** Multi-line scrollable text area for entering the text or keystroke script.
* **FR-AT-07 (Clipboard Override):**
  * Provide a checkbox: **`Use Clipboard Text instead of Above Text`**.
  * When checked, triggering the hotkey dynamically reads plain text from the Windows clipboard (`CF_TEXT` / `CF_UNICODETEXT`) and types it instead of the static text box content.
* **FR-AT-08 (Typing Speed Control):**
  * Provide a numeric input: **`Time Delay For Every Character Typing`** in **Milliseconds** (default: `20` ms; `0` = instantaneous paste/injection).
* **FR-AT-09 (Caps Lock / Casing Transformation):**
  * Provide four mutually exclusive radio buttons under **`Caps Lock On :`**:
    1. `Type As it Is` (Default; preserves original string casing)
    2. `Type All Capital` (Converts all alphabetical characters to `UPPERCASE`)
    3. `Type Sentence Case` (Capitalizes the first character of each sentence)
    4. `Type Lower Case` (Converts all alphabetical characters to `lowercase`)
* **FR-AT-10 (Special Key Processing Toggle & Reference):**
  * Provide a checkbox: **`No Special Key Processing`**.
  * When **checked**, characters like `{`, `}`, `+`, `^`, `%`, and `~` are typed literally as plain text.
  * When **unchecked**, the parser interprets special key tokens and modifier prefixes (see Section 3.4).
  * Provide a **`Special Keys`** button that opens a quick-reference cheat sheet modal listing all supported key codes.
* **FR-AT-11 (Emergency Abort):**
  * Pressing the **`Esc`** key at any time during macro playback must immediately terminate the typing thread and release any held modifier keys.

---

### 3.2 Module 2: Auto Talker (Sequential Message Queue Typer)

#### 3.2.1 Message Queue Management
* **FR-TK-01 (Message List Grid):** Display a table titled *List of Messages to be Typed onto Application with Focus* with columns:
  1. `Sr` (Serial number)
  2. `Message` (Text string to send)
  3. `Delay` (Wait time in milliseconds/seconds after or before message)
  4. `Enter Before` (Boolean/Yes-No flag to press `Enter` before typing the message—useful for opening chat boxes in games/apps)
  5. `Enter After` (Boolean/Yes-No flag to press `Enter` after typing the message—useful for submitting chat messages)
* **FR-TK-02 (Queue Controls):** Provide **`Add New (Enter)`**, **`Edit Selected`**, and **`Delete Selected`** buttons.
* **FR-TK-03 (Randomization):** Provide a **`Random Order`** checkbox. When checked, messages are selected randomly from the list rather than strictly top-to-bottom.

#### 3.2.2 Playback & Loop Controls
* **FR-TK-04 (Start/Stop Hotkey):** Provide a hotkey assignment box with **`Assign`** and **`Clear`** buttons to toggle automated message playback on/off.
* **FR-TK-05 (Loop Count):** Provide a numeric field **`Number of Times Text Must be Typed`** (default: `5`). Entering `0` configures infinite looping until manually stopped via the hotkey.
* **FR-TK-06 (Tray Minimization & Menu):** Include a **`Hide to System Tray`** button and a top **`Menu`** button (Save List, Load List, Clear List, Exit).

---

### 3.3 Module 3: Auto Keyboard (Single-Key Auto Presser)

#### 3.3.1 Key & Hotkey Configuration
* **FR-AK-01 (Key to Automate):**
  * Dropdown 1 (Modifier): `None`, `Ctrl`, `Alt`, `Shift`, `Win`.
  * Dropdown 2 (Target Key): Complete list of alphanumeric keys (`a-z`, `0-9`), `Spacebar`, `Enter`, `Tab`, `Esc`, `Backspace`, `Delete`, Arrow keys, and Function keys (`F1-F12`).
* **FR-AK-02 (Start/Stop Hotkey):**
  * Input field to bind a global toggle key (default: `F6`), paired with **`Save Shortcut Key`** and **`Clear`** buttons.

#### 3.3.2 Timing, Repeat & Hold Modes
* **FR-AK-03 (Interval Configuration):**
  * Three numeric inputs under **`Delay between Keys :`**:
    * `Minutes` (Default: `0`)
    * `Seconds` (Default: `0`)
    * `Milli Seconds` (Default: `10`)
  * Total interval formula: $T_{\text{total}} = (\text{Minutes} \times 60000) + (\text{Seconds} \times 1000) + \text{MilliSeconds}$.
* **FR-AK-04 (Random Delay):**
  * Provide a **`Random Delay`** toggle/dialog allowing a minimum and maximum jitter range (e.g., $\pm \Delta t$ ms) to prevent uniform robotic intervals.
* **FR-AK-05 (Repeat Count):**
  * Numeric input **`Number of Keys to Automate`** (default: `10`). A value of `0` denotes **`Infinite until Stopped`**.
* **FR-AK-06 (Hold Key Mode):**
  * Provide a **`Hold Key`** checkbox. When checked, the utility sends a `KEYEVENTF_KEYDOWN` event and holds the key down continuously until stopped, rather than sending discrete press-and-release cycles.

#### 3.3.3 Execution & Window Targeting
* **FR-AK-07 (Window Targeting):**
  * Provide a **`Target...`** button (drag-and-drop crosshair or window picker) to bind keystrokes to a specific background/inactive window handle (`HWND`) via `PostMessage` / `SendMessage`, or default to the active foreground window.
* **FR-AK-08 (Manual Controls & Status):**
  * Provide **`Start KeyPressing`** and **`Stop KeyPressing`** buttons (mutually enabled/disabled based on running state).
  * Display a live **`Current Status`** label (e.g., *Idle*, *Running - 4/10 keys sent*, *Stopped*).
  * Include **`Menu`** and **`Hide to System Tray`** buttons.

---

## 4. Special Key & Macro Parser Specification

When **No Special Key Processing** is disabled in Auto Typer (and by default in Auto Talker), the text parser must tokenize and execute the following grammar:

### 4.1 Modifier Prefixes
| Token | Modifier Key | Example | Resulting Action |
| :--- | :--- | :--- | :--- |
| `+` | `Shift` | `+{ENTER}` | Presses `Shift + Enter` |
| `^` | `Ctrl` | `^C` / `^V` | Presses `Ctrl + C` / `Ctrl + V` |
| `%` | `Alt` | `%{TAB}` | Presses `Alt + Tab` |
| `%(...)` | Grouped `Alt` | `%({TAB}{TAB})` | Holds `Alt`, presses `Tab` twice, releases `Alt` |

### 4.2 Escaped Literal Characters
| Token | Output Character | Example | Output |
| :--- | :--- | :--- | :--- |
| `{+}` | `+` | `A{+}B` | `A+B` |
| `{%}` | `%` | `50{%}` | `50%` |
| `{^}` | `^` | `2{^}3` | `2^3` |
| `{~}` | `~` | `{~}` | `~` |
| `{{}` / `{}}` | `{` / `}` | `{{}test{}}` | `{test}` |

### 4.3 Named Special Key Tokens
| Key Action | Supported Token(s) | Virtual Key (`VK_*`) |
| :--- | :--- | :--- |
| Backspace | `{BACKSPACE}`, `{BS}`, `{BKSP}` | `VK_BACK` (`0x08`) |
| Break | `{BREAK}` | `VK_CANCEL` (`0x03`) |
| Caps Lock | `{CAPSLOCK}` | `VK_CAPITAL` (`0x14`) |
| Delete | `{DELETE}`, `{DEL}` | `VK_DELETE` (`0x2E`) |
| Down Arrow | `{DOWN}` | `VK_DOWN` (`0x28`) |
| Left Arrow | `{LEFT}` | `VK_LEFT` (`0x25`) |
| Right Arrow | `{RIGHT}` | `VK_RIGHT` (`0x27`) |
| Up Arrow | `{UP}` | `VK_UP` (`0x26`) |
| End | `{END}` | `VK_END` (`0x23`) |
| Home | `{HOME}` | `VK_HOME` (`0x24`) |
| Page Down | `{PGDN}` | `VK_NEXT` (`0x22`) |
| Page Up | `{PGUP}` | `VK_PRIOR` (`0x21`) |
| Print Screen | `{PRTSC}` | `VK_SNAPSHOT` (`0x2C`) |
| Tab | `{TAB}` | `VK_TAB` (`0x09`) |
| Escape | `{ESC}` | `VK_ESCAPE` (`0x1B`) |
| Enter | `{ENTER}` or `~` | `VK_RETURN` (`0x0D`) |
| Function Keys | `{F1}` through `{F16}` | `VK_F1` (`0x70`) – `VK_F16` (`0x7F`) |
| Context Menu | `+{F10}` | `VK_SHIFT` + `VK_F10` |

---

## 5. Non-Functional Requirements

* **NFR-01 (Non-Blocking Execution):** All typing loops and key-pressing timers must run on background worker threads (`Task` / `Thread`) so the UI remains responsive and can register stop commands immediately.
* **NFR-02 (Unicode & Layout Support):** Standard text characters should be dispatched using `KEYEVENTF_UNICODE` in Win32 `SendInput` so special symbols, emojis, and non-English keyboard layouts type accurately without shift-state mismatches.
* **NFR-03 (Modifier State Safety):** If an automation sequence is interrupted (via `Esc`, hotkey toggle, or window closure), the engine must explicitly send `KEYEVENTF_KEYUP` events for `Shift`, `Ctrl`, `Alt`, and `Win` to prevent stuck modifier keys in Windows.
* **NFR-04 (Low Resource Footprint):** Idle memory consumption should remain under 50 MB, and CPU usage at idle should be ~0%.
* **NFR-05 (Conflict Handling):** If a user attempts to register a global hotkey already claimed by Windows or another application, display a clear non-crashing warning dialog.

---

## 6. Antigravity Implementation Prompt Blueprint

When feeding this SRS into Antigravity to generate the codebase, use the following build sequence:
1. **Core Input Engine (`KeyboardSimulator.cs` / `input_engine.py`):** Implement Win32 `SendInput` wrappers for Unicode characters, hardware scan codes, modifier chords, and global hotkey hooks (`RegisterHotKey` + low-level `WH_KEYBOARD_LL` hook for `Esc` abort).
2. **Macro Tokenizer (`MacroParser.cs` / `macro_parser.py`):** Implement regex/state-machine parsing for `{KEY}` tokens, `+`/`^`/`%` prefixes, and casing transformations.
3. **UI Views:** Build the three views (**Auto Typer**, **Auto Talker**, **Auto Keyboard**) plus the **Edit Record** modal and **System Tray** controller.
4. **Persistence Layer:** Serialize macro lists and settings to JSON on every state change.