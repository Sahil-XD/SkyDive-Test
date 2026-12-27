"""Named lists of steps that can be run again with one sentence."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from ..language.text import name_similarity, normalize
from .actions import Action

log = logging.getLogger(__name__)

# Steps about Ishara itself make no sense inside a routine, and a routine that
# could run routines might never end.
NOT_IN_ROUTINES = {"undo", "repeat", "save_routine", "record_routine", "run_routine", "delete_routine", "show_panel", "teach",
                   "set_language", "dictation", "show_numbers", "hide_numbers", "tell", "say"}


@dataclass
class Routine:
    name: str
    steps: list[Action] = field(default_factory=list)
    created: str = ""
    times_run: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "steps": [s.to_dict() for s in self.steps], "created": self.created,
                "times_run": self.times_run}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Routine:
        steps = [Action.from_dict(step) for step in data["steps"]]
        if any(step.name in NOT_IN_ROUTINES for step in steps):
            raise ValueError("a routine may not contain this step")
        name = str(data["name"]).strip()
        if not name or not steps:
            raise ValueError("a routine needs a name and at least one step")
        return cls(name, steps, str(data.get("created", "")), int(data.get("times_run", 0)))


class Routines:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.items: list[Routine] = []
        if path and path.exists():
            self._load()

    def find(self, name: str, loose: float = 0.8) -> Routine | None:
        best = max(self.items, key=lambda r: name_similarity(r.name, name), default=None)
        return best if best and name_similarity(best.name, name) >= loose else None

    def exact(self, name: str) -> Routine | None:
        wanted = normalize(name)
        return next((r for r in self.items if normalize(r.name) == wanted), None)

    def save(self, name: str, steps: list[Action]) -> Routine:
        routine = Routine(name.strip(), [s for s in steps if s.name not in NOT_IN_ROUTINES],
                          datetime.now().isoformat(timespec="seconds"))
        if existing := self.exact(name):
            self.items[self.items.index(existing)] = routine
        else:
            self.items.append(routine)
        self.write()
        return routine

    def remove(self, routine: Routine) -> None:
        self.items.remove(routine)
        self.write()

    def write(self) -> None:
        if not self.path:
            return
        # Write beside the file and swap, so a crash cannot leave half a file.
        draft = self.path.with_suffix(".tmp")
        draft.write_text(json.dumps([r.to_dict() for r in self.items], ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(draft, self.path)

    def _load(self) -> None:
        assert self.path is not None
        try:
            rows = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            log.warning("routines could not be read: %s", exc)
            # Keep the damaged file for repair instead of overwriting it.
            self.path.replace(self.path.with_suffix(".damaged.json"))
            return
        for row in rows if isinstance(rows, list) else []:
            try:
                self.items.append(Routine.from_dict(row))
            except (ValueError, KeyError, TypeError) as exc:
                log.warning("skipped a damaged routine: %s", exc)
