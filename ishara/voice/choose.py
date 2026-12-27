"""Deciding what was said, and in which language, from several guesses.

For every language there are two recognisers. One knows which commands to expect
and turns anything into a command. The other knows no commands and often gets
short ones wrong. Alone, neither can be trusted. When both hear nearly the same
thing, it is almost certainly right, and that is also what gives the language
away: Hindi heard by a Gujarati recogniser makes the two disagree.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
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
    clear: bool = False  # no other language comes near it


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
        if action.name == "say":
            worth -= 0.3  # rare, and "say the file" is far more often "save the file"
        name = action.get(_NAMED.get(action.name, ""))
        if name and name != "all" and not _is_known(str(name), here):
            worth -= 0.3
        if (free := action.get(_FREE.get(action.name, ""))) and len(str(free)) < 3:
            worth -= 0.3  # "search for a" has lost its end
    return max(0.1, worth)


def _is_free(text: str, language: str) -> bool:
    return any(action.name in _FREE for action in _read(text, language).actions)


# How much each sign counts. Fitted on recordings of computer voices saying 96
# commands and 42 ordinary sentences, and checked on phrases left out of the fitting.
_STRICT, _FREELY = -0.67, -1.2  # where each recogniser starts from
_KNOWN_NAME, _UNKNOWN_NAME, _QUICK = 0.54, 0.43, 0.68
_ALIKE, _LESS_LIKELY, _LENGTH, _OPEN_ENDED = 0.9, -1.2, -0.32, 0.55
_OWN_LANGUAGE = 0.12  # the language of the person's settings
_SAME_THING = 0.45  # how much worse it may be in their own language and still be taken as that
_SAME_NAME = 0.1  # the same between English and the others, which share only names such as "WhatsApp"

# After pressing the shortcut a command is what comes next, so anything above zero
# will do. While merely still listening, people may be talking to each other.
STILL_LISTENING = 0.6


def _near(one: Heard, other: Heard) -> bool:
    """The same sentence may have been said in either language."""
    allowed = _SAME_NAME if "en" in (one.language, other.language) else _SAME_THING
    return one.language != other.language and one.sure > other.sure - allowed


def _points(makes: float) -> float:
    return 0.0 if makes == 0 else _KNOWN_NAME if makes >= 0.95 else _QUICK if makes == 0.9 else _UNKNOWN_NAME


def candidates(guess: Guess, here: Sequence[str] = ()) -> list[Heard]:
    """Every reading that one language offers, each with how sure it is."""
    free = as_written(guess.free)
    length = len(free.split())
    found = []
    top = guess.strict[0][1] if guess.strict else 0.0
    for text, likelihood in guess.strict:
        if not (text := as_written(text)):
            continue
        makes = sense(text, guess.language, here)
        sure = (_STRICT + _points(makes) + _ALIKE * alike(text, free) + _LESS_LIKELY * min(top - likelihood, 40) / 40
                + _LENGTH * min(abs(len(text.split()) - length), 6) / 6)
        found.append(Heard(text, guess.language, makes > 0, sure, _is_free(text, guess.language)))
    if free:
        makes = sense(free, guess.language, here)
        open_ended = makes > 0 and _is_free(free, guess.language)
        nearest = max((alike(text, free) for text, _ in guess.strict[:3]), default=0.0)
        sure = _FREELY + _points(makes) + _ALIKE * nearest + (_OPEN_ENDED if open_ended else 0.0)
        found.append(Heard(free, guess.language, makes > 0, sure, open_ended))
    return found


def choose(guesses: Sequence[Guess], preferred: str = "", here: Sequence[str] = (), lately: str = "") -> Heard | None:
    """The likeliest sentence over all languages.

    preferred is the language of the person's settings, lately the one they last spoke."""
    found = [heard for guess in guesses for heard in candidates(guess, here) if heard.understood]
    best = max(found, key=lambda h: h.sure + (_OWN_LANGUAGE if h.language == preferred else 0.0), default=None)
    if best and best.sure > 0:
        # "Notepad kholo" is the same in Hindi and Gujarati. Then it was probably said in
        # the person's own language, and the answer should come in that one.
        wanted = _read(best.text, best.language).actions
        near = [h for h in found if _near(h, best)]
        for language in (preferred, lately):
            if best.language == language:
                break
            if wanted and (own := [h for h in near if h.language == language and _read(h.text, h.language).actions == wanted]):
                return max(own, key=lambda h: h.sure)
        return replace(best, clear=bool(wanted) and not near)
    # Not a command. Then the free recognisers know best what was said.
    plain = [g for g in guesses if g.free]
    if not plain:
        return None

    def likely(guess: Guess) -> float:
        agrees = max((alike(text, guess.free) for text, _ in guess.strict[:2]), default=0.0)
        return guess.confidence + 0.3 * agrees + (0.05 if guess.language == preferred else 0.0)

    guess = max(plain, key=likely)
    return Heard(as_written(guess.free), guess.language, False, min(-0.01, best.sure if best else -1.0))
