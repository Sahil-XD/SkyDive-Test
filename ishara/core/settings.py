"""The person's choices, and where Ishara keeps its files."""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, ClassVar

log = logging.getLogger(__name__)


def data_folder() -> Path:
    """Ishara's own folder. Set ISHARA_HOME to use another, for example in tests."""
    if chosen := os.environ.get("ISHARA_HOME"):
        folder = Path(chosen)
    elif sys.platform == "win32":
        folder = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Ishara"
    else:
        folder = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "ishara"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@dataclass
class Settings:
    language: str = "en"  # of the interface, and of replies when the request does not say
    reply_in: str = "same"  # same as the request, or always en, hi or gu
    speak: bool = True
    speed: str = "normal"  # slow, normal or fast
    careful: bool = False  # ask before every step
    pause_on_mouse: bool = True
    start_early: bool = True  # begin while the person is still speaking
    hotkey: str = "ctrl+alt+space"

    # Listening
    speech_engine: str = "offline"  # offline, gemini, groq, openai or sarvam
    listen_for: list[str] = field(default_factory=lambda: ["en", "hi", "gu"])
    microphone: str = ""  # empty for the Windows default
    hands_free: bool = False  # always listen, but only act after "computer"

    # AI. Empty means commands only, with nothing sent anywhere.
    ai_provider: str = ""
    ai_model: str = ""
    ai_address: str = ""  # for a server of one's own
    share_screen: str = "ask"  # ask, always or never

    keep_history_days: int = 30
    show_button: bool = True  # the dots on the desktop. The shortcut and the icon near the clock work without them
    show_in_recordings: bool = False  # otherwise screenshots and recordings leave Ishara out
    setup_done: bool = False

    _choices: ClassVar[dict[str, tuple[str, ...]]] = {"language": ("en", "hi", "gu"), "reply_in": ("same", "en", "hi", "gu"), "speed": ("slow", "normal", "fast"),
                "share_screen": ("ask", "always", "never"), "speech_engine": ("offline", "gemini", "groq", "openai", "sarvam")}

    @classmethod
    def load(cls, path: Path) -> Settings:
        """Read the file, ignoring anything in it that makes no sense."""
        settings = cls()
        settings._path = path  # type: ignore[attr-defined]
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return settings
        except (OSError, ValueError) as exc:
            log.warning("settings could not be read, using the defaults: %s", exc)
            return settings
        for item in fields(cls):
            value = stored.get(item.name) if isinstance(stored, dict) else None
            if value is not None and settings._fits(item.name, value):
                setattr(settings, item.name, value)
        return settings

    def _fits(self, name: str, value: Any) -> bool:
        current = getattr(self, name)
        if type(value) is not type(current):
            return False
        if name == "listen_for":
            return bool(value) and all(v in ("en", "hi", "gu") for v in value)
        return value in self._choices[name] if name in self._choices else True

    def save(self) -> None:
        path: Path | None = getattr(self, "_path", None)
        if path is None:
            return
        draft = path.with_suffix(".tmp")
        draft.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(draft, path)

    def language_for(self, spoken: str) -> str:
        return spoken if self.reply_in == "same" else self.reply_in
