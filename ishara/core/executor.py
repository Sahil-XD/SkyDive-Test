"""Carry out one step at a time, and note how to take it back.

There is one method per action, named do_<action>. Each returns an Outcome.
Steps that concern Ishara itself, such as undo and routines, are in engine.py.
"""

from __future__ import annotations

import logging
import re
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from ..desktop.base import LINKS, Control, Desktop, Picture, Problem, Rect, Snapshot, Window
from ..language import names
from ..language.amounts import show_number, show_sum, work_out
from ..language.replies import folder_name, reply, say_date, say_time, say_when
from ..language.text import script_of
from . import files, match
from .actions import FOLDERS, Action
from .events import Events
from .guard import AI, FILE_BOX
from .private import HIDDEN, is_private
from .shortcuts import canonical, plain_text, shown
from .wording import shorten

log = logging.getLogger(__name__)


class Cancelled(Exception):
    """The person said stop."""


class Declined(Exception):
    """The person said no, or did not answer."""

    def __init__(self, answered: bool = True) -> None:
        self.answered = answered


class Blocked(Exception):
    """The guard does not allow this step at all."""

    def __init__(self, reason: str, details: dict[str, Any] | None = None, try_again: bool = False) -> None:
        self.reason, self.details, self.try_again = reason, details or {}, try_again


class NeedsChoice(Exception):
    """Several controls fit, so the person has to pick one."""

    def __init__(self, choices: list[Control]) -> None:
        self.choices = choices


@dataclass
class Outcome:
    message: str  # a key in ishara.language.replies
    details: dict[str, Any] = field(default_factory=dict)
    undo: Callable[[], None] | None = None
    # The step in a form that will still work another day, when the original
    # referred to something temporary such as "[7]".
    lasting: Action | None = None
    answer: bool = False  # worth saying aloud, because it is what was asked for
    private: bool = False  # involved a password, so nothing about it is written down


@dataclass
class Context:
    """Who asked, in which language, and how to check with them."""

    language: str
    origin: str
    said: str
    check: Callable[[Action, Control | None], None]  # raises Declined or Blocked
    pause: Callable[[float], None]  # waits, but wakes up for "stop"
    labels: dict[int, Control] = field(default_factory=dict)  # the numbers on the screen
    snapshot: Snapshot | None = None  # what the AI was looking at
    picture: Picture | None = None


# Shortcuts that take back other shortcuts.
_OPPOSITE = {
    "ctrl+t": "ctrl+w", "ctrl+w": "ctrl+shift+t", "ctrl+shift+t": "ctrl+w", "ctrl+tab": "ctrl+shift+tab",
    "ctrl+shift+tab": "ctrl+tab", "alt+left": "alt+right", "alt+right": "alt+left", "ctrl+=": "ctrl+-", "ctrl+-": "ctrl+=",
    "ctrl+v": "ctrl+z", "ctrl+x": "ctrl+z", "ctrl+y": "ctrl+z", "ctrl+b": "ctrl+b", "ctrl+i": "ctrl+i", "ctrl+u": "ctrl+u",
    "delete": "ctrl+z", "backspace": "ctrl+z", "win": "escape", "f11": "f11",
}
_EDITABLE = ("text box", "document", "dropdown")
_TYPABLE = (*_EDITABLE, "custom", "pane", "group", "window")
_STATE_WORDS = {"minimize": "minimized", "maximize": "maximized", "restore": "restored", "left": "snapped_left",
                "right": "snapped_right"}
_SPEEDS = {"slow": 0.75, "normal": 0.22, "fast": 0.0}  # seconds Ishara's pointer takes to travel


# These look first at what exactly they are about to do, and then ask the guard.
_CHECK_THEMSELVES = {"open", "open_file", "open_newest", "close_window", "click", "click_at", "type_text", "clear_text", "press_keys", "delete_file", "power", "empty_bin"}
_MOST_PRESSES = 50
_LONGEST_READING = 4000  # letters, about five minutes


