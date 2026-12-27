"""The part that decides what to do with each sentence and sees it through.

All work happens on one thread, one request at a time, so steps never overlap.
The methods in the first section may be called from any thread. They only leave
a note for the worker, which is how "stop" gets through at any moment.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Protocol

from ..desktop.base import Control, Desktop, Picture, Problem, Snapshot, Window
from ..language import chat, quick
from ..language.amounts import next_time
from ..language.numbers import parse_number
from ..language.parser import Parsed, parse
from ..language.replies import reply, say_when
from ..language.text import tokenize
from . import match
from .actions import Action, Risk
from .events import Events
from .executor import Blocked, Cancelled, Context, Declined, Executor, NeedsChoice, Outcome
from .guard import AI, PERSON, ROUTINE, Situation, judge
from .history import DECLINED, DONE, FAILED, UNDONE, Entry, History
from .private import HIDDEN, SECRET_BOX, is_private
from .reminders import Reminder, Reminders
from .routines import NOT_IN_ROUTINES, Routines
from .settings import Settings
from .teach import Teacher
from .wording import describe

log = logging.getLogger(__name__)

_ANSWER_TIME = 45.0  # seconds before silence counts as "no"
_CLEARLY = 0.6  # how sure the microphone must be of a yes
# Steps that act on whatever is in front at that moment.
_ON_THE_SCREEN = {"click", "click_at", "press_keys", "type_text", "clear_text"}


class Brain(Protocol):
    """An AI model that can work out requests the grammar does not cover."""

    @property
    def available(self) -> bool: ...

    def carry_out(self, request: str, language: str, helper: Engine) -> None: ...


class Watching(Protocol):
    watch_pointer: bool
    watch_clicks: bool


@dataclass
class _Early:
    """Steps already done from the first part of a sentence."""

    request: int
    clauses: list[list[Action]] = field(default_factory=list)
    entries: list[list[Entry]] = field(default_factory=list)


@dataclass
class _Question:
    kind: str  # yes_no, choice, name or lesson
    answer: str | None = None


class Engine:
    def __init__(self, desktop: Desktop, settings: Settings, history: History | None = None, routines: Routines | None = None,
                 events: Events | None = None, brain: Brain | None = None, watcher: Watching | None = None,
                 reminders: Reminders | None = None) -> None:
        self.desktop, self.settings = desktop, settings
        self.history, self.routines = history or History(), routines or Routines()
        self.events = events or Events()
        self.brain, self.watcher = brain, watcher
        self.reminders = reminders or Reminders()
        self.reminders.on_due = self._on_due
        self.executor = Executor(desktop, self.events, lambda: settings.speed)
        self.teacher = Teacher(self)
        self.language = settings.language

        self._jobs: queue.Queue[Callable[[], None] | None] = queue.Queue()
        self._stop = threading.Event()
        self._paused = threading.Event()
        self._wake = threading.Condition()
        self._question: _Question | None = None
        self._clicks: list[tuple[int, int]] = []
        self._working = False

        self._labels: dict[int, Control] = {}
        self._recording: list[Action] | None = None
        self._dictation = False
        self._last_plan: tuple[str, list[Action]] | None = None
        self._early: _Early | None = None
        self._typed = ""  # text typed during this request, for the guard
        self._said = ""
        self._origin = PERSON
        self._request = 0
        self._allowed: set[str] = set()  # what an earlier yes in this request also covers
        self._agreed = False  # the person has said yes to the current step
        self._secret = False  # the current step is about a password or a code
        self._snapshot: Snapshot | None = None
        self.picture: Picture | None = None  # the last one the AI was given
        self.last_status, self.last_text = DONE, ""  # how the latest step went

        self._thread = threading.Thread(target=self._work, name="ishara-engine", daemon=True)
        self._thread.start()

    # --- Called from any thread ---------------------------------------------------------

    def submit(self, text: str, sure: float | None = None) -> None:
        """A finished sentence. sure says how well it was heard, and None that it was typed."""
        text = text.strip()
        if not text:
            return
        if self._question and self._answer_with(text, sure):
            return
        if quick.is_stop(text):
            self.stop()
            return
        if self._paused.is_set() and (quick.is_continue(text) or quick.is_yes(text)):
            self.resume()
            return
        self._jobs.put(lambda: self._sentence(text))

    def partial(self, text: str, settled: bool = False) -> None:
        """Speech recognised so far. settled means it has not changed for a moment."""
        if quick.is_stop(text) and self._working:
            self.stop()
        elif self.settings.start_early and not self._question and not self._dictation:
            self._jobs.put(lambda: self._first_words(text, settled))

    def stop(self) -> None:
        busy = self._working or self._question is not None
        self._stop.set()
        self._paused.clear()
        self._forget_jobs()
        with self._wake:
            self._wake.notify_all()
        self.events.emit("clear")
        self.events.emit("hush")
        self._labels = {}
        self.events.emit("numbers", items=[])
        if not busy:
            self._stop.clear()
        self._say("stopped", "good")

    def take_over(self) -> None:
        """The person has grabbed the mouse."""
        if self._working and self.settings.pause_on_mouse and not self._question and not self._paused.is_set():
            self._paused.set()
            self.events.emit("state", name="paused")
            self._say("paused", "question")

    def resume(self) -> None:
        if self._paused.is_set():
            self._paused.clear()
            with self._wake:
                self._wake.notify_all()
            self.events.emit("state", name="working")
            self._say("resumed", "good")

    def answer(self, value: str) -> None:
        """The person's reply to a question: "yes", "no", a number or a name."""
        with self._wake:
            if self._question and self._question.answer is None:  # the first answer counts
                self._question.answer = value
                self._wake.notify_all()

    def clicked(self, x: int, y: int) -> None:
        with self._wake:
            self._clicks.append((x, y))
            self._wake.notify_all()

    def run_actions(self, actions: list[Action], said: str) -> None:
        """Run steps chosen in the interface, for example by a button."""
        self._jobs.put(lambda: self._run(actions, said, self.settings.language_for(self.settings.language)))

    def undo_entry(self, number: int) -> None:
        self._jobs.put(lambda: self._undo_one(number))

    def wait_until_idle(self, timeout: float = 30.0) -> bool:
        """For tests and scripts: True once everything submitted so far is done."""
        done = threading.Event()
        self._jobs.put(done.set)
        return done.wait(timeout)

    def close(self) -> None:
        self.reminders.close()
        self._stop.set()
        self._forget_jobs()
        self._jobs.put(None)
        with self._wake:
            self._wake.notify_all()

    @property
    def is_waiting(self) -> str:
        """The kind of answer being waited for, or an empty string."""
        return self._question.kind if self._question else ""

    # --- The worker -----------------------------------------------------------------------

    def _forget_jobs(self) -> None:
        try:
            while True:
                self._jobs.get_nowait()
        except queue.Empty:
            pass

    def _work(self) -> None:
        while (job := self._jobs.get()) is not None:
            self._stop.clear()
            try:
                self._attempt(job)
            except Exception:  # whatever happens, the next request must still be heard
                log.exception("the engine had a problem")

    def _attempt(self, job: Callable[[], None]) -> None:
        try:
            job()
        except Cancelled:
            pass
        except Exception:
            log.exception("a request failed")
            self._say("failed", "problem")
        finally:
            self._set_working(False)

    def _set_working(self, on: bool) -> None:
        if on == self._working:
            return
        self._working = on
        if self.watcher:
            self.watcher.watch_pointer = on
        self.events.emit("state", name="working" if on else "idle")

    def pause_for(self, seconds: float) -> None:
        """Wait, but give way at once to stop, and hold while paused."""
        end = time.monotonic() + seconds
        with self._wake:
            while True:
                if self._stop.is_set():
                    raise Cancelled
                left = end - time.monotonic()
                if self._paused.is_set():
                    self._wake.wait(0.2)
                    end = max(end, time.monotonic())
                elif left <= 0:
                    return
                else:
                    self._wake.wait(min(left, 0.2))

    # --- Talking to the person ----------------------------------------------------------------

    def _say(self, key: str, tone: str = "good", /, **details: Any) -> None:
        self.events.emit("say", text=reply(key, self.language, **details), language=self.language, tone=tone)

    def tell(self, text: str, tone: str = "answer") -> None:
        self.events.emit("say", text=text, language=self.language, tone=tone)

    def ask(self, text: str, kind: str = "yes_no", options: list[str] | None = None, timeout: float = _ANSWER_TIME) -> str | None:
        """Ask and wait. None when there was no answer in time."""
        question = _Question(kind)
        with self._wake:
            self._question = question
        self.events.emit("state", name="asking")
        self.events.emit("ask", text=text, wants=kind, options=options or [], language=self.language)
        end = time.monotonic() + timeout
        try:
            with self._wake:
                while question.answer is None:
                    if self._stop.is_set():
                        raise Cancelled
                    left = end - time.monotonic()
                    if left <= 0:
                        return None
                    self._wake.wait(min(left, 0.5))
            return question.answer
        finally:
            self._question = None
            self.events.emit("asked")
            self.events.emit("state", name="working" if self._working else "idle")

    def _answer_with(self, text: str, sure: float | None = None) -> bool:
        """Use a sentence as the answer to the open question. False if it is a new request."""
        question = self._question
        if question is None or question.answer is not None:
            return False
        if question.kind == "name":
            self.answer("" if quick.is_no(text) else text)
            return True
        if quick.is_no(text):
            self.answer("no") if question.kind != "lesson" else self.stop()
            return True
        if question.kind == "yes_no" and quick.is_yes(text):
            if sure is not None and not (sure >= _CLEARLY and quick.is_clear_yes(text)):
                # Somebody else in the room, or a film, may have said it.
                self._say("say_yes_clearly", "question")
                return True
            self.answer("yes")
            return True
        if question.kind == "choice":
            words = [t for t in tokenize(text)[1] if not t.is_break]
            number = parse_number(words[-1:], self.language) if words else None
            if number is not None:
                self.answer(str(number))
                return True
        if question.kind == "lesson":
            if quick.is_do_it_for_me(text):
                self.answer("do")
                return True
            if quick.is_next(text) or quick.is_yes(text) or quick.is_continue(text):
                self.answer("next")
                return True
            return True  # stay in the lesson rather than run something by accident
        # Something else entirely: drop the question and do that instead.
        self.answer("no")
        return False

    # --- From a sentence to steps ------------------------------------------------------------------

    def _sentence(self, text: str) -> None:
        early, self._early = self._early, None
        if self._dictation and self._dictate(text):
            return
        parsed = parse(text, self.settings.language)
        self.language = language = self.settings.language_for(parsed.language)

        if routine := self.routines.exact(text):
            self._run([Action("run_routine", {"name": routine.name})], text, language)
            return
        if self._labels and (number := self._bare_number(text)) is not None:
            self._run([Action("click", {"target": f"[{number}]"})], text, language)
            return
        if early:
            done = self._keep_or_take_back(early, parsed)
            if parsed.understood:
                rest = [a for clause in parsed.clauses[done:] for a in clause.actions]
                self._run(rest, text, language, request=early.request, before=done)
                return
        if parsed.understood:
            self._run(parsed.actions, text, language)
            return
        if answer := chat.small_talk(text):
            self.events.emit("request", text=text, language=language)
            self._say(answer, "answer")
            return
        if self.brain and self.brain.available:
            self._think(text, language, early)
            return
        if not parsed.clauses and chat.is_question(text):
            if self._run([Action("web_search", {"query": text.strip(" ?")})], text, language, quiet=True):
                self._say("searched_instead", "answer")
            return
        # Without AI, do the part that is clear only if it is harmless on its own.
        # "close it but save first" must not turn into "close it".
        if parsed.clauses and all(a.spec.early for a in parsed.actions):
            self._run(parsed.actions, text, language)
            self._say("needs_ai", "problem", text=parsed.rest)
        else:
            self._say("needs_ai" if len(text.split()) > 2 else "not_understood", "problem", text=text)

    def _bare_number(self, text: str) -> int | None:
        words = [t for t in tokenize(text)[1] if not t.is_break]
        return parse_number(words, self.language) if len(words) <= 3 else None

    def _dictate(self, text: str) -> bool:
        """In dictation everything is typed, apart from a few commands about the text."""
        parsed = parse(text, self.settings.language)
        names = [c.rule.name for c in parsed.clauses]
        if parsed.understood and len(names) == 1 and names[0] in (
                "dictation_off", "undo", "new_line", "select_all", "clear_text", "press_keys"):
            return False
        self._run([Action("type_text", {"text": text.rstrip() + " "})], text, self.language)
        return True

    def _think(self, text: str, language: str, early: _Early | None) -> None:
        assert self.brain is not None
        self._begin(text, language, AI, early.request if early else None)
        self.events.emit("request", text=text, language=language)
        self.events.emit("steps", items=[])
        try:
            self.brain.carry_out(text, language, self)
        except Problem as exc:
            self._say(exc.key, "problem", **exc.details)

    def done_so_far(self) -> list[str]:
        """Steps already taken for this request, before the AI was asked."""
        return [e.text for e in self.history.entries if e.request == self._request and e.status == DONE]

    # --- Starting before the sentence is finished ------------------------------------------------------

    def _first_words(self, text: str, settled: bool) -> None:
        """Do harmless steps as soon as they are certain, while the person keeps talking.

        A step is certain once more words follow it, or after a short silence.
        If the finished sentence turns out different, the step is taken back.
        """
        parsed = parse(text, self.settings.language)
        ready = parsed.clauses if settled and parsed.understood else parsed.clauses[:-1] if parsed.understood else parsed.clauses
        done = len(self._early.clauses) if self._early else 0
        for clause in ready[done:]:
            if not all(a.spec.early for a in clause.actions) or any(self._is_doubtful(a) for a in clause.actions):
                return
            if self._early is None:
                self._early = _Early(self.history.new_request())
            self.language = self.settings.language_for(parsed.language)
            before = len(self.history.entries)
            self._early.clauses.append(clause.actions)
            self._run(clause.actions, text, self.language, request=self._early.request, quiet=True)
            if self._early:
                self._early.entries.append(self.history.entries[before:])

    def _is_doubtful(self, action: Action) -> bool:
        return action.name == "open_app" and not self.desktop.app_exists(action["name"])

    def _keep_or_take_back(self, early: _Early, parsed: Parsed) -> int:
        """How many clauses of the final sentence are already done."""
        kept = 0
        for clause, actions in zip(parsed.clauses, early.clauses, strict=False):
            if clause.actions != actions:
                break
            kept += 1
        for entries in reversed(early.entries[kept:]):
            for entry in reversed(entries):
                self._take_back(entry)
        return kept

    # --- Carrying out steps ----------------------------------------------------------------------------------

    def _begin(self, said: str, language: str, origin: str, request: int | None = None) -> None:
        self._said, self._origin, self.language = said, origin, language
        self._typed, self._snapshot, self.picture = "", None, None
        self._allowed, self._agreed, self._secret = set(), False, False
        self._request = self.history.new_request() if request is None else request
        self._set_working(True)

    def _run(self, actions: list[Action], said: str, language: str, origin: str = PERSON, request: int | None = None,
             quiet: bool = False, before: int = 0) -> bool:
        """Run a list of steps. True when all of them worked."""
        self._begin(said, language, origin, request)
        if any(a.name == "type_text" and SECRET_BOX.search(str(a.get("target") or "")) for a in actions):
            self._said = HIDDEN  # the whole sentence would be stored with every one of its steps
        self.events.emit("request", text=said if self._said != HIDDEN else HIDDEN, language=language)
        self.events.emit("steps", items=[describe(a, language) for a in actions])
        if not any(a.name in ("repeat", "undo", "save_routine", "record_routine") for a in actions) and actions:
            self._last_plan = (said, actions)
        last: Outcome | None = None
        for index, action in enumerate(actions):
            outcome = self.perform(action, index)
            if outcome is None:
                return False
            last = outcome
            if index + 1 < len(actions):
                self.pause_for(0.06)
        if last and not quiet:
            self._say(last.message, "answer" if last.answer else "good", **last.details)
        return True

    def perform(self, action: Action, index: int = 0) -> Outcome | None:
        """Run one step, with every check, and write it down. None if it did not happen."""
        self.pause_for(0)
        self._agreed = self._secret = False
        self.events.emit("step", index=index, status="running", text=describe(action, self.language))
        try:
            outcome = self._own(action) or self._external(action, self.context())
        except Cancelled:
            self.events.emit("step", index=index, status="declined", text=describe(action, self.language))
            raise
        except Declined as exc:
            self._note(action, index, DECLINED, describe(action, self.language))
            self._say("declined" if exc.answered else "no_answer", "good")
            return None
        except Blocked as exc:
            reason = reply(exc.reason, self.language, **exc.details)
            self._note(action, index, FAILED if exc.try_again else DECLINED, reason)
            if not exc.try_again:
                self.tell(reason, "problem")
            return None
        except Problem as exc:
            self._note(action, index, FAILED, reply(exc.key, self.language, **exc.details))
            self._say(exc.key, "problem", **exc.details)
            return None
        except Exception:
            log.exception("step failed: %s", action.name)  # not its text, which may be private
            self._note(action, index, FAILED, reply("failed", self.language))
            self._say("failed", "problem")
            return None
        text = reply(outcome.message, self.language, **outcome.details)
        self.last_status, self.last_text = DONE, text
        if action.name not in ("run_routine", "repeat"):  # these have shown steps of their own
            self.events.emit("step", index=index, status="done", text=text)
        if action.name not in NOT_IN_ROUTINES:
            lasting = outcome.lasting or action
            if self._origin == AI:
                lasting = replace(lasting, by=AI)
            if outcome.private:
                self._said, self._last_plan = HIDDEN, None
            said = self._said
            self.history.add(self._request, said, lasting, text, self._origin, DONE, outcome.undo)
            self.events.emit("history")
            if self._recording is not None and not outcome.private:
                self._recording.append(lasting)
                self.events.emit("recording", on=True, count=len(self._recording))
            if action.name == "type_text" and not outcome.private:
                self._typed += action["text"]
        return outcome

    def context(self) -> Context:
        return Context(self.language, self._origin, self._said, self._check, self.pause_for, self._labels, self._snapshot,
                       self.picture)

    def _external(self, action: Action, context: Context) -> Outcome:
        """A step on the computer. When several things fit, ask which one is meant."""
        try:
            outcome = self.executor.run(action, context)
        except NeedsChoice as exc:
            control = self._choose(exc.choices)
            if action.name != "click":
                raise Problem("target_not_found", name=action.get("target", "")) from None
            outcome = self.executor.click_control(action, control, context)
        if self._labels and action.name in ("click", "press_keys", "scroll", "switch_to", "open_app", "close_window"):
            self._hide_numbers()  # the screen has changed, so the numbers are wrong now
        return outcome

    def _choose(self, choices: list[Control]) -> Control:
        numbered = dict(enumerate(choices, 1))
        self.events.emit("numbers", items=[(n, c.rect) for n, c in numbered.items()])
        try:
            names = [match.clean_name(c.name) for c in choices]
            answer = self.ask(reply("which_one", self.language, count=len(choices)), "choice", names)
        finally:
            self.events.emit("numbers", items=[])
        if answer is None:
            raise Declined(answered=False)
        chosen = numbered.get(int(answer)) if answer.isdigit() else None
        if chosen is None:
            raise Declined
        return chosen

    def _note(self, action: Action, index: int, status: str, text: str) -> None:
        if action.name == "type_text" and (self._secret or SECRET_BOX.search(str(action.get("target") or ""))):
            # A password that was not typed after all must not be written down either.
            action, self._said, self._last_plan = Action("type_text", {"text": HIDDEN}), HIDDEN, None
            text = describe(action, self.language) if status == DECLINED else text
        self.last_status, self.last_text = status, text
        self.events.emit("step", index=index, status=status, text=text)
        if action.name not in NOT_IN_ROUTINES:
            self.history.add(self._request, self._said, action, text, self._origin, status)
            self.events.emit("history")

    def _check(self, action: Action, control: Control | None) -> None:
        """Every step on the computer comes through here before it happens."""
        window = self.desktop.active_window()
        count = len(self.desktop.windows()) if action.get("name") == "all" else 0
        self._secret = self._secret or is_private(control)
        around: list[Control] | None = None

        def read_window() -> list[Control]:
            nonlocal around
            if around is None:
                around = self.desktop.snapshot(window).controls if window else []
            return around

        verdict = judge(action, Situation(self._origin, window, control, self._said, self._typed, count,
                                          describe(action, self.language), read_window, self._allowed), self.settings.careful)
        if verdict.risk is Risk.SAFE or (verdict.reason == "ask_every_step" and self._agreed):
            return
        log.info("guard: %s %s for %s", verdict.risk.name, verdict.reason, action.name)
        if verdict.risk is Risk.BLOCK:
            raise Blocked(verdict.reason, verdict.details, verdict.try_again)
        if control and control.rect.area:
            self.events.emit("ring", rect=control.rect, label="")
        details = dict(verdict.details)
        if seconds := details.get("seconds"):
            now = datetime.now()
            details["time"] = say_when(now + timedelta(seconds=seconds), now, self.language)
        answer = self.ask(reply(verdict.reason, self.language, **details))
        self.events.emit("clear")
        if answer != "yes":
            raise Declined(answered=answer is not None)
        self._agreed = True
        if verdict.remember:
            self._allowed.add(verdict.remember)
        if action.name in _ON_THE_SCREEN:
            self._make_sure_nothing_changed(action, window, control)

    def _make_sure_nothing_changed(self, action: Action, window: Window | None, control: Control | None) -> None:
        """The yes was for what was on the screen then. A dialog may have opened since."""
        now = self.desktop.active_window()
        if (now.handle if now else None) != (window.handle if window else None):
            raise Problem("changed_meanwhile")
        if control is None:
            return
        if action.name == "press_keys":
            focused = self.desktop.focused_control()
            if focused is None or (focused.role, focused.name) != (control.role, control.name):
                raise Problem("changed_meanwhile")
        elif self.desktop.still_there(control) is None:
            raise Problem("changed_meanwhile")

    @contextmanager
    def acting_for(self, origin: str) -> Iterator[None]:
        """Judge the steps inside as coming from somebody else than the person."""
        before, self._origin = self._origin, origin
        try:
            yield
        finally:
            self._origin = before

    # --- Steps about Ishara itself ---------------------------------------------------------------------------------

    def _own(self, action: Action) -> Outcome | None:
        method = getattr(self, f"_own_{action.name}", None)
        return method(action) if method else None

    def _own_undo(self, action: Action) -> Outcome:
        if action.get("scope") == "request":
            entries = self.history.last_request()
        else:
            entries = self.history.last_steps(action.get("count", 1))
        if not entries:
            # Ishara has done nothing, so the person means the program in front.
            if self.desktop.active_window() is None:
                raise Problem("nothing_to_undo")
            self.desktop.press_keys("ctrl+z")
            return Outcome("pressed", {"keys": "Ctrl + Z"})
        done = [entry for entry in reversed(entries) if self._take_back(entry)]
        if not done:
            raise Problem("cannot_undo", what=entries[-1].text)
        if len(done) == 1:
            return Outcome("undone", {"what": done[0].text})
        return Outcome("undone_many", {"count": len(done)})

    def _take_back(self, entry: Entry) -> bool:
        if not entry.can_undo:
            return False
        assert entry.undo is not None
        entry.undo()
        self.history.mark(entry, UNDONE)
        self.events.emit("history")
        return True

    def _undo_one(self, number: int) -> None:
        entry = self.history.by_id(number)
        self._begin("", self.settings.language_for(self.settings.language), PERSON)
        try:
            if entry is None or not self._take_back(entry):
                self._say("cannot_undo", "problem", what=entry.text if entry else "")
            else:
                self._say("undone", what=entry.text)
        except Problem as exc:
            self._say(exc.key, "problem", **exc.details)

    def _own_write_message(self, action: Action) -> Outcome | None:
        """Ask what to write when only the person was named. The rest is a step like any other."""
        if action["text"].strip():
            return None
        text = self.ask(reply("ask_message", self.language), "name", timeout=90)
        if not text:
            raise Declined(answered=text is not None)
        full = Action("write_message", {**action.params, "text": text})
        outcome = self._external(full, self.context())
        outcome.lasting = full
        return outcome

    # --- Reminders, which need no computer to be operated -----------------------------------------------------------

    def _own_remind(self, action: Action) -> Outcome:
        now, text = datetime.now(), action.get("text", "").strip()
        try:
            when = now + timedelta(seconds=action["seconds"]) if action.get("seconds") else next_time(action.get("at") or "", now)
        except (ValueError, OverflowError):
            raise Problem("bad_time") from None
        made = self.reminders.add(when.timestamp(), text)
        self.events.emit("reminders")
        return Outcome("reminder_set" if text else "timer_set", {"time": say_when(when, now, self.language), "text": text},
                       lambda: self.reminders.remove(made), answer=True)

    def _own_cancel_reminders(self, action: Action) -> Outcome:
        items = self.reminders.items
        if not items:
            return Outcome("reminders_none")
        self.reminders.remove(*items)
        return Outcome("reminders_cancelled", {"items": self._list(items)}, lambda: self.reminders.put_back(items))

    def _own_tell(self, action: Action) -> Outcome | None:
        if action["what"] != "reminders":
            return None
        items = self.reminders.items
        return Outcome("reminders_list", {"items": self._list(items)}, answer=True) if items else Outcome("reminders_none", answer=True)

    def _list(self, items: list[Reminder]) -> str:
        now = datetime.now()
        return "; ".join(" ".join(filter(None, (say_when(datetime.fromtimestamp(r.when), now, self.language), r.text))) for r in items[:8])

    def _on_due(self, reminder: Reminder, late: bool) -> None:
        """Comes on a thread of its own, at any moment, so it only announces."""
        language = self.settings.language_for(self.settings.language)
        key = "timer_due" if not reminder.text else "reminder_late" if late else "reminder_due"
        if late and not reminder.text:
            return  # a timer that ran out while the computer was off
        self.events.emit("reminder", text=reply(key, language, text=reminder.text), language=language)

    def _own_repeat(self, action: Action) -> Outcome:
        if self._last_plan is None:
            raise Problem("nothing_to_repeat")
        _, actions = self._last_plan
        outcome = None
        for index, step in enumerate(actions):
            outcome = self.perform(step, index)
            if outcome is None:
                raise Cancelled
        assert outcome is not None
        return outcome

    def _own_show_numbers(self, action: Action) -> Outcome:
        snapshot = self.desktop.snapshot()
        screen = snapshot.window.rect if snapshot.window else None
        shown = [c for c in snapshot.controls if match.usable(c) and c.enabled and c.rect.width > 6 and c.rect.height > 6
                 and c.role != "document" and (screen is None or c.rect.overlaps(screen))]
        seen: set[tuple[int, int]] = set()
        chosen = []
        for control in match.reading_order(shown):
            spot = (control.rect.center[0] // 8, control.rect.center[1] // 8)
            if spot not in seen:
                seen.add(spot)
                chosen.append(control)
        self._labels = dict(enumerate(chosen[:150], 1))
        self.events.emit("numbers", items=[(n, c.rect) for n, c in self._labels.items()])
        return Outcome("numbers_shown", answer=True)

    def _own_hide_numbers(self, action: Action) -> Outcome:
        self._hide_numbers()
        return Outcome("numbers_hidden")

    def _hide_numbers(self) -> None:
        self._labels = {}
        self.events.emit("numbers", items=[])

    def _own_teach(self, action: Action) -> Outcome:
        return self.teacher.teach(action["task"])

    def _own_save_routine(self, action: Action) -> Outcome:
        count = action.get("count")
        entries = self.history.last_steps(count) if count else self.history.last_request()
        steps = [e.action for e in entries if e.said != HIDDEN]
        if not steps:
            raise Problem("routine_nothing")
        return self._save_routine(action["name"], steps)

    def _save_routine(self, name: str, steps: list[Action]) -> Outcome:
        routine = self.routines.save(name, steps)
        self.events.emit("routines")
        return Outcome("routine_saved", {"name": routine.name, "count": len(routine.steps)}, answer=True)

    def _own_record_routine(self, action: Action) -> Outcome:
        if action["on"]:
            self._recording = []
            self.events.emit("recording", on=True, count=0)
            return Outcome("recording_on", answer=True)
        steps, self._recording = self._recording or [], None
        self.events.emit("recording", on=False, count=0)
        if not steps:
            raise Problem("routine_nothing")
        name = action.get("name") or self.ask(reply("recording_name", self.language, count=len(steps)), "name")
        if not name:
            raise Declined(answered=name is not None)
        return self._save_routine(name, steps)

    def _own_run_routine(self, action: Action) -> Outcome:
        routine = self.routines.find(action["name"])
        if routine is None:
            raise Problem("routine_not_found", name=action["name"])
        self._say("routine_running", name=routine.name)
        self.events.emit("steps", items=[describe(s, self.language) for s in routine.steps])
        for index, step in enumerate(routine.steps):
            with self.acting_for(AI if step.by == AI else ROUTINE):
                if self.perform(step, index) is None:
                    raise Cancelled
            self.pause_for(0.06)
        routine.times_run += 1
        self.routines.write()
        self.events.emit("routines")
        return Outcome("routine_done", {"name": routine.name})

    def _own_delete_routine(self, action: Action) -> Outcome:
        routine = self.routines.find(action["name"])
        if routine is None:
            raise Problem("routine_not_found", name=action["name"])
        self._check(Action("delete_routine", {"name": routine.name}), None)
        self.routines.remove(routine)
        self.events.emit("routines")
        return Outcome("routine_deleted", {"name": routine.name})

    def _own_show_panel(self, action: Action) -> Outcome:
        self.events.emit("page", name=action["page"])
        return Outcome("page_shown")

    def _own_set_language(self, action: Action) -> Outcome:
        self.language = self.settings.language = action["language"]
        if self.settings.reply_in != "same":
            self.settings.reply_in = action["language"]
        self.settings.save()
        self.events.emit("language", code=self.language)
        return Outcome("language_set", answer=True)

    def _own_dictation(self, action: Action) -> Outcome:
        self._dictation = action["on"]
        self.events.emit("dictation", on=self._dictation)
        return Outcome("dictation_on" if self._dictation else "dictation_off", answer=True)

    # --- For lessons and the AI ---------------------------------------------------------------------------------------

    def look(self) -> Snapshot:
        """Read the screen and remember it, so that [numbers] refer to it."""
        self._snapshot = self.desktop.snapshot()
        return self._snapshot

    def wait_for_click(self, seconds: float) -> tuple[int, int] | None:
        """The next place the person clicks. None after some seconds."""
        end = time.monotonic() + seconds
        with self._wake:
            while not self._clicks:
                if self._stop.is_set():
                    raise Cancelled
                left = end - time.monotonic()
                if left <= 0 or (self._question is not None and self._question.answer is not None):
                    return None
                self._wake.wait(min(left, 0.2))
            return self._clicks.pop(0)

    def forget_clicks(self) -> None:
        with self._wake:
            self._clicks.clear()

    def open_question(self, kind: str) -> _Question:
        """Let the person answer while something else is being waited for as well."""
        with self._wake:
            self._question = _Question(kind)
            return self._question

    def close_question(self) -> None:
        with self._wake:
            self._question = None
