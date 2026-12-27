"""Synthetic typing, shortcuts and clicks."""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes as w

from ..base import Problem
from .api import INPUT, KEYBDINPUT, MOUSEINPUT, user32

_KEYBOARD, _MOUSE = 1, 0
_KEYUP, _UNICODE, _EXTENDED, _SCANCODE = 0x0002, 0x0004, 0x0001, 0x0008

KEYS = {
    "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B, "enter": 0x0D, "escape": 0x1B, "tab": 0x09,
    "space": 0x20, "backspace": 0x08, "delete": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23, "pageup": 0x21,
    "pagedown": 0x22, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "printscreen": 0x2C, "capslock": 0x14,
    "menu": 0x5D, "volumeup": 0xAF, "volumedown": 0xAE, "volumemute": 0xAD, "playpause": 0xB3, "nexttrack": 0xB0,
    "previoustrack": 0xB1, "stoptrack": 0xB2, "+": 0xBB, "=": 0xBB, "-": 0xBD, ",": 0xBC, ".": 0xBE, "/": 0xBF,
    "\\": 0xDC, ";": 0xBA, "'": 0xDE, "[": 0xDB, "]": 0xDD, "`": 0xC0,
    **{f"f{n}": 0x6F + n for n in range(1, 25)},
}
# These need the "extended" mark, or they act as number pad keys.
_EXTENDED_KEYS = {0x2D, 0x2E, 0x24, 0x23, 0x21, 0x22, 0x26, 0x28, 0x25, 0x27, 0x2C, 0x5B, 0x5D,
                  0xAF, 0xAE, 0xAD, 0xB3, 0xB0, 0xB1, 0xB2}


def _send(events: list[INPUT]) -> None:
    array = (INPUT * len(events))(*events)
    if user32.SendInput(len(events), array, ctypes.sizeof(INPUT)) != len(events):
        # Windows refuses input aimed at a program running as administrator, and
        # while the lock screen or an elevation prompt is showing.
        raise Problem("input_blocked")


def _key(code: int, up: bool = False) -> INPUT:
    flags = (_EXTENDED if code in _EXTENDED_KEYS else 0) | (_KEYUP if up else 0)
    return INPUT(type=_KEYBOARD, ki=KEYBDINPUT(code, user32.MapVirtualKeyW(code, 0), flags, 0, 0))


def _code(name: str) -> int:
    if name in KEYS:
        return KEYS[name]
    if len(name) == 1:
        if name.isalnum() and name.isascii():
            return ord(name.upper())
        scan = user32.VkKeyScanW(name)
        if scan != -1:
            return scan & 0xFF
    raise Problem("unknown_key", key=name)


def press_keys(keys: str, count: int = 1) -> None:
    """Press a shortcut such as "ctrl+shift+s"."""
    names = [k for k in keys.lower().replace("++", "+plus").split("+") if k]
    codes = [_code("+" if name == "plus" else name) for name in names]
    if not codes:
        raise Problem("unknown_key", key=keys)
    release_modifiers()
    for _ in range(max(1, count)):
        _send([_key(c) for c in codes])
        time.sleep(0.02)
        _send([_key(c, up=True) for c in reversed(codes)])
        time.sleep(0.02)


def release_modifiers() -> None:
    """Let go of Ctrl, Alt, Shift and Win if the person still holds the hotkey.

    Otherwise "press s" right after Ctrl+Alt+Space would arrive as Ctrl+Alt+S.
    """
    held = [c for c in (0x11, 0x12, 0x10, 0x5B, 0x5C) if user32.GetAsyncKeyState(c) & 0x8000]
    if held:
        _send([_key(c, up=True) for c in held])


def _keystrokes(text: str) -> list[tuple[int, bool]] | None:
    """The keys that write this text, each with whether it needs Shift.

    None if the keyboard cannot write it.

    Depends on the layout in use: a Gujarati layout has no Latin letters, and on
    some layouts a quote mark waits for the next letter to combine with.
    """
    front = user32.GetForegroundWindow()
    layout = user32.GetKeyboardLayout(user32.GetWindowThreadProcessId(front, None)) or 0
    if layout & 0x3FF != 0x09:  # not an English layout
        return None
    caps = bool(user32.GetKeyState(0x14) & 1)
    strokes: list[tuple[int, bool]] = []
    for char in text:
        scan = user32.VkKeyScanExW(char, layout)
        code, modifiers = scan & 0xFF, (scan >> 8) & 0xFF
        if scan == -1 or modifiers not in (0, 1) or user32.MapVirtualKeyExW(code, 2, layout) & 0x80000000:
            return None
        strokes.append((code, bool(modifiers) != (caps and char.isalpha())))
    return strokes


def type_with_keys(text: str) -> bool:
    """Type with ordinary key presses. False if this keyboard has no such letters."""
    strokes = _keystrokes(text)
    if strokes is None:
        return False
    release_modifiers()
    plain: list[INPUT] = []
    for code, shift in [*strokes, (0, True)]:
        if not shift:
            plain += [_key(code), _key(code, up=True)]
        if plain and (shift or len(plain) >= 24):
            _send(plain)
            plain = []
            time.sleep(0.006)
        if shift and code:
            # Sent all at once, a busy program can see Shift released before it
            # has looked at the letter: "World!" becomes "world1".
            _send([_key(0x10)])
            time.sleep(0.005)
            _send([_key(code), _key(code, up=True)])
            time.sleep(0.005)
            _send([_key(0x10, up=True)])
            time.sleep(0.005)
    return True


def type_letters(text: str, pause: float = 0.012) -> None:
    """Send the letters themselves, whatever the keyboard. Works for any script.

    Windows keeps only the latest such letter at hand, so a program that reads
    them late gets the same one several times. Notepad in Windows 11 does this,
    which is why each letter is given a moment.
    """
    release_modifiers()
    for char in text.replace("\r\n", "\n").replace("\r", "\n"):
        if char in "\n\t":
            code = 0x0D if char == "\n" else 0x09
            _send([_key(code), _key(code, up=True)])
        else:
            data = char.encode("utf-16-le")
            for i in range(0, len(data), 2):
                unit = int.from_bytes(data[i:i + 2], "little")
                _send([INPUT(type=_KEYBOARD, ki=KEYBDINPUT(0, unit, _UNICODE | up, 0, 0)) for up in (0, _KEYUP)])
                time.sleep(pause)
        time.sleep(pause)


def pointer() -> tuple[int, int]:
    point = w.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    return point.x, point.y


def move_pointer(x: int, y: int) -> None:
    user32.SetCursorPos(int(x), int(y))


def click(button: str = "left", count: int = 1) -> None:
    down, up = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}[button]
    for i in range(count):
        if i:
            time.sleep(0.05)
        _send([INPUT(type=_MOUSE, mi=MOUSEINPUT(0, 0, 0, down, 0, 0))])
        time.sleep(0.02)
        _send([INPUT(type=_MOUSE, mi=MOUSEINPUT(0, 0, 0, up, 0, 0))])


def turn_wheel(notches: int, sideways: bool = False) -> None:
    """Positive is up, or right when sideways."""
    step = 1 if notches > 0 else -1
    for _ in range(abs(notches)):
        amount = ctypes.c_uint32(step * 120).value
        _send([INPUT(type=_MOUSE, mi=MOUSEINPUT(0, 0, amount, 0x01000 if sideways else 0x0800, 0, 0))])
        time.sleep(0.008)
