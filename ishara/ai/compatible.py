"""The "chat completions" format that Groq, OpenRouter, LM Studio and many others share."""

from __future__ import annotations

import base64
import json
import re
import uuid
from typing import Any

from ..desktop.base import Picture
from . import web
from .base import AiProblem, Call, Chat, Provider, Reply, Result, Tool


class Compatible(Provider):
    def __init__(self, label: str, address: str, key: str, model: str, pictures: bool = True, extra: dict[str, Any] | None = None,
                 is_local: bool = False) -> None:
        self.label, self.address, self.model = label, address.rstrip("/"), model
        self.sees_pictures, self.is_local, self.extra = pictures, is_local, extra or {}
        self.headers = {"Authorization": f"Bearer {key}"} if key else {}

    def start(self, system: str, tools: list[Tool]) -> Chat:
        return _Chat(self, system, tools)


class _Chat(Chat):
    def __init__(self, provider: Compatible, system: str, tools: list[Tool]) -> None:
        self.provider = provider
        self.tools = [{"type": "function", "function": {"name": t.name, "description": t.help, "parameters": t.schema}} for t in tools]
        self.names = {t.name for t in tools}
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": system}]

    def say(self, text: str, picture: Picture | None = None) -> None:
        self.messages.append({"role": "user", "content": _content(text, picture)})

    def give(self, results: list[Result]) -> None:
        for r in results:
            self.messages.append({"role": "tool", "tool_call_id": r.call.id, "name": r.call.name,
                                  "content": f"Failed: {r.text}" if r.failed else r.text})
        for r in results:
            if r.picture:  # a tool answer may only hold text
                self.say("The picture of the screen:", r.picture)

    def reply(self) -> Reply:
        p = self.provider
        body = {"model": p.model, "messages": self.messages, "tools": self.tools, "max_tokens": 4000, **p.extra}
        for attempt in (1, 2):
            try:
                answer = web.post(f"{p.address}/chat/completions", p.headers, body, p.label, p.model)
                break
            except AiProblem as exc:
                # Groq reports a badly written tool call as an error. The next try is usually fine.
                if attempt == 2 or "tool" not in str(exc.details.get("text", "")).lower():
                    raise
        if error := answer.get("error"):
            text = error.get("message", "") if isinstance(error, dict) else str(error)
            raise AiProblem("ai_error", provider=p.label, text=text[:200])
        choice = (answer.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        usage = answer.get("usage") or {}
        reply = Reply(message.get("content") or "", tokens_in=usage.get("prompt_tokens", 0), tokens_out=usage.get("completion_tokens", 0))
        for call in message.get("tool_calls") or []:
            function = call.get("function", {})
            args, unreadable = web.read_arguments(function.get("arguments", ""))
            reply.calls.append(Call(call.get("id") or uuid.uuid4().hex, function.get("name", ""), args, unreadable))
        if not reply.calls and p.is_local and (found := call_in_text(reply.text, self.names)):
            # Small local models sometimes write the call as ordinary text.
            reply.calls, reply.text = [found], ""
            message = {"role": "assistant", "content": None, "tool_calls": [
                {"id": found.id, "type": "function", "function": {"name": found.name, "arguments": json.dumps(found.args)}}]}
        if choice.get("finish_reason") == "length" and not reply.calls:
            raise AiProblem("ai_error", provider=p.label, text="the answer was cut off")
        kept = {k: v for k, v in message.items() if k in ("role", "content", "tool_calls", "reasoning_details") and v is not None}
        self.messages.append({"role": "assistant", "content": message.get("content"), **kept})
        return reply


def call_in_text(text: str, names: set[str]) -> Call | None:
    """Read {"name": ..., "arguments": ...} when it is the whole answer.

    Inside a sentence it may be quoted from a web page, and then it is no request."""
    try:
        data = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip()))
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    name = data.get("name") or data.get("tool") or data.get("function")
    args = data.get("arguments", data.get("args", data.get("parameters", {})))
    return Call(uuid.uuid4().hex, name, args) if name in names and isinstance(args, dict) else None


def _content(text: str, picture: Picture | None) -> str | list[dict[str, Any]]:
    if not picture:
        return text
    data = base64.b64encode(picture.data).decode()
    return [{"type": "text", "text": text}, {"type": "image_url", "image_url": {"url": f"data:{picture.mime};base64,{data}"}}]
