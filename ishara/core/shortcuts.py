"""One spelling for every shortcut and for every text that is typed.

The safety rules compare words, and Windows presses keys. If "enter+", "return" or a
strange line break could reach Windows as Enter without being called Enter here, the
rules would judge one thing and the computer would do another. So there is one
agreed form, and it is used both for judging and for doing.
"""

from __future__ import annotations

import re

MODIFIERS = ("win", "ctrl", "alt", "shift")
NAMED = frozenset([
    "enter", "escape", "tab", "space", "backspace", "delete", "insert", "home", "end", "pageup", "pagedown", "up", "down", "left",
    "right", "printscreen", "capslock", "menu", "volumeup", "volumedown", "volumemute", "playpause", "nexttrack", "previoustrack",
    "stoptrack", "plus", *(f"f{n}" for n in range(1, 25))])  # fmt: skip
_SAME = {
    "control": "ctrl", "ctl": "ctrl", "windows": "win", "super": "win", "meta": "win", "cmd": "win", "command": "win", "option": "alt",
    "return": "enter", "esc": "escape", "del": "delete", "ins": "insert", "back": "backspace", "spacebar": "space", "pgup": "pageup",
    "pgdn": "pagedown", "pgdown": "pagedown", "arrowup": "up", "arrowdown": "down", "arrowleft": "left", "arrowright": "right",
    "uparrow": "up", "downarrow": "down", "leftarrow": "left", "rightarrow": "right", "prtsc": "printscreen", "prtscn": "printscreen",
    "printscrn": "printscreen", "caps": "capslock", "contextmenu": "menu", "apps": "menu", "minus": "-", "dash": "-", "hyphen": "-",
    "equals": "=", "equal": "=", "comma": ",", "period": ".", "dot": ".", "slash": "/", "backslash": "\\", "semicolon": ";",
}  # fmt: skip


def canonical(keys: str) -> str | None:
    """ "Shift + Ctrl+S" becomes "ctrl+shift+s". None for anything that is not clearly one shortcut."""
    text = re.sub(r"[ _]+", "", keys.lower())
    if text == "+":
        return "plus"
    names = [_SAME.get(name, name) for name in text.replace("++", "+plus").split("+")]
    main = [name for name in names if name not in MODIFIERS]
    if len(main) > 1 or len(set(names)) != len(names) or (not main and len(names) > 1):
        return None
    if main and main[0] not in NAMED and not (len(main[0]) == 1 and main[0].isprintable() and not main[0].isspace()):
        return None  # also "", which is what "enter+" leaves behind
    return "+".join([m for m in MODIFIERS if m in names] + main)


def shown(keys: str) -> str:
    """ "ctrl+plus" as people see it on their keyboard: "Ctrl + +"."""
    names = {"win": "Windows", "escape": "Esc", "plus": "+", "pageup": "Page Up", "pagedown": "Page Down"}
    return " + ".join(names.get(k, k.capitalize() if len(k) > 1 else k.upper()) for k in keys.split("+"))


_LINE_ENDS = re.compile("\r\n|[\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")
_CONTROL = re.compile(r"[\x00-\x08\x0e-\x1b\x1f\x7f-\x84\x86-\x9f]")


def plain_text(text: str) -> str:
    """Text to type, with every kind of line break as \\n and nothing that acts as a key by itself."""
    return _CONTROL.sub("", _LINE_ENDS.sub("\n", text))
