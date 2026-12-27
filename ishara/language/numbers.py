"""Numbers as people say them: "50", "fifty five", "पचास", "પચાસ" or "pachaas"."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from .text import Token, attach, roman, script_of, to_latin

_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60,
         "seventy": 70, "eighty": 80, "ninety": 90}

# Unlike English, Hindi and Gujarati have a separate word for every number to 100.
_HINDI = ["शून्य|जीरो", "एक", "दो", "तीन", "चार", "पांच", "छह|छः|छे", "सात", "आठ", "नौ", "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह|पन्द्रह", "सोलह", "सत्रह", "अठारह|अट्ठारह", "उन्नीस", "बीस", "इक्कीस", "बाईस|बाइस", "तेईस|तेइस", "चौबीस", "पच्चीस|पचीस", "छब्बीस", "सत्ताईस|सत्ताइस", "अट्ठाईस|अठ्ठाइस", "उनतीस", "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस", "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चौवालीस|चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास", "पचास", "इक्यावन", "बावन", "तिरपन|तिरेपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन|अठ्ठावन", "उनसठ", "साठ", "इकसठ", "बासठ", "तिरसठ|तिरेसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर", "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उनासी|उन्यासी", "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी|अठासी", "नवासी", "नब्बे", "इक्यानवे|इक्यानबे", "बानवे|बानबे", "तिरानवे|तिरानबे", "चौरानवे|चौरानबे", "पंचानवे|पचानवे|पंचानबे", "छियानवे|छियानबे", "सत्तानवे|सत्तानबे", "अट्ठानवे|अट्ठानबे", "निन्यानवे|निन्यानबे", "सौ"]

_GUJARATI = ["શૂન્ય|ઝીરો", "એક", "બે", "ત્રણ", "ચાર", "પાંચ", "છ", "સાત", "આઠ", "નવ", "દસ|દશ", "અગિયાર", "બાર", "તેર", "ચૌદ", "પંદર", "સોળ", "સત્તર", "અઢાર", "ઓગણીસ", "વીસ|વીશ", "એકવીસ", "બાવીસ", "ત્રેવીસ", "ચોવીસ", "પચ્ચીસ|પચીસ", "છવ્વીસ", "સત્તાવીસ", "અઠ્ઠાવીસ|અઠ્યાવીસ", "ઓગણત્રીસ", "ત્રીસ", "એકત્રીસ", "બત્રીસ", "તેત્રીસ", "ચોત્રીસ", "પાંત્રીસ", "છત્રીસ", "સાડત્રીસ", "આડત્રીસ", "ઓગણચાલીસ", "ચાલીસ|ચાળીસ", "એકતાલીસ", "બેતાલીસ", "તેતાલીસ|ત્રેતાલીસ", "ચુંમાલીસ|ચુમ્માલીસ", "પિસ્તાલીસ", "છેતાલીસ", "સુડતાલીસ", "અડતાલીસ", "ઓગણપચાસ", "પચાસ", "એકાવન", "બાવન", "ત્રેપન", "ચોપન", "પંચાવન", "છપ્પન", "સત્તાવન", "અઠ્ઠાવન", "ઓગણસાઠ|ઓગણસાઇઠ", "સાઠ|સાઇઠ", "એકસઠ", "બાસઠ", "ત્રેસઠ", "ચોસઠ", "પાંસઠ", "છાસઠ", "સડસઠ", "અડસઠ", "અગણોસિત્તેર|ઓગણોસિત્તેર", "સિત્તેર", "એકોતેર", "બોતેર", "તોતેર", "ચુમોતેર", "પંચોતેર", "છોતેર", "સિત્યોતેર", "ઇઠ્યોતેર", "ઓગણાએંસી|અગણ્યાએંસી", "એંસી|એંશી", "એક્યાસી", "બ્યાસી", "ત્યાસી", "ચોર્યાસી", "પંચાસી", "છ્યાસી", "સિત્યાસી", "ઇઠ્યાસી", "નેવ્યાસી", "નેવું", "એકાણું", "બાણું", "ત્રાણું", "ચોરાણું", "પંચાણું", "છન્નું", "સત્તાણું", "અઠ્ઠાણું", "નવ્વાણું", "સો"]


def _native(word: str) -> str:
    """The word in its own script, minus marks that people leave out."""
    word = unicodedata.normalize("NFD", word).replace("़", "")
    return unicodedata.normalize("NFC", word).replace("ँ", "ं").replace("ઁ", "ં")


def _strict(word: str) -> str:
    """Latin spelling that keeps "th" and "t" apart.

    roman() treats them as one sound, which is right for commands and wrong
    here: saat is 7 and saath is 60.
    """
    word = to_latin(word)
    for pattern, replacement in ((r"aa+", "a"), (r"ee+", "i"), (r"oo+", "u"), (r"chh", "ch"),
                                 (r"w", "v"), (r"z", "j"), (r"([a-z])\1+", r"\1")):
        word = re.sub(pattern, replacement, word)
    return word


def _table(words: list[str], typed: dict[str, int]) -> dict[str, int]:
    table: dict[str, int] = {}
    for value, spellings in enumerate(words):
        for spelling in spellings.split("|"):
            table[_native(spelling)] = value
    for value, spellings in enumerate(words):
        for spelling in spellings.split("|"):
            table.setdefault(_strict(spelling), value)
    table.update({_strict(word): value for word, value in typed.items()})
    return table


# The last part lists typed spellings the rules above would miss or confuse.
HINDI = _table(_HINDI, {
    "panch": 5, "chhe": 6, "che": 6, "cheh": 6, "nau": 9, "gyarah": 11, "gyara": 11, "bara": 12,
    "tera": 13, "pandrah": 15, "pandra": 15, "sola": 16, "satra": 17, "athara": 18, "unnis": 19,
    "teis": 23, "teyis": 23, "pachis": 25, "tees": 30, "tis": 30, "saat": 7, "saath": 60,
    "assi": 80, "nabbe": 90, "sau": 100})
GUJARATI = _table(_GUJARATI, {
    "tran": 3, "panch": 5, "chha": 6, "chh": 6, "nav": 9, "agiyar": 11, "vis": 20, "tris": 30,
    "saat": 7, "saath": 60, "sitter": 70, "ensi": 80, "nevu": 90})

_ORDINALS = {
    1: "first 1st | पहल પહેલ", 2: "second 2nd | दूसर બીજ", 3: "third 3rd | तीसर ત્રીજ", 4: "fourth 4th | चौथ ચોથ",
    5: "fifth 5th | पांचव પાંચમ", 6: "sixth 6th | छठ છઠ્ઠ", 7: "seventh 7th | सातव સાતમ", 8: "eighth 8th | आठव આઠમ",
    9: "ninth 9th | नौव નવમ", 10: "tenth 10th | दसव દસમ", -1: "last | आखिर अंतिम છેલ્લ",
}
_ENGLISH_ORDINALS: dict[str, int] = {}
_INDIC_ORDINALS: dict[str, int] = {}
for _value, _words in _ORDINALS.items():
    _english, _indic = _words.split("|")
    _ENGLISH_ORDINALS.update(dict.fromkeys(_english.split(), _value))
    for _stem in _indic.split():
        # The ending follows the thing counted: दूसरा, दूसरी, दूसरे, બીજું, બીજો, બીજી, બીજા.
        _INDIC_ORDINALS.update({roman(form): _value for e in ("a", "i", "e", "u", "un", "o", "an", "")
                                for form in attach(_stem, e)})


def _word_value(token: Token, language: str) -> int | None:
    if token.text in _ONES:
        return _ONES.index(token.text)
    if token.text in _TENS:
        return _TENS[token.text]
    script = script_of(token.text)
    # "sattar" is 70 in Hindi but 17 in Gujarati, so the script decides, and for
    # typed Latin letters the person's own language does.
    if script == "gu" or (script == "en" and language == "gu"):
        order = (GUJARATI, HINDI)
    else:
        order = (HINDI, GUJARATI)
    keys = (_native(token.text), _strict(token.text)) if script != "en" else (_strict(token.text),)
    for table in order[:1] if script != "en" else order:
        for key in keys:
            if key in table:
                return table[key]
    return None


def parse_number(tokens: Sequence[Token], language: str = "en") -> int | None:
    """Read a whole run of words as one number, or return None."""
    if not tokens or len(tokens) > 4:
        return None
    if len(tokens) == 1:
        text = tokens[0].text.rstrip("%")
        sign = -1 if text.startswith("-") else 1
        if text.lstrip("-").isdigit() and len(text) <= 6:
            return sign * int(text.lstrip("-"))
        if "-" in text:  # twenty-five
            parts = [Token(p, roman(p), 0, 0) for p in text.split("-") if p]
            return parse_number(parts, language) if len(parts) > 1 else None
        return _word_value(tokens[0], language)

    words = [t.text for t in tokens]
    if words == ["a", "hundred"]:
        return 100
    if len(words) == 2 and words[1] == "hundred":
        first = _word_value(tokens[0], "en")
        return first * 100 if first and first < 10 else None
    if len(words) == 2 and words[0] in _TENS and words[1] in _ONES[1:10]:
        return _TENS[words[0]] + _ONES.index(words[1])
    if len(tokens) == 2 and tokens[1].roman in (roman("सौ"), roman("સો")):
        first = _word_value(tokens[0], language)
        return first * 100 if first and first < 10 else None
    return None


def parse_ordinal(token: Token) -> int | None:
    """"second", "दूसरा" or "બીજું" gives 2. "last" gives -1."""
    if token.text in _ENGLISH_ORDINALS:
        return _ENGLISH_ORDINALS[token.text]
    value = _INDIC_ORDINALS.get(token.roman)
    if value == 4 and token.text.startswith(("छ", "છ", "chh")):
        return None  # छोटा is small. Only चौथा is the fourth
    return value
