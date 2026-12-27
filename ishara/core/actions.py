"""The list of everything Ishara can do.

Every part of the app speaks in terms of these actions: the command parser
produces them, the AI is only allowed to ask for them, the safety guard judges
them, the history stores them and routines replay them. Adding a new ability
means adding one entry here and one function in the executor.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any


class Risk(IntEnum):
    """How careful to be before running an action."""

    SAFE = 0  # run straight away
    CONFIRM = 1  # ask first, and do nothing unless the answer is yes
    BLOCK = 2  # never run


@dataclass(frozen=True)
class Param:
    """One value an action needs."""

    kind: str  # "string", "integer", "number", "boolean"
    help: str
    required: bool = True
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class ActionSpec:
    """What an action is, independent of any one request."""

    name: str
    help: str
    params: dict[str, Param] = field(default_factory=dict)
    undoable: bool = False
    # Safe to run while the person is still talking: harmless, repeatable and
    # reversible. Everything else waits for the end of the sentence.
    early: bool = False
    # Shown to the AI as a tool it may call.
    ai: bool = True
    base_risk: Risk = Risk.SAFE


@dataclass
class Action:
    """One concrete step, such as open_app(name="notepad")."""

    name: str
    params: dict[str, Any] = field(default_factory=dict)
    # "ai" for a step that the AI chose, so that it is judged as one even years later in a routine.
    by: str = field(default="", compare=False)

    def __post_init__(self) -> None:
        if self.name not in CATALOG:
            raise ValueError(f"unknown action: {self.name}")

    @property
    def spec(self) -> ActionSpec:
        return CATALOG[self.name]

    def get(self, key: str, default: Any = None) -> Any:
        return self.params.get(key, default)

    def __getitem__(self, key: str) -> Any:
        return self.params[key]

    def to_dict(self) -> dict[str, Any]:
        return {"action": self.name, "params": dict(self.params), **({"by": self.by} if self.by else {})}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Action:
        """Build an action from saved or AI-supplied data, checking it first."""
        name = data.get("action")
        if not isinstance(name, str) or name not in CATALOG:
            raise ValueError(f"unknown action: {name!r}")
        return cls(name, clean_params(name, data.get("params") or {}), "ai" if data.get("by") == "ai" else "")

    def __str__(self) -> str:
        inside = ", ".join(f"{k}={v!r}" for k, v in self.params.items())
        return f"{self.name}({inside})"


class BadParams(ValueError):
    """The values given for an action are missing or make no sense."""


def clean_params(name: str, params: dict[str, Any]) -> dict[str, Any]:
    """Check and convert parameters so the executor never sees surprises.

    Routines are files a person can edit and AI replies are free text, so
    neither can be trusted to have the right names or types.
    """
    if not isinstance(params, dict):
        raise BadParams(f"{name}: parameters must be an object")
    spec = CATALOG[name]
    unknown = set(params) - set(spec.params)
    if unknown:
        raise BadParams(f"{name}: unknown parameter {', '.join(sorted(unknown))}")

    clean: dict[str, Any] = {}
    for key, param in spec.params.items():
        value = params.get(key)
        if value is None or (value == "" and param.kind != "string"):
            if param.required:
                raise BadParams(f"{name}: {key} is required")
            continue
        try:
            if param.kind == "integer":
                value = int(float(value))
            elif param.kind == "number":
                value = float(value)
            elif param.kind == "boolean":
                value = value if isinstance(value, bool) else str(value).lower() in ("true", "1", "yes")
            else:
                value = str(value)
        except (TypeError, ValueError) as exc:
            raise BadParams(f"{name}: {key} should be a {param.kind}, got {value!r}") from exc
        if param.required and value == "":
            raise BadParams(f"{name}: {key} is required")
        if param.choices and value not in param.choices:
            raise BadParams(f"{name}: {key} must be one of {', '.join(param.choices)}")
        clean[key] = value
    return clean


def _text(help_: str, required: bool = True) -> Param:
    return Param("string", help_, required)


def _choice(help_: str, *choices: str, required: bool = True) -> Param:
    return Param("string", help_, required, choices)


_TARGET = _text(
    "The on-screen control: its visible name such as 'Save', or its [number] from the control list"
)
_ORDINAL = Param("integer", "Which one, when several match: 1 is the first, -1 the last", False)
_BROWSER = _text("Browser to use, for example 'google chrome'. Leave out for the usual one", False)
_WINDOW = _text("App or window name. Leave out for the current window", False)

FOLDERS = ("desktop", "documents", "downloads", "pictures", "music", "videos")

_SPECS = [
    # Apps and windows ------------------------------------------------------
    ActionSpec("open_app", "Open an installed app, or bring it to the front if it is already open",
               {"name": _text("App name, for example 'notepad'")}, undoable=True, early=True),
    ActionSpec("open", "Open something by name when it is unclear whether it is an app, folder, "
               "website, settings page or something on the screen",
               {"name": _text("What to open")}, undoable=True, ai=False),
    ActionSpec("close_window", "Close a window, or every window with the name 'all'", {"name": _WINDOW}),
    ActionSpec("switch_to", "Bring an open window to the front",
               {"name": _text("App or window name")}, undoable=True, early=True),
    ActionSpec("window_state", "Resize or move a window",
               {"state": _choice("What to do", "minimize", "maximize", "restore", "left", "right"),
                "name": _WINDOW}, undoable=True),
    ActionSpec("show_desktop", "Minimize every window, or bring them back", undoable=True),
    ActionSpec("next_window", "Switch to the previously used window", undoable=True),
    # Web -------------------------------------------------------------------
    ActionSpec("open_url", "Open a web address in a browser",
               {"url": _text("Address, for example https://example.com"), "browser": _BROWSER}, early=True),
    ActionSpec("web_search", "Search the web or one site",
               {"query": _text("What to search for"),
                "site": _choice("Where to search", "google", "youtube", "wikipedia", "maps",
                                "amazon", "flipkart", "github", "images", required=False),
                "browser": _BROWSER}),
    # Pointing and clicking ---------------------------------------------------
    ActionSpec("click", "Click a button, link, menu, tab, checkbox or any other control",
               {"target": _TARGET,
                "button": _choice("Mouse button", "left", "right", required=False),
                "count": Param("integer", "2 for a double click", False),
                "ordinal": _ORDINAL}, undoable=True),
    ActionSpec("click_at", "Click an exact point. Only when the control has no name or number",
               {"x": Param("integer", "Pixels from the left of the screenshot"),
                "y": Param("integer", "Pixels from the top of the screenshot"),
                "button": _choice("Mouse button", "left", "right", required=False),
                "count": Param("integer", "2 for a double click", False)}),
    ActionSpec("scroll", "Scroll the current window",
               {"direction": _choice("Direction", "up", "down", "left", "right", "top", "bottom"),
                "amount": Param("integer", "Number of notches, 3 is a small scroll", False)},
               early=True),
    ActionSpec("show_numbers", "Put a number on everything clickable so it can be chosen by number",
               ai=False, early=True),
    ActionSpec("hide_numbers", "Remove the numbers", ai=False, early=True),
    # Typing and keys ---------------------------------------------------------
    ActionSpec("type_text", "Type text where the cursor is, or into a named box",
               {"text": _text("Exactly what to type"),
                "target": _text("Name or [number] of the text box, if not the current one", False)},
               undoable=True),
    ActionSpec("press_keys", "Press a key or shortcut such as 'enter', 'ctrl+s' or 'alt+f4'",
               {"keys": _text("Keys joined by +"),
                "count": Param("integer", "How many times", False)}),
    ActionSpec("save_as", "Save the document in front as a new file, through its own Save dialog",
               {"name": _text("File name, with or without its ending"),
                "where": _choice("Folder", *FOLDERS, required=False)}),
    ActionSpec("clear_text", "Clear the current text box",
               {"target": _text("Name or [number] of the text box", False)}, undoable=True),
    ActionSpec("write_message", "Put a message into WhatsApp. It is not sent: the person chooses who gets it and sends it",
               {"text": _text("The message"), "to": _text("Who it is for, as the person said it", False)}),
    # System --------------------------------------------------------------------
    ActionSpec("set_volume", "Set the sound level", {"level": Param("integer", "0 to 100")},
               undoable=True, early=True),
    ActionSpec("change_volume", "Make the sound louder or quieter",
               {"by": Param("integer", "Positive for louder, negative for quieter")},
               undoable=True),
    ActionSpec("mute", "Turn sound off or on",
               {"on": Param("boolean", "true to mute, false to unmute")},
               undoable=True, early=True),
    ActionSpec("set_brightness", "Set the screen brightness",
               {"level": Param("integer", "0 to 100")}, undoable=True),
    ActionSpec("change_brightness", "Make the screen brighter or dimmer",
               {"by": Param("integer", "Positive for brighter, negative for dimmer")},
               undoable=True),
    ActionSpec("media", "Control music or video playback",
               {"command": _choice("Command", "play_pause", "next", "previous", "stop")}),
    ActionSpec("open_settings", "Open a page of Windows Settings",
               {"page": _text("Page, for example 'wifi', 'bluetooth', 'display', 'sound'")},
               undoable=True, early=True),
    ActionSpec("dark_mode", "Turn dark mode on or off",
               {"on": Param("boolean", "true for dark, false for light")}, undoable=True),
    ActionSpec("screenshot", "Save a picture of the screen", undoable=True),
    ActionSpec("power", "Lock, sleep, restart, shut down or sign out",
               {"command": _choice("Command", "lock", "sleep", "restart", "shutdown", "signout", "cancel"),
                "seconds": Param("integer", "How long to wait before a restart or shutdown", False)},
               undoable=True, ai=False),
    ActionSpec("get_app", "Look for an app in the Microsoft Store, so that the person can install it",
               {"name": _text("Name of the app")}),
    ActionSpec("remind", "Remind the person of something later, or sound an alarm",
               {"text": _text("What to remind them of. Leave out for a timer or an alarm", False),
                "seconds": Param("integer", "In how many seconds", False),
                "at": _text("Or the time of day, as 18:30. Put 'tomorrow ' in front for tomorrow", False)}, undoable=True),
    ActionSpec("cancel_reminders", "Cancel all timers, alarms and reminders", undoable=True),
    # Files ----------------------------------------------------------------------
    ActionSpec("open_folder", "Open a folder in File Explorer",
               {"name": _text("Folder: desktop, documents, downloads, pictures, music, videos, "
                              "or the name of a folder inside them")}, undoable=True, early=True),
    ActionSpec("open_file", "Find a file by name in the usual folders and open it",
               {"name": _text("File name, with or without its ending")}, undoable=True),
    ActionSpec("create_folder", "Make a new folder",
               {"name": _text("Folder name"),
                "where": _choice("Location", *FOLDERS, required=False)}, undoable=True),
    ActionSpec("rename_file", "Rename a file or folder",
               {"name": _text("Current name"), "new_name": _text("New name"),
                "where": _choice("Location", *FOLDERS, required=False)}, undoable=True),
    ActionSpec("move_file", "Move a file or folder to another folder",
               {"name": _text("File name"), "to": _choice("Destination", *FOLDERS),
                "where": _choice("Current location", *FOLDERS, required=False)}, undoable=True),
    ActionSpec("delete_file", "Move a file or folder to the Recycle Bin",
               {"name": _text("File name"),
                "where": _choice("Location", *FOLDERS, required=False)},
               undoable=True, base_risk=Risk.CONFIRM),
    ActionSpec("open_newest", "Open the newest file of a folder",
               {"where": _choice("Folder", *FOLDERS, "screenshots")}, undoable=True),
    ActionSpec("empty_bin", "Delete for good what is in the Recycle Bin", ai=False, base_risk=Risk.CONFIRM),
    # Telling the person something --------------------------------------------------
    ActionSpec("say", "Tell the person something short",
               {"text": _text("What to say, in the person's language")}, ai=False),
    ActionSpec("tell", "Answer a simple question about the computer",
               {"what": _choice("What", "time", "date", "battery", "window", "screen", "clipboard", "storage", "reminders")},
               ai=False, early=True),
    ActionSpec("calculate", "Work out a sum", {"sum": _text("Numbers with + - * / and brackets")}, ai=False, early=True),
    ActionSpec("read_aloud", "Read out what is selected, or the text of the window in front", ai=False),
    ActionSpec("point_at", "Point at a control on the screen without clicking it",
               {"target": _TARGET, "note": _text("A few words to show beside it", False),
                "ordinal": _ORDINAL}),
    ActionSpec("wait", "Wait for something slow to finish",
               {"seconds": Param("number", "0.2 to 10")}),
    # Controlling Ishara itself --------------------------------------------------------
    ActionSpec("undo", "Undo the last thing Ishara did",
               {"count": Param("integer", "How many steps", False),
                "scope": _choice("Undo one step or the whole last request", "step", "request",
                                 required=False)}, ai=False),
    ActionSpec("repeat", "Do the last request again", ai=False),
    ActionSpec("teach", "Show the person how to do something, one step at a time",
               {"task": _text("What they want to learn")}, ai=False),
    ActionSpec("save_routine", "Save recent steps under a name",
               {"name": _text("Routine name"),
                "count": Param("integer", "How many recent steps; leave out for the last request",
                               False)}, ai=False),
    ActionSpec("record_routine", "Start or stop recording steps for a routine",
               {"on": Param("boolean", "true to start"), "name": _text("Routine name", False)},
               ai=False),
    ActionSpec("run_routine", "Run a saved routine", {"name": _text("Routine name")}, ai=False),
    ActionSpec("delete_routine", "Delete a saved routine",
               {"name": _text("Routine name")}, ai=False, base_risk=Risk.CONFIRM),
    ActionSpec("show_panel", "Open one of Ishara's own pages",
               {"page": _choice("Page", "history", "routines", "settings", "help")}, ai=False),
    ActionSpec("set_language", "Change the language Ishara listens and replies in",
               {"language": _choice("Language", "en", "hi", "gu")}, ai=False),
    ActionSpec("dictation", "Turn dictation on or off: everything said is typed",
               {"on": Param("boolean", "true to start")}, ai=False),
]

CATALOG: dict[str, ActionSpec] = {spec.name: spec for spec in _SPECS}
