"""A small pattern language for commands.

    "<open> {x}"            open chrome
    "{x} (<ko>) <open>"     chrome ko kholo / क्रोम को खोलो / ક્રોમ ખોલો

<name>    any phrase from that word group (see words.py)
{x}       captures one or more words; {n:number} also checks and converts them
(...)     optional; (a|b) is optional too, and allows either
[a|b]     one of these is required
word      that exact word

Patterns are compared with the words of a sentence, not its letters, so matching
stays quick enough to run on every partial result while someone is speaking.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from .text import Token, tokenize


class Words:
    """A group of phrases that mean the same thing.

    English phrases are compared letter for letter. Hindi and Gujarati phrases
    are compared by sound, so one entry covers every script and spelling. The
    two are kept apart because, by sound alone, "then" would equal "ten".
    """

    def __init__(self, english: str = "", indic: Sequence[str] = ()) -> None:
        self.english: dict[str, list[tuple[str, ...]]] = {}
        self.indic: dict[str, list[tuple[str, ...]]] = {}
        # As written, for teaching the speech recogniser. English comes first.
        self.spoken = [*filter(None, (p.strip() for p in english.split(","))), *indic]
        self.english_count = len(self.spoken) - len(indic)
        for phrase in filter(None, (p.strip() for p in english.split(","))):
            words = tuple(t.text for t in tokenize(phrase)[1])
            self._add(self.english, words)
        for phrase in filter(None, (p.strip() for p in indic)):
            words = tuple(t.roman for t in tokenize(phrase)[1])
            self._add(self.indic, words)

    @staticmethod
    def _add(table: dict[str, list[tuple[str, ...]]], words: tuple[str, ...]) -> None:
        if words and words not in table.setdefault(words[0], []):
            table[words[0]].append(words)


# For each word group: where it occurs, and how many words it covers there.
Hits = dict[Words, dict[int, dict[int, bool]]]


class Index:
    """Finds every word group in a sentence in one pass.

    Asking hundreds of groups about every word would be too slow to repeat many
    times a second, so the groups are looked up by their first word instead.
    """

    def __init__(self, groups: Iterable[Words]) -> None:
        self.english: dict[str, list[tuple[Words, tuple[str, ...]]]] = {}
        self.indic: dict[str, list[tuple[Words, tuple[str, ...]]]] = {}
        for group in dict.fromkeys(groups):
            for table, index in ((group.english, self.english), (group.indic, self.indic)):
                for first, phrases in table.items():
                    index.setdefault(first, []).extend((group, words) for words in phrases)

    def scan(self, tokens: Sequence[Token]) -> Hits:
        hits: Hits = {}
        texts, romans = [t.text for t in tokens], [t.roman for t in tokens]
        for at in range(len(tokens)):
            for group, words in self.english.get(texts[at], ()):
                if tuple(texts[at:at + len(words)]) == words:
                    hits.setdefault(group, {}).setdefault(at, {})[len(words)] = False
            for group, words in self.indic.get(romans[at], ()):
                if tuple(romans[at:at + len(words)]) == words:
                    hits.setdefault(group, {}).setdefault(at, {}).setdefault(len(words), True)
        return hits


@dataclass(frozen=True)
class Slot:
    name: str
    kind: str


@dataclass(frozen=True)
class Maybe:
    """An optional part, or a choice between parts."""

    options: tuple[tuple[Any, ...], ...]
    optional: bool  # round brackets, as opposed to square ones


@dataclass
class Match:
    """What a pattern found in a sentence."""

    slots: dict[str, Any] = field(default_factory=dict)
    fixed: int = 0  # words the pattern was sure about, as opposed to free text
    indic: int = 0  # how many of those were Hindi or Gujarati


# Turns the words in a {slot:kind} into a value, or None when they do not fit.
Converter = Callable[[str, Sequence[Token]], Any]
# Slots of these kinds accept anything. The others check their words, so a match
# there is as good as matching a word of the pattern itself.
FREE = ("name", "title", "text")


class Pattern:
    def __init__(self, source: str, groups: dict[str, Words]) -> None:
        self.source = source
        self.groups = groups
        self.items = self._compile(source)
        self.needs = frozenset(item for item in self.items if isinstance(item, Words))
        self.has_text = any(isinstance(i, Slot) and i.kind == "text" for i in self.items)
        first, last = self.items[0], self.items[-1]
        self.starts_with_name = isinstance(first, Slot) and first.kind in FREE
        self.ends_in_text = isinstance(last, Slot) and last.kind == "text"

    def all_groups(self) -> Iterator[Words]:
        def visit(items: Sequence[Any]) -> Iterator[Words]:
            for item in items:
                if isinstance(item, Words):
                    yield item
                elif isinstance(item, Maybe):
                    for option in item.options:
                        yield from visit(option)

        return visit(self.items)

    def _compile(self, source: str) -> tuple[Any, ...]:
        parts = re.findall(r"<\w+>|\{\w+(?::\w+)?\}|[()|\[\]]|[^\s<>{}()|\[\]]+", source)
        items, rest = self._sequence(parts)
        if rest:
            raise ValueError(f"unbalanced brackets in {source!r}")
        return items

    def _sequence(self, parts: list[str]) -> tuple[tuple[Any, ...], list[str]]:
        items: list[Any] = []
        while parts:
            part, parts = parts[0], parts[1:]
            if part in ("(", "["):
                close = ")" if part == "(" else "]"
                options: list[tuple[Any, ...]] = []
                while True:
                    option, parts = self._sequence(parts)
                    options.append(option)
                    if not parts:
                        raise ValueError(f"missing {close} in {self.source!r}")
                    ending, parts = parts[0], parts[1:]
                    if ending == close:
                        break
                    if ending != "|":
                        raise ValueError(f"mismatched brackets in {self.source!r}")
                items.append(Maybe(tuple(options), optional=close == ")"))
            elif part in (")", "]", "|"):
                return tuple(items), [part, *parts]
            elif part.startswith("<"):
                name = part[1:-1]
                if name not in self.groups:
                    raise ValueError(f"unknown word group <{name}> in {self.source!r}")
                items.append(self.groups[name])
            elif part.startswith("{"):
                name, _, kind = part[1:-1].partition(":")
                items.append(Slot(name, kind or "name"))
            else:
                items.append(Words(part, [part]))
        return tuple(items), parts

    def match(self, tokens: Sequence[Token], hits: Hits, convert: Converter) -> Match | None:
        """The best way this pattern covers the whole sentence, if there is one."""
        if not self.needs <= hits.keys():
            return None
        best: Match | None = None
        for slots, fixed, indic in self._walk(self.items, tokens, 0, hits, convert):
            if best is None or fixed > best.fixed:
                best = Match(slots, fixed, indic)
        return best

    def _walk(self, items: Sequence[Any], tokens: Sequence[Token], at: int, hits: Hits, convert: Converter
              ) -> Iterator[tuple[dict[str, Any], int, int]]:
        end = len(tokens)
        if not items:
            if at == end:
                yield {}, 0, 0
            return
        head, rest = items[0], items[1:]
        if isinstance(head, Maybe):
            for option in head.options:
                yield from self._walk((*option, *rest), tokens, at, hits, convert)
            if head.optional:
                yield from self._walk(rest, tokens, at, hits, convert)
            return
        if at >= end:
            return
        if isinstance(head, Words):
            for size, is_indic in sorted(hits.get(head, {}).get(at, {}).items(), reverse=True):
                for slots, fixed, indic in self._walk(rest, tokens, at + size, hits, convert):
                    yield slots, fixed + size, indic + size * is_indic
            return
        # A slot. Leave room for the parts that must follow it.
        least = sum(1 for item in rest if not isinstance(item, Maybe) or not item.optional)
        stops = range(end - least, at, -1) if head.kind == "text" else range(at + 1, end - least + 1)
        for stop in stops:
            value = convert(head.kind, tokens[at:stop])
            if value is None:
                continue
            sure = 0 if head.kind in FREE else stop - at
            for slots, fixed, indic in self._walk(rest, tokens, stop, hits, convert):
                yield {head.name: value, **slots}, fixed + sure, indic
