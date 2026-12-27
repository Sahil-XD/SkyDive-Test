"""How the engine tells the interface what is happening.

The engine runs on its own thread and knows nothing about windows or widgets.
It only announces events, and whoever is interested listens.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Event:
    """kinds:

    state     name: idle, working, paused, asking, teaching
    request   text, language                     a new sentence is being carried out
    steps     items: [text, ...]                 what is going to happen
    step      index, status, text                running, done, failed, declined or undone
    say       text, language, tone               answer, good, problem or question
    ask       text, wants, options               waiting for a yes_no, choice or name
    asked                                        that question is settled
    cursor    x, y, label, press                 Ishara's own pointer moves here
    ring      rect, label                        draw attention to something
    numbers   items: [(number, rect), ...]       put numbers on controls; empty removes them
    keys      text                               show the shortcut being pressed
    clear                                        remove everything drawn on the screen
    lesson    title, step, total, text           teach mode progress
    recording on, count
    dictation on
    language  code
    page      name                               open one of Ishara's own pages
    own_window state                             close, minimize, maximize... Ishara's own window
    history, routines                            their contents changed
    usage     provider, model, input, output     tokens used by the AI
    """

    kind: str
    data: dict[str, Any] = field(default_factory=dict)

    def __getattr__(self, name: str) -> Any:
        try:
            return self.data[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


class Events:
    def __init__(self) -> None:
        self._listeners: list[Callable[[Event], None]] = []

    def listen(self, listener: Callable[[Event], None]) -> None:
        self._listeners.append(listener)

    def emit(self, kind: str, /, **data: Any) -> None:
        event = Event(kind, data)
        for listener in list(self._listeners):
            try:
                listener(event)
            except Exception:
                log.exception("a listener failed on %s", kind)
