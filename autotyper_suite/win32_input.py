"""Win32 SendInput, clipboard, global hotkeys, Esc abort hook, and window targeting."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import queue
import sys
import threading
import time
from typing import Callable


IS_WINDOWS = sys.platform == "win32"

# SendInput constants
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008

# Virtual key codes
VK_BACK = 0x08
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_PRIOR = 0x21
VK_NEXT = 0x22
VK_END = 0x23
VK_HOME = 0x24
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_SNAPSHOT = 0x2C
VK_INSERT = 0x2D
VK_DELETE = 0x2E
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LMENU = 0xA4
VK_RMENU = 0xA5

EXTENDED_VKS = {
    VK_PRIOR,
    VK_NEXT,
    VK_END,
    VK_HOME,
    VK_LEFT,
    VK_UP,
    VK_RIGHT,
    VK_DOWN,
    VK_INSERT,
    VK_DELETE,
    VK_SNAPSHOT,
    VK_LWIN,
    VK_RWIN,
    VK_RCONTROL,
    VK_RMENU,
}

# Hotkey modifiers
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

WM_HOTKEY = 0x0312
WM_APP = 0x8000
WM_COMMAND_WAKE = WM_APP + 1
WM_QUIT = 0x0012
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105

CF_UNICODETEXT = 13
GA_ROOT = 2

WH_KEYBOARD_LL = 13
HC_ACTION = 0


AUTO_KEYBOARD_MODIFIERS = ("None", "Ctrl", "Alt", "Shift", "Win")
AUTO_KEYBOARD_KEYS: list[str] = (
    [chr(c) for c in range(ord("a"), ord("z") + 1)]
    + [str(d) for d in range(10)]
    + ["Spacebar", "Enter", "Tab", "Esc", "Backspace", "Delete", "Left", "Up", "Right", "Down"]
    + [f"F{i}" for i in range(1, 13)]
)

KEY_NAME_TO_VK: dict[str, int] = {
    "NONE": 0,
    "CTRL": VK_CONTROL,
    "CONTROL": VK_CONTROL,
    "ALT": VK_MENU,
    "SHIFT": VK_SHIFT,
    "WIN": VK_LWIN,
    "SPACE": VK_SPACE,
    "SPACEBAR": VK_SPACE,
    "ENTER": VK_RETURN,
    "RETURN": VK_RETURN,
    "TAB": VK_TAB,
    "ESC": VK_ESCAPE,
    "ESCAPE": VK_ESCAPE,
    "BACKSPACE": VK_BACK,
    "BS": VK_BACK,
    "DELETE": VK_DELETE,
    "DEL": VK_DELETE,
    "LEFT": VK_LEFT,
    "UP": VK_UP,
    "RIGHT": VK_RIGHT,
    "DOWN": VK_DOWN,
    "HOME": VK_HOME,
    "END": VK_END,
    "PGUP": VK_PRIOR,
    "PAGEUP": VK_PRIOR,
    "PGDN": VK_NEXT,
    "PAGEDOWN": VK_NEXT,
    "INSERT": VK_INSERT,
    "PRTSC": VK_SNAPSHOT,
    **{f"F{i}": 0x6F + i for i in range(1, 25)},
    **{chr(c): c for c in range(ord("A"), ord("Z") + 1)},
    **{str(d): ord(str(d)) for d in range(10)},
}


if IS_WINDOWS:
    ULONG_PTR = ctypes.c_size_t

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [
            ("mi", MOUSEINPUT),
            ("ki", KEYBDINPUT),
            ("hi", HARDWAREINPUT),
        ]

    class INPUT(ctypes.Structure):
        _anonymous_ = ("_u",)
        _fields_ = [
            ("type", wintypes.DWORD),
            ("_u", _INPUT_UNION),
        ]

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ("vkCode", wintypes.DWORD),
            ("scanCode", wintypes.DWORD),
            ("flags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    winmm = ctypes.WinDLL("winmm", use_last_error=True)

    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    user32.SendInput.restype = wintypes.UINT
    user32.MapVirtualKeyW.argtypes = (wintypes.UINT, wintypes.UINT)
    user32.MapVirtualKeyW.restype = wintypes.UINT
    user32.VkKeyScanW.argtypes = (wintypes.WCHAR,)
    user32.VkKeyScanW.restype = ctypes.c_short
    user32.OpenClipboard.argtypes = (wintypes.HWND,)
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.argtypes = ()
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = (wintypes.UINT,)
    user32.GetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
    kernel32.GlobalUnlock.restype = wintypes.BOOL

    HOOKPROC = ctypes.WINFUNCTYPE(
        ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM
    )
    user32.SetWindowsHookExW.argtypes = (
        ctypes.c_int,
        HOOKPROC,
        wintypes.HINSTANCE,
        wintypes.DWORD,
    )
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.UnhookWindowsHookEx.argtypes = (wintypes.HHOOK,)
    user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    user32.CallNextHookEx.argtypes = (
        wintypes.HHOOK,
        ctypes.c_int,
        wintypes.WPARAM,
        wintypes.LPARAM,
    )
    user32.CallNextHookEx.restype = ctypes.c_ssize_t


def set_high_res_timer(enabled: bool) -> None:
    """Request 1ms Windows timer resolution while automation is running."""
    if not IS_WINDOWS:
        return
    try:
        if enabled:
            winmm.timeBeginPeriod(1)
        else:
            winmm.timeEndPeriod(1)
    except Exception:
        pass


def _send_inputs(inputs: list[INPUT]) -> None:
    if not IS_WINDOWS or not inputs:
        return
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def send_unicode_char(ch: str) -> None:
    """Send a single Unicode character using KEYEVENTF_UNICODE (handles surrogates)."""
    if not IS_WINDOWS or not ch:
        return
    encoded = ch.encode("utf-16-le")
    inputs: list[INPUT] = []
    for i in range(0, len(encoded), 2):
        code_unit = int.from_bytes(encoded[i : i + 2], "little")
        inputs.append(
            INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(wVk=0, wScan=code_unit, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=0),
            )
        )
        inputs.append(
            INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(
                    wVk=0,
                    wScan=code_unit,
                    dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP,
                    time=0,
                    dwExtraInfo=0,
                ),
            )
        )
    _send_inputs(inputs)


def send_vk(vk: int, *, down: bool = True, up: bool = True) -> None:
    """Send a virtual-key press and/or release via Win32 SendInput."""
    if not IS_WINDOWS or vk <= 0:
        return
    scan = user32.MapVirtualKeyW(vk, 0) & 0xFFFF
    ext = KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0
    inputs: list[INPUT] = []
    if down:
        inputs.append(
            INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=ext, time=0, dwExtraInfo=0),
            )
        )
    if up:
        inputs.append(
            INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=ext | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0),
            )
        )
    _send_inputs(inputs)


def send_key_chord(modifiers: tuple[int, ...], *, vk: int | None = None, char: str | None = None) -> None:
    """Send a key or character wrapped in modifier key presses/releases."""
    if not IS_WINDOWS:
        return
    for mod in modifiers:
        send_vk(mod, down=True, up=False)
    try:
        if vk is not None:
            send_vk(vk, down=True, up=False)
            time.sleep(0.012)
            send_vk(vk, down=False, up=True)
        elif char is not None:
            if modifiers:
                scan_res = user32.VkKeyScanW(char)
                if scan_res != -1:
                    target_vk = scan_res & 0xFF
                    send_vk(target_vk, down=True, up=True)
                else:
                    send_unicode_char(char)
            else:
                send_unicode_char(char)
    finally:
        for mod in reversed(modifiers):
            send_vk(mod, down=False, up=True)


def release_all_modifiers() -> None:
    """Explicitly release all Shift, Ctrl, Alt, and Win keys to avoid stuck states."""
    if not IS_WINDOWS:
        return
    inputs: list[INPUT] = []
    for vk in (
        VK_LSHIFT,
        VK_RSHIFT,
        VK_SHIFT,
        VK_LCONTROL,
        VK_RCONTROL,
        VK_CONTROL,
        VK_LMENU,
        VK_RMENU,
        VK_MENU,
        VK_LWIN,
        VK_RWIN,
    ):
        ext = KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0
        inputs.append(
            INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=ext | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0),
            )
        )
    _send_inputs(inputs)


def wait_for_modifiers_release(
    stop_event: threading.Event | None = None,
    timeout: float = 0.5,
) -> None:
    """Wait briefly until physically held hotkey modifiers (Ctrl/Alt/Shift/Win) are released."""
    if not IS_WINDOWS:
        return
    deadline = time.perf_counter() + timeout
    mod_vks = (VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN)
    while time.perf_counter() < deadline:
        if stop_event is not None and stop_event.is_set():
            return
        if not any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in mod_vks):
            return
        time.sleep(0.01)


def get_clipboard_text() -> str:
    """Read plain Unicode text from the Windows clipboard."""
    if not IS_WINDOWS:
        return ""
    if not user32.OpenClipboard(None):
        return ""
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def resolve_key_name(name: str) -> int:
    """Map a UI key name (e.g. 'Spacebar', 'F6', 'a') to a Win32 VK code."""
    cleaned = name.strip().upper()
    if cleaned in KEY_NAME_TO_VK:
        return KEY_NAME_TO_VK[cleaned]
    if len(cleaned) == 1:
        return ord(cleaned)
    return 0


def parse_hotkey_string(hotkey: str) -> tuple[int, int] | None:
    """Parse a shortcut string like 'Ctrl+Alt+T' or 'F6' into (mod_flags, vk)."""
    cleaned = hotkey.strip()
    if not cleaned:
        return None
    parts = [p.strip() for p in cleaned.split("+") if p.strip()]
    if not parts:
        return None

    mods = 0
    for part in parts[:-1]:
        up = part.upper()
        if up in ("CTRL", "CONTROL"):
            mods |= MOD_CONTROL
        elif up == "ALT":
            mods |= MOD_ALT
        elif up == "SHIFT":
            mods |= MOD_SHIFT
        elif up in ("WIN", "WINDOWS", "SUPER"):
            mods |= MOD_WIN
        else:
            return None

    vk = resolve_key_name(parts[-1])
    if vk <= 0:
        return None
    return mods, vk


def is_window_valid(hwnd: int | None) -> bool:
    if not IS_WINDOWS or not hwnd:
        return False
    return bool(user32.IsWindow(wintypes.HWND(hwnd)))


def focus_window(hwnd: int | None) -> bool:
    """Bring a target window to the foreground if valid."""
    if not IS_WINDOWS or not hwnd or not is_window_valid(hwnd):
        return False
    target = wintypes.HWND(hwnd)
    if user32.IsIconic(target):
        user32.ShowWindow(target, 9)  # SW_RESTORE
    return bool(user32.SetForegroundWindow(target))


def get_window_at_point(x: int, y: int) -> int:
    if not IS_WINDOWS:
        return 0
    pt = wintypes.POINT(int(x), int(y))
    hwnd = user32.WindowFromPoint(pt)
    if not hwnd:
        return 0
    root = user32.GetAncestor(hwnd, GA_ROOT)
    return int(root or hwnd)


def get_window_title(hwnd: int) -> str:
    if not IS_WINDOWS or not hwnd:
        return ""
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(wintypes.HWND(hwnd), buf, 256)
    return buf.value


def send_vk_to_hwnd(
    hwnd: int | None,
    vk: int,
    modifiers: tuple[int, ...] = (),
    *,
    hold_only: bool = False,
    release_only: bool = False,
) -> None:
    """Send key events either to a specific HWND (PostMessageW) or active window (SendInput)."""
    if not IS_WINDOWS or vk <= 0:
        return
    if not hwnd or not is_window_valid(hwnd):
        if release_only:
            send_vk(vk, down=False, up=True)
            for mod in reversed(modifiers):
                send_vk(mod, down=False, up=True)
            return
        if hold_only:
            for mod in modifiers:
                send_vk(mod, down=True, up=False)
            send_vk(vk, down=True, up=False)
            return
        send_key_chord(modifiers, vk=vk)
        return

    target = wintypes.HWND(hwnd)
    scan = user32.MapVirtualKeyW(vk, 0) & 0xFF
    lparam_down = 1 | (scan << 16)
    lparam_up = 1 | (scan << 16) | (1 << 30) | (1 << 31)

    if release_only:
        user32.PostMessageW(target, WM_KEYUP, vk, lparam_up)
        for mod in reversed(modifiers):
            mscan = user32.MapVirtualKeyW(mod, 0) & 0xFF
            user32.PostMessageW(target, WM_KEYUP, mod, 1 | (mscan << 16) | (1 << 30) | (1 << 31))
        return

    for mod in modifiers:
        mscan = user32.MapVirtualKeyW(mod, 0) & 0xFF
        user32.PostMessageW(target, WM_KEYDOWN, mod, 1 | (mscan << 16))
    user32.PostMessageW(target, WM_KEYDOWN, vk, lparam_down)
    if not hold_only:
        user32.PostMessageW(target, WM_KEYUP, vk, lparam_up)
        for mod in reversed(modifiers):
            mscan = user32.MapVirtualKeyW(mod, 0) & 0xFF
            user32.PostMessageW(target, WM_KEYUP, mod, 1 | (mscan << 16) | (1 << 30) | (1 << 31))


class HotkeyManager:
    """Registers and dispatches global Windows hotkeys on a dedicated message thread."""

    def __init__(self) -> None:
        self._thread_id: int | None = None
        self._ready = threading.Event()
        self._cmd_queue: queue.Queue[tuple[str, tuple, threading.Event, list]] = queue.Queue()
        self._callbacks: dict[int, Callable[[], None]] = {}
        self._name_to_id: dict[str, int] = {}
        self._saved_bindings: dict[str, tuple[int, int, Callable[[], None]]] = {}
        self._suspended = False
        self._next_id = 1
        self._running = False
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if not IS_WINDOWS or self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="HotkeyManager")
        self._thread.start()
        self._ready.wait(timeout=2.0)

    def stop(self) -> None:
        if not IS_WINDOWS or not self._running:
            return
        self._running = False
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)

    def register(self, hotkey_str: str, callback: Callable[[], None]) -> tuple[bool, str]:
        """Register a global hotkey. Returns (success, error_message)."""
        parsed = parse_hotkey_string(hotkey_str)
        if not parsed:
            return False, f"Invalid shortcut key format: '{hotkey_str}'."
        if not IS_WINDOWS:
            return True, ""
        if not self._running:
            self.start()

        done = threading.Event()
        result: list = []
        self._cmd_queue.put(("register", (hotkey_str.strip(), parsed[0], parsed[1], callback), done, result))
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_COMMAND_WAKE, 0, 0)
        done.wait(timeout=2.0)
        if not result:
            return False, "Timed out registering hotkey."
        return result[0]

    def unregister(self, hotkey_str: str) -> None:
        if not IS_WINDOWS or not self._running or not hotkey_str.strip():
            return
        done = threading.Event()
        result: list = []
        self._cmd_queue.put(("unregister", (hotkey_str.strip(),), done, result))
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_COMMAND_WAKE, 0, 0)
        done.wait(timeout=2.0)

    def set_suspended(self, suspended: bool) -> None:
        """Temporarily unregister all Win32 hotkeys (e.g. while editing records) and restore later."""
        if not IS_WINDOWS or not self._running:
            self._suspended = suspended
            return
        done = threading.Event()
        result: list = []
        self._cmd_queue.put(("set_suspended", (suspended,), done, result))
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_COMMAND_WAKE, 0, 0)
        done.wait(timeout=2.0)

    def unregister_all(self) -> None:
        if not IS_WINDOWS or not self._running:
            return
        done = threading.Event()
        result: list = []
        self._cmd_queue.put(("unregister_all", (), done, result))
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_COMMAND_WAKE, 0, 0)
        done.wait(timeout=2.0)

    def _process_commands(self) -> None:
        while True:
            try:
                cmd, args, done, result = self._cmd_queue.get_nowait()
            except queue.Empty:
                break
            try:
                if cmd == "register":
                    key_label, mods, vk, cb = args
                    norm = key_label.upper()
                    self._saved_bindings[norm] = (mods, vk, cb)
                    if self._suspended:
                        result.append((True, ""))
                        continue
                    if norm in self._name_to_id:
                        old_id = self._name_to_id.pop(norm)
                        user32.UnregisterHotKey(None, old_id)
                        self._callbacks.pop(old_id, None)
                    hk_id = self._next_id
                    self._next_id += 1
                    ok = bool(user32.RegisterHotKey(None, hk_id, mods | MOD_NOREPEAT, vk))
                    if ok:
                        self._name_to_id[norm] = hk_id
                        self._callbacks[hk_id] = cb
                        result.append((True, ""))
                    else:
                        err = ctypes.get_last_error()
                        self._saved_bindings.pop(norm, None)
                        result.append(
                            (
                                False,
                                f"Hotkey '{key_label}' is already claimed by Windows or another application (Win32 error {err}).",
                            )
                        )
                elif cmd == "unregister":
                    norm = args[0].upper()
                    self._saved_bindings.pop(norm, None)
                    old_id = self._name_to_id.pop(norm, None)
                    if old_id is not None:
                        user32.UnregisterHotKey(None, old_id)
                        self._callbacks.pop(old_id, None)
                    result.append((True, ""))
                elif cmd == "set_suspended":
                    want_suspended = bool(args[0])
                    if want_suspended and not self._suspended:
                        self._suspended = True
                        for hk_id in list(self._callbacks):
                            user32.UnregisterHotKey(None, hk_id)
                        self._callbacks.clear()
                        self._name_to_id.clear()
                    elif not want_suspended and self._suspended:
                        self._suspended = False
                        for norm, (mods, vk, cb) in list(self._saved_bindings.items()):
                            hk_id = self._next_id
                            self._next_id += 1
                            if user32.RegisterHotKey(None, hk_id, mods | MOD_NOREPEAT, vk):
                                self._name_to_id[norm] = hk_id
                                self._callbacks[hk_id] = cb
                    result.append((True, ""))
                elif cmd == "unregister_all":
                    self._saved_bindings.clear()
                    for hk_id in list(self._callbacks):
                        user32.UnregisterHotKey(None, hk_id)
                    self._callbacks.clear()
                    self._name_to_id.clear()
                    result.append((True, ""))
            finally:
                done.set()

    def _run(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        # Force message queue creation before signaling ready
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        self._ready.set()

        while self._running:
            res = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if res <= 0:
                break
            if msg.message == WM_COMMAND_WAKE:
                self._process_commands()
            elif msg.message == WM_HOTKEY:
                cb = self._callbacks.get(int(msg.wParam))
                if cb:
                    try:
                        cb()
                    except Exception:
                        pass
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        for hk_id in list(self._callbacks):
            user32.UnregisterHotKey(None, hk_id)
        self._callbacks.clear()
        self._name_to_id.clear()


class EscAbortMonitor:
    """Low-level keyboard hook that fires an abort callback immediately when Esc is pressed."""

    def __init__(self, on_abort: Callable[[], None]) -> None:
        self._on_abort = on_abort
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._running = False
        self._hook: wintypes.HHOOK | None = None
        self._proc = None

    def start(self) -> None:
        if not IS_WINDOWS or self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="EscAbortMonitor")
        self._thread.start()

    def stop(self) -> None:
        if not IS_WINDOWS or not self._running:
            return
        self._running = False
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

    def _run(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()

        def low_level_handler(nCode: int, wParam: int, lParam: int) -> int:
            if nCode == HC_ACTION and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if not (kb.flags & 0x10) and kb.vkCode == VK_ESCAPE:
                    try:
                        self._on_abort()
                    except Exception:
                        pass
            return user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

        self._proc = HOOKPROC(low_level_handler)
        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, None, 0)
        msg = wintypes.MSG()
        while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None
