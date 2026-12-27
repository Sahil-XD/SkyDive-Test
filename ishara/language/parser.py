"""Turn a sentence into a list of actions, without AI.

    parse("notepad kholo aur hello likho")
      -> open_app(name="notepad"), type_text(text="hello")

The sentence is cut into clauses, each clause is matched against the grammar,
and the cut that explains the most words wins. English puts the verb first and
Hindi and Gujarati put it last, so a new clause may begin at a joining word,
before an English verb, or after a Hindi or Gujarati verb.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

from ..core.actions import Action
from . import names
from .grammar import RULES, Rule, convert
from .patterns import Index, Match, Pattern
from .text import Token, edit_similarity, roman, script_of, tokenize
from .words import GROUPS

_INDEX = Index([*GROUPS.values(), *(g for r in RULES for p in r.patterns for g in p.all_groups())])

_VERBS = [GROUPS[name] for name in (
    "open goto close switch minimize maximize restore click double rightclick press type scroll search play take make "
    "delete rename move clear save send enable disable more less stop set").split()]
_AND, _THEN, _FILLER = GROUPS["and"], GROUPS["then"], GROUPS["filler"]

# Politeness that can also turn up in the middle of a sentence. These are dropped
# only from commands, never from text that is to be typed or searched for.
_SOFTENERS = {"please", "jara", "plij", "bai", "yar", "abi", "jaldi", "just", "kripya", "krpya"}

# Longer than any command people speak. Beyond it, only typing makes sense.
_MOST_WORDS = 40


@dataclass
class Clause:
    """One instruction inside a sentence."""

    actions: list[Action]
    rule: Rule
    text: str
    start: int  # position of its first word
    end: int  # position after its last word
    score: float
    indic: int
    ends_in_text: bool


@dataclass
class Parsed:
    text: str
    clauses: list[Clause] = field(default_factory=list)
    language: str = "en"  # the language to answer in: en, hi or gu
    # Words that no rule explains. Empty when the sentence was fully understood.
    rest: str = ""

    @property
    def understood(self) -> bool:
        return bool(self.clauses) and not self.rest

    @property
    def actions(self) -> list[Action]:
        return [action for clause in self.clauses for action in clause.actions]


def parse(text: str, language: str = "en") -> Parsed:
    """Understand a whole sentence. language is the person's own setting."""
    source, tokens = tokenize(text)
    result = Parsed(source)
    if not tokens:
        return result
    best: tuple[float, list[Clause]] | None = None
    for reading in _readings(tokens):
        found = _split(source, reading, language)
        if found and (best is None or found[0] > best[0]):
            best = found
    if best is None and (repaired := _repair(tokens)):
        best = _split(source, repaired, language)
    if best is None:
        result.clauses, result.rest = _known_start(source, tokens, language)
    else:
        result.clauses = best[1]
    result.language = _reply_language(source, result.clauses, language)
    return result


def _known_start(source: str, tokens: list[Token], language: str) -> tuple[list[Clause], str]:
    """The part before a joining word that is understood, and the text after it.

    "open notepad and write a leave application" gives the first step and
    leaves the letter for the AI.
    """
    hits = _INDEX.scan(tokens)
    joins = {at: max(sizes) for group in (_AND, _THEN) for at, sizes in hits.get(group, {}).items()}
    for at in sorted(joins, reverse=True):
        after = at + joins[at]
        if 0 < at and after < len(tokens) and (found := _split(source, tokens[:at], language)):
            return found[1], source[tokens[after].start:].strip()
    return [], source.strip()


# Gujarati joins small words to the end of the one before: ડોક્યુમેન્ટ્સમાં is
# "documents" + "in". Hindi writes them separately. Longest first.
_ENDINGS = ("માંથી", "માં", "ને", "નું", "નો", "ની", "ના", "થી")
_NAMES = {"ishara", "isara", "इशारा", "ઇશારા", "ઈશારા", "ઇશારો", "ઈશારો"}


def _readings(tokens: list[Token]) -> list[list[Token]]:
    """Different ways to divide the same sentence into words."""
    readings = [tokens]
    if tokens[0].text in _NAMES and len(tokens) > 1:
        readings.append(tokens[1:])  # "Ishara, open notepad"
    divided: list[Token] = []
    known = _INDEX.scan(tokens)
    whole_words = {at for spots in known.values() for at in spots}
    for at, token in enumerate(tokens):
        ending = next((e for e in _ENDINGS if token.text.endswith(e) and len(token.text) > len(e) + 1), None)
        if ending is None or at in whole_words:
            divided.append(token)
            continue
        middle = token.end - len(ending)
        stem = token.text[: -len(ending)]
        divided.append(Token(stem, roman(stem), token.start, middle))
        divided.append(Token(ending, roman(ending), middle, token.end))
    if len(divided) > len(tokens):
        readings.append(divided)
    return readings


