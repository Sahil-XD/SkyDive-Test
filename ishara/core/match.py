"""Find the control someone means: "save", "the second link", "सेव बटन"."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..desktop.base import Control, Snapshot
from ..language.labels import translations
from ..language.numbers import parse_ordinal
from ..language.text import name_similarity, normalize, tokenize

# What people call kinds of controls, and the roles that fit.
_KINDS: list[tuple[str, tuple[str, ...]]] = [
    ("button btn बटन બટન key", ("button", "split button", "checkbox", "menu item", "radio button", "link", "tab")),
    ("link links लिंक લિંક", ("link",)),
    ("menu मेनू मेन्यू મેનુ મેનૂ", ("menu item", "menu", "dropdown", "button", "split button")),
    ("tab टैब ટેબ", ("tab",)),
    ("checkbox tickbox tick चेकबॉक्स ચેકબોક્સ", ("checkbox",)),
    ("box field bar textbox input area बॉक्स फील्ड બોક્સ ફીલ્ડ", ("text box", "dropdown", "document", "checkbox")),
    ("dropdown combobox ड्रॉपडाउन ડ્રોપડાઉન", ("dropdown",)),
    ("switch toggle स्विच સ્વિચ", ("checkbox", "button")),
    ("slider स्लाइडर સ્લાઇડર", ("slider",)),
    ("icon image picture photo आइकन फोटो આઇકન ફોટો", ("button", "image", "list item", "link", "menu item")),
    ("option विकल्प વિકલ્પ", ("menu item", "radio button", "list item", "checkbox", "button", "tab")),
    ("item file folder row entry फाइल फोल्डर ફાઇલ ફોલ્ડર", ("list item", "row", "tree item", "menu item")),
    ("result results video article रिजल्ट परिणाम वीडियो પરિણામ રિઝલ્ટ વિડિયો", ("link", "list item", "row")),
]
_KIND_OF = {word: roles for words, roles in _KINDS for word in words.split()}

# Describing words that help a person but do not appear in names.
_LOOKS = set(["blue", "red", "green", "yellow", "white", "black", "orange", "grey", "gray", "big", "small", "little", "large", "the", "a", "an", "on", "in", "at", "of", "this", "that", "नीला", "लाल", "हरा", "पीला", "बड़ा", "छोटा", "वाला", "वाली", "वाले", "લાલ", "વાદળી", "લીલું", "પીળું", "મોટું", "નાનું", "વાળું", "વાળો", "wala", "wali", "wale"])
_PLACES = {
    "top": (0, -1), "upper": (0, -1), "ऊपर": (0, -1), "ઉપર": (0, -1), "upar": (0, -1),
    "bottom": (0, 1), "lower": (0, 1), "नीचे": (0, 1), "નીચે": (0, 1), "neeche": (0, 1), "niche": (0, 1),
    "left": (-1, 0), "बाएं": (-1, 0), "ડાબી": (-1, 0), "ડાબે": (-1, 0),
    "right": (1, 0), "दाएं": (1, 0), "જમણી": (1, 0), "જમણે": (1, 0),
}

USABLE = {"button", "checkbox", "dropdown", "text box", "link", "list item", "menu item", "radio button", "slider",
          "spinner", "tab", "tree item", "split button", "row", "document", "column header"}
_GOOD, _CLEAR_LEAD = 0.72, 0.045


@dataclass
class Wanted:
    """A spoken description, taken apart."""

    names: list[str]  # the name and its translations; empty for "the second link"
    roles: tuple[str, ...] = ()
    ordinal: int | None = None
    places: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class Found:
    control: Control | None = None
    # More than one fits equally well, so the person should choose.
    choices: list[Control] = field(default_factory=list)
    # Names that come close, for "did you mean" when nothing fits.
    similar: list[str] = field(default_factory=list)


def understand(phrase: str, ordinal: int | None = None) -> Wanted:
    plain = normalize(phrase)
    names = translations(plain)
    if len(names) > 1:  # a known label such as "select all" or "ठीक है"
        return Wanted(names, ordinal=ordinal)
    words, roles, places = [], (), []
    tokens = [t for t in tokenize(phrase)[1] if not t.is_break]
    # Only the last such word says what kind it is: in "file menu", File is a name.
    kind_at = max((i for i, t in enumerate(tokens) if t.text in _KIND_OF), default=-1)
    for at, token in enumerate(tokens):
        number = parse_ordinal(token)
        if number is not None and ordinal is None:
            ordinal = number
        elif at == kind_at:
            roles = _KIND_OF[token.text]
        elif token.text in _PLACES:
            places.append(_PLACES[token.text])
        elif token.text not in _LOOKS:
            words.append(token.text)
    core = " ".join(words)
    names = translations(core) if core else []
    if plain and plain != core:
        names.append(plain)  # it may really be called "Left panel" or "Tab color"
    if not core and not roles and places:
        return Wanted([plain], ordinal=ordinal)
    if not core and roles and ordinal is None and not places:
        return Wanted([plain], roles)  # just "menu" or "button": treat as a name
    return Wanted(names if core else [], roles, ordinal, places)


_SHORTCUT = re.compile(r"\t.*$|\s*\(?(?:Ctrl|Alt|Shift|Win)\s?\+\s?\S+\)?$|…|\.\.\.$")


def clean_name(name: str) -> str:
    """A label as people say it: "&Save As...\tCtrl+S" is "Save As"."""
    return _SHORTCUT.sub("", name).replace("&", "").strip()


def usable(control: Control) -> bool:
    return control.role in USABLE or bool(control.can & {"press", "toggle", "select", "expand", "write"})


def _name_score(wanted: str, name: str) -> float:
    if not wanted or not name:
        return 0.0
    if wanted == name:
        return 1.0
    score = name_similarity(wanted, name)
    have, want = name.split(), wanted.split()
    if len(name) > 60:
        score *= 0.9
    if all(word in have for word in want):
        # "save" for "Save changes". The fewer extra words, the better.
        inside = 0.94 - 0.03 * min(8, len(have) - len(want))
        score = max(score, inside + (0.02 if have[: len(want)] == want else 0))
    elif all(any(h.startswith(word) and len(word) >= 3 for h in have) for word in want):
        score = max(score, 0.86 - 0.03 * min(4, len(have) - len(want)))  # "more info" for "More information"
    return score


def score(control: Control, wanted: Wanted) -> float:
    label = normalize(clean_name(control.name))
    if wanted.names:
        # What was actually said counts for more than a translation of it.
        best = max(_name_score(name, label) - 0.05 * (i > 0) for i, name in enumerate(wanted.names))
        if control.role in ("text box", "document", "dropdown") and not label and wanted.roles:
            best = max(best, 0.6)  # an unnamed box, when a box was asked for
    else:
        best = 0.9 if wanted.roles else 0.0
    if wanted.roles:
        best += 0.05 if control.role in wanted.roles else (-0.12 if wanted.names else -1)
    if not usable(control):
        best -= 0.1  # plain text can still be clicked, but only as a last resort
    if not control.enabled:
        best -= 0.15
    if control.area == "popup":
        best += 0.03  # an open menu is what the person is looking at
    return best


def names_on_screen(snapshot: Snapshot) -> list[str]:
    """What people might name out loud, for speech recognition to expect."""
    names = (clean_name(c.name) for c in reading_order([c for c in snapshot.controls if usable(c) and c.enabled]))
    return [name for name in dict.fromkeys(names) if name and len(name) < 40]


def reading_order(controls: list[Control]) -> list[Control]:
    """Top to bottom and left to right, treating nearly level controls as one line."""
    return sorted(controls, key=lambda c: (round((c.rect.y + c.rect.height / 2) / 14), c.rect.x))


def find(snapshot: Snapshot, phrase: str, ordinal: int | None = None) -> Found:
    wanted = understand(phrase, ordinal)
    ranked = sorted(((score(c, wanted), c) for c in snapshot.controls if c.rect.area > 0),
                    key=lambda pair: -pair[0])
    good = [(s, c) for s, c in ranked if s >= _GOOD]
    if not good:
        names = [clean_name(c.name) for s, c in ranked if s >= 0.5 and c.name and usable(c)]
        return Found(similar=list(dict.fromkeys(names))[:3])
    good = _drop_repeats(snapshot, good)

    if wanted.ordinal is not None:
        level = good[0][0] - 0.12
        choices = [c for s, c in good if s >= level]
        if not wanted.names:
            choices = _main_items(snapshot, choices, wanted.roles)
        ordered = reading_order(choices)
        index = wanted.ordinal - 1 if wanted.ordinal > 0 else wanted.ordinal
        try:
            return Found(ordered[index])
        except IndexError:
            return Found(similar=[clean_name(c.name) for c in ordered[:3]])

    if wanted.places:
        across, down = (sum(p[i] for p in wanted.places) for i in (0, 1))
        close = [c for s, c in good if s >= good[0][0] - _CLEAR_LEAD]
        return Found(max(close, key=lambda c: across * c.rect.center[0] + down * c.rect.center[1]))

    best_score, best = good[0]
    rivals = [c for s, c in good[1:] if s > best_score - _CLEAR_LEAD and c.role == best.role]
    if rivals:
        return Found(choices=reading_order([best, *rivals])[:20])
    return Found(best)


def _drop_repeats(snapshot: Snapshot, ranked: list[tuple[float, Control]]) -> list[tuple[float, Control]]:
    """A button often contains a text with the same words. Keep the outer one."""
    chosen = {c.id for _, c in ranked}
    kept = []
    for value, control in ranked:
        above = [a for a in snapshot.ancestors(control)[:4] if a.id in chosen and usable(a)]
        same = [a for a in above if normalize(a.name) == normalize(control.name)]
        if same and (not usable(control) or control.role == "link"):
            continue
        if any(o.rect == control.rect and o.name == control.name for _, o in kept):
            continue
        kept.append((value, control))
    return kept


def _main_items(snapshot: Snapshot, controls: list[Control], roles: tuple[str, ...]) -> list[Control]:
    """For "the first result": skip navigation, and keep the substantial items."""
    if "link" not in roles or len(controls) < 4:
        return controls
    inside = [c for c in controls if any(a.role == "document" for a in snapshot.ancestors(c))] or controls
    if roles == ("link",):
        return inside
    big = [c for c in inside if len(c.name) >= 15 and c.rect.width >= 120]
    return big or inside
