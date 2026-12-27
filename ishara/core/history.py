"""What Ishara did, in order, with a way back where there is one."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .actions import Action

log = logging.getLogger(__name__)

DONE, UNDONE, FAILED, DECLINED = "done", "undone", "failed", "declined"


@dataclass
class Entry:
    id: int
    request: int  # steps that came from one sentence share this number
    said: str
    action: Action  # written so that it can be run again later
    text: str  # what happened, in the person's language
    when: datetime
    origin: str
    status: str = DONE
    # Takes the step back. Lives only as long as the program runs, because it
    # may refer to an open window or a text box.
    undo: Callable[[], None] | None = None

    @property
    def can_undo(self) -> bool:
        return self.undo is not None and self.status == DONE


class History:
    def __init__(self, path: Path | None = None, keep_days: int = 30) -> None:
        self.path, self.keep_days = path, keep_days
        self.entries: list[Entry] = []
        self._next_id = 1
        self._next_request = 1
        if path and keep_days > 0:
            self._load()

    def new_request(self) -> int:
        self._next_request += 1
        return self._next_request - 1

    def add(self, request: int, said: str, action: Action, text: str, origin: str, status: str = DONE,
            undo: Callable[[], None] | None = None) -> Entry:
        entry = Entry(self._next_id, request, said, action, text, datetime.now(), origin, status, undo)
        self._next_id += 1
        self.entries.append(entry)
        self._append(entry)
        return entry

    def last_done(self) -> Entry | None:
        """The most recent step that is still in effect."""
        return next((e for e in reversed(self.entries) if e.status == DONE), None)

    def last_request(self) -> list[Entry]:
        """The steps of the most recent sentence that did something."""
        last = self.last_done()
        return [e for e in self.entries if e.request == last.request and e.status == DONE] if last else []

    def last_steps(self, count: int) -> list[Entry]:
        done = [e for e in self.entries if e.status == DONE]
        return done[-count:]

    def by_id(self, number: int) -> Entry | None:
        return next((e for e in self.entries if e.id == number), None)

    def mark(self, entry: Entry, status: str) -> None:
        entry.status = status
        self._append(entry)

    def clear(self) -> None:
        self.entries.clear()
        if self.path and self.path.exists():
            self.path.unlink()

    # On disk: one line per change, so nothing is lost if the computer loses power.

    def _append(self, entry: Entry) -> None:
        if not self.path or self.keep_days <= 0:
            return
        row = {"id": entry.id, "request": entry.request, "said": entry.said, **entry.action.to_dict(), "text": entry.text,
               "when": entry.when.isoformat(timespec="seconds"), "origin": entry.origin, "status": entry.status}
        try:
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError as exc:
            log.warning("history was not saved: %s", exc)

    def _load(self) -> None:
        assert self.path is not None
        if not self.path.exists():
            return
        oldest = datetime.now() - timedelta(days=self.keep_days)
        latest: dict[int, Entry] = {}
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            log.warning("history could not be read: %s", exc)
            return
        for line in lines:
            entry = _read_row(line)
            if entry and entry.when >= oldest:
                latest[entry.id] = entry
        self.entries = [latest[i] for i in sorted(latest)]
        self._next_id = max(latest, default=0) + 1
        self._next_request = max((e.request for e in self.entries), default=0) + 1
        self._rewrite()

    def _rewrite(self) -> None:
        """Drop outdated lines once per start."""
        assert self.path is not None
        kept, self.entries = self.entries, []
        try:
            self.path.unlink()
        except OSError:
            self.entries = kept
            return
        for entry in kept:
            self.entries.append(entry)
            self._append(entry)


def _read_row(line: str) -> Entry | None:
    try:
        row: dict[str, Any] = json.loads(line)
        return Entry(int(row["id"]), int(row["request"]), str(row["said"]), Action.from_dict(row), str(row["text"]),
                     datetime.fromisoformat(row["when"]), str(row["origin"]), str(row["status"]))
    except (ValueError, KeyError, TypeError):
        return None  # a damaged line loses one entry, not the whole history