def _reply_language(source: str, clauses: list[Clause], language: str) -> str:
    script = script_of(source)
    if script != "en":
        return script
    if any(c.indic for c in clauses):
        # Typed Hinglish or Gujlish. The letters cannot tell which, so use the
        # person's setting, and Hindi if that says English.
        return language if language in ("hi", "gu") else "hi"
    return "en"


def _split(source: str, tokens: list[Token], language: str) -> tuple[float, list[Clause]] | None:
    """The division into clauses that explains the most words, with its score."""
    hits = _INDEX.scan(tokens)
    count = len(tokens)
    joins: dict[int, tuple[int, str]] = {}  # where a joining word starts: (length, kind)
    for at, token in enumerate(tokens):
        if at in hits.get(_THEN, {}):
            joins[at] = (max(hits[_THEN][at]), "then")
        elif token.is_break:
            joins[at] = (1, "break")
        elif at in hits.get(_AND, {}):
            joins[at] = (max(hits[_AND][at]), "and")

    cuts = {count, *joins}
    if count <= _MOST_WORDS:
        for group in _VERBS:
            for at, sizes in hits.get(group, {}).items():
                for size, is_indic in sizes.items():
                    cuts.add(at + size if is_indic else at)
    ordered = sorted(cuts, reverse=True)

    def after_join(at: int) -> tuple[int, str]:
        """Skip joining words. Returns the next word and the strongest join."""
        kind = ""
        while at in joins:
            size, found = joins[at]
            kind = "then" if "then" in (kind, found) else found
            at += size
        return at, kind

    @lru_cache(maxsize=None)
    def best_from(start: int) -> tuple[float, tuple[Clause, ...]] | None:
        if start >= count:
            return 0.0, ()
        best: tuple[float, tuple[Clause, ...]] | None = None
        for end in ordered:
            if end <= start:
                break
            clause = _match_clause(source, tokens, start, end, language)
            if clause is None:
                continue
            following, kind = after_join(end)
            rest = best_from(following)
            if rest is None and following != end:
                rest = best_from(end)  # "फिर" can mean "then", but "फिर से" is "again"
            if rest is None:
                continue
            score = clause.score + rest[0]
            if rest[1]:
                after = rest[1][0]
                if clause.ends_in_text and kind != "then" and not (kind and after.rule.after_text):
                    continue  # "type salt and pepper"
                if not kind:
                    score -= 6  # no joining word, so be less keen to cut here
            if best is None or score > best[0]:
                best = score, (clause, *rest[1])
        return best

    found = best_from(0) or best_from(after_join(0)[0])
    return (found[0], list(found[1])) if found and found[1] else None


def _trim(tokens: list[Token], leading: bool, trailing: bool) -> list[Token]:
    """Remove "please", "zara" and the like from the edges."""
    changed = True
    while changed and tokens:
        changed = False
        spots = _INDEX.scan(tokens).get(_FILLER, {})
        if leading and 0 in spots and max(spots[0]) < len(tokens):
            tokens, changed = tokens[max(spots[0]):], True
            continue
        if trailing:
            for at, sizes in spots.items():
                if at > 0 and any(at + size == len(tokens) for size in sizes):
                    tokens, changed = tokens[:at], True
                    break
    return tokens


def _match_clause(source: str, tokens: list[Token], start: int, end: int, language: str, nested: bool = False
                  ) -> Clause | None:
    whole = tokens[start:end]
    lead = _trim(whole, True, False)
    both = _trim(whole, True, True)
    if not both:
        return None
    soft = [t for t in both if t.roman not in _SOFTENERS] or both
    versions = {id(version): (version, _INDEX.scan(version)) for version in (lead, both, soft)}

    def read(kind: str, words: list[Token]) -> object:
        return convert(kind, words, source, language)

    best: Clause | None = None
    for rule in RULES:
        for pattern in rule.patterns:
            words, hits = versions[id(lead if pattern.ends_in_text else both if pattern.has_text else soft)]
            match = pattern.match(words, hits, read)
            if match is None:
                continue
            free = len(words) - match.fixed
            score = 10 * match.fixed - 4 - 0.5 * free + 0.1 * rule.priority
            if best is not None and score <= best.score:
                continue
            if pattern.ends_in_text:
                _keep_ending(match, pattern, source, words, next((t for t in tokens[end:] if not t.is_break), None))
            actions = rule.build(**match.slots)
            if not actions:
                continue
            text = source[whole[0].start:whole[-1].end]
            best = Clause(actions, rule, text, start, end, score, match.indic, pattern.ends_in_text)
    if not nested and end - start >= 3:
        inside = _inside_app(source, tokens, start, end, language)
        if inside and (best is None or inside.score > best.score):
            return inside
    return best


