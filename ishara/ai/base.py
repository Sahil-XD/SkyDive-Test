"""What every AI provider has in common, whatever its format looks like."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..desktop.base import Picture, Problem


class AiProblem(Problem):
    """The provider could not answer. The key names a message for the person."""


@dataclass(frozen=True)
class Tool:
    """Something the model may ask for."""

    name: str
    help: str
    schema: dict[str, Any]  # JSON Schema of its arguments


@dataclass(frozen=True)
class Call:
    """The model asking for one tool."""

    id: str
    name: str
    args: dict[str, Any]
    unreadable: str = ""  # what came instead, when the arguments were not valid


@dataclass(frozen=True)
class Result:
    """What came of a call."""

    call: Call
    text: str
    failed: bool = False
    picture: Picture | None = None


@dataclass
class Reply:
    text: str = ""
    calls: list[Call] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0


class Chat(ABC):
    """One conversation. Each provider keeps it in its own format.

    History is only ever added to. Some models attach signed reasoning to their
    turns and refuse a conversation in which anything earlier was changed.
    """

    @abstractmethod
    def say(self, text: str, picture: Picture | None = None) -> None:
        """Add a message from the person or from Ishara."""

    @abstractmethod
    def give(self, results: list[Result]) -> None:
        """Answer the calls of the last reply. Every call needs an answer."""

    @abstractmethod
    def reply(self) -> Reply:
        """Send the conversation and wait for the model's turn."""


class Provider(ABC):
    label = ""
    sees_pictures = True
    is_local = False  # nothing leaves the computer

    @abstractmethod
    def start(self, system: str, tools: list[Tool]) -> Chat: ...
