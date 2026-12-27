"""The keys for AI services. They are never written anywhere in readable form."""

from __future__ import annotations

import base64
import json
import logging
import os
import sys
from pathlib import Path

log = logging.getLogger(__name__)

# Keys that developers often have set already.
_ENVIRONMENT = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY",
                "openrouter": "OPENROUTER_API_KEY", "sarvam": "SARVAM_API_KEY"}


class Keys:
    """Kept encrypted by Windows. Elsewhere they last only until Ishara closes."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path if sys.platform == "win32" else None
        self._keys: dict[str, str] = {}
        if self._path and self._path.exists():
            try:
                stored = json.loads(self._path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                stored = {}
            for service, secret in stored.items() if isinstance(stored, dict) else ():
                try:
                    self._keys[service] = self._unlock(secret)
                except (OSError, ValueError):
                    log.warning("the key for %s belongs to another account and is ignored", service)

    def get(self, service: str) -> str:
        return self._keys.get(service) or os.environ.get(_ENVIRONMENT.get(service, ""), "")

    def set(self, service: str, key: str) -> None:
        if key:
            self._keys[service] = key
        else:
            self._keys.pop(service, None)
        if self._path:
            draft = self._path.with_suffix(".tmp")
            draft.write_text(json.dumps({name: self._lock(value) for name, value in self._keys.items()}), encoding="utf-8")
            os.replace(draft, self._path)

    @property
    def services(self) -> set[str]:
        return {service for service in (*_ENVIRONMENT, *self._keys) if self.get(service)}

    @staticmethod
    def _lock(key: str) -> str:
        from ..desktop.windows.secrets import protect

        return base64.b64encode(protect(key.encode())).decode()

    @staticmethod
    def _unlock(secret: str) -> str:
        from ..desktop.windows.secrets import unprotect

        return unprotect(base64.b64decode(secret)).decode()
