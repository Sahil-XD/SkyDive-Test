"""What Ishara needs from a computer, without saying how it is done.

The engine only ever talks to this interface. WindowsDesktop implements it for
real, and FakeDesktop imitates it so the engine can be tested anywhere.

All positions are real screen pixels, before any display scaling.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class Problem(Exception):
    """Something could not be done, for a reason worth telling the person.

    key selects a message in ishara.language.replies, which exists in all three
    languages. details fill in its blanks.
    """

    def __init__(self, key: str, **details: Any) -> None:
        self.key, self.details = key, details
        super().__init__(f"{key} {details}" if details else key)


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int

    @property
    def center(self) -> tuple[int, int]:
        return self.x + self.width // 2, self.y + self.height // 2

    @property
    def area(self) -> int:
        return max(0, self.width) * max(0, self.height)

    def contains(self, x: int, y: int, margin: int = 0) -> bool:
        return (self.x - margin <= x < self.x + self.width + margin
                and self.y - margin <= y < self.y + self.height + margin)

    def overlaps(self, other: Rect) -> bool:
        return (self.x < other.x + other.width and other.x < self.x + self.width
                and self.y < other.y + other.height and other.y < self.y + self.height)


@dataclass(frozen=True)
class Window:
    handle: int
    title: str
    app: str  # program name in lower case without .exe, such as "notepad"
    rect: Rect
    state: str = "normal"  # normal, minimized or maximized
    pid: int = 0
    kind: str = ""  # what Windows calls this sort of window, such as "#32770" for its own dialogs


@dataclass
class Control:
    """One thing in a window: a button, a text box, a menu entry..."""

    id: int
    role: str
    name: str
    rect: Rect
    enabled: bool = True
    focused: bool = False
    value: str = ""
    password: bool = False
    # What it accepts: press, toggle, select, expand, write, scroll
    can: frozenset[str] = frozenset()
    state: str = ""  # on, off, selected, expanded or collapsed
    key: str = ""  # the program's own fixed id for it, when it has one
    parent: int | None = None
    area: str = "window"  # window, popup, taskbar or desktop
    handle: Any = field(default=None, repr=False, compare=False)


@dataclass
class Snapshot:
    """Everything readable in a window at one moment."""

    window: Window | None
    controls: list[Control] = field(default_factory=list)

    def by_id(self, number: int) -> Control | None:
        return next((c for c in self.controls if c.id == number), None)

    def ancestors(self, control: Control) -> list[Control]:
        found, parent = [], control.parent
        while parent is not None and (above := self.by_id(parent)) is not None:
            found.append(above)
            parent = above.parent
        return found


@dataclass(frozen=True)
class Opened:
    """The outcome of opening something."""

    name: str
    window: Window | None
    was_open: bool = False
    new_tab: bool = False  # inside a window that was there before


@dataclass(frozen=True)
class Picture:
    data: bytes  # an encoded image
    mime: str
    width: int
    height: int
    # Multiply picture coordinates by scale and add the offset to get screen ones.
    scale: float = 1.0
    left: int = 0
    top: int = 0


# The only addresses besides web pages that Ishara hands to Windows. Such an address
# starts a program, so nothing else gets through, wherever it comes from.
LINKS = ("whatsapp://send?text=", "https://wa.me/?text=", "ms-windows-store://search/?query=", "https://apps.microsoft.com/search?query=")


class Desktop(ABC):
    """A computer that can be looked at and operated."""

    # Called before Ishara moves the real pointer, with where it is going, so
    # that the person taking over the mouse can be told apart from Ishara.
    on_pointer: Callable[[int, int], None] | None = None

    # Looking --------------------------------------------------------------------
    @abstractmethod
    def windows(self) -> list[Window]:
        """Ordinary windows, front to back, without Ishara's own."""

    @abstractmethod
    def active_window(self) -> Window | None: ...

    @abstractmethod
    def snapshot(self, window: Window | None = None) -> Snapshot:
        """Read the controls of a window (the active one by default)."""

    @abstractmethod
    def snapshot_area(self, area: str) -> Snapshot:
        """Read the "taskbar" or the "desktop"."""

    @abstractmethod
    def still_there(self, control: Control) -> Control | None:
        """The same control as it is now, or None if it is gone or has become something else."""

    @abstractmethod
    def control_at(self, x: int, y: int) -> Control | None:
        """What a click at this point would reach, whichever window it belongs to."""

    @abstractmethod
    def reveal(self, matches: Callable[[Control], bool]) -> bool:
        """Scroll something into view that is further down the page. False if there is no such thing."""

    @abstractmethod
    def focused_control(self) -> Control | None: ...

    @abstractmethod
    def picture(self, window: Window | None = None, longest: int = 1280, hide: Sequence[Rect] = ()) -> Picture:
        """What the window looks like, or the whole screen. The places to hide are painted over."""

    @abstractmethod
    def save_picture(self, path: Path) -> None:
        """Save a picture of the whole screen."""

    @abstractmethod
    def settle(self, timeout: float = 2.0) -> None:
        """Wait until the screen stops changing, or the time is up."""

    # Apps and windows -------------------------------------------------------------
    @abstractmethod
    def open_app(self, name: str) -> Opened: ...

    @abstractmethod
    def app_exists(self, name: str) -> bool: ...

    @abstractmethod
    def find_window(self, name: str) -> Window | None: ...

    @abstractmethod
    def activate(self, window: Window) -> None: ...

    @abstractmethod
    def is_in_front(self, window: Window) -> bool:
        """Whether the keyboard writes into this window or into a dialog of the same program."""

    @abstractmethod
    def close(self, window: Window) -> bool:
        """Ask a window to close. False when it is still there, asking something."""

    @abstractmethod
    def placement(self, window: Window) -> Any: ...

    @abstractmethod
    def restore_placement(self, window: Window, placement: Any) -> None: ...

    @abstractmethod
    def set_window_state(self, window: Window, state: str) -> None: ...

    @abstractmethod
    def open_url(self, url: str, browser: str | None = None) -> Opened: ...

    @abstractmethod
    def open_path(self, path: Path) -> Opened: ...

    @abstractmethod
    def open_settings(self, address: str) -> Opened: ...

    @abstractmethod
    def can_open_link(self, address: str) -> bool:
        """Whether there is a program for this kind of address."""

    @abstractmethod
    def open_link(self, address: str, name: str) -> Opened:
        """Hand something over to WhatsApp or the Microsoft Store. No other kind of address is taken."""

    # Controls ------------------------------------------------------------------------
    @abstractmethod
    def press(self, control: Control) -> bool:
        """Activate a control without the pointer. False if it cannot be done."""

    @abstractmethod
    def click(self, x: int, y: int, button: str = "left", count: int = 1) -> None: ...

    @abstractmethod
    def focus(self, control: Control) -> None: ...

    @abstractmethod
    def read_text(self, control: Control) -> str | None: ...

    @abstractmethod
    def selected_text(self) -> str:
        """What is marked in the program in front. Empty if nothing is, or if it does not say."""

    @abstractmethod
    def write_text(self, control: Control, text: str) -> bool:
        """Replace a text box's contents. False if it cannot be done directly."""

    @abstractmethod
    def scroll(self, direction: str, amount: int | None) -> None: ...

    @abstractmethod
    def type_text(self, text: str, attempt: int = 0) -> None:
        """Type into whatever has the keyboard. Each further attempt uses another way."""

    @abstractmethod
    def press_keys(self, keys: str, count: int = 1) -> None: ...

    @abstractmethod
    def own_window_in_front(self) -> bool:
        """True while the person is using Ishara's own window."""

    # The computer itself ------------------------------------------------------------------
    @abstractmethod
    def volume(self) -> int | None: ...

    @abstractmethod
    def set_volume(self, level: int) -> None: ...

    @abstractmethod
    def muted(self) -> bool | None: ...

    @abstractmethod
    def set_muted(self, on: bool) -> None: ...

    @abstractmethod
    def brightness(self) -> int | None: ...

    @abstractmethod
    def set_brightness(self, level: int) -> None: ...

    @abstractmethod
    def media(self, command: str) -> None: ...

    @abstractmethod
    def dark_mode(self) -> bool: ...

    @abstractmethod
    def set_dark_mode(self, on: bool) -> None: ...

    @abstractmethod
    def power(self, command: str, seconds: int | None = None) -> None: ...

    @abstractmethod
    def cancel_power(self) -> bool: ...

    @abstractmethod
    def battery(self) -> tuple[int, bool] | None:
        """Percent left and whether it is charging. None without a battery."""

    @abstractmethod
    def clipboard(self) -> str: ...

    @abstractmethod
    def set_clipboard(self, text: str) -> None: ...

    # Files ---------------------------------------------------------------------------------
    @abstractmethod
    def folder(self, name: str) -> Path:
        """Where "desktop", "downloads" and the other personal folders are."""

    @abstractmethod
    def current_folder(self) -> Path | None:
        """The folder shown in the front window, when that is File Explorer."""

    @abstractmethod
    def recycle(self, path: Path) -> None: ...

    @abstractmethod
    def unrecycle(self, path: Path) -> bool: ...

    @abstractmethod
    def bin_count(self) -> int:
        """How many things are in the Recycle Bin."""

    @abstractmethod
    def empty_bin(self) -> None: ...

    def chime(self) -> None:  # noqa: B027 - optional
        """A sound that a reminder is due."""

    def close_all(self) -> None:  # noqa: B027 - optional
        """Release resources when Ishara exits."""
