"""Reading answers aloud with the voices that Windows has.

Windows has no Gujarati voice. Gujarati and Hindi share their alphabet letter for
letter, so Gujarati is read by the Hindi voice instead, with a Hindi accent.
"""

from __future__ import annotations

import logging
import queue
import re
import sys
import threading
from collections.abc import Callable
from typing import Any

from ..language.text import script_of, to_devanagari

log = logging.getLogger(__name__)

# Voices of older and of newer programs are listed in two places.
_LISTS = (r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices")
# Windows numbers its languages. Indian English first, then any other English.
_CODES = {"hi": ("439",), "gu": ("447",), "en": ("4009", "809", "409", "c09", "1009")}
_ASYNC, _REPLACE, _PLAIN = 1, 2, 16


class Speaker:
    """Speaks one thing at a time. Something new replaces what is being said."""

    def __init__(self, on_speaking: Callable[[bool], None] = lambda speaking: None) -> None:
        self.on_speaking = on_speaking
        self.languages: set[str] = set()  # that can be read aloud
        self._jobs: queue.Queue[tuple[str, str] | None] = queue.Queue()
        self._hush = threading.Event()
        self._ready = threading.Event()
        if sys.platform == "win32":
            threading.Thread(target=self._work, name="ishara-speaking", daemon=True).start()
        else:
            self._ready.set()

    def say(self, text: str, language: str) -> None:
        self._hush.set()  # stop whatever is being said
        self._jobs.put((text, language))

    def stop(self) -> None:
        self._hush.set()

    def close(self) -> None:
        self._hush.set()
        self._jobs.put(None)

    def wait_until_ready(self, timeout: float = 5.0) -> bool:
        return self._ready.wait(timeout)

    # The speaking thread ----------------------------------------------------------------------

    def _work(self) -> None:
        import comtypes
        import comtypes.client

        comtypes.CoInitialize()
        voices = self._find_voices()
        self.languages = set(voices) | ({"gu"} if "hi" in voices else set())
        self._ready.set()
        voice = None
        while (job := self._jobs.get()) is not None:
            if not self._jobs.empty():
                continue  # only the latest is still worth saying
            self._hush.clear()
            text, language = job
            try:
                voice = voice or comtypes.client.CreateObject("SAPI.SpVoice")
                self._speak(voice, voices, text, language)
            except (OSError, comtypes.COMError) as exc:
                # No loudspeaker, or a headset that has gone. Look again next time.
                log.warning("could not speak: %s", exc)
                voice = None

    def _speak(self, voice: Any, voices: dict[str, Any], text: str, language: str) -> None:
        if script_of(text) != "en":
            language = script_of(text)
        if language == "gu" and "gu" not in voices:
            text, language = to_devanagari(text), "hi"
        chosen = voices.get(language)
        if chosen is None:
            return
        voice.Voice = chosen
        voice.Rate = 1
        self.on_speaking(True)
        try:
            voice.Speak(speakable(text), _ASYNC | _REPLACE | _PLAIN)
            while not voice.WaitUntilDone(40):
                if self._hush.is_set():
                    voice.Speak("", _ASYNC | _REPLACE)
                    break
        finally:
            self.on_speaking(False)

    @staticmethod
    def _find_voices() -> dict[str, Any]:
        import comtypes
        import comtypes.client

        found: dict[str, tuple[int, Any]] = {}
        for place in _LISTS:
            try:
                category = comtypes.client.CreateObject("SAPI.SpObjectTokenCategory")
                category.SetId(place, False)
                tokens = category.EnumerateTokens()
                for i in range(tokens.Count):
                    token = tokens.Item(i)
                    codes = token.GetAttribute("Language").lower().split(";")
                    for language, wanted in _CODES.items():
                        rank = min((wanted.index(c.lstrip("0")) for c in codes if c.lstrip("0") in wanted), default=None)
                        if rank is not None and (language not in found or rank < found[language][0]):
                            found[language] = (rank, token)
            except (OSError, comtypes.COMError) as exc:
                log.info("voices in %s: %s", place, exc)
        return {language: token for language, (_, token) in found.items()}


def speakable(text: str) -> str:
    """Leave out what sounds odd when read: quote marks, long addresses and file endings."""
    text = re.sub(r"https?://(www\.)?([^\s/]+)\S*", r"\2", text)
    text = re.sub(r"[“”\"•*_`|]", " ", text)
    return " ".join(text.split())[:400]
