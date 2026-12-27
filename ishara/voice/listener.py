"""When to listen, and when a sentence is over.

    press the shortcut -> listening -> a sentence -> still listening for a while -> off

In hands-free mode the microphone stays open instead, and a sentence only counts
when it begins with "computer", or follows soon after one that did.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import deque
from collections.abc import Callable, Sequence
from typing import Protocol

from ..desktop.base import Problem
from ..language.text import normalize, roman
from .choose import STILL_LISTENING, Heard
from .microphone import PIECE, Microphone
from .silence import Voice

log = logging.getLogger(__name__)

PATIENCE = 8.0  # seconds to keep listening when nobody speaks
_LONGEST = 25.0  # seconds before a sentence is taken as it is
_LEAD = 0.5  # seconds of sound from before somebody was noticed to speak
_RETRIES, _RETRY_AFTER = 40, 3.0  # for a microphone that is away, as after the laptop has slept
_DEAD = 2.0  # seconds of perfect silence, which no working microphone gives

# How long a pause ends the sentence. Somebody who has said a whole command has
# probably finished. After "search for..." or "and..." more is coming.
_PAUSE_DONE, _PAUSE_USUAL, _PAUSE_FREE, _PAUSE_MORE = 0.5, 0.8, 1.0, 1.7
_SETTLED = 0.3  # a pause this long makes a harmless first step safe to begin

_MORE_COMES = {roman(word) for word in (
    "and", "then", "in", "on", "the", "to", "for", "a", "with", "called", "और", "फिर", "में", "पर", "को", "का", "की", "के", "नाम",
    "અને", "પછી", "માં", "પર", "ને", "નું", "ની", "નો", "નામ")}
_WAKE = {roman(word) for word in ("computer", "कंप्यूटर", "कम्प्यूटर", "કમ્પ્યુટર", "કોમ્પ્યુટર", "કમ્પ્યૂટર", "ishara", "इशारा", "ઇશારા", "ઈશારા", "ઇશારો")}
_CALLS = {"hey", "ok", "okay", "hello", "he", "ए", "हे", "अरे", "हेलो", "એ", "હે", "અરે", "હેલો"}


class Recogniser(Protocol):
    @property
    def ready(self) -> bool: ...
    def begin(self, names: Sequence[str] = ()) -> None: ...
    def feed(self, piece: bytes) -> None: ...
    def so_far(self) -> Heard | None: ...
    def finish(self, meant: bool = True) -> Heard | None: ...
    def close(self) -> None: ...


def without_wake_word(text: str) -> str | None:
    """What follows "computer". None if the sentence does not begin with it."""
    words = normalize(text).split()
    start = 1 if words and words[0] in _CALLS else 0
    if len(words) > start and roman(words[start]) in _WAKE:
        rest = re.split(r"\s+", text.strip(), maxsplit=start + 1)
        return rest[start + 1].lstrip(" ,.!") if len(rest) > start + 1 else ""
    return None


class Listener:
    """Owns the microphone. Its methods may be called from any thread."""

    def __init__(self, recogniser: Recogniser, *, microphone: Callable[[], Microphone] = Microphone,
                 names: Callable[[], Sequence[str]] = tuple) -> None:
        self.recogniser = recogniser
        self.microphone, self.names = microphone, names
        self.hands_free = False
        self.dictating = False
        # What happens is told through these. They are called on the listening thread.
        self.on_state: Callable[[bool], None] = lambda listening: None
        self.on_level: Callable[[float], None] = lambda level: None
        self.on_partial: Callable[[Heard, bool], None] = lambda heard, settled: None
        self.on_sentence: Callable[[Heard], None] = lambda heard: None
        self.on_ignored: Callable[[Heard], None] = lambda heard: None
        self.on_problem: Callable[[Problem], None] = lambda problem: None

        self._until = 0.0  # listen at least until then
        self._expecting = False  # the shortcut was pressed or a question asked, so the next words are for Ishara
        self._hushed_until = 0.0  # Ishara itself is speaking
        self._failures = 0
        self._wake = threading.Condition()
        self._closed = False
        self._thread = threading.Thread(target=self._run, name="ishara-listening", daemon=True)
        self._thread.start()

    # Called from any thread ------------------------------------------------------------------

    def listen(self, patience: float = PATIENCE) -> None:
        """Listen now, until nothing has been said for this long."""
        with self._wake:
            self._until, self._expecting = max(self._until, time.monotonic() + patience), True
            self._wake.notify_all()

    def keep_listening(self, patience: float = PATIENCE) -> None:
        """Go on for a while, in case something follows. Now only clear commands count."""
        with self._wake:
            self._until = max(self._until, time.monotonic() + patience)
            self._wake.notify_all()

    def stop(self) -> None:
        with self._wake:
            self._until = 0.0
            self._wake.notify_all()

    def set_hands_free(self, on: bool) -> None:
        with self._wake:
            self.hands_free = on
            self._wake.notify_all()

    def hush(self, speaking: bool) -> None:
        """Do not listen while Ishara is speaking, or it would hear itself."""
        self._hushed_until = float("inf") if speaking else time.monotonic() + 0.25

    def close(self) -> None:
        self._closed = True
        self.stop()
        self.recogniser.close()

    @property
    def listening(self) -> bool:
        return time.monotonic() < self._until

    # The listening thread ---------------------------------------------------------------------------

    def _wanted(self) -> bool:
        return self.listening or self.hands_free

    def _run(self) -> None:
        while not self._closed:
            with self._wake:
                while not self._closed and not self._wanted():
                    self._wake.wait()
            if self._closed:
                return
            try:
                self._session()
            except Problem as problem:
                if self.hands_free and not self.listening and self._failures < _RETRIES:
                    self._failures += 1
                    with self._wake:
                        self._wake.wait(_RETRY_AFTER)
                    continue
                self._give_up(problem)
            except Exception:
                log.exception("listening failed")
                self._give_up(Problem("no_microphone"))

    def _give_up(self, problem: Problem) -> None:
        self._until, self.hands_free = 0.0, False
        self.on_problem(problem)

    def _session(self) -> None:
        """From opening the microphone to closing it."""
        microphone = self.microphone()
        microphone.start()
        voice = Voice(PIECE)
        try:
            self.on_state(True)
            while self._wanted() and not self._closed:
                self._sentence(microphone, voice)
        finally:
            microphone.stop()
            self.on_state(False)

    def _sentence(self, microphone: Microphone, voice: Voice) -> None:
        """Listen to one sentence, or give up when none comes."""
        self.recogniser.begin(self.names())
        voice.start()
        said, since, settled = "", time.monotonic(), False
        silent = 0.0
        before: deque[bytes] = deque(maxlen=round(_LEAD / PIECE))  # so that the first sound of a word is not lost
        while self._wanted() and not self._closed:
            piece = microphone.read()
            if piece is None:
                raise Problem("no_microphone")
            silent = silent + PIECE if not any(piece) else 0.0
            if silent > _DEAD and voice.spoke == 0:
                raise Problem("microphone_silent")
            if time.monotonic() < self._hushed_until:
                if voice.spoke:
                    return  # whatever was being said, it is mixed with Ishara's own voice
                continue
            voice.feed(piece)
            self.on_level(voice.level)
            self._failures = 0
            before.append(piece)
            if not voice.spoke:
                continue  # recognising silence for hours would only warm the laptop
            while before:
                self.recogniser.feed(before.popleft())
            self._until = max(self._until, time.monotonic() + 1.0) if self.listening else self._until
            heard = self.recogniser.so_far()
            if heard and heard.text != said:
                said, since, settled = heard.text, time.monotonic(), False
                self._tell_partial(heard, False)
            elif heard and not settled and voice.quiet_for >= _SETTLED and time.monotonic() - since >= _SETTLED:
                settled = True
                self._tell_partial(heard, True)
            if (voice.quiet_for >= self._pause_after(heard) and not voice.stirring) or voice.waited > _LONGEST:
                self._finish(voice)
                return
            if heard is None and voice.quiet_for > 1.5:
                return  # a cough or a door, not words

    def _pause_after(self, heard: Heard | None) -> float:
        if heard is None:
            return 1.6
        words = normalize(heard.text).split()
        if words and roman(words[-1]) in _MORE_COMES and len(words) > 1:
            return _PAUSE_MORE
        if self.dictating or heard.free_text:
            return _PAUSE_FREE
        return _PAUSE_DONE if heard.understood and heard.sure > 0.4 else _PAUSE_USUAL

    def _tell_partial(self, heard: Heard, settled: bool) -> None:
        if self.listening:
            self.on_partial(heard, settled)
        elif (rest := without_wake_word(heard.text)) is not None:
            self.on_partial(Heard(rest, heard.language, heard.understood, heard.sure, heard.free_text), False)

    def _finish(self, voice: Voice) -> None:
        heard = self.recogniser.finish(self._expecting or self.dictating)
        if heard is None:
            return
        rest = without_wake_word(heard.text)
        if rest is None and not self.listening:
            return  # hands-free, and this was not meant for Ishara
        if rest is not None:
            self.listen()
            if not rest:
                return  # just "computer", and now it is listening
            heard = Heard(rest, heard.language, heard.understood, heard.sure, heard.free_text)
        elif not self._expecting and not self.dictating and not (heard.understood and heard.sure >= STILL_LISTENING):
            self.on_ignored(heard)  # probably said to somebody else
            return
        self._expecting = False
        self.on_sentence(heard)
        self.keep_listening()
