"""Telling speech from silence by loudness, compared with the room."""

from __future__ import annotations

import math
from array import array
from collections import deque
from operator import mul, sub

_QUIETEST = 7.0  # even the quietest room and microphone are about this loud
_ABOVE_ROOM = 2.6  # speech is this many times louder than the background


class Voice:
    """Follows how loud it is. Feed it every piece of sound in turn."""

    def __init__(self, seconds_per_piece: float = 0.05) -> None:
        self.step = seconds_per_piece
        self.room = 0.0  # loudness of the background
        self.level = 0.0  # 0 to 1, for showing
        self.start()

    def start(self) -> None:
        """A new sentence. What was learned about the room is kept."""
        self.spoke = 0.0  # seconds of speech so far
        self.quiet_for = 0.0  # seconds since it stopped
        self.waited = 0.0  # seconds altogether
        self._recent: deque[bool] = deque(maxlen=4)

    @property
    def stirring(self) -> bool:
        """Something was heard just now. It may be the start of the next word."""
        return any(self._recent)

    def feed(self, piece: bytes) -> None:
        loud = _loudness(piece)
        # The background is the quietest it has been, creeping up in case the room
        # gets noisier. Pauses between words keep bringing it back down.
        self.room = loud if self.room == 0 else min(loud, self.room * 1.004 + 0.01)
        self.level = min(1.0, max(0.0, math.log10(max(loud, 1.0) / max(self.room * 1.4, _QUIETEST)) / 1.5))
        self._recent.append(loud > max(self.room * _ABOVE_ROOM, _QUIETEST * 1.8))
        self.waited += self.step
        # A click or a knock is short. Speech lasts.
        if self._recent[-1] and sum(self._recent) >= 2:
            self.spoke += self.step
            self.quiet_for = 0.0
        elif self.spoke:
            self.quiet_for += self.step


def _loudness(piece: bytes) -> float:
    """Loudness of the change from sample to sample, which leaves out the hum of
    fans and mains electricity."""
    samples = array("h", piece[: len(piece) // 2 * 2])
    if len(samples) < 2:
        return 0.0
    changes = list(map(sub, samples[1:], samples))
    return math.sqrt(sum(map(mul, changes, changes)) / len(changes))
