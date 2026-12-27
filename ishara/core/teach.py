"""Teach mode: point at the next thing, wait for the person to do it, repeat.

Doing something once yourself is remembered better than watching it done.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from ..desktop.base import Control, Snapshot
from ..language.names import search_url
from ..language.replies import reply
from ..language.text import normalize
from . import match
from .actions import Action
from .executor import Cancelled, Declined, Outcome
from .guard import AI
from .lessons import Lesson, Step, find_lesson

if TYPE_CHECKING:
    from .engine import Engine

_LANGUAGES = ("en", "hi", "gu")
_PATIENCE = 600  # seconds to wait on one step before giving up on the lesson


class Teacher:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    # Lessons written in advance ------------------------------------------------------------

    def teach(self, task: str) -> Outcome:
        lesson = find_lesson(task)
        if lesson:
            return self._run(lesson)
        engine = self.engine
        if engine.brain and engine.brain.available and hasattr(engine.brain, "teach"):
            with _Lesson(engine), engine.acting_for(AI):
                engine.brain.teach(task, engine.language, engine)
            return Outcome("teach_done", {"title": task}, answer=True)
        answer = engine.ask(reply("teach_unknown", engine.language))
        if answer != "yes":
            raise Declined(answered=answer is not None)
        engine.desktop.open_url(search_url(f"{task} windows 11", "youtube"))
        return Outcome("searching", {"query": task, "site": "YouTube"})

    def _run(self, lesson: Lesson) -> Outcome:
        engine = self.engine
        title = lesson.title[_LANGUAGES.index(engine.language)]
        engine.tell(reply("teach_start", engine.language, title=title), "good")
        with _Lesson(engine):
            for number, step in enumerate(lesson.steps, 1):
                following = lesson.steps[number] if number < len(lesson.steps) else None
                self._step(step, following, title, number, len(lesson.steps))
        return Outcome("teach_done", {"title": title}, answer=True)

    def _step(self, step: Step, following: Step | None, title: str, number: int, total: int) -> None:
        engine = self.engine
        if step.prepare and engine.perform(step.prepare) is None:
            raise Cancelled
        if step.if_needed and following and self._find(following):
            return
        engine.pause_for(0.2)
        self._bring_into_view(step)
        text = step.text[_LANGUAGES.index(engine.language)]
        engine.events.emit("lesson", title=title, step=number, total=total, text=text)
        if step.keys:
            engine.events.emit("keys", text=_show_keys(step.keys))
        # Notice when the person gets ahead, unless it was already there to begin with.
        watch_for = following if following and following.find and not self._find(following) else None
        self.wait_for(lambda: self._find(step) if step.find else None, step.find[0].lstrip("#") if step.find else "", text,
                      step.keys, step.just_show or not step.find, lambda: bool(watch_for and self._find(watch_for)))

    def _find(self, step: Step) -> Control | None:
        desktop = self.engine.desktop
        snapshot = desktop.snapshot() if step.area == "window" else desktop.snapshot_area(step.area)
        for name in step.find:
            if control := _by_name(snapshot, name):
                return control
        return None

    def _bring_into_view(self, step: Step) -> None:
        if step.area == "window" and step.find and not self._find(step):
            wanted = {normalize(name) for name in step.find}
            self.engine.desktop.reveal(lambda c: normalize(match.clean_name(c.name)) in wanted)

    # Shared with lessons that the AI makes up as it goes --------------------------------------

    def wait_for(self, find: object, name: str, text: str, keys: str = "", just_show: bool = False,
                 moved_on: object = lambda: False) -> str:
        """Point at something until the person has dealt with it.

        Returns how it ended: clicked, next, done for them, or moved on.
        """
        engine = self.engine
        assert callable(find) and callable(moved_on)
        question = engine.open_question("lesson")
        engine.forget_clicks()
        started, last_hint, control, shown_at = time.monotonic(), 0.0, None, None
        warned = False
        try:
            while time.monotonic() - started < _PATIENCE:
                engine.pause_for(0)
                if name:
                    control = find()
                    if control and control.rect != shown_at:
                        shown_at = control.rect
                        engine.events.emit("ring", rect=control.rect, label=text)
                    elif control is None and shown_at is not None:
                        shown_at = None
                        engine.events.emit("clear")
                    if control is None and not warned and time.monotonic() - started > 4:
                        warned = True
                        engine.tell(reply("teach_not_found", engine.language, name=name), "problem")
                click = engine.wait_for_click(0.35)
                if question.answer == "next":
                    return "next"
                if question.answer == "do":
                    self._do(control, keys)
                    return "done for them"
                if click and control and not just_show:
                    if control.rect.contains(*click, margin=8):
                        engine.events.emit("clear")
                        engine.pause_for(0.5)  # let the program react before looking for the next step
                        return "clicked"
                    if time.monotonic() - last_hint > 4 and self._inside_same_window(click):
                        last_hint = time.monotonic()
                        engine.tell(reply("teach_wrong", engine.language), "problem")
                if moved_on():
                    return "moved on"
            raise Declined(answered=False)
        finally:
            engine.close_question()
            engine.events.emit("clear")

    def _do(self, control: Control | None, keys: str) -> None:
        # Both go through the normal route, so the safety guard still has its say.
        if keys:
            self.engine.executor.run(Action("press_keys", {"keys": keys}), self.engine.context())
        elif control:
            self.engine.executor.click_control(
                Action("click", {"target": match.clean_name(control.name) or "button"}), control, self.engine.context())
        self.engine.pause_for(0.6)

    def _inside_same_window(self, click: tuple[int, int]) -> bool:
        window = self.engine.desktop.active_window()
        return bool(window and window.rect.contains(*click))


class _Lesson:
    """While a lesson runs, watch clicks and let the person use the mouse freely."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def __enter__(self) -> None:
        self.engine.events.emit("state", name="teaching")
        if watcher := self.engine.watcher:
            watcher.watch_pointer, watcher.watch_clicks = False, True

    def __exit__(self, *_: object) -> None:
        self.engine.events.emit("lesson", title="", step=0, total=0, text="")
        if watcher := self.engine.watcher:
            watcher.watch_clicks = False


def _by_name(snapshot: Snapshot, name: str) -> Control | None:
    if name.startswith("#"):
        return next((c for c in snapshot.controls if c.key == name[1:]), None)
    wanted = normalize(name)
    ranked = []
    for control in snapshot.controls:
        label = normalize(match.clean_name(control.name))
        if not label or not control.rect.area:
            continue
        if label == wanted:
            score = 3
        elif label.startswith(wanted + " "):
            score = 2  # "Volume 40%" in the taskbar, "Notepad, App" in Start
        else:
            continue
        ranked.append((score + (1 if match.usable(control) else 0), -len(label), control.id, control))
    return max(ranked, default=(0, 0, 0, None), key=lambda r: r[:3])[3]


def _show_keys(keys: str) -> str:
    return " + ".join({"win": "Windows", "escape": "Esc"}.get(k, k.capitalize() if len(k) > 1 else k.upper()) for k in keys.split("+"))

