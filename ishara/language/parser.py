"""Turn a sentence into a list of actions, without AI.

    parse("notepad kholo aur hello likho")
      -> open_app(name="notepad"), type_text(text="hello")

The sentence is cut into clauses, each clause is matched against the grammar,
and the cut that explains the most words wins. English puts the verb first and
Hindi and Gujarati put it last, so a new clause may begin at a joining word,
before an English verb, or after a Hindi or Gujarati verb.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import cache

from ..core.actions import Action
from . import (
    everyday,  # noqa: F401 - adds its rules to the others
    names,
)
from .grammar import RULES, Rule, convert, is_known, needs_writing, open_target
from .patterns import Index, Match, Pattern, Words
from .text import Token, edit_similarity, roman, script_of, tokenize
from .words import GROUPS

_VERBS = [GROUPS[name] for name in ["open", "goto", "close", "switch", "minimize", "maximize", "restore", "click", "double", "rightclick", "press", "type", "scroll", "search", "play", "take", "make", "delete", "rename", "move", "clear", "save", "send", "enable", "disable", "more", "less", "stop", "set", "wait"]]
_AND, _THEN, _FILLER, _SOFT = GROUPS["and"], GROUPS["then"], GROUPS["filler"], GROUPS["soft"]
# Conditions change what is being asked. Words around them are never skipped.
_IF = Words("if, when, unless, until, before, after, except", ["अगर", "यदि", "जब", "जब तक", "से पहले", "के बाद", "જો", "જ્યારે", "પહેલાં", "પછી જ", "agar", "jab", "jo", "jyare"])
_FORBID = Words("don't, do not, never", ["मत", "ન", "mat"])

# How people tell something, as opposed to asking for it. Hindi and Gujarati end
# such sentences with "is", "was", "went" or "will". English begins them with a person or thing.
_TELLING = {roman(w) for w in ["है", "हैं", "हूं", "हो", "था", "थी", "थे", "गया", "गई", "गए", "गये", "रहा", "रही", "रहे", "चुका", "चुकी", "चाहिए", "लगा", "लगी", "लगे", "पड़ा", "दिया", "दिए", "लिया", "लिए", "किया", "आया", "आई", "मिला", "બેઠો", "કર્યું", "કર્યો", "દીધું", "લીધું", "આવ્યું", "આવ્યો", "લાગ્યું", "छे", "છે", "છું", "છો", "હતું", "હતો", "હતી", "હતા", "ગયું", "ગયો", "ગઈ", "ગયા", "નથી", "નહીં", "રહ્યું", "રહ્યો", "રહી", "જોઈએ", "hai", "hain", "hoon", "tha", "thi", "the", "gaya", "gayi", "gaye", "raha", "rahi", "rahe", "che", "chhe", "chu", "chhu", "nathi", "hatu", "hato", "hati", "gayu", "gayo", "gai", "rahyu", "rahyo"]}
_TELLING_ENDS = re.compile(r"(?:[\u0900-\u097f]{2,}(?:ता|ती|ते|गा|गी|गे)|[\u0a80-\u0aff]{2,}(?:શે|શું|તું|તો|તી|્યું|્યો))$")
_TELLING_LATIN = {"jaata", "jata", "jaati", "jati", "aata", "ata", "aati", "ati", "hota", "hoti", "karta", "karti", "lagta", "lagti", "padta", "padti", "dikhta", "dikhti", "chahiye", "gamtu", "gamto"}
_TELLING_VERBS = {"is", "are", "am", "was", "were", "has", "have", "had", "can't", "cannot", "don't", "didn't", "doesn't", "isn't", "feel", "need", "will", "looks",
                  "got", "forgot", "keeps", "i'm", "it's", "he's", "she's", "there's", "that's", "we're", "i've", "hurts", "hurt", "wants", "want"}
_NOT = {roman(w) for w in ["नहीं", "નથી", "નહીં", "nahi", "nathi"]}
_PRONOUNS = {roman(w) for w in ["मैं", "में", "हम", "मुझे", "वो", "वह", "ये", "यह", "हूं", "હું", "અમે", "મને", "એ", "તે", "main", "mein", "mai", "hum", "hu", "ame"]}

# Longer than any command people speak. Beyond it, only typing makes sense.
_MOST_WORDS = 40

_TOO = Words("too, also, as well", ["भी", "પણ", "bhi", "pan"])
_INDEX = Index([*GROUPS.values(), _IF, _FORBID, _TOO, *(g for r in RULES for p in r.patterns for g in p.all_groups())])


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
    if best is None or any(t.is_break for t in tokens):
        # "The kids are asleep, play the first part" is not a search for all of that.
        plain = _without_remarks(source, tokens, language)
        if plain and (best is None or not _text_goes_on(best[1], tokens)):
            best = plain
    if best and not any(t.is_break for t in tokens) and _is_doubtful(best[1]):
        # "The children want to draw open Paint": the name has swallowed the remark.
        best = _without_remarks(source, tokens, language) or best
    if best is None and (repaired := _repair(tokens)):
        best = _split(source, repaired, language)
    if best is None:
        result.clauses, result.rest = _known_start(source, tokens, language)
    else:
        result.clauses = best[1]
        if result.rest and (more := _same_again(source, tokens, result.clauses)):
            result.clauses.append(more)
            result.rest = ""
    _connect(result.clauses)
    result.language = _reply_language(source, result.clauses, language)
    return result


def _is_remark(tokens: list[Token]) -> bool:
    """True for words that only tell something, such as "the client is waiting".

    Instructions are never remarks, and neither are conditions: in "if it rains,
    shut down" and "don't save, close it" every word counts.
    """
    hits = _INDEX.scan(tokens)
    if _IF in hits or _FORBID in hits:
        return False
    if any(len(tokens) in sizes for group in (GROUPS["remark"], _FILLER) for sizes in [hits.get(group, {}).get(0, {})]):
        return True
    words = [t.text for t in tokens]
    if len(words) < 2:
        return False
    if any(0 in hits.get(group, {}) for group in _VERBS):
        return False  # it begins with what looks like an instruction
    asks = {"how", "what", "where", "which", "why"} | {roman(w) for w in ["क्या", "कैसे", "कितना", "कितनी", "कितने", "कहां", "कहाँ", "कौन", "શું", "કેવી", "કેટલા", "કેટલી", "ક્યાં", "કોણ", "kya", "kaise", "kitna", "kitne", "kahan", "shu", "kevi", "ketla", "kya"]}
    if any(t.text in asks or t.roman in asks for t in tokens):
        return False
    if any(w in _TELLING_VERBS for w in words[:5]):
        return True
    ends = [t for t in tokens[-3:]]
    while len(ends) > 1 and (ends[-1].roman in _PRONOUNS or _FILLER in _INDEX.scan(ends[-1:])) and ends[-1].roman not in _TELLING:
        ends.pop()
    if len(tokens) > 2 and tokens[-2].roman in _NOT and tokens[-1].roman not in _TELLING:
        return True  # "આ નથી કરવું", "ye nahi karna"
    return _closes(ends[-1])


def _segments(tokens: list[Token]) -> list[list[Token]]:
    found: list[list[Token]] = [[]]
    for token in tokens:
        if token.is_break:
            found.append([])
        else:
            found[-1].append(token)
    return [part for part in found if part]


def _is_doubtful(clauses: list[Clause]) -> bool:
    """True when some name or search text looks like more than that."""
    for clause in clauses:
        for action in clause.actions:
            value = str(action.get("name") or action.get("target") or (clause.indic and not clause.ends_in_text and action.get("query")) or "")
            if len(value.split()) >= 3 and not is_known(value) and (holds_a_verb(value) or any(t.roman in _TELLING for t in tokenize(value)[1])):
                return True
    return False


def _text_goes_on(clauses: list[Clause], tokens: list[Token]) -> bool:
    """True when text to write or search for comes last and has a pause in it, as in
    "type sorry, I am late". There the comma belongs to the text."""
    return any(clause.ends_in_text and any(t.is_break for t in tokens[clause.start:clause.end]) for clause in clauses)


def _without_remarks(source: str, tokens: list[Token], language: str) -> tuple[float, list[Clause]] | None:
    """ "I can't see properly, make the screen brighter": the reason is not a request."""
    parts = _segments(tokens)
    if len(parts) > 1:
        keep = [part for part in parts if not _is_remark(part)]
        if keep and len(keep) < len(parts):
            joined: list[Token] = []
            for part in keep:
                if joined:
                    joined.append(Token(",", ",", part[0].start, part[0].start))
                joined += part
            if found := _split(source, joined, language):
                return found
        return None
    if GROUPS["type"] in _INDEX.scan(tokens) and any(needs_writing(source[tokens[0].start:tokens[-n].end]) for n in (2, 3) if len(tokens) > n):
        return None  # "हिंदी में पाँच लाइन गाय पर लिखो": all of it says what to write
    # Speech has no commas. Then a remark must be told apart by how it ends, or in
    # English by having a verb like "is", and what is left must be beyond doubt.
    english = all(t.text.isascii() for t in tokens) and any(t.text in _TELLING_VERBS for t in tokens)
    for at in range(2, len(tokens)):
        if _closes(tokens[at]) and not english:
            continue  # "is" and the like still belong to it
        if (_closes(tokens[at - 1]) or english) and _is_remark(tokens[:at]) and (found := _split(source, tokens[at:], language)) and _is_sure(found[1], True):
            return found
    # After the command: the reading that leaves nothing unknown, and then the fullest one.
    ways = [found for at in range(len(tokens) - 2, 0, -1)
            if _is_remark(tokens[at:]) and (found := _split(source, tokens[:at], language)) and _is_sure(found[1])]
    return max(ways, key=lambda way: way[0] - 20 * sum(a.name == "open" for c in way[1] for a in c.actions), default=None)


# These only look like the end of a statement. "नमस्ते" is no verb like "करते".
_NOT_CLOSING = {"नमस्ते", "નમસ્તે", "हाय", "હાય", "रास्ते", "रास्ता", "नाश्ता", "नाश्ते", "रिश्ते", "जूते", "पता", "माता", "पिता", "कविता", "जनता", "खाता", "खाते",
                "दोस्ती", "गलती", "खेती", "गाय", "ગાય", "चाय", "राय", "आरती", "गुजराती", "ગુજરાતી", "मराठी", "આરતી", "ખેતી", "દોસ્તી", "રસ્તો", "નાસ્તો", "માતા", "પિતા", "hi"}


def _closes(token: Token) -> bool:
    """True for a word that ends a statement."""
    if token.text in _NOT_CLOSING:
        return False
    return token.roman in _TELLING or token.text in _TELLING_LATIN or bool(_TELLING_ENDS.search(token.text))


def _is_sure(clauses: list[Clause], after: bool = False) -> bool:
    """Without a comma to go by, only commands that leave no doubt count. Words that
    follow something to be written may never be taken away: they belong to it."""
    def is_vague(action: Action) -> bool:
        if action.name == "click" and action["target"] == "send":
            return True  # what stands before "send" is what to send, and to whom
        if action.name in ("open", "switch_to", "click"):
            return len(str(action.get("name") or action.get("target")).split()) > 2
        return action.name in ("type_text", "say") and not after

    return all(clause.score >= 5 and not any(map(is_vague, clause.actions)) for clause in clauses)


_IT = {roman(w) for w in ["it", "that", "them", "इसे", "उसे", "इसको", "उसको", "ये", "यह", "वो", "આને", "તેને", "એને", "એ", "તે", "ise", "use", "isko", "usko", "ene", "tene", "aane"]}


def _connect(clauses: list[Clause]) -> None:
    """Let later steps refer to earlier ones."""
    made: str | None = None  # the file or folder just dealt with
    site: str | None = None  # the website just opened
    for index, clause in enumerate(clauses):
        for i, action in enumerate(list(clause.actions)):
            if action.name == "rename_file" and action["name"] == "it" and index and clauses[index - 1].actions:
                before = clauses[index - 1].actions[-1]
                if before.name == "create_folder":  # "make a folder, call it Bills"
                    clauses[index - 1].actions[-1] = Action("create_folder", {**before.params, "name": action["new_name"]})
                    clause.actions[i:i + 1] = []
                    continue
            if action.name == "teach" and index and clauses[index - 1].actions[-1:] and clauses[index - 1].actions[-1].name == "teach":
                clause.actions[i:i + 1] = []  # "how do video calls work, teach me slowly" is one lesson
                continue
            if action.name in ("open", "open_folder", "open_file", "delete_file", "move_file", "rename_file") and made and (
                    " ".join(roman(w) for w in str(action["name"]).split()) in _IT):
                name = "open_folder" if action.name == "open" and clauses[index - 1].rule.name.startswith("create_folder") else (
                    "open_file" if action.name == "open" else action.name)
                clause.actions[i] = action = Action(name, {**action.params, "name": made})
            if action.name == "switch_to" and site and not is_known(str(action["name"])):
                clause.actions[i] = action = Action("web_search", {"query": action["name"]})  # "open Amazon, show me shoes"
            if action.name == "web_search" and not action.get("site") and site:
                # "Open YouTube and search for lofi" is one search, on YouTube.
                clause.actions[i] = action = Action("web_search", {**action.params, "site": site})
                clauses[index - 1].actions[-1:] = []
            made = {"create_folder": "name", "rename_file": "new_name", "move_file": "name", "open_file": "name"}.get(action.name)
            made = action[made] if made else None
            site = next((n for n, (address, _) in names.SITES.items() if action.name == "open_url" and address == action["url"]
                         and not action.get("browser") and names.find_search_site(n) == n and n != "google"), None)
    clauses[:] = [c for c in clauses if c.actions]


def _known_start(source: str, tokens: list[Token], language: str) -> tuple[list[Clause], str]:
    """The part before a joining word that is understood, and the text after it.

    "open notepad and write a leave application" gives the first step and
    leaves the letter for the AI.
    """
    hits = _INDEX.scan(tokens)
    joins = {at: max(sizes) for group in (_AND, _THEN) for at, sizes in hits.get(group, {}).items()}
    for at in sorted(joins, reverse=True):
        after = at + joins[at]
        if at > 0 and after < len(tokens) and (found := _split(source, tokens[:at], language)):
            return found[1], source[tokens[after].start:].strip()
    return [], source.strip()


# Gujarati joins small words to the end of the one before: ડોક્યુમેન્ટ્સમાં is
# "documents" + "in". Hindi writes them separately. Longest first.
_ENDINGS = ("માંથી", "માં", "ને", "નું", "નો", "ની", "ના", "થી")
_NAMES = {"ishara", "isara", "इशारा", "ઇશારા", "ઈશારા", "ઇશારો", "ઈશારો"}


def _same_again(source: str, tokens: list[Token], clauses: list[Clause]) -> Clause | None:
    """ "Open Wi-Fi settings and Bluetooth too": the last part only names another thing."""
    if not clauses:
        return None
    last = clauses[-1]
    rest = [t for t in tokens[last.end:] if not t.is_break]
    hits = _INDEX.scan(rest)
    while (rest and 0 in hits.get(_AND, {})) or (rest and 0 in hits.get(_THEN, {})):
        rest = rest[max(max(hits.get(g, {}).get(0, {0: 0})) for g in (_AND, _THEN)):]
        hits = _INDEX.scan(rest)
    ends = {at for at, sizes in hits.get(_TOO, {}).items() if at + max(sizes) == len(rest)} | {
        at for at, sizes in hits.get(GROUPS["named"], {}).items() if at and at + max(sizes) == len(rest)}
    if not rest or not ends or len(rest) > 6:
        return None
    named = rest[:min(ends)]
    while len(named) > 1 and any(len(named) - 1 in _INDEX.scan(named).get(GROUPS[g], {}) for g in ("ka", "ko")):
        named = named[:-1]
    if not named or not last.actions:
        return None
    name, before = source[named[0].start:named[-1].end], last.actions[-1]
    if before.name == "open_settings" and (page := names.find_settings_page(name)):
        again = Action("open_settings", {"page": page})
    elif before.name in ("open_app", "open_url", "open_folder", "open") and is_known(name):
        again = open_target(name)
    elif before.name == "close_window" and names.find_app(name):
        again = Action("close_window", {"name": names.find_app(name)})
    elif before.name == "create_folder":
        again = Action("create_folder", {**before.params, "name": name})
    else:
        return None
    return Clause([again], last.rule, name, last.end, len(tokens), 5.0, 1, False)


def _readings(tokens: list[Token]) -> list[list[Token]]:
    """Different ways to divide the same sentence into words."""
    readings = [tokens]
    if tokens[0].text in _NAMES and len(tokens) > 1:
        readings.append(tokens[1:])  # "Ishara, open notepad"
    divided: list[Token] = []
    known = _INDEX.scan(tokens)
    whole_words = {at for spots in known.values() for at in spots}
    for at, token in enumerate(tokens):
        # What is left must be a word: જૂની is "old", not "of જૂ".
        ending = next((e for e in _ENDINGS if token.text.endswith(e) and sum(c.isalpha() for c in token.text[: -len(e)]) >= 2), None)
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

    @cache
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
            # "और फिर" can mean "and then", but "और फिर से" is "and again", so try
            # leaving out all of the joining words, some, or none.
            ways = [way for way in map(best_from, range(end, following + 1)) if way]
            if not ways:
                continue
            rest = max(ways, key=lambda way: way[0])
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
        if (leading and tokens[0].is_break) or (trailing and tokens[-1].is_break):
            tokens, changed = tokens[tokens[0].is_break:len(tokens) - tokens[-1].is_break], True
            continue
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


def _different(*versions: list[Token]) -> list[list[Token]]:
    found: list[list[Token]] = []
    for version in versions:
        if version not in found:
            found.append(version)
    return found


_WAKE = {roman(w) for w in ("ishara", "इशारा", "ઇશારા", "ઈશારા")}


def _without_wake(tokens: list[Token]) -> list[Token]:
    """Leave out "hey Ishara", when something follows."""
    for at in (0, 1):
        if len(tokens) > at + 2 and tokens[at].roman in _WAKE and (at == 0 or tokens[0].text in _MAY_BEGIN or tokens[0].roman in _CALLS):
            return tokens[at + 1:]
    return tokens


_CALLS = {roman(w) for w in ("he", "are", "suno", "हे", "अरे", "सुनो", "હે", "અરે", "સાંભળો")}


def _without_soft(tokens: list[Token]) -> list[Token]:
    """Drop words like "bhi", "ek baar" and "પણ" wherever they are."""
    skip: set[int] = set()
    for at, sizes in _INDEX.scan(tokens).get(_SOFT, {}).items():
        skip.update(range(at, at + max(sizes)))
    return [t for i, t in enumerate(tokens) if i not in skip]


def _match_clause(source: str, tokens: list[Token], start: int, end: int, language: str, nested: bool = False
                  ) -> Clause | None:
    whole = tokens[start:end]
    called = _without_wake(whole)
    lead = _trim(whole, True, False)
    tail = _trim(whole, False, True)
    both = _trim(whole, True, True)
    # The same words with less and less around them. The fullest reading that a
    # rule explains is best, so "ok" stays in "click ok" and goes in "ok, scroll".
    versions = [(words, _INDEX.scan(words)) for words in _different(whole, lead, tail, called, both, _without_soft(both), _without_soft(whole)) if words]

    def read(kind: str, words: list[Token]) -> object:
        return convert(kind, words, source, language)

    best: Clause | None = None
    for words, hits in versions:
        # "ને" is a short "and", but far more often it means "to" or nothing at all.
        joins = [at for group in (_AND, _THEN) for at in hits.get(group, {}) if words[at].text not in ("ને", "ne")]
        for rule in RULES:
            if words is called and words is not whole and rule.name != "type_text":
                continue  # "ishara band karo" means Ishara itself
            for pattern in rule.patterns:
                if pattern.ends_in_text and words is not whole and words is not lead:
                    continue  # what comes last is part of the text
                match = pattern.match(words, hits, read)
                if match is None:
                    continue
                free = len(words) - match.fixed
                score = 10 * match.fixed - 4 - 0.5 * free + 0.1 * rule.priority - 0.2 * (len(whole) - len(words))
                for slot, value in match.slots.items():
                    if isinstance(value, str) and slot in ("x", "y", "f", "g"):
                        if is_known(value) and rule.name not in ("use_known", "show_known"):
                            score += 8 * len(value.split())  # as good as a word of the command itself
                        elif slot in ("x", "y") and rule.name not in _TITLED and holds_a_verb(value, True):
                            score -= 14  # more than a name was caught
                if pattern.ends_in_text and match.indic and rule.name == "type_text":
                    score -= 1  # Hindi and Gujarati put it last: "hello likh do bhai"
                if pattern.starts_with_name and not match.indic:
                    score -= 5  # English puts the verb first, so "terms of use" is no request to use
                if joins and pattern.has_text and not pattern.ends_in_text:
                    score -= 9 * len(joins)  # "kholo ane ghadiyal" is hardly something to search for
                if pattern.has_text and not pattern.ends_in_text and rule.name != "teach":
                    if holds_a_verb(str(match.slots.get("q") or match.slots.get("text") or "")):
                        score -= 12  # nor is "chrome kholkar"
                if best is not None and score <= best.score:
                    continue
                if pattern.ends_in_text:
                    _keep_ending(match, pattern, source, words, next((t for t in tokens[end:] if not t.is_break), None))
                if rule.name == "type_text" and not pattern.ends_in_text:
                    match.slots["text"] = _with_its_edges(source, whole, str(match.slots["text"]))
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


# Rules whose names are given by the person, so they may be anything.
_TITLED = {"create_folder", "create_folder_in", "create_folder_there", "rename", "save_routine", "save_last_steps", "run_routine", "delete_routine", "name_it", "type_into"}
_STRONG = [GROUPS[name] for name in ("open", "close", "minimize", "maximize", "scroll", "type", "save", "copy", "paste", "screenshot")]
_ANY = [*_STRONG, *(GROUPS[name] for name in ("look", "takeout", "print", "delete", "send", "press", "click", "select", "restart", "switch", "install", "download", "translate"))]
_IN_PROGRESS = re.compile(r"(?:रहा|रही|रहे|गया|गई|गए|લાગ્યું|રહ્યો|રહી|રહ્યું|ગયું|ગઈ|ગયો)\s+(?:है|हैं|था|थी|छे|છે|હતું)(?:\s|$)|(?<!\S)(?:raha|rahi|rahe|gaya|gayi|gai)\s+(?:hai|hain|hu|hoon|h|che|chhe)(?:\s|$)")


@cache
def holds_a_verb(name: str, is_name: bool = False) -> bool:
    """True when what should be a name or a search contains an instruction, or a whole
    statement such as "it is raining". Names contain verbs less often than searches do."""
    words = tokenize(name)[1]
    if len(words) < 2:
        return False
    if _IN_PROGRESS.search(name):
        return True
    hits = _INDEX.scan(words)
    return any(indic and (size > 1 or len(words[at].text) > 3) for group in (_ANY if is_name else _STRONG)
               for at, sizes in hits.get(group, {}).items() for size, indic in sizes.items())


@cache
def is_all_verb(name: str) -> bool:
    """True when every word belongs to an instruction, so there is no name in it at all."""
    words = tokenize(name)[1]
    hits = _INDEX.scan(words)
    return any(len(words) in hits.get(group, {}).get(0, {}) and hits[group][0][len(words)] for group in _VERBS)


_BROWSERS = ("google chrome", "microsoft edge", "firefox")


# Said to Ishara these are only polite, but they may as well begin or end what is to be
# written: "hello world likho", "कल मिलते हैं भाई लिखो".
_MAY_BEGIN = {"hello", "hi", "hey", "ok", "okay", "please", "thanks", "thank", "you", "dear", "sir", "madam", "well", "हैलो", "हेलो", "हाय", "जी", "सर", "मैडम", "ठीक", "है", "प्लीज",
              "હેલો", "હાય", "જી", "સર", "પ્લીઝ"}
_MAY_END = {"bhai", "yaar", "yar", "bro", "sir", "madam", "ji", "please", "thanks", "भाई", "यार", "सर", "मैडम", "जी", "प्लीज", "ભાઈ", "યાર", "સર", "જી", "પ્લીઝ"}


def _with_its_edges(source: str, whole: list[Token], text: str) -> str:
    """Give the text back the words at its edges that were taken for politeness."""
    begin = source.find(text, whole[0].start)
    if begin < 0:
        return text
    end = begin + len(text)
    for token in reversed([t for t in whole if t.end <= begin]):
        if token.is_break or token.text not in _MAY_BEGIN:
            break
        begin = token.start
    for token in (t for t in whole if t.start >= end):
        if token.is_break or token.text not in _MAY_END:
            break
        end = token.end
    # "likh do bhai": this one comes after the verb
    return source[begin:end] if any(t.start >= end and not t.is_break for t in whole) else text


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
            if at == 0 and tokens[start].text.isascii() and tokens[start].text not in ("mai", "main", "me", "mein", "ma", "pe", "par"):  # "मैं" only sounds like "में"
                places += [((size, size + n), (size + n, count)) for n in (3, 2, 1) if size + n < count]  # in notepad ...
            if at >= 1 and 1 <= count - after <= 3:
                places.append(((after, count), (0, at)))  # ... in notepad
            for n in (3, 2, 1):  # "नमस्ते दुनिया नोटपैड में लिखो": the app stands between the text and the verb
                if at - n >= 1 and after < count and (app := _app_in(source, tokens, start + at - n, start + at)):
                    around = tokens[start:start + at - n] + tokens[start + after:end]
                    clause = _match_clause(source, around, 0, len(around), language, nested=True)
                    text = str(clause.actions[0].get("text")) if clause is not None and clause.rule.name == "type_text" else ""
                    if clause is not None and text and source.find(text, around[0].start) + len(text) <= tokens[start + at - n].start:
                        return Clause([Action("open_app", {"name": app}), *clause.actions], clause.rule, source[tokens[start].start:tokens[end - 1].end],
                                      start, end, clause.score + 10 * (n + size), clause.indic, False)
                    break
            for (app_from, app_to), (from_, to) in places:
                app = _app_in(source, tokens, start + app_from, start + app_to)
                if app is None:
                    continue
                clause = _match_clause(source, tokens, start + from_, start + to, language, nested=True)
                if clause is None or clause.rule.name in ("teach", "open_settings_page") or (
                        clause.rule.name == "go_back" and app_from == 0):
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
