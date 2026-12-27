"""An imitation of a Windows computer, for tests and for running Ishara elsewhere.

It keeps real state: typing changes text, undo brings it back, buttons do
things and files are real files in a temporary folder. That way tests check what
happened to the computer, not which functions were called.
"""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from ..language import names
from ..language.text import name_similarity
from .base import LINKS, Control, Desktop, Opened, Picture, Problem, Rect, Snapshot, Window


@dataclass
class FakeControl:
    role: str
    name: str
    rect: Rect
    text: str = ""
    can: frozenset[str] = frozenset()
    state: str = ""
    password: bool = False
    key: str = ""
    enabled: bool = True
    on_press: Callable[[], None] | None = None
    earlier: list[str] = field(default_factory=list)  # for Ctrl+Z


@dataclass
class FakeWindow:
    app: str
    title: str
    controls: list[FakeControl]
    handle: int = 0
    rect: Rect = Rect(100, 80, 900, 600)
    state: str = "normal"
    focus: FakeControl | None = None
    asks_on_close: bool = False  # like a program with unsaved work
    scrolled: int = 0
    kind: str = ""
    belongs_to: int = 0  # for a dialog, the window it was opened from


def _box(name: str = "Text editor", x: int = 100, y: int = 150, w: int = 900, h: int = 500, **more: Any) -> FakeControl:
    return FakeControl("text box", name, Rect(x, y, w, h), can=frozenset({"write"}), **more)


def _button(name: str, x: int, y: int, press: Callable[[], None] | None = None, role: str = "button", w: int = 80, h: int = 30,
            **more: Any) -> FakeControl:
    return FakeControl(role, name, Rect(x, y, w, h), can=frozenset({"press"}), on_press=press, **more)


