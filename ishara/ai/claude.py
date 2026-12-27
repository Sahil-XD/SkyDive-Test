"""Claude, through Anthropic's own library."""

from __future__ import annotations

import base64
from typing import Any

import anthropic

from ..desktop.base import Picture
from .base import AiProblem, Call, Chat, Provider, Reply, Result, Tool

LABEL = "Claude"


class Claude(Provider):
    label = LABEL

    def __init__(self, key: str, model: str, address: str | None = None) -> None:
        self.model = model
        self.client = anthropic.Anthropic(api_key=key, base_url=address, timeout=90.0)

    def start(self, system: str, tools: list[Tool]) -> Chat:
        return _Chat(self, system, tools)


class _Chat(Chat):
    def __init__(self, provider: Claude, system: str, tools: list[Tool]) -> None:
        self.provider, self.system = provider, system
        self.tools = [{"name": t.name, "description": t.help, "input_schema": t.schema} for t in tools]
        self.messages: list[dict[str, Any]] = []

    def say(self, text: str, picture: Picture | None = None) -> None:
        self.messages.append({"role": "user", "content": _content(text, picture)})

    def give(self, results: list[Result]) -> None:
        self.messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": r.call.id, "content": _content(r.text, r.picture), "is_error": r.failed}
            for r in results]})

    def reply(self) -> Reply:
        model = self.provider.model
        # If a safety check declines a harmless request, let another model answer
        # it. Haiku has no such second model.
        fallback: dict[str, Any] = {} if "haiku" in model else {
            "betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        try:
            with self.provider.client.beta.messages.stream(
                model=model,
                max_tokens=16000,
                system=self.system,
                tools=self.tools,
                messages=self.messages,
                # Someone is watching and waiting, so think briefly.
                output_config={"effort": "low"},
                # Each turn repeats everything before it. Stored, that costs a tenth.
                cache_control={"type": "ephemeral"},
                **fallback,
            ) as stream:
                message = stream.get_final_message()
        except anthropic.APIError as exc:
            raise _explain(exc, model) from exc
        if message.stop_reason == "refusal":
            raise AiProblem("ai_refused", provider=LABEL)
        if message.stop_reason in ("max_tokens", "schema_enforcement_failed"):
            raise AiProblem("ai_error", provider=LABEL, text="the answer was cut off")
        self.messages.append({"role": "assistant", "content": message.content})
        usage = message.usage
        reply = Reply(tokens_in=usage.input_tokens + (usage.cache_read_input_tokens or 0) + (usage.cache_creation_input_tokens or 0),
                      tokens_out=usage.output_tokens)
        for block in message.content:
            if block.type == "text":
                reply.text += block.text
            elif block.type == "tool_use" and message.stop_reason == "tool_use":
                reply.calls.append(Call(block.id, block.name, block.input if isinstance(block.input, dict) else {}))
        return reply


def _content(text: str, picture: Picture | None) -> list[dict[str, Any]]:
    content: list[dict[str, Any]] = [{"type": "text", "text": text}]
    if picture:
        content.append({"type": "image", "source": {"type": "base64", "media_type": picture.mime,
                                                    "data": base64.standard_b64encode(picture.data).decode()}})
    return content


def _explain(exc: anthropic.APIError, model: str) -> AiProblem:
    message = str(getattr(exc, "message", exc))
    if isinstance(exc, anthropic.APIConnectionError):
        return AiProblem("ai_offline", provider=LABEL)
    if "credit balance" in message.lower():
        return AiProblem("ai_no_credit", provider=LABEL)
    if isinstance(exc, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return AiProblem("ai_bad_key", provider=LABEL)
    if isinstance(exc, anthropic.NotFoundError):
        return AiProblem("ai_no_model", provider=LABEL, model=model)
    if isinstance(exc, anthropic.RateLimitError) or getattr(exc, "status_code", 0) in (503, 529):
        response = getattr(exc, "response", None)
        wait = response.headers.get("retry-after", "") if response is not None else ""
        return AiProblem("ai_busy", provider=LABEL, seconds=int(wait) if wait.isdigit() else 20)
    return AiProblem("ai_error", provider=LABEL, text=message[:200])
