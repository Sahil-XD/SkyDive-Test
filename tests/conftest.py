from __future__ import annotations

import time

import pytest

from ishara.core.engine import Engine
from ishara.core.history import History
from ishara.core.routines import Routines
from ishara.core.settings import Settings
from ishara.desktop.fake import FakeDesktop


class Bench:
    """An engine on an imitation computer, with everything it announced."""

    def __init__(self, folder, **settings):
        self.computer = FakeDesktop(folder / "computer")
        self.settings = Settings(speed="fast", **settings)
        self.history = History(folder / "history.jsonl")
        self.routines = Routines(folder / "routines.json")
        self.engine = Engine(self.computer, self.settings, self.history, self.routines)
        self.events = []
        self.engine.events.listen(self.events.append)

    def say(self, *sentences, wait=True):
        for sentence in sentences:
            self.engine.submit(sentence)
        if wait:
            assert self.engine.wait_until_idle(20), f"still busy after {sentences}"
        return self

    def until(self, check, seconds=5.0):
        end = time.monotonic() + seconds
        while not (result := check()):
            assert time.monotonic() < end, f"never happened; events: {[e.kind for e in self.events][-12:]}"
            time.sleep(0.005)
        return result

    def until_asked(self, kind="yes_no"):
        self.until(lambda: self.engine.is_waiting == kind)
        return self.last("ask").text if kind != "lesson" else ""

    def last(self, kind):
        return next(e for e in reversed(self.events) if e.kind == kind)

    @property
    def asked(self):
        return [e.text for e in self.events if e.kind == "ask"]

    @property
    def replies(self):
        return [e.text for e in self.events if e.kind == "say"]

    @property
    def text(self):
        """What is written in the front window."""
        return self.computer.front.focus.text


@pytest.fixture
def bench(tmp_path):
    made = []

    def make(**settings):
        made.append(Bench(tmp_path / str(len(made)), **settings))
        return made[-1]

    (tmp_path / "0").mkdir()
    for n in range(1, 4):
        (tmp_path / str(n)).mkdir()
    yield make
    for one in made:
        one.engine.close()
