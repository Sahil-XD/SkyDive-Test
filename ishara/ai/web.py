"""Plain HTTPS requests, and turning failures into something a person understands."""

from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .base import AiProblem

_TIMEOUT = 90


def post(url: str, headers: dict[str, str], body: dict[str, Any], label: str, model: str = "", timeout: float = _TIMEOUT) -> Any:
    """Send JSON and return the JSON answer."""
    return send(url, {**headers, "Content-Type": "application/json"}, json.dumps(body).encode(), label, model, timeout)


def get(url: str, headers: dict[str, str], label: str, timeout: float = 15) -> Any:
    return send(url, headers, None, label, "", timeout)


class _StayHere(urllib.request.HTTPRedirectHandler):
    """A redirect would take the key along to another address."""

    def redirect_request(self, *_: Any, **__: Any) -> None:
        return None


_opener = urllib.request.build_opener(_StayHere)


def is_this_computer(address: str) -> bool:
    return (urllib.parse.urlsplit(address).hostname or "").lower() in ("localhost", "127.0.0.1", "::1")


def send(url: str, headers: dict[str, str], data: bytes | None, label: str, model: str = "", timeout: float = _TIMEOUT) -> Any:
    if not url.startswith("https://") and not is_this_computer(url):
        raise AiProblem("ai_not_private", provider=label)  # anybody on the same Wi-Fi could read the key and the screen
    request = urllib.request.Request(url, data, {"User-Agent": "Ishara", **headers})
    try:
        with _opener.open(request, timeout=timeout) as answer:
            return json.loads(answer.read())
    except urllib.error.HTTPError as exc:
        raise explain(exc.code, exc.read(), dict(exc.headers), label, model) from None
    except (urllib.error.URLError, TimeoutError, ssl.SSLError, ConnectionError, OSError) as exc:
        if isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError):
            raise AiProblem("ai_slow_local" if is_this_computer(url) else "ai_slow", provider=label) from exc
        raise AiProblem("ai_not_running" if is_this_computer(url) else "ai_offline", provider=label) from exc
    except ValueError as exc:
        raise AiProblem("ai_error", provider=label, text="the answer was not readable") from exc


def explain(status: int, body: bytes, headers: dict[str, str], label: str, model: str) -> AiProblem:
    """Each provider reports the same few problems in its own way."""
    message, code = _message(body)
    lower = f"{message} {code}".lower()
    if status in (401, 403) and "verif" in lower:
        return AiProblem("ai_error", provider=label, text=message[:200])
    if status in (401, 403) or any(sign in lower for sign in ("api_key_invalid", "api key not valid", "incorrect api key")):
        return AiProblem("ai_bad_key", provider=label)
    if status == 402 or any(sign in lower for sign in ("credit_balance", "insufficient_quota", "spend_limit", "credit balance",
                                                       "quota_exceeded", "payment_required")):
        return AiProblem("ai_no_credit", provider=label)
    if status in (429, 529, 503):
        return AiProblem("ai_busy", provider=label, seconds=_wait(headers))
    if status == 404 or ("model" in lower and any(sign in lower for sign in ("not found", "does not exist", "not_found", "decommissioned"))):
        return AiProblem("ai_no_model", provider=label, model=model)
    return AiProblem("ai_error", provider=label, text=(message or f"HTTP {status}")[:200])


def _message(body: bytes) -> tuple[str, str]:
    """Find the message, which may be in an object, inside a list, or plain text."""
    try:
        data = json.loads(body)
    except ValueError:
        return body.decode("utf-8", "replace").strip()[:300], ""
    if isinstance(data, list):
        data = data[0] if data else {}
    if not isinstance(data, dict):
        return str(data)[:300], ""
    error = data.get("error", data.get("detail", data))
    if isinstance(error, dict):
        reasons = " ".join(str(d.get("reason", "")) for d in error.get("details", []) if isinstance(d, dict))
        return str(error.get("message", "")), f"{error.get('code', '')} {error.get('type', '')} {reasons}"
    return str(error)[:300], ""


def _wait(headers: dict[str, str]) -> int:
    lower = {k.lower(): v for k, v in headers.items()}
    for name, scale in (("retry-after-ms", 0.001), ("retry-after", 1.0)):
        try:
            return max(1, round(float(lower[name]) * scale))
        except (KeyError, ValueError):
            continue
    return 20


def read_arguments(text: str) -> tuple[dict[str, Any], str]:
    """Arguments that arrive as JSON text. Returns them, or what could not be read."""
    try:
        args = json.loads(text or "{}")
    except ValueError:
        return {}, text[:200]
    return (args, "") if isinstance(args, dict) else ({}, text[:200])
