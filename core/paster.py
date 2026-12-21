"""
LocalWhisper Pro — Paster & Universal Typing Engine
Supports both high-speed clipboard pasting (Ctrl+V) and direct Windows SendInput
Unicode typing for applications that disallow clipboard pasting.
"""

import sys
import time
import threading
import ctypes
from typing import Optional
import pyperclip
import pyautogui
from config import config

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.02

# ─── Windows SendInput Native Structures ──────────────────────────
if sys.platform == "win32":
    from ctypes import wintypes

    INPUT_KEYBOARD = 1
    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_ulonglong if sys.maxsize > 2**32 else ctypes.c_ulong),
        ]

    class INPUT(ctypes.Structure):
        class _INPUT_UNION(ctypes.Union):
            # INPUT must fit MOUSEINPUT, the largest member of the Win32 union.
            _fields_ = [("ki", KEYBDINPUT), ("padding", ctypes.c_byte * (32 if sys.maxsize > 2**32 else 24))]
        _anonymous_ = ("_union",)
        _fields_ = [
            ("type", wintypes.DWORD),
            ("_union", _INPUT_UNION),
        ]

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _SendInput = _user32.SendInput
    _SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    _SendInput.restype = wintypes.UINT


def type_unicode_direct(text: str) -> None:
    """Directly type Unicode characters into the active window using Win32 SendInput."""
    if not text or sys.platform != "win32":
        return

    # Windows handles UTF-16 code units for SendInput Unicode
    utf16_bytes = text.encode("utf-16le")
    code_units = [
        int.from_bytes(utf16_bytes[i : i + 2], "little")
        for i in range(0, len(utf16_bytes), 2)
    ]

    inputs = []
    for unit in code_units:
        # Key down
        inp_down = INPUT(type=INPUT_KEYBOARD)
        inp_down.ki.wVk = 0
        inp_down.ki.wScan = unit
        inp_down.ki.dwFlags = KEYEVENTF_UNICODE
        inputs.append(inp_down)

        # Key up
        inp_up = INPUT(type=INPUT_KEYBOARD)
        inp_up.ki.wVk = 0
        inp_up.ki.wScan = unit
        inp_up.ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
        inputs.append(inp_up)

    n_inputs = len(inputs)
    input_array = (INPUT * n_inputs)(*inputs)
    sent = _SendInput(n_inputs, input_array, ctypes.sizeof(INPUT))
    if sent != n_inputs:
        raise OSError(f"Windows accepted {sent} of {n_inputs} input events")


def paste_via_clipboard(text: str) -> None:
    """Copy text to clipboard, simulate Ctrl+V, and restore previous clipboard."""
    if not text:
        return

    old_clipboard = None
    restore_enabled = config.get("restore_clipboard", True)
    if restore_enabled:
        try:
            old_clipboard = pyperclip.paste()
        except Exception:
            pass

    # Copy new text
    pyperclip.copy(text)
    time.sleep(0.04)

    # Trigger paste
    pyautogui.hotkey("ctrl", "v")

    # Restore old clipboard asynchronously
    if restore_enabled and old_clipboard is not None:
        delay = config.get("clipboard_restore_delay", 0.4)

        def _restore():
            time.sleep(delay)
            try:
                if pyperclip.paste() == text:
                    pyperclip.copy(old_clipboard)
            except Exception:
                pass

        threading.Thread(target=_restore, daemon=True).start()


# ─── Singleton pynput Controller (reuse to avoid resource leaks) ───
_pynput_controller = None

def _get_pynput_controller():
    """Get or create a singleton pynput keyboard Controller."""
    global _pynput_controller
    if _pynput_controller is None:
        from pynput.keyboard import Controller
        _pynput_controller = Controller()
    return _pynput_controller


def paste_text(text: str) -> None:
    """Universal paste dispatcher. Types text at the active cursor position according to settings."""
    if not text or not text.strip():
        return

    # Handle trailing space option
    if config.get("add_trailing_space", True) and not text.endswith((" ", "\n", "\t")):
        text = text + " "

    method = config.get("paste_method", "clipboard")

    # Explicit clipboard paste mode
    if method == "clipboard":
        paste_via_clipboard(text)
        return

    # Explicit sendinput mode
    if method == "sendinput":
        type_unicode_direct(text)
        return

    # Release Ctrl and Shift only (NOT Alt/Win — those trigger menus and close apps)
    try:
        from pynput.keyboard import Key
        kb = _get_pynput_controller()
        for key in (Key.ctrl, Key.ctrl_l, Key.ctrl_r, Key.shift):
            try:
                kb.release(key)
            except Exception:
                pass
    except Exception:
        pass

    # Strategy 1: pynput direct typing
    try:
        kb = _get_pynput_controller()
        kb.type(text)
        print(f"[Paster] Typed {len(text)} chars (pynput) OK")
        return
    except Exception as e:
        print(f"[Paster] pynput.type() failed: {e}")

    # Strategy 2: Win32 SendInput (fallback)
    try:
        type_unicode_direct(text)
        print(f"[Paster] Typed {len(text)} chars (sendinput) OK")
        return
    except Exception as e:
        print(f"[Paster] SendInput failed: {e}")

    # Strategy 3: Clipboard paste (last resort)
    try:
        paste_via_clipboard(text)
        print(f"[Paster] Pasted {len(text)} chars (clipboard) OK")
    except Exception as e:
        raise RuntimeError("All paste methods failed") from e

