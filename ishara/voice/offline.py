"""Speech recognition on this computer, with Vosk. Nothing leaves it.

Every language the person speaks is listened for at once, so nobody has to say
beforehand which one comes next.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from collections.abc import Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .choose import Guess, Heard, choose
from .microphone import RATE
from .models import path_of
from .phrases import expected

log = logging.getLogger(__name__)

_GUESSES = 6


def _load(language: str) -> Any:
    import vosk

    vosk.SetLogLevel(-1)
    path = path_of(language)
    if str(path).isascii():
        return vosk.Model(str(path))
    # The library cannot open a path with letters beyond ASCII, but a bare folder name is fine.
    with _in_folder:
        before = Path.cwd()
        try:
            os.chdir(path.parent)
            return vosk.Model(path.name)
        finally:
            os.chdir(before)


_in_folder = threading.Lock()


class _Ear:
    """The two recognisers of one language."""

    def __init__(self, language: str) -> None:
        self.language = language
        self.model = _load(language)
        self.names: tuple[str, ...] = ()
        self.strict = self._strict(())
        self.free = self._recogniser(None)
        self.clear()

    def _recogniser(self, phrases: list[str] | None) -> Any:
        import vosk

        if phrases is None:
            made = vosk.KaldiRecognizer(self.model, RATE)
            made.SetWords(True)  # gives how sure it is of each word
        else:
            made = vosk.KaldiRecognizer(self.model, RATE, json.dumps([*phrases, "[unk]"], ensure_ascii=False))
            made.SetMaxAlternatives(_GUESSES)
        return made

    def _strict(self, names: tuple[str, ...]) -> Any:
        return self._recogniser(expected(self.language, names, lambda word: self.model.vosk_model_find_word(word) >= 0))

    def begin(self, names: tuple[str, ...]) -> None:
        if names != self.names:
            self.names, self.strict = names, self._strict(names)
        self.clear()

    def clear(self) -> None:
        self.strict.Reset()
        self.free.Reset()
        self._strict_done: list[list[tuple[str, float]]] = []
        self._free_done: list[tuple[str, float]] = []
        self._now = Guess(self.language, (), "")

    def feed(self, piece: bytes) -> Guess:
        # Each closes a stretch of speech by itself after a silence, so collect the stretches.
        if self.strict.AcceptWaveform(piece):
            self._strict_done.append(_alternatives(self.strict.Result()))
            strict = ""
        else:
            strict = json.loads(self.strict.PartialResult()).get("partial", "")
        if self.free.AcceptWaveform(piece):
            self._free_done.append(_with_confidence(self.free.Result()))
            free = ""
        else:
            free = json.loads(self.free.PartialResult()).get("partial", "")
        return self._guess([(_tidy(strict), 0.0)] if strict else [], (free, 0.0))

    def finish(self) -> Guess:
        self._strict_done.append(_alternatives(self.strict.FinalResult()))
        self._free_done.append(_with_confidence(self.free.FinalResult()))
        guess = self._guess([], ("", 0.0))
        self.clear()
        return guess

    def _guess(self, strict: list[tuple[str, float]], free: tuple[str, float]) -> Guess:
        stretches = [s for s in (*self._strict_done, strict) if s]
        if len(stretches) <= 1:
            texts = tuple(stretches[0]) if stretches else ()
        else:
            texts = ((" ".join(s[0][0] for s in stretches), 0.0),)
        heard = [f for f in (*self._free_done, free) if f[0]]
        letters = sum(len(text) for text, _ in heard)
        confidence = sum(sure * len(text) for text, sure in heard) / letters if letters else 0.0
        return Guess(self.language, texts, " ".join(text for text, _ in heard), confidence)


def _tidy(text: str) -> str:
    return " ".join(word for word in text.split() if word != "[unk]")


def _alternatives(result: str) -> list[tuple[str, float]]:
    found: dict[str, float] = {}
    for item in json.loads(result).get("alternatives", []):
        if text := _tidy(item.get("text", "")):
            found.setdefault(text, float(item.get("confidence", 0.0)))
    return list(found.items())


def _with_confidence(result: str) -> tuple[str, float]:
    data = json.loads(result)
    words = data.get("result", [])
    return data.get("text", ""), sum(w["conf"] for w in words) / len(words) if words else 0.0


class Offline:
    """Listens in several languages at the same time."""

    def __init__(self, languages: Sequence[str], preferred: str = "") -> None:
        self.preferred, self._lately = preferred, ""
        self._names: tuple[str, ...] = ()
        self._now: list[Guess] = []
        self._pool = ThreadPoolExecutor(max(1, len(languages)), "ishara-hearing")
        self._loading: list[Future[_Ear]] = [self._pool.submit(_Ear, language) for language in languages]

    @property
    def ready(self) -> bool:
        return all(future.done() for future in self._loading)

    def wait(self, timeout: float | None = None) -> None:
        for future in self._loading:
            future.result(timeout)

    @property
    def _ears(self) -> list[_Ear]:
        ears = []
        for future in self._loading:
            try:
                ears.append(future.result())
            except Exception:
                log.exception("a language could not be loaded")
        return ears

    def begin(self, names: Sequence[str] = ()) -> None:
        """Start on a new sentence. names are worth expecting, such as the buttons on the screen."""
        self._names, self._now = tuple(names), []
        self._each(lambda ear: ear.begin(self._names))

    def feed(self, piece: bytes) -> None:
        self._now = self._each(lambda ear: ear.feed(piece))

    def so_far(self) -> Heard | None:
        return choose(self._now, self.preferred, self._names, self._lately)

    def finish(self, meant: bool = True) -> Heard | None:
        self._now = []
        heard = choose(self._each(_Ear.finish), self.preferred, self._names, self._lately)
        if heard and heard.understood and heard.clear:
            self._lately = heard.language
        return heard

    def _each(self, act: Any) -> list[Any]:
        return list(self._pool.map(act, self._ears))

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
