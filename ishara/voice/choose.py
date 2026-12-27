"""Deciding what was said, and in which language, from several guesses.

For every language there are two recognisers. One knows which commands to expect
and turns anything into a command. The other knows no commands and often gets
short ones wrong. Alone, neither can be trusted. When both hear nearly the same
thing, it is almost certainly right, and that is also what gives the language
away: Hindi heard by a Gujarati recogniser makes the two disagree.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import lru_cache

from ..language import labels, names, quick
from ..language.parser import Parsed, parse
from ..language.text import edit_similarity, name_similarity, normalize, roman
from .phrases import as_written


@dataclass(frozen=True)
class Guess:
    """What the two recognisers of one language made of it."""

    language: str
    strict: tuple[tuple[str, float], ...]  # (text, likelihood) of the one with expectations, best first
    free: str
    confidence: float = 0.0  # of the free one, 0 to 1


@dataclass(frozen=True)
class Heard:
    text: str
    language: str
    understood: bool  # a command that Ishara's rules know
    sure: float  # higher is surer. Below zero it is probably not a command at all
    free_text: bool = False  # it holds words to type or search for, which may go on


# In these, one part can be any words at all.
_FREE = {"type_text": "text", "web_search": "query", "create_folder": "name", "rename_file": "new_name", "save_routine": "name", "teach": "task"}
_NAMED = {"open": "name", "open_app": "name", "close_window": "name", "switch_to": "name", "window_state": "name", "click": "target",
          "open_file": "name", "open_folder": "name", "delete_file": "name", "move_file": "name", "run_routine": "name", "delete_routine": "name",
          "point_at": "target"}


def _plain(text: str) -> str:
    return "".join(roman(word) for word in normalize(text).split())


def alike(a: str, b: str) -> float:
    """How alike two transcripts sound, from 0 to 1, whatever the spelling."""
    a, b = _plain(a), _plain(b)
    return edit_similarity(a, b) if a and b else 0.0


def _is_known(name: str, here: Sequence[str]) -> bool:
    return bool(names.find_app(name) or names.find_site(name) or names.find_folder(name) or names.find_settings_page(name)
                or labels.translations(name) or any(name_similarity(name, other) >= 0.85 for other in here))


@lru_cache(maxsize=512)
def _read(text: str, language: str) -> Parsed:
    return parse(text, language)


def sense(text: str, language: str, here: Sequence[str] = ()) -> float:
    """From 0 to 1: how much sense a sentence makes as a command."""
    if not text:
        return 0.0
    if any(check(text) for check in (quick.is_stop, quick.is_yes, quick.is_no, quick.is_continue, quick.is_next)):
        return 0.9
    parsed = _read(text, language)
    if not parsed.understood:
        return 0.0
    worth = 1.0
    for action in parsed.actions:
        name = action.get(_NAMED.get(action.name, ""))
        if name and name != "all" and not _is_known(str(name), here):
            worth -= 0.3
        if (free := action.get(_FREE.get(action.name, ""))) and len(str(free)) < 3:
            worth -= 0.3  # "search for a" has lost its end
    return max(0.1, worth)


def _is_free(text: str, language: str) -> bool:
    return any(action.name in _FREE for action in _read(text, language).actions)


def candidates(guess: Guess, here: Sequence[str] = ()) -> list[tuple[float, Heard]]:
    free = as_written(guess.free)
    found = []
    top = guess.strict[0][1] if guess.strict else 0.0
    for text, likelihood in guess.strict:
        text = as_written(text)
        if not text:
            continue
        makes = sense(text, guess.language, here)
        score = makes + 0.9 * alike(text, free) - 0.03 * (top - likelihood) - 1.2
        found.append((score, Heard(text, guess.language, makes > 0, score, _is_free(text, guess.language))))
    if free:
        makes = sense(free, guess.language, here)
        nearest = max((alike(text, free) for text, _ in guess.strict[:3]), default=0.0)
        open_ended = _is_free(free, guess.language)
        score = makes + 0.9 * nearest + 0.3 * guess.confidence - 1.4 + (0.35 if open_ended and makes else 0)
        found.append((score, Heard(free, guess.language, makes > 0, score, open_ended)))
    return found


def choose(guesses: Sequence[Guess], preferred: str = "", here: Sequence[str] = ()) -> Heard | None:
    """The likeliest sentence over all languages. preferred breaks near ties."""
    found = [(score + (0.05 if heard.language == preferred else 0.0), heard) for guess in guesses for score, heard in candidates(guess, here)]
    if not found:
        return None
    best = max(found, key=lambda pair: (pair[1].understood, pair[0]))
    if best[1].understood and best[1].sure > 0:
        return best[1]
    # Not a command. Then the free recognisers know best what was said.
    plain = [g for g in guesses if g.free]
    if not plain:
        return None
    guess = max(plain, key=lambda g: g.confidence + 0.3 * max((alike(t, g.free) for t, _ in g.strict[:2]), default=0.0) + (0.05 if g.language == preferred else 0))
    return Heard(as_written(guess.free), guess.language, False, min(-0.01, best[1].sure), False)


Chooser = Callable[[Sequence[Guess]], Heard | None]
