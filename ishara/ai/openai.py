"""OpenAI, through its Responses API. Grok speaks the same format."""

from __future__ import annotations

import base64
from typing import Any

from ..desktop.base import Picture
from . import web
from .base import AiProblem, Call, Chat, Provider, Reply, Result, Tool

LABEL = "OpenAI"


class OpenAI(Provider):
    def __init__(self, key: str, model: str, address: str = "https://api.openai.com/v1", label: str = LABEL) -> None:
        self.model, self.address, self.label = model, address.rstrip("/"), label
        self.headers = {"Authorization": f"Bearer {key}"}

    def start(self, system: str, tools: list[Tool]) -> Chat:
        return _Chat(self, system, tools)


class _Chat(Chat):
    def __init__(self, provider: OpenAI, system: str, tools: list[Tool]) -> None:
        self.provider, self.system = provider, system
        self.tools = [{"type": "function", "name": t.name, "description": t.help, "parameters": t.schema, "strict": False}
                      for t in tools]
        self.items: list[dict[str, Any]] = []

    def say(self, text: str, picture: Picture | None = None) -> None:
        self.items.append({"role": "user", "content": _content(text, picture)})

    def give(self, results: list[Result]) -> None:
        for r in results:
            text = f"Failed: {r.text}" if r.failed else r.text
            self.items.append({"type": "function_call_output", "call_id": r.call.id, "output": _content(text, r.picture)})

    def reply(self) -> Reply:
        p = self.provider
        answer = web.post(f"{p.address}/responses", p.headers, {
            "model": p.model, "instructions": self.system, "input": self.items, "tools": self.tools,
            "store": False,  # keep nothing on their side
            "reasoning": {"effort": "low"}, "max_output_tokens": 8000,
        }, p.label, p.model)
        if answer.get("status") == "incomplete":
            raise AiProblem("ai_error", provider=p.label, text="the answer was cut off")
        if answer.get("error"):
            raise AiProblem("ai_error", provider=p.label, text=str(answer["error"].get("message", ""))[:200])
        output = answer.get("output", [])
        self.items += output  # including its reasoning, unchanged
        usage = answer.get("usage") or {}
        reply = Reply(tokens_in=usage.get("input_tokens", 0), tokens_out=usage.get("output_tokens", 0))
        for item in output:
            if item.get("type") == "function_call":
                args, unreadable = web.read_arguments(item.get("arguments", ""))
                reply.calls.append(Call(item["call_id"], item["name"], args, unreadable))
            elif item.get("type") == "message":
                for part in item.get("content", []):
                    if part.get("type") == "refusal":
                        raise AiProblem("ai_refused", provider=p.label)
                    reply.text += part.get("text", "")
        return reply


def _content(text: str, picture: Picture | None) -> list[dict[str, Any]]:
    content: list[dict[str, Any]] = [{"type": "input_text", "text": text}]
    if picture:
        data = base64.b64encode(picture.data).decode()
        content.append({"type": "input_image", "image_url": f"data:{picture.mime};base64,{data}", "detail": "high"})
    return content
