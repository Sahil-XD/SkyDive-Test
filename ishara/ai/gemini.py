"""Google Gemini, through its Interactions API."""

from __future__ import annotations

import base64
from typing import Any

from ..desktop.base import Picture
from . import web
from .base import AiProblem, Call, Chat, Provider, Reply, Result, Tool

LABEL = "Gemini"
ADDRESS = "https://generativelanguage.googleapis.com/v1beta"


class Gemini(Provider):
    label = LABEL

    def __init__(self, key: str, model: str, address: str = ADDRESS) -> None:
        self.model, self.address = model, address.rstrip("/")
        self.headers = {"x-goog-api-key": key}

    def start(self, system: str, tools: list[Tool]) -> Chat:
        return _Chat(self, system, tools)


class _Chat(Chat):
    def __init__(self, provider: Gemini, system: str, tools: list[Tool]) -> None:
        self.provider, self.system = provider, system
        self.tools = [{"type": "function", "name": t.name, "description": t.help, "parameters": _plain(t.schema)} for t in tools]
        self.steps: list[dict[str, Any]] = []

    def say(self, text: str, picture: Picture | None = None) -> None:
        self.steps.append({"type": "user_input", "content": _content(text, picture)})

    def give(self, results: list[Result]) -> None:
        for r in results:
            text = f"Failed: {r.text}" if r.failed else r.text
            self.steps.append({"type": "function_result", "name": r.call.name, "call_id": r.call.id,
                               "result": _content(text, r.picture)})

    def reply(self) -> Reply:
        p = self.provider
        body = {"model": p.model, "store": False, "stream": False, "system_instruction": self.system, "input": self.steps,
                "tools": self.tools, "generation_config": {"thinking_level": "low", "tool_choice": "auto"}}
        for attempt in (1, 2):
            try:
                answer = web.post(f"{p.address}/interactions", p.headers, body, LABEL, p.model)
                break
            except AiProblem as exc:
                if attempt == 2 or "malformed" not in str(exc.details.get("text", "")).lower():
                    raise
        steps = answer.get("steps", [])
        self.steps += steps  # thoughts carry a signature and must go back as they came
        usage = answer.get("usage") or {}
        reply = Reply(tokens_in=usage.get("total_input_tokens", usage.get("input_tokens", 0)) or 0,
                      tokens_out=usage.get("total_output_tokens", usage.get("output_tokens", 0)) or 0)
        for step in steps:
            if step.get("type") == "function_call":
                args = step.get("arguments")
                if isinstance(args, str):
                    args, unreadable = web.read_arguments(args)
                else:
                    args, unreadable = (args, "") if isinstance(args, dict) else ({}, str(args)[:200])
                reply.calls.append(Call(str(step.get("id", step["name"])), step["name"], args, unreadable))
            elif step.get("type") in ("model_output", "message", "text"):
                reply.text += "".join(part.get("text", "") for part in step.get("content", []) if part.get("type") == "text")
        if not reply.calls and not reply.text and answer.get("status") in ("failed", "blocked", "cancelled"):
            raise AiProblem("ai_refused", provider=LABEL)
        return reply


def _plain(schema: Any) -> Any:
    """Gemini accepts a smaller vocabulary of JSON Schema."""
    if isinstance(schema, dict):
        return {k: _plain(v) for k, v in schema.items() if k != "additionalProperties"}
    return [_plain(v) for v in schema] if isinstance(schema, list) else schema


def _content(text: str, picture: Picture | None) -> list[dict[str, Any]]:
    content: list[dict[str, Any]] = [{"type": "text", "text": text}]
    if picture:
        content.append({"type": "image", "mime_type": picture.mime, "data": base64.b64encode(picture.data).decode(),
                        "resolution": "high"})
    return content
