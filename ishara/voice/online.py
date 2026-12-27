"""Speech recognition by an online service, for sentences this computer is unsure about.

Commands are still recognised here first, which is faster and private. Only when
that gives nothing clear is the recording of that one sentence sent out, and only
if it was meant for Ishara: after the shortcut, a question, or the word "computer".
"""

from __future__ import annotations

import base64
import io
import logging
import uuid
import wave
from collections.abc import Callable, Sequence
from typing import Any

from ..ai.base import AiProblem
from ..ai.web import post, send
from ..language.text import script_of
from .choose import STILL_LISTENING, Heard, sense
from .microphone import RATE
from .offline import Offline

log = logging.getLogger(__name__)

_WAIT = 12.0  # seconds before giving up on the service
_NAMES = 40


def _wav(sound: bytes) -> bytes:
    file = io.BytesIO()
    with wave.open(file, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(sound)
    return file.getvalue()


def _form(fields: list[tuple[str, str]], sound: bytes) -> tuple[bytes, str]:
    """A form with a file, the way browsers send one."""
    edge = uuid.uuid4().hex
    parts = [f'--{edge}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode() for name, value in fields]
    parts.append(f'--{edge}\r\nContent-Disposition: form-data; name="file"; filename="speech.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode())
    return b"".join([*parts, _wav(sound), f"\r\n--{edge}--\r\n".encode()]), f"multipart/form-data; boundary={edge}"


def gemini(key: str, sound: bytes, languages: Sequence[str], names: Sequence[str], address: str = "https://generativelanguage.googleapis.com/v1beta") -> str:
    body = {"model": "gemini-transcribe-1", "store": False,
            "input": [{"type": "audio", "mime_type": "audio/wav", "data": base64.b64encode(_wav(sound)).decode()}],
            "generation_config": {"transcription_config": {"language_codes": [], "custom_vocabulary": list(names)}}}
    answer = post(f"{address}/interactions", {"x-goog-api-key": key}, body, "Gemini", "gemini-transcribe-1", _WAIT)
    return " ".join(part.get("text", "") for step in answer.get("steps", []) for part in step.get("content", []) or [] if part.get("text"))


def openai(key: str, sound: bytes, languages: Sequence[str], names: Sequence[str], address: str = "https://api.openai.com/v1") -> str:
    fields = [("model", "gpt-transcribe"), *(("languages[]", language) for language in languages), *(("keywords[]", name) for name in names)]
    data, kind = _form(fields, sound)
    return str(send(f"{address}/audio/transcriptions", {"Authorization": f"Bearer {key}", "Content-Type": kind}, data, "OpenAI", "gpt-transcribe", _WAIT)
               .get("text", ""))


def groq(key: str, sound: bytes, languages: Sequence[str], names: Sequence[str], address: str = "https://api.groq.com/openai/v1") -> str:
    fields = [("model", "whisper-large-v3"), ("temperature", "0"), ("prompt", ", ".join(names)[:600])]
    if len(languages) == 1:
        fields.append(("language", languages[0]))
    data, kind = _form(fields, sound)
    return str(send(f"{address}/audio/transcriptions", {"Authorization": f"Bearer {key}", "Content-Type": kind}, data, "Groq", "whisper-large-v3", _WAIT)
               .get("text", ""))


def sarvam(key: str, sound: bytes, languages: Sequence[str], names: Sequence[str], address: str = "https://api.sarvam.ai") -> str:
    fields = [("model", "saaras:v4"), ("mode", "codemix"), ("language_code", f"{languages[0]}-IN" if len(languages) == 1 else "unknown"),
              *(("keyterms", name[:64]) for name in names)]
    data, kind = _form(fields, sound)
    return str(send(f"{address}/speech-to-text", {"api-subscription-key": key, "Content-Type": kind}, data, "Sarvam", "saaras:v4", _WAIT)
               .get("transcript", ""))


SERVICES: dict[str, Callable[..., str]] = {"gemini": gemini, "openai": openai, "groq": groq, "sarvam": sarvam}


class Online:
    """An online service behind the recognisers on this computer, or alone if there are none."""

    def __init__(self, service: str, key: str, languages: Sequence[str], preferred: str = "", offline: Offline | None = None,
                 on_problem: Callable[[AiProblem], None] = lambda problem: None, address: str = "",
                 names: Callable[[], Sequence[str]] = tuple) -> None:
        self.service, self.key, self.languages, self.preferred = service, key, list(languages), preferred
        self.offline, self.on_problem, self.names = offline, on_problem, names
        self._extra: dict[str, Any] = {"address": address} if address else {}
        self._sound = bytearray()
        self._names: tuple[str, ...] = ()

    @property
    def ready(self) -> bool:
        return self.offline is None or self.offline.ready

    def begin(self, names: Sequence[str] = ()) -> None:
        self._names = tuple(names)
        self._sound.clear()
        if self.offline:
            self.offline.begin(names)

    def feed(self, piece: bytes) -> None:
        self._sound += piece
        if self.offline:
            self.offline.feed(piece)

    def so_far(self) -> Heard | None:
        # Without partial words, the text stays empty and only the pause decides.
        return self.offline.so_far() if self.offline else Heard("", self.preferred or self.languages[0], False, 0.0)

    def finish(self, meant: bool = True) -> Heard | None:
        from .listener import without_wake_word

        here = self.offline.finish() if self.offline else None
        if not meant and (here is None or without_wake_word(here.text) is None):
            return here  # people talking to each other
        if here and here.understood and here.sure >= STILL_LISTENING and not here.free_text:
            return here
        try:
            # The names of routines help the service. Those on the screen are nobody else's business.
            text = SERVICES[self.service](self.key, bytes(self._sound), self.languages, tuple(self.names())[:_NAMES], **self._extra).strip()
        except AiProblem as problem:
            self.on_problem(problem)
            return here
        if not text:
            return here
        language = script_of(text)
        if language == "en" and here and here.language != "en" and sense(text, here.language) > sense(text, "en"):
            language = here.language  # Hinglish, written in English letters
        makes = sense(text, language, self._names)
        return Heard(text, language, makes > 0, makes)

    def close(self) -> None:
        if self.offline:
            self.offline.close()