_BROWSERS = ("google chrome", "microsoft edge", "firefox")


def _inside_app(source: str, tokens: list[Token], start: int, end: int, language: str) -> Clause | None:
    """ "chrome me youtube kholo" and "type hello in notepad": an app, then a command."""
    hits = _INDEX.scan(tokens[start:end]).get(GROUPS["on"], {})
    count = end - start
    for at, sizes in hits.items():
        for size in sizes:
            after = at + size
            # Where the app's name is, and where the command is.
            places = []
            if 1 <= at <= 4 and after < count:
                places.append(((0, at), (after, count)))  # notepad me ...
            if at == 0:
                places += [((size, size + n), (size + n, count)) for n in (3, 2, 1) if size + n < count]  # in notepad ...
            if at >= 1 and 1 <= count - after <= 3:
                places.append(((after, count), (0, at)))  # ... in notepad
            for (app_from, app_to), (from_, to) in places:
                app = _app_in(source, tokens, start + app_from, start + app_to)
                if app is None:
                    continue
                clause = _match_clause(source, tokens, start + from_, start + to, language, nested=True)
                if clause is None or clause.rule.name in ("teach", "open_settings_page"):
                    continue
                actions = clause.actions
                if app in _BROWSERS and all(a.name in ("open_url", "web_search") for a in actions):
                    actions = [Action(a.name, {**a.params, "browser": app}) for a in actions]
                elif not (actions[0].name == "open_app" and actions[0].get("name") == app):
                    actions = [Action("open_app", {"name": app}), *actions]
                sure = app_to - app_from + size
                return Clause(actions, clause.rule, source[tokens[start].start:tokens[end - 1].end], start, end,
                              clause.score + 10 * sure, clause.indic, clause.ends_in_text and to == count)
    return None


def _app_in(source: str, tokens: list[Token], start: int, end: int) -> str | None:
    if any(t.is_break for t in tokens[start:end]):
        return None
    app = names.find_app(source[tokens[start].start:tokens[end - 1].end])
    return None if app == "settings" else app


def _keep_ending(match: Match, pattern: Pattern, source: str, words: list[Token], following: Token | None) -> None:
    """Keep the "!" in "type Hello World!", which is not part of any word."""
    slot = pattern.items[-1]
    tail = source[words[-1].end:following.start if following else len(source)].rstrip()
    if following:  # a full stop here ends the instruction, not the text
        tail = tail.rstrip(".,;")
    if not tail or any(c.isalnum() for c in tail):
        return
    value = match.slots[slot.name] + tail
    if value[0] not in "\"'" and tail[-1] in "\"'" and source.count(tail[-1]) >= 2:
        value = value[:-1]  # type "hello": the quotes only mark the text
    match.slots[slot.name] = value


# --- Forgiving typing slips and misheard words ---------------------------------------------

def _vocabulary() -> list[str]:
    words = {w for g in _VERBS for phrases in g.english.values() for p in phrases for w in p}
    for name in ("volume", "brightness", "window", "screenshot", "settings", "folder", "routine"):
        words |= {w for phrases in GROUPS[name].english.values() for p in phrases for w in p}
    return sorted(w for w in words if len(w) >= 4)


_KNOWN = _vocabulary()


def _repair(tokens: list[Token]) -> list[Token] | None:
    """Swap words that are nearly a command word for that word: "opne" to "open".

    Only the comparison form changes. Text to be typed is still taken from what
    the person wrote.
    """
    fixed, changes = [], 0
    for token in tokens:
        if token.text.isascii() and token.text.isalpha() and len(token.text) >= 4 and token.text not in _KNOWN:
            guess = max(_KNOWN, key=lambda w: edit_similarity(token.text, w))
            if edit_similarity(token.text, guess) >= 0.74:
                fixed.append(Token(guess, guess, token.start, token.end))
                changes += 1
                continue
        fixed.append(token)
    return fixed if 0 < changes <= 2 else None
