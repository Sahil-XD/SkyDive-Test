"""Timers, alarms and reminders. They live as long as Ishara runs, and are caught up on at the next start."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

log = logging.getLogger(__name__)

_TOO_OLD = 24 * 3600.0  # a reminder missed by more than a day only confuses


@dataclass(frozen=True)
class Reminder:
    id: int
    when: float  # seconds, as time.time() counts them
    text: str = ""  # empty for a timer or an alarm


class Reminders:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.on_due: Callable[[Reminder, bool], None] = lambda reminder, late: None
        self._items: list[Reminder] = []
        self._next_id = 1
        self._changed = threading.Condition()
        self._thread: threading.Thread | None = None
        self._closed = False
        self._load()

    @property
    def items(self) -> list[Reminder]:
        """What is still to come, soonest first."""
        with self._changed:
            return sorted(self._items, key=lambda r: r.when)

    def add(self, when: float, text: str = "") -> Reminder:
        with self._changed:
            made = Reminder(self._next_id, when, text)
            self._next_id += 1
            self._items.append(made)
            self._write()
            self._changed.notify_all()
        return made

    def put_back(self, reminders: list[Reminder]) -> None:
        with self._changed:
            self._items += [r for r in reminders if r not in self._items]
            self._write()
            self._changed.notify_all()

    def remove(self, *reminders: Reminder) -> None:
        with self._changed:
            self._items = [r for r in self._items if r not in reminders]
            self._write()
            self._changed.notify_all()

    def start(self) -> None:
        """Begin to watch the time. Not before somebody is there to be told."""
        if self._thread is None:
            self._thread = threading.Thread(target=self._watch, name="ishara-reminders", daemon=True)
            self._thread.start()

    def close(self) -> None:
        with self._changed:
            self._closed = True
            self._changed.notify_all()

    def _watch(self) -> None:
        begun = time.time()
        while True:
            with self._changed:
                if self._closed:
                    return
                now = time.time()
                due = sorted((r for r in self._items if r.when <= now), key=lambda r: r.when)
                if not due:
                    soonest = min((r.when for r in self._items), default=now + 3600)
                    # Not much longer than half a minute at a time, because the computer may sleep meanwhile.
                    self._changed.wait(max(0.02, min(30.0, soonest - now)))
                    continue
                self._items = [r for r in self._items if r not in due]
                self._write()
            for reminder in due:
                if now - reminder.when < _TOO_OLD:
                    try:
                        self.on_due(reminder, reminder.when < begun - 60)
                    except Exception:
                        log.exception("a reminder could not be shown")

    def _load(self) -> None:
        if self.path is None or not self.path.exists():
            return
        try:
            rows = json.loads(self.path.read_text(encoding="utf-8"))
            self._items = [Reminder(int(r["id"]), float(r["when"]), str(r.get("text", ""))) for r in rows]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            log.warning("reminders could not be read: %s", exc)
        self._next_id = max((r.id for r in self._items), default=0) + 1

    def _write(self) -> None:
        if self.path is None:
            return
        draft = self.path.with_suffix(".tmp")
        try:
            draft.write_text(json.dumps([asdict(r) for r in self._items], ensure_ascii=False), encoding="utf-8")
            os.replace(draft, self.path)
        except OSError as exc:
            log.warning("reminders were not saved: %s", exc)
