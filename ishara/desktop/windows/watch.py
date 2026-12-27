"""Noticing what the person does: the hotkey, Esc twice, and moving the mouse.

This checks key states a few dozen times a second instead of installing a
keyboard hook. A hook would see everything typed on the computer, which Ishara
has no business seeing, and antivirus programs rightly dislike it.
"""

from __future__ import annotations

import ctypes
import logging
import threading
import time
from collections.abc import Callable
from ctypes import wintypes as w

from . import api
from .api import kernel32, user32
from .keyboard_mouse import KEYS, pointer

log = logging.getLogger(__name__)

_MODIFIERS = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}
_NO_REPEAT = 0x4000


class Hotkey:
    """A shortcut that works in every program."""

    def __init__(self, choices: list[str], pressed: Callable[[], None]) -> None:
        self._choices, self._pressed = choices, pressed
        self._thread_id = 0
        self._ready = threading.Event()
        self.active: str | None = None  # the one Windows accepted
        threading.Thread(target=self._run, name="ishara-hotkey", daemon=True).start()
        self._ready.wait(3)

    def _run(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()
        for keys in self._choices:
            *modifiers, key = keys.lower().split("+")
            flags = sum(_MODIFIERS[m] for m in modifiers) | _NO_REPEAT
            code = KEYS.get(key) or ord(key.upper())
            if user32.RegisterHotKey(None, 1, flags, code):
                self.active = keys
                break
            log.info("the shortcut %s is taken by another program", keys)
        self._ready.set()
        if self.active is None:
            return
        message = w.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == api.WM_HOTKEY:
                self._pressed()
        user32.UnregisterHotKey(None, 1)

    def stop(self) -> None:
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, api.WM_QUIT, 0, 0)


class Watcher:
    """Tells the engine when the person wants to stop or takes the mouse."""

    # A nudge of the desk is not a takeover, a deliberate movement is.
    DISTANCE = 60

    def __init__(self, on_stop: Callable[[], None], on_takeover: Callable[[], None],
                 on_click: Callable[[int, int], None] | None = None) -> None:
        self._on_stop, self._on_takeover, self._on_click = on_stop, on_takeover, on_click
        self._running = True
        self._expected: tuple[int, int] | None = None  # where the pointer should be
        self._own_move_until = 0.0
        self._own_escape_until = 0.0
        self.watch_pointer = False  # only while Ishara is doing something
        self.watch_clicks = False  # only in teach mode
        threading.Thread(target=self._run, name="ishara-watch", daemon=True).start()

    def moving_pointer(self, x: int, y: int) -> None:
        """Ishara is about to move the pointer itself, so do not mistake it for the person."""
        self._expected = (x, y)
        self._own_move_until = time.monotonic() + 0.15

    def pressing_escape(self) -> None:
        self._own_escape_until = time.monotonic() + 0.3

    def _run(self) -> None:
        escape_was_down, last_escape, button_was_down = False, 0.0, False
        settling_until = 0.0
        while self._running:
            time.sleep(0.015)
            now = time.monotonic()

            escape = bool(user32.GetAsyncKeyState(0x1B) & 0x8000)
            if escape and not escape_was_down and now > self._own_escape_until:
                if now - last_escape < 1.0:
                    self._on_stop()
                    last_escape = 0.0
                else:
                    last_escape = now
            escape_was_down = escape

            if self.watch_clicks and self._on_click:
                button = bool(user32.GetAsyncKeyState(0x01) & 0x8000)
                if button_was_down and not button:
                    self._on_click(*pointer())
                button_was_down = button

            if not self.watch_pointer:
                self._expected = None
                continue
            position = pointer()
            if self._expected is None:
                # The hand is often still leaving the mouse when a command starts.
                self._expected, settling_until = position, now + 0.5
            if now < self._own_move_until:
                continue
            if now < settling_until:
                self._expected = position
            elif abs(position[0] - self._expected[0]) + abs(position[1] - self._expected[1]) > self.DISTANCE:
                self._expected = position
                self._on_takeover()

    def stop(self) -> None:
        self._running = False
