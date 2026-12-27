"""Models that run on the person's own computer, through Ollama."""

from __future__ import annotations

import base64
import json
import uuid
from typing import Any

from ..desktop.base import Picture
from . import web
from .base import AiProblem, Call, Chat, Provider, Reply, Result, Tool
from .compatible import call_in_text

LABEL = "Ollama"
ADDRESS = "http://localhost:11434"


class Ollama(Provider):
    label = LABEL
    is_local = True

    def __init__(self, model: str, address: str = ADDRESS) -> None:
        self.model, self.address = model, (address or ADDRESS).rstrip("/")

        self._abilities: set[str] | None = None

    def abilities(self) -> set[str]:
        """What the model can do: "tools", "vision". Empty if Ollama does not say."""
        if self._abilities is None:
            answer = web.post(f"{self.address}/api/show", {}, {"model": self.model}, LABEL, self.model, timeout=10)
            self._abilities = set(answer.get("capabilities") or ())
        return self._abilities

    @property
    def sees_pictures(self) -> bool:  # type: ignore[override]
        return not self.abilities() or "vision" in self.abilities()

    def start(self, system: str, tools: list[Tool]) -> Chat:
        if self.abilities() and "tools" not in self.abilities():
            raise AiProblem("ai_no_tools", model=self.model)
        return _Chat(self, system, tools)

    def installed(self) -> list[str]:
        """Names of the models already downloaded."""
        return sorted(m["name"] for m in web.get(f"{self.address}/api/tags", {}, LABEL, 4).get("models", []))


class _Chat(Chat):
    def __init__(self, provider: Ollama, system: str, tools: list[Tool]) -> None:
        self.provider = provider
        self.tools = [{"type": "function", "function": {"name": t.name, "description": t.help, "parameters": t.schema}} for t in tools]
        self.names = {t.name for t in tools}
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": system}]

    def say(self, text: str, picture: Picture | None = None) -> None:
        message: dict[str, Any] = {"role": "user", "content": text}
        if picture:
            message["images"] = [base64.b64encode(picture.data).decode()]
        self.messages.append(message)

    def give(self, results: list[Result]) -> None:
        for r in results:
            self.messages.append({"role": "tool", "tool_name": r.call.name, "content": f"Failed: {r.text}" if r.failed else r.text})
        for r in results:
            if r.picture:
                self.say("The picture of the screen:", r.picture)

    def reply(self) -> Reply:
        p = self.provider
        answer = web.post(f"{p.address}/api/chat", {}, {
            "model": p.model, "messages": self.messages, "tools": self.tools, "stream": False, "think": False,
            "keep_alive": "15m",  # loading a model takes long, so keep it ready
            # The usual limit of 4096 would silently cut off the list of controls.
            "options": {"num_ctx": 12288, "temperature": 0},
        }, LABEL, p.model, timeout=240)
        message = answer.get("message") or {}
        reply = Reply(message.get("content") or "", tokens_in=answer.get("prompt_eval_count", 0), tokens_out=answer.get("eval_count", 0))
        for call in message.get("tool_calls") or []:
            function = call.get("function", {})
            args = function.get("arguments")
            if isinstance(args, str):
                args, unreadable = web.read_arguments(args)
            else:
                args, unreadable = (args, "") if isinstance(args, dict) else ({}, json.dumps(args)[:200])
            reply.calls.append(Call(uuid.uuid4().hex, function.get("name", ""), args, unreadable))
        if not reply.calls and (found := call_in_text(reply.text, self.names)):
            reply.calls, reply.text = [found], ""
            message = {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": found.name, "arguments": found.args}}]}
        self.messages.append({k: v for k, v in {"role": "assistant", "content": "", **message}.items() if k != "thinking"})
        return reply