class Executor:
    def __init__(self, desktop: Desktop, events: Events, speed: Callable[[], str] = lambda: "normal") -> None:
        self.desktop, self.events, self._speed = desktop, events, speed

    def run(self, action: Action, context: Context) -> Outcome:
        method = getattr(self, f"do_{action.name}", None)
        if method is None:
            raise Problem("failed")
        if action.name not in _CHECK_THEMSELVES:
            context.check(action, None)
        return method(action, context)

    # Helpers ---------------------------------------------------------------------------

    def _window(self, name: str | None) -> Window:
        window = self.desktop.find_window(name) if name else self.desktop.active_window()
        if window is None:
            raise Problem("window_not_found", name=name) if name else Problem("no_window")
        return window

    def _show(self, rect: Rect, label: str, context: Context, press: bool = True) -> None:
        """Let the person see where Ishara is about to act."""
        x, y = rect.center
        self.events.emit("cursor", x=x, y=y, label=label, press=press, rect=rect)
        context.pause(_SPEEDS.get(self._speed(), 0.22))

    def locate(self, phrase: str, ordinal: int | None, context: Context, patience: float = 2.5) -> Control:
        """Find a control on the screen, waiting a moment if it is still appearing."""
        if number := re.fullmatch(r"\[?(\d{1,4})\]?", phrase.strip()):
            # The AI means the numbers in its list, not the ones that the person sees on the screen.
            labels = context.labels if context.origin != AI else {}
            labels = labels or ({c.id: c for c in context.snapshot.controls} if context.snapshot else {})
            if (found := labels.get(int(number[1]))) is not None:
                # It was read a moment ago. Make sure it is still there and still
                # the same thing before anything happens to it.
                now = self.desktop.still_there(found)
                if now is None:
                    raise Problem("number_not_found", name=number[1])
                return now
            if phrase.startswith("[") and context.origin == AI:
                raise Problem("number_not_found", name=number[1])
            phrase = number[1]  # the "5" key of the calculator

        end = time.monotonic() + patience
        similar: list[str] = []
        while True:
            result = match.find(self.desktop.snapshot(), phrase, ordinal)
            if result.control:
                return result.control
            if result.choices:
                raise NeedsChoice(result.choices)
            similar = similar or result.similar
            if time.monotonic() > end:
                break
            context.pause(0.15)
        # Perhaps it is further down the page. Only a clear match is worth scrolling to.
        wanted = match.understand(phrase, ordinal)
        if wanted.names and ordinal is None and self.desktop.reveal(
                lambda c: match.usable(c) and match.score(c, wanted) >= 0.88):
            result = match.find(self.desktop.snapshot(), phrase, ordinal)
            if result.control:
                return result.control
            if result.choices:
                raise NeedsChoice(result.choices)
        for area in ("taskbar", "desktop"):
            result = match.find(self.desktop.snapshot_area(area), phrase, ordinal)
            if result.control:
                return result.control
        if number:
            raise Problem("number_not_found", name=number[1])
        if similar:
            raise Problem("did_you_mean", name=phrase, options=" / ".join(similar))
        raise Problem("target_not_found", name=phrase)

    def _places(self) -> list[Path]:
        found = []
        if here := self.desktop.current_folder():
            found.append(here)
        for name in FOLDERS:
            try:
                found.append(self.desktop.folder(name))
            except Problem:
                continue
        return found

    def _file(self, name: str, where: str | None, folders: bool | None = None) -> Path:
        places = [self.desktop.folder(where)] if where else self._places()
        return files.pick(places, name, folders)

    # Apps and windows ----------------------------------------------------------------------

    def do_open_app(self, action: Action, context: Context) -> Outcome:
        if (page := names.web_version(action["name"])) and not self.desktop.app_exists(action["name"]):
            context.check(Action("open_url", {"url": page}), None)
            self.desktop.open_url(page)
            return Outcome("opened_page_instead", {"name": names.written(names.find_app(action["name"]) or action["name"])})
        front = self.desktop.active_window()
        opened = self.desktop.open_app(action["name"])
        if opened.was_open:
            return Outcome("already_open", {"name": opened.name}, self._go_back_to(front))
        undo = self._close_tab(opened.window) if opened.new_tab and opened.window else self._close_again(opened.window)
        return Outcome("opened" if opened.window else "opening", {"name": opened.name}, undo)

    def _close_tab(self, window: Window) -> Callable[[], None]:
        def undo() -> None:
            self.desktop.activate(window)
            self.desktop.press_keys("ctrl+w")

        return undo

    def _go_back_to(self, window: Window | None) -> Callable[[], None] | None:
        return (lambda: self.desktop.activate(window)) if window else None

    def _close_again(self, window: Window | None) -> Callable[[], None] | None:
        """Undo opening something. If it now asks about unsaved work, leave it asking."""
        if window is None:
            return None
        return lambda: self.desktop.close(window) and None

    def do_open(self, action: Action, context: Context) -> Outcome:
        """The name alone did not say what it is, so look at what exists."""
        name = action["name"]
        on_screen = match.find(self.desktop.snapshot(), name)
        exact = on_screen.control and match.score(on_screen.control, match.understand(name)) >= 0.93
        if self.desktop.app_exists(name) and not exact:
            context.check(Action("open_app", {"name": name}), None)
            return self.do_open_app(Action("open_app", {"name": name}), context)
        if (here := self.desktop.current_folder()) and (nearby := files.search([here], name, depth=1)):
            return self._open_path(nearby[0], "open_folder" if nearby[0].is_dir() else "open_file", context)
        if on_screen.control or on_screen.choices:
            count = 2 if on_screen.control and on_screen.control.area == "desktop" else 1
            return self.do_click(Action("click", {"target": name, "count": count}), context)
        icon = match.find(self.desktop.snapshot_area("desktop"), name).control
        if icon:
            return self.do_click(Action("click", {"target": name, "count": 2}), context)
        if found := files.search(self._places(), name):
            path = files.pick(self._places(), name)
            assert found
            return self._open_path(path, "open_folder" if path.is_dir() else "open_file", context)
        raise Problem("app_not_found", name=name)

    def do_close_window(self, action: Action, context: Context) -> Outcome:
        name = action.get("name")
        if name == "all":
            context.check(action, None)
            closed = sum(self.desktop.close(window) for window in self.desktop.windows())
            return Outcome("closed_all", {"count": closed})
        if not name and self.desktop.own_window_in_front():
            self.events.emit("own_window", state="close")
            return Outcome("closed", {"name": "Ishara"})
        window = self._window(name)
        label = names.find_app(name) if name else None
        label = (label or window.title.rsplit(" - ", 1)[-1] or window.app).strip()
        context.check(action, None)
        if self.desktop.close(window):
            return Outcome("closed", {"name": names.written(label)})
        return Outcome("closing_asks", {"name": label}, answer=True)

    def do_switch_to(self, action: Action, context: Context) -> Outcome:
        front = self.desktop.active_window()
        window = self.desktop.find_window(action["name"])
        if window is None:
            if self.desktop.app_exists(action["name"]):
                return self.do_open_app(Action("open_app", {"name": action["name"]}), context)
            raise Problem("window_not_found", name=action["name"])
        self.desktop.activate(window)
        return Outcome("switched", {"name": window.title}, self._go_back_to(front))

    def do_window_state(self, action: Action, context: Context) -> Outcome:
        state = action["state"]
        if not action.get("name") and self.desktop.own_window_in_front():
            self.events.emit("own_window", state=state)
            return Outcome(_STATE_WORDS[state], {"name": "Ishara"})
        window = self._window(action.get("name"))
        before = self.desktop.placement(window)
        self.desktop.set_window_state(window, state)

        def undo() -> None:
            self.desktop.restore_placement(window, before)
            self.desktop.activate(window)

        return Outcome(_STATE_WORDS[state], {"name": window.title.rsplit(" - ", 1)[-1]}, undo)

    def do_show_desktop(self, action: Action, context: Context) -> Outcome:
        saved = [(w, self.desktop.placement(w)) for w in self.desktop.windows() if w.state != "minimized"]
        for window, _ in saved:
            self.desktop.set_window_state(window, "minimize")

        def undo() -> None:
            for window, before in reversed(saved):  # the front one last, so it ends up in front
                self.desktop.restore_placement(window, before)
            if saved:
                self.desktop.activate(saved[0][0])

        return Outcome("desktop_shown", undo=undo if saved else None)

    def do_next_window(self, action: Action, context: Context) -> Outcome:
        front = self.desktop.active_window()
        others = [w for w in self.desktop.windows() if w.state != "minimized" and (not front or w.handle != front.handle)]
        others = others or [w for w in self.desktop.windows() if not front or w.handle != front.handle]
        if not others:
            raise Problem("no_window")
        self.desktop.activate(others[0])
        return Outcome("switched", {"name": others[0].title}, self._go_back_to(front))

    # The web -----------------------------------------------------------------------------------

    def do_open_url(self, action: Action, context: Context) -> Outcome:
        opened = self.desktop.open_url(action["url"], action.get("browser"))
        return Outcome("opened" if opened.window else "opening", {"name": names.written_address(action["url"])[:60]})

    def do_web_search(self, action: Action, context: Context) -> Outcome:
        site = action.get("site")
        self.desktop.open_url(names.search_url(action["query"], site), action.get("browser"))
        return Outcome("searching", {"query": action["query"], "site": names.written(site or "google")})

    # Clicking --------------------------------------------------------------------------------------

    def do_click(self, action: Action, context: Context) -> Outcome:
        control = self.locate(action["target"], action.get("ordinal"), context)
        return self.click_control(action, control, context)

    def click_control(self, action: Action, control: Control, context: Context) -> Outcome:
        context.check(action, control)
        name = match.clean_name(control.name) or action["target"].strip("[]")
        self._show(control.rect, name, context)
        button, count = action.get("button", "left"), action.get("count", 1)
        lasting = self._lasting_click(action, control)

        if button == "left" and count == 1 and self.desktop.press(control):
            return self._pressed(control, name, lasting)
        # The program offers no other way, so use the real pointer.
        self.desktop.click(*control.rect.center, button, count)
        key = "right_clicked" if button == "right" else "double_clicked" if count > 1 else "clicked"
        return Outcome(key, {"name": name}, lasting=lasting)

    def _pressed(self, control: Control, name: str, lasting: Action | None) -> Outcome:
        if "toggle" in control.can and control.state in ("on", "off"):
            key = "turned_off" if control.state == "on" else "turned_on"
            return Outcome(key, {"name": name}, lambda: self.desktop.press(control) and None, lasting)
        if control.role in ("tab", "radio button", "list item", "tree item") and "select" in control.can:
            return Outcome("selected", {"name": name}, lasting=lasting)
        if "expand" in control.can and control.state in ("collapsed", "expanded"):
            return Outcome("clicked", {"name": name}, lambda: self.desktop.press(control) and None, lasting)
        return Outcome("clicked", {"name": name}, lasting=lasting)

    @staticmethod
    def _lasting_click(action: Action, control: Control) -> Action | None:
        """Numbers change every time, so remember the name behind the number."""
        if not re.fullmatch(r"\[?\d+\]?", action["target"].strip()):
            return None
        name = match.clean_name(control.name)
        return Action("click", {**action.params, "target": name}) if name else None

    def do_click_at(self, action: Action, context: Context) -> Outcome:
        x, y = action["x"], action["y"]
        if picture := context.picture:  # the AI counts pixels of a smaller picture
            x, y = round(x * picture.scale) + picture.left, round(y * picture.scale) + picture.top
        control = self.desktop.control_at(x, y)
        context.check(action, control)
        self._show(Rect(x - 4, y - 4, 8, 8), control.name if control else "", context)
        self.desktop.click(x, y, action.get("button", "left"), action.get("count", 1))
        # Another day something else will be at this spot, so a routine keeps the name.
        name = match.clean_name(control.name) if control and match.usable(control) else ""
        extra = {k: v for k, v in action.params.items() if k in ("button", "count")}
        return Outcome("clicked_point", lasting=Action("click", {"target": name, **extra}) if name else None)

    def do_point_at(self, action: Action, context: Context) -> Outcome:
        control = self.locate(action["target"], action.get("ordinal"), context)
        name = match.clean_name(control.name) or action["target"]
        self.events.emit("ring", rect=control.rect, label=action.get("note") or name)
        return Outcome("pointed", {"name": name}, answer=True)

    def do_scroll(self, action: Action, context: Context) -> Outcome:
        self.desktop.scroll(action["direction"], action.get("amount"))
        return Outcome(f"scrolled_{action['direction']}")

    # Typing ----------------------------------------------------------------------------------------------

    def _text_box(self, target: str | None, context: Context) -> Control | None:
        """The box to type into, given the keyboard. None if the program does not say."""
        if target:
            control = self.locate(target, None, context)
            if control.role not in _EDITABLE and "write" not in control.can:
                boxes = [c for c in self.desktop.snapshot().controls if c.role in _EDITABLE and c.rect.overlaps(control.rect)]
                if not boxes:
                    raise Problem("not_a_box", name=target)
                control = boxes[0]  # its label was found instead of the box itself
            self._show(control.rect, match.clean_name(control.name), context)
            self.desktop.focus(control)
            return control
        focused = self.desktop.focused_control()
        if focused and (focused.role in _EDITABLE or "write" in focused.can):
            return focused
        if focused is None or focused.role in _TYPABLE:
            boxes = self._main_boxes()
            if focused is None and len(boxes) == 1:
                self.desktop.focus(boxes[0])
                return boxes[0]
            return None  # some programs draw their own text area and never describe it
        boxes = self._main_boxes()
        if len(boxes) != 1:
            raise Problem("no_text_box")
        self.desktop.focus(boxes[0])
        return boxes[0]

    def _main_boxes(self) -> list[Control]:
        """Text areas big enough to be what a window is for, unlike a search box."""
        snapshot = self.desktop.snapshot()
        whole = snapshot.window.rect.area if snapshot.window else 0
        return [c for c in snapshot.controls if c.role in ("text box", "document") and "write" in c.can and c.enabled
                and c.rect.area > 0.25 * whole]

    def do_type_text(self, action: Action, context: Context) -> Outcome:
        window = self.desktop.active_window()
        if window is None:
            raise Problem("no_window")
        text, target = plain_text(action["text"]), action.get("target")
        action = Action("type_text", {**action.params, "text": text})
        box = self._text_box(target, context)
        context.check(action, box)
        before = self.desktop.read_text(box) if box else None
        self._make_sure_it_is_in_front(window)
        key = "typed_into" if target else "typed"
        if is_private(box):
            self.desktop.type_text(text, 2)  # letter by letter, and not by way of the clipboard
            return Outcome(key, {"text": HIDDEN, "name": target}, lasting=Action("type_text", {"text": HIDDEN}), private=True)
        self.desktop.type_text(text)
        after = self._wait_for_text(text, box, before, context)
        # A box with text in it that stays exactly as it was did not get ours. Of an empty one
        # nobody knows: Google Docs looks empty to the end, and a second time would write it twice.
        tells = box is not None and before is not None and box.role in ("text box", "document") and 0 < len(before.strip()) < 150_000
        for attempt in (1, 2) if "\n" not in text else (1,):  # letter by letter, a new line would send a chat message
            if after is None and tells:
                after = self._wait_for_text(text, box, before, context, 1.5)
            if before is None or (after is None and not tells) or (after is not None and _arrived(text, after, before)):
                break
            # Some programs garble fast typing. Take it back and use another way.
            log.info("the text did not arrive %s, trying another way", "at all" if after is None else "intact")
            if after is not None:
                self._undo_typing(window, box, before, after)()
            self.desktop.type_text(text, attempt)
            after = self._wait_for_text(text, box, before, context)
            if after is not None and _times(text, after) - _times(text, before) > 1:  # the first one was only late
                self.desktop.press_keys("ctrl+z")
                after = self._wait_for_text(text, box, after, context)
        if after is None and tells:
            raise Problem("text_lost", text=shorten(text))
        return Outcome(key, {"text": shorten(text), "name": target}, self._undo_typing(window, box, before, after))

    def _make_sure_it_is_in_front(self, window: Window) -> None:
        """Text must never land in the wrong program."""
        if not self.desktop.is_in_front(window):
            self.desktop.activate(window)

    def _wait_for_text(self, text: str, box: Control | None, before: str | None, context: Context, patience: float = 0.8) -> str | None:
        """Read the box once the program has caught up with the typing.

        The next step must not overtake it: closing a window while letters are
        still on their way would lose them.
        """
        if box is None or before is None:
            return None
        start = changed = time.monotonic()
        last = before
        while time.monotonic() - start < 4 and time.monotonic() - changed < patience:
            now = self.desktop.read_text(box)
            if now is not None and now != last:
                last, changed = now, time.monotonic()
            elif last != before and _arrived(text, last, before):
                return last
            context.pause(0.02)
        return last if last != before else None

    def _undo_typing(self, window: Window, box: Control | None, before: str | None, after: str | None) -> Callable[[], None]:
        def undo() -> None:
            self.desktop.activate(window)
            if box is None or before is None or after is None:
                self.desktop.press_keys("ctrl+z")
                return
            self.desktop.focus(box)
            now = self.desktop.read_text(box)
            if now == before:
                return
            if now != after:
                raise Problem("undo_changed")  # the person has typed since
            # The program's own undo keeps fonts and cursor position. Watch what
            # it does, because some programs undo one word at a time.
            for _ in range(25):
                self.desktop.press_keys("ctrl+z")
                time.sleep(0.05)
                previous, now = now, self.desktop.read_text(box)
                if now == before:
                    return
                if now is None or now == previous or len(now) < len(before):
                    break
            if not self.desktop.write_text(box, before):
                raise Problem("cannot_undo", what="")

        return undo

    # A new file, through the program's own window for saving -----------------------------------

    def do_save_as(self, action: Action, context: Context) -> Outcome:
        window = self._window(None)
        name = files.check_name(action["name"])
        folder = self.desktop.folder(action["where"]) if action.get("where") else None
        path = str(folder / name) if folder else name
        self._make_sure_it_is_in_front(window)
        ways = ("f12", "ctrl+shift+s", "ctrl+s") if window.app in ("winword", "excel", "powerpnt") else ("ctrl+shift+s", "ctrl+s")
        box = next((found for keys in ways if (found := self._save_box(keys, context))), None)
        if box is None:
            raise Problem("no_save_window")
        dialog = self.desktop.active_window()
        button = next((c for c in self.desktop.snapshot().controls if c.role in ("button", "split button")
                       and (c.key == "1" or match.clean_name(c.name).lower() in ("save", "सहेजें", "સાચવો"))), None)
        if not self._fill(box, path, context):
            raise Problem("save_name_lost", name=name)
        had_the_name, before = name.lower() in window.title.lower(), files.marks(folder, name)
        if button is None or not self.desktop.press(button):
            self.desktop.press_keys("enter")
        pressed = time.monotonic()
        while (waited := time.monotonic() - pressed) < 6:
            context.pause(0.1)
            now = self.desktop.active_window()
            if now and dialog and now.handle == dialog.handle:
                continue  # it is still there, busy or not content with the name
            if now and now.handle != window.handle and now.pid == window.pid and now.kind == "#32770":
                return Outcome("save_asks", answer=True)  # another question, such as whether to replace the file
            title = next((w.title for w in self.desktop.windows() if w.handle == window.handle), "")
            if files.marks(folder, name) - before or (name.lower() in title.lower() and (not had_the_name or (waited > 1.2 and not title.startswith("*")))):
                return Outcome("saved_as", {"name": name})
        now = self.desktop.active_window()
        return Outcome("save_asks" if now and dialog and now.handle == dialog.handle else "save_unsure", {"name": name}, answer=True)

    def _fill(self, box: Control, text: str, context: Context) -> bool:
        """Write the name into a Save window until it stays there.

        With the keyboard, because Notepad in Windows 11 shows what is put there in another way and
        then saves under its own suggestion. That suggestion may also come a moment late."""
        for attempt in range(4):
            self.desktop.focus(box)
            self.desktop.press_keys("ctrl+a")
            self.desktop.type_text(text, 1 if attempt < 2 else 0)
            calm = 0
            for _ in range(20):
                context.pause(0.08)
                calm = calm + 1 if (self.desktop.read_text(box) or "").strip() == text else 0
                if calm == 5:
                    return True
            log.info("the name did not stay in the Save window")
        return False

    def _save_box(self, keys: str, context: Context) -> Control | None:
        """Press a shortcut and wait for the box in which the name of the file goes."""
        self.desktop.press_keys(keys)
        end = time.monotonic() + 2.5
        while True:
            for control in self.desktop.snapshot().controls:
                if control.role == "text box" and (FILE_BOX.search(control.name) or control.key == "FileNameControlHost"):
                    return control
            if time.monotonic() > end:
                return None
            context.pause(0.1)

    def do_write_message(self, action: Action, context: Context) -> Outcome:
        """Hand a text to WhatsApp, which then asks who should get it. Ishara never chooses that, and never sends it."""
        text = plain_text(action["text"]).strip()
        if len(text) > 1500:
            raise Problem("too_long")
        address = LINKS[0] if self.desktop.can_open_link(LINKS[0]) else LINKS[1]
        self.desktop.open_link(address + quote(text), "WhatsApp")
        who = action.get("to")
        return Outcome("message_ready_for" if who else "message_ready", {"name": who}, answer=True)

    def do_clear_text(self, action: Action, context: Context) -> Outcome:
        window = self._window(None)
        box = self._text_box(action.get("target"), context)
        context.check(action, box)
        before = self.desktop.read_text(box) if box else None
        self._make_sure_it_is_in_front(window)
        self.desktop.press_keys("ctrl+a")
        self.desktop.press_keys("delete")

        def undo() -> None:
            self.desktop.activate(window)
            self.desktop.press_keys("ctrl+z")
            time.sleep(0.05)
            if box and before is not None and self.desktop.read_text(box) != before:
                self.desktop.write_text(box, before)

        return Outcome("cleared", undo=undo)

    def do_press_keys(self, action: Action, context: Context) -> Outcome:
        keys, count = canonical(action["keys"]), max(1, min(action.get("count", 1), _MOST_PRESSES))
        if keys is None:
            raise Problem("unknown_key", name=action["keys"][:40])
        context.check(Action("press_keys", {"keys": keys, "count": count}), self.desktop.focused_control())
        self.events.emit("keys", text=shown(keys) + (f" × {count}" if count > 1 else ""))
        window = self.desktop.active_window()
        for _ in range(count):  # one at a time, so that "stop" gets through
            context.pause(0)
            self.desktop.press_keys(keys)
        undo = None
        if (opposite := _OPPOSITE.get(keys)) and window:
            def undo() -> None:
                self.desktop.activate(window)
                self.desktop.press_keys(opposite, count)
        return Outcome("pressed", {"keys": shown(keys)}, undo)

    # The computer itself ------------------------------------------------------------------------------------

    def _volume_outcome(self, before: int | None, was_muted: bool | None, level: int) -> Outcome:
        self.desktop.set_volume(level)
        if level > 0 and was_muted:
            self.desktop.set_muted(False)

        def undo() -> None:
            if before is not None:
                self.desktop.set_volume(before)
            if was_muted:
                self.desktop.set_muted(True)

        return Outcome("volume_set", {"level": level}, undo)

    def do_set_volume(self, action: Action, context: Context) -> Outcome:
        return self._volume_outcome(self.desktop.volume(), self.desktop.muted(), max(0, min(100, action["level"])))

    def do_change_volume(self, action: Action, context: Context) -> Outcome:
        now = self.desktop.volume()
        if now is None:
            raise Problem("no_speaker")
        return self._volume_outcome(now, self.desktop.muted(), max(0, min(100, now + action["by"])))

    def do_mute(self, action: Action, context: Context) -> Outcome:
        before, on = self.desktop.muted(), action["on"]
        self.desktop.set_muted(on)
        undo = (lambda: self.desktop.set_muted(before)) if before is not None and before != on else None
        return Outcome("muted" if on else "unmuted", undo=undo)

    def _brightness_outcome(self, before: int | None, level: int) -> Outcome:
        self.desktop.set_brightness(level)
        return Outcome("brightness_set", {"level": level},
                       (lambda: self.desktop.set_brightness(before)) if before is not None else None)

    def do_set_brightness(self, action: Action, context: Context) -> Outcome:
        return self._brightness_outcome(self.desktop.brightness(), max(0, min(100, action["level"])))

    def do_change_brightness(self, action: Action, context: Context) -> Outcome:
        now = self.desktop.brightness()
        if now is None:
            raise Problem("no_brightness")
        # Stop short of black, or the person could not see how to undo it.
        return self._brightness_outcome(now, max(5, min(100, now + action["by"])))

    def do_media(self, action: Action, context: Context) -> Outcome:
        self.desktop.media(action["command"])
        opposite = {"play_pause": "play_pause", "next": "previous", "previous": "next"}.get(action["command"])
        return Outcome(f"media_{action['command']}", undo=(lambda: self.desktop.media(opposite)) if opposite else None)

    def do_open_settings(self, action: Action, context: Context) -> Outcome:
        page = action["page"]
        if page == "home":
            address, label = "", "Windows"
        else:
            found = page if page in names.SETTINGS else names.find_settings_page(page)
            if found is None:
                raise Problem("unknown_page", name=page)
            address, label = names.SETTINGS[found][0], found.capitalize()
        opened = self.desktop.open_settings(address)
        return Outcome("settings_opened", {"page": label}, None if opened.was_open else self._close_again(opened.window))

    def do_dark_mode(self, action: Action, context: Context) -> Outcome:
        before = self.desktop.dark_mode()
        self.desktop.set_dark_mode(action["on"])
        return Outcome("dark_on" if action["on"] else "dark_off",
                       undo=(lambda: self.desktop.set_dark_mode(before)) if before != action["on"] else None)

    def do_screenshot(self, action: Action, context: Context) -> Outcome:
        folder = self.desktop.folder("pictures")
        folder.mkdir(parents=True, exist_ok=True)
        path = files.free_path(folder, f"Screenshot {datetime.now():%Y-%m-%d %H.%M.%S}.png")
        self.events.emit("clear")
        context.pause(0.12)  # so that Ishara's own drawings are gone from the picture
        self.desktop.save_picture(path)
        return Outcome("screenshot_saved", {"name": path.name}, lambda: self.desktop.recycle(path))

    def do_power(self, action: Action, context: Context) -> Outcome:
        context.check(action, None)
        command, seconds = action["command"], action.get("seconds")
        if command == "cancel":
            if not self.desktop.cancel_power():
                raise Problem("nothing_to_cancel")
            return Outcome("power_cancel")
        self.desktop.power(command, seconds)
        undo = None
        if command in ("restart", "shutdown"):
            def undo() -> None:
                if not self.desktop.cancel_power():
                    raise Problem("cannot_undo", what="")
        if command == "shutdown" and seconds:
            now = datetime.now()
            return Outcome("power_shutdown_later", {"time": say_when(now + timedelta(seconds=seconds), now, context.language)}, undo, answer=True)
        return Outcome(f"power_{command}", {"seconds": 20}, undo, answer=command in ("restart", "shutdown"))

    def do_get_app(self, action: Action, context: Context) -> Outcome:
        self.desktop.open_link((LINKS[2] if self.desktop.can_open_link(LINKS[2]) else LINKS[3]) + quote(action["name"]), "Microsoft Store")
        return Outcome("store_searched", {"name": action["name"]}, answer=True)

    def do_empty_bin(self, action: Action, context: Context) -> Outcome:
        if self.desktop.bin_count() == 0:
            return Outcome("bin_was_empty")
        context.check(action, None)
        self.desktop.empty_bin()
        return Outcome("bin_emptied")

    # Files --------------------------------------------------------------------------------------------------------

    def _open_path(self, path: Path, action: str, context: Context) -> Outcome:
        # Only here is it known what the file really is. Some kinds start a program.
        context.check(Action(action, {"name": path.name}), None)
        opened = self.desktop.open_path(path)
        return Outcome("opened" if opened.window else "opening", {"name": path.name}, self._close_again(opened.window),
                       Action(action, {"name": path.name}))

    def do_open_folder(self, action: Action, context: Context) -> Outcome:
        name = action["name"]
        known = name if name in FOLDERS else names.find_folder(name)
        path = self.desktop.folder(known) if known else self._file(name, None, folders=True)
        outcome = self._open_path(path, "open_folder", context)
        if known:
            outcome.details, outcome.lasting = {"name": folder_name(known, context.language)}, None
        return outcome

    def do_open_file(self, action: Action, context: Context) -> Outcome:
        return self._open_path(self._file(action["name"], None, folders=False), "open_file", context)

    def do_open_newest(self, action: Action, context: Context) -> Outcome:
        where = action["where"]
        if where == "screenshots":
            pictures = self.desktop.folder("pictures")
            own = [p for p in pictures.glob("Screenshot*") if p.is_file()] if pictures.is_dir() else []
            path = max([p for p in (files.newest(pictures / "Screenshots"), *own) if p], key=lambda p: p.stat().st_mtime, default=None)
        else:
            path = files.newest(self.desktop.folder(where))
        if path is None:
            raise Problem("file_not_found", name=folder_name(where, context.language))
        return self._open_path(path, "open_file", context)

    def _target_folder(self, where: str | None) -> tuple[Path, str]:
        if where:
            return self.desktop.folder(where), where
        if here := self.desktop.current_folder():
            return here, here.name
        return self.desktop.folder("desktop"), "desktop"

    def do_create_folder(self, action: Action, context: Context) -> Outcome:
        folder, where = self._target_folder(action.get("where"))
        name = files.check_name(action["name"])
        path = files.free_path(folder, name) if name == "New folder" else folder / name
        if path.exists():
            raise Problem("already_exists", name=path.name)
        path.mkdir()

        def undo() -> None:
            if path.exists():
                self.desktop.recycle(path)  # not removed for good: it may have files in it by now

        return Outcome("folder_created", {"name": path.name, "where": folder_name(where, context.language)}, undo)

    def do_rename_file(self, action: Action, context: Context) -> Outcome:
        path = self._file(action["name"], action.get("where"))
        new_name = files.check_name(action["new_name"])
        if path.is_file() and not Path(new_name).suffix:
            new_name += path.suffix  # "rename photo to passport" keeps .jpg
        new_path = path.with_name(new_name)
        if new_path.exists() and new_path != path:
            raise Problem("already_exists", name=new_name)
        path.rename(new_path)
        return Outcome("renamed", {"name": path.name, "new_name": new_name}, _move_back(new_path, path))

    def do_move_file(self, action: Action, context: Context) -> Outcome:
        path = self._file(action["name"], action.get("where"))
        new_path = self.desktop.folder(action["to"]) / path.name
        if new_path.exists():
            raise Problem("already_exists", name=path.name)
        path.rename(new_path) if path.drive == new_path.drive else _move_across_drives(path, new_path)
        return Outcome("moved", {"name": path.name, "where": folder_name(action["to"], context.language)},
                       _move_back(new_path, path))

    def do_delete_file(self, action: Action, context: Context) -> Outcome:
        path = self._file(action["name"], action.get("where"))
        # Ask about the file that was found, not the words that were heard.
        inside = sum(1 for _ in path.iterdir()) if path.is_dir() else 0
        context.check(Action("delete_file", {"name": path.name, **({"count": inside} if inside else {})}), None)
        self.desktop.recycle(path)

        def undo() -> None:
            if not self.desktop.unrecycle(path):
                raise Problem("cannot_undo", what=path.name)

        return Outcome("deleted", {"name": path.name}, undo)

    # Answers -------------------------------------------------------------------------------------------------------------

    def do_tell(self, action: Action, context: Context) -> Outcome:
        what, language = action["what"], context.language
        if what == "time":
            return Outcome("time", {"time": say_time(datetime.now(), language)}, answer=True)
        if what == "date":
            return Outcome("date", {"date": say_date(datetime.now(), language)}, answer=True)
        if what == "battery":
            battery = self.desktop.battery()
            if battery is None:
                return Outcome("battery_none", answer=True)
            return Outcome("battery_charging" if battery[1] else "battery", {"level": battery[0]}, answer=True)
        if what == "clipboard":
            text = self.desktop.clipboard().strip()
            return Outcome("clipboard", {"text": shorten(text, 200)}, answer=True) if text else Outcome("clipboard_empty", answer=True)
        if what == "storage":
            space = shutil.disk_usage(Path.home())
            return Outcome("storage", {"free": round(space.free / 1e9), "total": round(space.total / 1e9)}, answer=True)
        window = self.desktop.active_window()
        if window is None:
            return Outcome("window_none", answer=True)
        if what == "window":
            return Outcome("window", {"name": window.title}, answer=True)
        labels = [match.clean_name(c.name) for c in match.reading_order(self.desktop.snapshot(window).controls)
                  if match.usable(c) and c.enabled and 1 < len(c.name) <= 40 and c.role != "document"]
        items = list(dict.fromkeys(labels))[:12]
        return Outcome("screen", {"name": window.title, "items": ", ".join(items)}, answer=True)

    def do_calculate(self, action: Action, context: Context) -> Outcome:
        try:
            result = work_out(action["sum"])
        except ZeroDivisionError:
            raise Problem("divide_by_zero") from None
        except ValueError:
            raise Problem("failed") from None
        return Outcome("sum", {"sum": show_sum(action["sum"]), "result": show_number(result)}, answer=True)

    def do_read_aloud(self, action: Action, context: Context) -> Outcome:
        text = self.desktop.selected_text().strip()
        if not text:
            pages = [c for c in self.desktop.snapshot().controls if c.role in ("document", "text box") and not is_private(c) and c.rect.area]
            for page in sorted(pages, key=lambda c: -c.rect.area)[:2]:
                if text := (self.desktop.read_text(page) or "").strip():
                    break
        if not text:
            raise Problem("nothing_to_read")
        text = " ".join(text.split())[:_LONGEST_READING]
        self.events.emit("read", text=text, language=script_of(text))
        return Outcome("reading", {"text": shorten(text, 90)})

    def do_say(self, action: Action, context: Context) -> Outcome:
        self.events.emit("say", text=action["text"], language=context.language, tone="answer")
        return Outcome("said", {"text": action["text"]})

    def do_wait(self, action: Action, context: Context) -> Outcome:
        context.pause(max(0.2, min(10.0, action["seconds"])))
        return Outcome("waited")


