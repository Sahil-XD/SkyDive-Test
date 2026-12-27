"""What people are likely to say, so that the recogniser knows what to expect.

A small recogniser that may write any of 180,000 words often gets a short command
wrong. Told what to expect, it is right far more often. The lists beside this
file are made from the very rules that understand the commands, by
tools/build_speech_phrases.py. Names that only this computer knows, such as the
buttons on the screen, are added while listening.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from functools import lru_cache
from pathlib import Path

from ..language.text import normalize, script_of

# The English model has never heard of these, so they are spelled with words that
# it does know. as_written() turns them back.
RESPELLED = {
    "notepad": "note pad", "wifi": "why fi", "bluetooth": "blue tooth", "downloads": "down loads", "firefox": "fire fox",
    "github": "get hub", "netflix": "net flicks", "flipkart": "flip cart", "hotstar": "hot star", "linkedin": "linked in",
    "vlc": "v l c", "vpn": "v p n", "pdf": "p d f", "ppt": "p p t", "cmd": "c m d", "irctc": "i r c t c",
    "chatgpt": "chat g p t", "vs code": "v s code", "powershell": "power shell", "taskbar": "task bar",
    "touchpad": "touch pad", "webcam": "web cam", "unmute": "un mute", "login": "log in", "logout": "log out",
    "backspace": "back space", "bookmark": "book mark", "docs": "docks", "ahmedabad": "ahmed abad", "minimise": "minimize",
    "maximise": "maximize", "colour": "color", "colours": "colors", "favourites": "favorites", "ctrl": "control", "esc": "escape",
}
_BACK = {heard: written for written, heard in RESPELLED.items()
         if written not in ("minimise", "maximise", "colour", "colours", "favourites", "login", "logout", "docs", "bookmark")}
_BACK |= {"wife i": "wifi", "why file": "wifi", "y fi": "wifi", "wife eye": "wifi", "net flex": "netflix", "good hub": "github",
          "on mute": "unmute", "screen shot": "screenshot", "hot spot": "hotspot", "you tube": "youtube", "what's app": "whatsapp",
          "whats app": "whatsapp", "google docks": "google docs"}
_BACK_PATTERN = re.compile(r"\b(" + "|".join(sorted(map(re.escape, _BACK), key=len, reverse=True)) + r")\b")

# What to say around a name that is on the screen or belongs to this computer.
_AROUND = {
    "en": ("click {}", "click on {}", "{}"),
    "hi": ("{} पर क्लिक करो", "{} दबाओ", "{} खोलो", "{}"),
    "gu": ("{} પર ક્લિક કરો", "{} દબાવો", "{} ખોલો", "{}"),
}
_MOST_NAMES = 120


def as_written(text: str) -> str:
    """Undo the respelling: "open note pad" becomes "open notepad"."""
    return _BACK_PATTERN.sub(lambda m: _BACK[m[0]], text)


@lru_cache(maxsize=3)
def usual(language: str) -> tuple[str, ...]:
    path = Path(__file__).parent / "phrases" / f"{language}.txt"
    return tuple(line for line in path.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#"))


def expected(language: str, names: Iterable[str], knows: Callable[[str], bool]) -> list[str]:
    """Everything to listen for. knows says whether the model has a word at all."""
    phrases = list(usual(language))
    for name in list(dict.fromkeys(filter(None, map(normalize, names))))[:_MOST_NAMES]:
        if script_of(name) != language or len(name.split()) > 6:
            continue
        spelled = " ".join(RESPELLED.get(word, word) for word in re.split(r"[\s\-_.&/+]+", name) if word) if language == "en" else name
        if spelled and all(knows(word) for word in spelled.split()):
            phrases += [pattern.format(spelled) for pattern in _AROUND[language]]
    return phrases
