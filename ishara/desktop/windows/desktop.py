"""The real Windows desktop, put together from the modules beside this one."""

from __future__ import annotations

import logging
import os
import time
import zlib
from collections import deque
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import mss

from ..base import LINKS, Control, Desktop, Opened, Picture, Problem, Rect, Snapshot, Window
from . import api, apps, keyboard_mouse, recycle, system, toplevel
from .api import user32
from .controls import Controls

log = logging.getLogger(__name__)

# These run what is pasted, or treat Ctrl+V as something else.
_WITH_PAGES = {"Chrome_WidgetWin_1", "MozillaWindowClass"}
_TERMINALS = {"cmd", "powershell", "pwsh", "windowsterminal", "conhost", "openconsole", "mintty", "wsl", "putty"}


def _shows_a_page(controls: list[Control]) -> bool:
    """Whether anything inside a web page has been described."""
    pages = {c.id for c in controls if c.role == "document"}
    return any(c.parent in pages for c in controls)


class WindowsDesktop(Desktop):
    def __init__(self) -> None:
        api.use_real_pixels()
        self.controls = Controls()
        self.apps = apps.Apps()
        self.paster = system.Paster()
        self._pages_seen: deque[tuple[int, str]] = deque(maxlen=50)

    # Looking ----------------------------------------------------------------------

    def windows(self) -> list[Window]:
        return toplevel.windows()

    def active_window(self) -> Window | None:
        """The window that would receive typing right now.

        When the Start menu is open that is the Start menu, even though an
        ordinary window may look as if it were in front.
        """
        front = toplevel.foreground()
        if front and (toplevel.is_ordinary(front) or toplevel.start_is_open()):
            return toplevel.describe(front)
        if front:
            # A dialog without a title, or a menu: use the window it belongs to.
            owner = user32.GetAncestor(front, api.GA_ROOTOWNER) or front
            if toplevel.is_ordinary(owner):
                return toplevel.describe(owner)
            if toplevel.is_question(front):
                return toplevel.describe(front)
        return next((w for w in toplevel.windows() if w.state != "minimized"), None)

    def is_in_front(self, window: Window) -> bool:
        front = toplevel.foreground()
        if not front:
            return False
        owner = user32.GetAncestor(front, api.GA_ROOTOWNER)
        return window.handle in (front, owner) or toplevel.describe(front).pid == window.pid

    def snapshot(self, window: Window | None = None) -> Snapshot:
        window = window or self.active_window()
        if window is None:
            return self.snapshot_area("desktop")
        controls = self._read(window)
        page = (window.handle, window.title)
        if window.kind in _WITH_PAGES and page not in self._pages_seen:
            # A browser only starts to describe its pages when somebody asks for the first time.
            end = time.monotonic() + 1.8
            while not _shows_a_page(controls) and time.monotonic() < end:
                time.sleep(0.1)
                controls = self._read(window)
            self._pages_seen.append(page)
        return Snapshot(window, controls)

    def _read(self, window: Window) -> list[Control]:
        controls: list[Control] = []
        for popup in toplevel.popups_of(window):
            controls += self.controls.read_window(popup, "popup", len(controls) + 1)
        return controls + self.controls.read_window(window.handle, "window", len(controls) + 1)

    def snapshot_area(self, area: str) -> Snapshot:
        if area == "taskbar":
            handle = user32.FindWindowW("Shell_TrayWnd", None)
        else:
            handle = user32.FindWindowW("Progman", None)
            # The icons live in one of two places, depending on the wallpaper.
            if handle and not user32.FindWindowExW(handle, None, "SHELLDLL_DefView", None):
                worker = None
                while worker := user32.FindWindowExW(None, worker, "WorkerW", None):
                    if user32.FindWindowExW(worker, None, "SHELLDLL_DefView", None):
                        handle = worker
                        break
        return Snapshot(None, self.controls.read_window(handle, area) if handle else [])

    def still_there(self, control: Control) -> Control | None:
        return self.controls.refresh(control)

    def reveal(self, matches: Callable[[Control], bool]) -> bool:
        window = self.active_window()
        if window is None or not self.controls.reveal(window.handle, matches):
            return False
        time.sleep(0.15)
        self.settle(1.0)
        return True

    def focused_control(self) -> Control | None:
        control = self.controls.focused()
        if control and toplevel.class_name(toplevel.foreground()) in ("Progman", "WorkerW"):
            control.area = "desktop"  # an icon there, although some program looks as if it were in front
        return control

    def control_at(self, x: int, y: int) -> Control | None:
        control = self.controls.at(x, y)
        if control and self.controls.process_of(control) == os.getpid():
            raise Problem("target_not_found", name=f"{x}, {y}")  # Ishara does not press its own buttons
        return control

    def picture(self, window: Window | None = None, longest: int = 1280, hide: Sequence[Rect] = ()) -> Picture:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRect, Qt
        from PySide6.QtGui import QColor, QImage, QPainter

        with mss.MSS() as grabber:
            area = grabber.monitors[1]
            if window:
                center = window.rect.center
                area = next((m for m in grabber.monitors[1:] if Rect(m["left"], m["top"], m["width"], m["height"])
                             .contains(*center)), area)
                # Only this window. What else is open is nobody's business.
                left, top = max(area["left"], window.rect.x), max(area["top"], window.rect.y)
                right = min(area["left"] + area["width"], window.rect.x + window.rect.width)
                bottom = min(area["top"] + area["height"], window.rect.y + window.rect.height)
                if right - left > 40 and bottom - top > 40:
                    area = {"left": left, "top": top, "width": right - left, "height": bottom - top}
            shot = grabber.grab(area)
        image = QImage(shot.raw, shot.width, shot.height, shot.width * 4, QImage.Format.Format_RGB32).copy()
        if hide:
            painter = QPainter(image)
            for rect in hide:
                painter.fillRect(QRect(rect.x - area["left"], rect.y - area["top"], rect.width, rect.height), QColor("#303030"))
            painter.end()
        scale = max(1.0, max(shot.width, shot.height) / longest)
        if scale > 1:
            image = image.scaled(round(shot.width / scale), round(shot.height / scale),
                                 Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "JPEG", 80)
        return Picture(bytes(data.data()), "image/jpeg", image.width(), image.height(), scale, area["left"], area["top"])

    def save_picture(self, path: Path) -> None:
        """Save the whole screen, across all monitors, as a PNG."""
        from PySide6.QtGui import QImage

        with mss.MSS() as grabber:
            shot = grabber.grab(grabber.monitors[0])
        image = QImage(shot.raw, shot.width, shot.height, shot.width * 4, QImage.Format.Format_RGB32)
        if not image.save(str(path), "PNG"):
            raise Problem("cannot_save", name=path.name)

    def settle(self, timeout: float = 2.0) -> None:
        """Wait for the front window to stop changing.

        The picture is compared in strips. One changing strip is ignored, since a
        blinking cursor or a clock never stops.
        """
        end = time.monotonic() + timeout
        with mss.MSS() as grabber:
            last: list[int] | None = None
            calm = 0
            while time.monotonic() < end:
                front = toplevel.foreground()
                box = toplevel.bounds(front) if front else None
                screen = grabber.monitors[0]
                area = screen
                if box and box.width > 50 and box.height > 50:
                    left, top = max(box.x, screen["left"]), max(box.y, screen["top"])
                    right = min(box.x + box.width, screen["left"] + screen["width"])
                    bottom = min(box.y + box.height, screen["top"] + screen["height"])
                    if right - left > 50 and bottom - top > 50:
                        area = {"left": left, "top": top, "width": right - left, "height": bottom - top}
                shot = grabber.grab(area)
                raw, row = shot.raw, shot.width * 4
                strip = max(1, shot.height // 24)
                now = [zlib.crc32(bytes(raw[y * row:(y + strip) * row:52])) for y in range(0, shot.height, strip)]
                changed = sum(a != b for a, b in zip(now, last, strict=False)) if last and len(last) == len(now) else 99
                calm = calm + 1 if changed <= 1 else 0
                if calm >= 2:
                    return
                last = now
                time.sleep(0.05)

    # Apps and windows ------------------------------------------------------------------

    def app_exists(self, name: str) -> bool:
        return self.apps.find(name) is not None

    def find_window(self, name: str) -> Window | None:
        ranked = [(apps.window_score(w, name), -i, w) for i, w in enumerate(self.windows())]
        best = max(ranked, key=lambda r: r[:2], default=None)
        return best[2] if best and best[0] >= 0.75 else None

    def open_app(self, name: str) -> Opened:
        app = self.apps.find(name)
        if app is None:
            raise Problem("app_not_found", name=name)
        from ...language.names import find_app

        known = find_app(name) or app.name.lower()
        existing = self.find_window(known)
        if existing and known not in apps.FRESH:
            self.activate(existing)
            return Opened(app.name, existing, was_open=True)
        before = {w.handle for w in self.windows()}
        window = self._start(app.name, lambda: self.apps.start(app), known)
        new_tab = self._make_blank(window, known) if window else False
        return Opened(app.name, window, new_tab=new_tab or bool(window and window.handle in before))

    def _make_blank(self, window: Window, known: str) -> bool:
        """Get to an empty page. Returns True if that took a new tab.

        Notepad in Windows 11 brings back what was written last time, and Office
        first shows a page of templates. Neither is the place to start typing.
        """
        if known == "notepad":
            controls = self.snapshot(window).controls
            page = next((c for c in controls if c.role in ("document", "text box") and "write" in c.can), None)
            if page and self.read_text(page) and any(c.role in ("tab", "tab list") for c in controls):
                keyboard_mouse.press_keys("ctrl+n")
                self.settle(1.5)
                return True
        elif known in ("word", "excel", "powerpoint"):
            end = time.monotonic() + 6
            while time.monotonic() < end:
                blank = next((c for c in self.snapshot().controls if c.name.lower() in (
                    "blank document", "blank workbook", "blank presentation")), None)
                if blank and self.press(blank):
                    self.settle(2.5)
                    break
                if any(c.role == "document" and "write" in c.can for c in self.snapshot().controls):
                    break
                time.sleep(0.3)
        return False

    def _start(self, name: str, start: Any, known: str, patience: float = 12.0) -> Window | None:
        """Start something and wait for its window, which is what the next step needs."""
        before = {w.handle: w.title for w in self.windows()}
        front_before = toplevel.foreground()
        if not start():
            raise Problem("cannot_open", name=name)
        began = time.monotonic()
        found: Window | None = None
        while found is None and time.monotonic() - began < patience:
            time.sleep(0.04)
            found = self._window_that_opened(before, front_before, known, time.monotonic() - began)
        if found is None:
            return None
        try:
            toplevel.activate(found.handle)
        except Problem:
            log.warning("%s opened behind other windows", known)  # not the address or file name, which are private
        self.settle(2.5)
        if not user32.IsWindow(found.handle):  # that was only a splash screen
            found = self._window_that_opened(before, front_before, known, patience)
            if found is None:
                return None
        # A program may take the front back while it is starting up. If this one cannot get
        # there, say so and stop: whatever comes next was meant for it.
        if not self.is_in_front(found):
            toplevel.activate(found.handle)
        return toplevel.describe(found.handle)

    def _window_that_opened(self, before: dict[int, str], front_before: int, known: str, waited: float) -> Window | None:
        """The window that appeared or changed since, if it is the right one.

        Something unrelated may open at the same moment, such as an update notice.
        Taking that for the program would send the next words there, so a window
        with another name only counts after a while.
        """
        now = self.windows()
        changed = [w for w in now if before.get(w.handle) != w.title]
        best = max(changed, key=lambda w: apps.window_score(w, known), default=None)
        if best and apps.window_score(best, known) >= 0.75:
            return best
        if waited < 1.5:
            return None
        front = toplevel.foreground()
        if front != front_before and (in_front := next((w for w in now if w.handle == front), None)):
            # Many programs reuse one window, and some have a name of their own.
            if waited > 4 or front in before or apps.window_score(in_front, known) >= 0.5:
                return in_front
        return best if waited > 6 else None

    def give_way(self) -> None:
        """If the person was just typing to Ishara, return the keyboard to their program."""
        front = toplevel.foreground()
        if not front or toplevel.process_id(front) != os.getpid():
            return
        window = next((w for w in toplevel.windows() if w.state != "minimized"), None)
        if window:
            toplevel.activate(window.handle)
        else:
            user32.SetForegroundWindow(user32.FindWindowW("Progman", None))

    def own_window_in_front(self) -> bool:
        front = toplevel.foreground()
        return bool(front and toplevel.process_id(front) == os.getpid()
                    and not user32.GetWindowLongPtrW(front, api.GWL_EXSTYLE) & api.WS_EX_TOOLWINDOW)

    def activate(self, window: Window) -> None:
        if not user32.IsWindow(window.handle):
            raise Problem("window_gone", name=window.title)
        toplevel.activate(window.handle)

    def close(self, window: Window) -> bool:
        return toplevel.close(window.handle)

    def placement(self, window: Window) -> Any:
        return toplevel.placement(window.handle)

    def restore_placement(self, window: Window, placement: Any) -> None:
        if not user32.IsWindow(window.handle):
            raise Problem("window_gone", name=window.title)
        toplevel.restore_placement(window.handle, placement)

    def set_window_state(self, window: Window, state: str) -> None:
        toplevel.set_state(window.handle, state)

    def open_url(self, url: str, browser: str | None = None) -> Opened:
        def start() -> bool:
            program = apps.BROWSER_PROGRAMS.get(browser or "")
            if not url.startswith(("https://", "http://")) or '"' in url or " " in url:
                raise Problem("blocked_address")  # the guard has refused it already. This is where it would do harm
            return bool(program and api.shell_open(program, f'"{url}"')) or api.shell_open(url)

        return Opened(url, self._start(url, start, browser or "browser", 10.0))

    def open_path(self, path: Path) -> Opened:
        if not path.exists():
            raise Problem("file_not_found", name=path.name)
        return Opened(path.name, self._start(path.name, lambda: api.shell_open(str(path)), path.stem))

    def open_settings(self, address: str) -> Opened:
        existing = self.find_window("settings")
        window = self._start("Settings", lambda: api.shell_open("ms-settings:" + address), "settings", 6.0)
        return Opened("Settings", window or existing, was_open=existing is not None)

    def can_open_link(self, address: str) -> bool:
        return api.opens_links(address)

    def open_link(self, address: str, name: str) -> Opened:
        if not address.startswith(LINKS):
            raise Problem("blocked_address")
        return Opened(name, self._start(name, lambda: api.shell_open(address), name.lower(), 8.0))

    # Controls ------------------------------------------------------------------------------

    def press(self, control: Control) -> bool:
        if not self.controls.press(control):
            return False
        if control.role != "menu item" or control.area != "window" or control.state == "expanded" or "expand" not in control.can:
            return True
        # Older programs accept the request to open a menu and then do nothing.
        window, end = self.active_window(), time.monotonic() + 0.5
        while window and time.monotonic() < end:
            now = self.still_there(control)
            if toplevel.popups_of(window) or (now and now.state == "expanded"):
                return True
            time.sleep(0.03)
        return False

    def click(self, x: int, y: int, button: str = "left", count: int = 1) -> None:
        if self.on_pointer:
            self.on_pointer(x, y)
        keyboard_mouse.move_pointer(x, y)
        time.sleep(0.03)
        keyboard_mouse.click(button, count)

    def focus(self, control: Control) -> None:
        if self.controls.is_focused(control):
            return
        if not self.controls.focus(control) and control.rect.area:
            self.click(*control.rect.center)

    def read_text(self, control: Control) -> str | None:
        return self.controls.read_text(control)

    def selected_text(self) -> str:
        return self.controls.selection()

    def write_text(self, control: Control, text: str) -> bool:
        return self.controls.write_text(control, text)

    def scroll(self, direction: str, amount: int | None) -> None:
        window = self.active_window()
        snapshot = self.snapshot(window)
        areas = [c for c in snapshot.controls if "scroll" in c.can and c.rect.area > 5000]
        for area in sorted(areas, key=lambda c: -c.rect.area)[:3]:
            if self.controls.scroll(area, direction, amount):
                return
        # No help from UI Automation, so turn the wheel over the window. The wheel
        # goes to whatever is under the pointer, so it has to visit for a moment.
        if direction in ("top", "bottom"):
            keyboard_mouse.press_keys("ctrl+home" if direction == "top" else "ctrl+end")
            return
        rect = window.rect if window else Rect(0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))
        back = keyboard_mouse.pointer()
        center = rect.center
        if self.on_pointer:
            self.on_pointer(*center)
        keyboard_mouse.move_pointer(*center)
        time.sleep(0.02)
        notches = amount or 5
        keyboard_mouse.turn_wheel(notches if direction in ("up", "right") else -notches, direction in ("left", "right"))
        time.sleep(0.05)
        if self.on_pointer:
            self.on_pointer(*back)
        keyboard_mouse.move_pointer(*back)

    def type_text(self, text: str, attempt: int = 0) -> None:
        self.give_way()
        front = toplevel.describe(toplevel.foreground())
        if attempt >= 2 or front.app in _TERMINALS:
            keyboard_mouse.type_letters(text)
        elif attempt == 1 or len(text.split()) != 1 or not keyboard_mouse.type_with_keys(text):
            # Pasting is exact in every script and arrives in one piece. Typed quickly,
            # letters go missing after a space, when Notepad stops to correct the word
            # before it, and a chat program would send line after line.
            self.paster.paste(text)

    def press_keys(self, keys: str, count: int = 1) -> None:
        self.give_way()
        keyboard_mouse.press_keys(keys, count)

    # The computer itself ----------------------------------------------------------------------

    def volume(self) -> int | None:
        return system.volume()

    def set_volume(self, level: int) -> None:
        system.set_volume(level)

    def muted(self) -> bool | None:
        return system.muted()

    def set_muted(self, on: bool) -> None:
        system.set_muted(on)

    def brightness(self) -> int | None:
        return system.brightness()

    def set_brightness(self, level: int) -> None:
        system.set_brightness(level)

    def media(self, command: str) -> None:
        system.media(command)

    def dark_mode(self) -> bool:
        return system.dark_mode()

    def set_dark_mode(self, on: bool) -> None:
        system.set_dark_mode(on)

    def power(self, command: str, seconds: int | None = None) -> None:
        system.power(command, seconds)

    def cancel_power(self) -> bool:
        return system.cancel_power()

    def battery(self) -> tuple[int, bool] | None:
        return system.battery()

    def clipboard(self) -> str:
        return system.clipboard()

    def set_clipboard(self, text: str) -> None:
        system.set_clipboard(text)

    # Files ---------------------------------------------------------------------------------------

    def folder(self, name: str) -> Path:
        return recycle.folder(name)

    def current_folder(self) -> Path | None:
        front = self.active_window()
        return recycle.explorer_folder(front.handle, front.title) if front and front.app == "explorer" else None

    def recycle(self, path: Path) -> None:
        recycle.recycle(path)

    def unrecycle(self, path: Path) -> bool:
        return recycle.unrecycle(path)

    def bin_count(self) -> int:
        return recycle.bin_count()

    def empty_bin(self) -> None:
        recycle.empty_bin()

    def chime(self) -> None:
        system.chime()

    def close_all(self) -> None:
        self.controls.close()