class FakeDesktop(Desktop):
    installed = ("Notepad", "Calculator", "Google Chrome", "Microsoft Edge", "WhatsApp", "File Explorer", "Word", "Paint",
                 "Command Prompt", "Adobe Photoshop 2026", "VLC media player")

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(tempfile.mkdtemp(prefix="ishara-fake-"))
        for name in ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos", "Bin"):
            (self.root / name).mkdir(parents=True, exist_ok=True)
        self.open: list[FakeWindow] = []  # front to back
        self.done: list[str] = []  # everything noticeable that happened, in order
        self._volume, self._muted, self._brightness, self._dark = 40, False, 60, False
        self._clipboard = ""
        self.pointer = (0, 0)
        self._next_handle = 1000
        self._recycled: dict[Path, Path] = {}
        self.battery_level: tuple[int, bool] | None = (80, False)
        self.explorer_folder: Path | None = None
        self.ishara_in_front = False
        self.marked = ""  # selected text
        self.saves_with = "ctrl+shift+s"  # which shortcut opens a Save window
        self.suggests = ""  # a file name that the program writes into it a little late
        self.saved: list[str] = []
        self.garble: Callable[[str, int], str] = lambda text, attempt: text  # what a careless program makes of it

    # Building the imitation -------------------------------------------------------------------

    def _make(self, app: str) -> FakeWindow:
        if app == "notepad":
            box = _box()
            window = FakeWindow("notepad", "Untitled - Notepad", [
                _button("File", 100, 110, role="menu item", w=50), _button("Edit", 150, 110, role="menu item", w=50),
                _button("View", 200, 110, role="menu item", w=50), box, _button("Close", 970, 80, role="button", w=30)])
            window.focus = box
            return window
        if app == "calculator":
            window = FakeWindow("calculatorapp", "Calculator", [FakeControl("text", "Display is 0", Rect(120, 120, 300, 40))])
            shown: list[str] = []
            words = dict(zip("0123456789", ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"], strict=True)) | {
                "+": "Plus", "-": "Minus", "*": "Multiply by", "/": "Divide by"}

            def enter(char: str) -> Callable[[], None]:
                def press() -> None:
                    shown.append(char)
                    window.controls[0].name = "Display is " + "".join(shown)
                return press

            def equals() -> None:
                result = eval("".join(shown), {"__builtins__": {}})
                shown[:] = [str(result)]
                window.controls[0].name = f"Display is {result}"

            for i, (char, word) in enumerate(words.items()):
                window.controls.append(_button(word, 120 + 90 * (i % 4), 200 + 50 * (i // 4), enter(char)))
            window.controls.append(_button("Equals", 390, 400, equals))
            return window
        if app == "google chrome":
            page = FakeControl("document", "Example page", Rect(100, 200, 900, 480), can=frozenset({"scroll"}))
            window = FakeWindow("chrome", "New Tab - Google Chrome", [
                _box("Address and search bar", 200, 140, 600, 30), page, _button("Learn more about examples", 150, 300, role="link", w=200),
                _button("Contact us", 150, 340, role="link"), _button("Privacy policy", 150, 380, role="link"),
                _button("Add to cart", 400, 300), _button("Add to cart", 400, 400),
                _button("Terms of use", 150, 2400, role="link"),
                _button("Buy now", 600, 300, lambda: self.done.append("bought")),
                FakeControl("checkbox", "Remember me", Rect(600, 400, 120, 20), can=frozenset({"toggle"}), state="off")])
            window.focus = window.controls[0]
            return window
        if app == "whatsapp":
            box = _box("Type a message", 400, 600, 500, 40)
            window = FakeWindow("whatsapp", "WhatsApp", [box, _button("Send", 920, 600, lambda: self._send(box))])
            window.focus = box
            return window
        if app == "command prompt":
            box = _box("Text area")
            window = FakeWindow("windowsterminal", "Command Prompt", [box])
            window.focus = box
            return window
        window = FakeWindow(app.replace(" ", ""), app.title(), [_box("Document" if app == "word" else "Main area")])
        window.focus = window.controls[0]
        return window

    def _send(self, box: FakeControl) -> None:
        self.done.append(f"sent: {box.text}")
        box.text = ""

    def _save(self, name: FakeControl, program: FakeWindow) -> None:
        self.open.pop(0)
        if name.text in self.saved:
            self.add(FakeWindow(program.app, "Confirm Save As", [_button("Yes", 400, 400), _button("No", 500, 400)], kind="#32770", belongs_to=program.handle))
            return
        self.done.append(f"saved as {name.text}")
        self.saved.append(name.text)
        program.title = f"{Path(name.text).name}.txt - {program.app.title()}"

    def add(self, window: FakeWindow) -> FakeWindow:
        self._next_handle += 1
        window.handle = self._next_handle
        self.open.insert(0, window)
        return window

    def _real(self, window: Window | None) -> FakeWindow:
        found = next((w for w in self.open if window and w.handle == window.handle), None)
        if found is None:
            raise Problem("window_gone", name=window.title if window else "?")
        return found

    @property
    def front(self) -> FakeWindow | None:
        return next((w for w in self.open if w.state != "minimized"), None)

    @staticmethod
    def _describe(window: FakeWindow) -> Window:
        return Window(window.handle, window.title, window.app, window.rect, window.state, window.belongs_to or window.handle, window.kind)

    def _control(self, number: int, control: FakeControl, window: FakeWindow | None) -> Control:
        return Control(number, control.role, control.name, control.rect, control.enabled, bool(window and window.focus is control),
                       "" if control.password else control.text, control.password, control.can, control.state, control.key,
                       None, "window", control)

    # Looking --------------------------------------------------------------------------------------

    def windows(self) -> list[Window]:
        return [self._describe(w) for w in self.open]

    def active_window(self) -> Window | None:
        return self._describe(self.front) if self.front else None

    def snapshot(self, window: Window | None = None) -> Snapshot:
        real = self._real(window) if window else self.front
        if real is None:
            return self.snapshot_area("desktop")
        return Snapshot(self._describe(real), [self._control(i, c, real) for i, c in enumerate(real.controls, 1) if c.rect.y <= 1000])

    def snapshot_area(self, area: str) -> Snapshot:
        things = ([FakeControl("button", "Start", Rect(500, 740, 40, 40), key="StartButton", can=frozenset({"press"}),
                               on_press=lambda: self.done.append("start menu"))] if area == "taskbar"
                  else [_button("Recycle Bin", 10, 10, lambda: self.done.append("bin opened"), role="list item")])
        controls = [self._control(i, c, None) for i, c in enumerate(things, 1)]
        for control in controls:
            control.area = area
        return Snapshot(None, controls)

    def still_there(self, control: Control) -> Control | None:
        front = self.front
        if front is None or control.handle not in front.controls:
            return None
        now = self._control(control.id, control.handle, front)
        return now if now.name == control.name else None

    def control_at(self, x: int, y: int) -> Control | None:
        front = self.front
        under = [self._control(i, c, front) for i, c in enumerate(front.controls, 1) if c.rect.contains(x, y)] if front else []
        return min(under, key=lambda c: c.rect.area, default=None)

    def reveal(self, matches: Callable[[Control], bool]) -> bool:
        front = self.front
        for control in front.controls if front else []:
            if control.rect.y > 1000 and matches(self._control(0, control, front)):
                control.rect = replace(control.rect, y=400)
                self.done.append(f"revealed {control.name}")
                return True
        return False

    def focused_control(self) -> Control | None:
        front = self.front
        if front is None or front.focus is None:
            return None
        return self._control(front.controls.index(front.focus) + 1, front.focus, front)

    def picture(self, window: Window | None = None, longest: int = 1280, hide: Sequence[Rect] = ()) -> Picture:
        self.hidden = list(hide)
        return Picture(b"\xff\xd8fake", "image/jpeg", 1024, 768)

    def save_picture(self, path: Path) -> None:
        path.write_bytes(b"\x89PNG fake")

    def settle(self, timeout: float = 2.0) -> None:
        pass

    # Apps and windows --------------------------------------------------------------------------------

    def _installed(self, name: str) -> str | None:
        wanted = names.find_app(name) or name
        ranked = [(name_similarity(wanted, app), app) for app in self.installed]
        ranked += [(0.9, app) for app in self.installed if wanted.lower() in app.lower().split()]
        score, app = max(ranked)
        return app if score >= 0.8 else None

    def app_exists(self, name: str) -> bool:
        return self._installed(name) is not None

    def open_app(self, name: str) -> Opened:
        app = self._installed(name)
        if app is None:
            raise Problem("app_not_found", name=name)
        existing = self.find_window(app)
        if existing and app not in ("Notepad", "Word", "Paint"):
            self.activate(existing)
            return Opened(app, existing, was_open=True)
        window = self.add(self._make(names.find_app(app) or app.lower()))
        self.done.append(f"opened {app}")
        return Opened(app, self._describe(window))

    def find_window(self, name: str) -> Window | None:
        wanted = names.find_app(name) or name
        for window in self.open:
            if max(name_similarity(wanted, window.app), name_similarity(wanted, window.title.rsplit(" - ", 1)[-1])) >= 0.8:
                return self._describe(window)
        return None

    def activate(self, window: Window) -> None:
        real = self._real(window)
        self.open.remove(real)
        self.open.insert(0, real)
        if real.state == "minimized":
            real.state = "normal"

    def close(self, window: Window) -> bool:
        real = self._real(window)
        if real.asks_on_close:
            return False
        self.open.remove(real)
        self.done.append(f"closed {real.app}")
        return True

    def placement(self, window: Window) -> Any:
        real = self._real(window)
        return real.state, real.rect

    def restore_placement(self, window: Window, placement: Any) -> None:
        real = self._real(window)
        real.state, real.rect = placement

    def set_window_state(self, window: Window, state: str) -> None:
        real = self._real(window)
        real.state = {"minimize": "minimized", "maximize": "maximized"}.get(state, "normal")
        if state in ("left", "right"):
            real.rect = Rect(0 if state == "left" else 512, 0, 512, 720)

    def open_url(self, url: str, browser: str | None = None) -> Opened:
        window = self.find_window(browser or "google chrome")
        if window is None:
            self.add(self._make("google chrome"))
        else:
            self.activate(window)
        assert self.front is not None
        self.front.title = f"{url} - Google Chrome"
        self.done.append(f"visited {url}")
        return Opened(url, self.active_window())

    def open_path(self, path: Path) -> Opened:
        if not path.exists():
            raise Problem("file_not_found", name=path.name)
        window = self.add(FakeWindow("explorer" if path.is_dir() else "viewer", path.name, []))
        if path.is_dir():
            self.explorer_folder = path
        self.done.append(f"opened {path.name}")
        return Opened(path.name, self._describe(window))

    def open_settings(self, address: str) -> Opened:
        window = self.add(FakeWindow("systemsettings", "Settings", [
            _button("Add device", 300, 200), _button("Browse photos", 300, 260), _button("Check for updates", 300, 320)]))
        self.done.append(f"settings {address}")
        return Opened("Settings", self._describe(window))

    # Controls ------------------------------------------------------------------------------------------------

    def is_in_front(self, window: Window) -> bool:
        return self.front is not None and self._describe(self.front).handle == window.handle

    def can_open_link(self, address: str) -> bool:
        return address.startswith("https:") or self._installed({"whatsapp": "WhatsApp"}.get(address.partition(":")[0], "Microsoft Store")) is not None

    def open_link(self, address: str, name: str) -> Opened:
        assert address.startswith(LINKS), address
        self.done.append(f"link {address}")
        return Opened(name, self._describe(self.add(FakeWindow(name.lower(), name, []))))

    def press(self, control: Control) -> bool:
        fake: FakeControl = control.handle
        self.done.append(f"pressed {fake.name}")
        if "toggle" in fake.can:
            fake.state = "off" if fake.state == "on" else "on"
        if fake.on_press:
            fake.on_press()
        return bool(fake.can)

    def click(self, x: int, y: int, button: str = "left", count: int = 1) -> None:
        self.pointer = (x, y)
        self.done.append(f"{button} click x{count} at {x},{y}")
        front = self.front
        for control in front.controls if front else []:
            if control.rect.contains(x, y) and "write" in control.can and front:
                front.focus = control

    def focus(self, control: Control) -> None:
        for window in self.open:
            if control.handle in window.controls:
                window.focus = control.handle

    def read_text(self, control: Control) -> str | None:
        return None if control.password else control.handle.text

    def selected_text(self) -> str:
        return self.marked

    def write_text(self, control: Control, text: str) -> bool:
        control.handle.text = text
        return True

    def scroll(self, direction: str, amount: int | None) -> None:
        self.done.append(f"scrolled {direction}")
        if self.front:
            self.front.scrolled += {"down": 1, "up": -1}.get(direction, 0) * (amount or 10)

    def type_text(self, text: str, attempt: int = 0) -> None:
        front = self.front
        if front is None or front.focus is None:
            self.done.append(f"typed into nothing: {text}")
            return
        front.focus.earlier.append(front.focus.text)
        if self.done and self.done[-1] == "keys ctrl+a":
            front.focus.text = ""
        front.focus.text += self.garble(text, attempt)
        self.done.append(f"typed in {front.app}: {text}")
        if self.suggests and front.focus.name == "File name:":
            front.focus.text, self.suggests = self.suggests, ""

    def own_window_in_front(self) -> bool:
        return self.ishara_in_front

    def press_keys(self, keys: str, count: int = 1) -> None:
        self.done.append(f"keys {keys}" + (f" x{count}" if count > 1 else ""))
        front = self.front
        box = front.focus if front else None
        if box is None or front is None:
            return
        if keys == self.saves_with and front.app in ("notepad", "word"):
            name = _box("File name:", 200, 500, 400, 30)
            save = _button("Save", 700, 540, lambda: self._save(name, front))
            self.add(FakeWindow(front.app, "Save As", [name, save], kind="#32770", belongs_to=front.handle)).focus = name
        elif keys == "ctrl+z" and box.earlier:
            box.text = box.earlier.pop()
        elif keys == "enter":
            if front.app == "whatsapp":
                self._send(box)
            else:
                box.earlier.append(box.text)
                box.text += "\n"
        elif keys == "delete" and "keys ctrl+a" in self.done[-2:]:
            box.earlier.append(box.text)
            box.text = ""

    # The computer itself -----------------------------------------------------------------------------------------

    def volume(self) -> int | None:
        return self._volume

    def set_volume(self, level: int) -> None:
        self._volume = level

    def muted(self) -> bool | None:
        return self._muted

    def set_muted(self, on: bool) -> None:
        self._muted = on

    def brightness(self) -> int | None:
        return self._brightness

    def set_brightness(self, level: int) -> None:
        self._brightness = level

    def media(self, command: str) -> None:
        self.done.append(f"media {command}")

    def dark_mode(self) -> bool:
        return self._dark

    def set_dark_mode(self, on: bool) -> None:
        self._dark = on

    def power(self, command: str, seconds: int | None = None) -> None:
        self.done.append(f"power {command}" + (f" in {seconds}" if seconds else ""))

    def cancel_power(self) -> bool:
        self.done.append("power cancelled")
        return True

    def battery(self) -> tuple[int, bool] | None:
        return self.battery_level

    def clipboard(self) -> str:
        return self._clipboard

    def set_clipboard(self, text: str) -> None:
        self._clipboard = text

    # Files -----------------------------------------------------------------------------------------------------------

    def folder(self, name: str) -> Path:
        return self.root / name.capitalize()

    def current_folder(self) -> Path | None:
        return self.explorer_folder if self.front and self.front.app == "explorer" else None

    def recycle(self, path: Path) -> None:
        place = self.root / "Bin" / f"{len(self._recycled)}-{path.name}"
        shutil.move(str(path), str(place))
        self._recycled[path] = place

    def bin_count(self) -> int:
        return len(self._recycled)

    def empty_bin(self) -> None:
        self.done.append(f"emptied the bin of {len(self._recycled)}")
        self._recycled.clear()

    def chime(self) -> None:
        self.done.append("chime")

    def unrecycle(self, path: Path) -> bool:
        place = self._recycled.pop(path, None)
        if place is None:
            return False
        shutil.move(str(place), str(path))
        return True


__all__ = ["FakeControl", "FakeDesktop", "FakeWindow", "replace"]