def _plain(text: str) -> str:
    return re.sub(r"\s+", "", text.translate(_QUOTES))


def _times(text: str, whole: str) -> int:
    return _plain(whole).count(_plain(text))


def _arrived(text: str, after: str, before: str) -> bool:
    """True when the text is in the box. Programs may add indents or curl the quotes."""
    typed, now, then = _plain(text), _plain(after), _plain(before)
    if now.count(typed) > then.count(typed):
        return True
    # Word capitalises the start of a sentence by itself. That is not garbling.
    return typed[1:] in now and now.lower().count(typed.lower()) > then.lower().count(typed.lower())


_QUOTES = str.maketrans({"“": '"', "”": '"', "’": "'", "‘": "'", "–": "-", "—": "-"})


def _move_back(now: Path, before: Path) -> Callable[[], None]:
    def undo() -> None:
        if not now.exists():
            raise Problem("file_not_found", name=now.name)
        if before.exists():
            raise Problem("already_exists", name=before.name)
        now.rename(before) if now.drive == before.drive else _move_across_drives(now, before)

    return undo


def _move_across_drives(source: Path, target: Path) -> None:
    shutil.move(str(source), str(target))


__all__ = ["Blocked", "Cancelled", "Context", "Declined", "Executor", "NeedsChoice", "Outcome", "reply"]
