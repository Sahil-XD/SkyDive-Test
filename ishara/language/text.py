"""Turn speech or typing in three scripts into one comparable form.

The same command can arrive as "खोलो", "ખોલો" or "kholo". Writing rules for each
spelling would triple the work and still miss variants, so every word is reduced
to a common Latin spelling first:

    Gujarati script --> Devanagari --> Latin --> one agreed spelling
    typed Hinglish  -------------------> Latin --> one agreed spelling

Two levels of looseness are used:

* roman("आवाज़") == roman("awaaz") == "avaj"     same word, different spelling
* sound_key("क्रोम") == sound_key("chrome") == "krm"   names, where the English
  spelling and the Indian spelling only share their consonants
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

# Gujarati letters sit in the same order as Devanagari ones, 0x180 further on.
_GUJARATI = range(0x0A80, 0x0B00)
_DEVANAGARI = range(0x0900, 0x0980)

_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri",
    "ऍ": "e", "ए": "e", "ऐ": "ai", "ऑ": "o", "ओ": "o", "औ": "au", "ऎ": "e", "ऒ": "o",
}
_SIGNS = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri", "ॅ": "e",
    "े": "e", "ै": "ai", "ॉ": "o", "ो": "o", "ौ": "au", "ॆ": "e", "ॊ": "o",
}
_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
}
_VIRAMA = "्"
_NASAL = "ंँ"
_NUKTA = "़"

# Characters that may sit inside one word: wi-fi, example.com, ctrl+s, don't.
_INNER = r"[.@\-_/:+#'’&%\\~=?]"
_WORD = re.compile(
    rf"[^\W_]\w*(?:[\u0900-\u0903\u093a-\u094f\u0a81-\u0a83\u0abc-\u0acd]\w*)*"
    rf"(?:{_INNER}+[^\W_][\w\u0900-\u094f\u0a81-\u0acd]*)*[+#%]*",
    re.UNICODE,
)
_BREAK = re.compile(r"[,;।॥\n]|[.!?](?=\s|$)")


def script_of(text: str) -> str:
    """Return 'hi', 'gu' or 'en' from the script most letters are written in."""
    counts = {"hi": 0, "gu": 0, "en": 0}
    for char in text:
        code = ord(char)
        if code in _DEVANAGARI:
            counts["hi"] += 1
        elif code in _GUJARATI:
            counts["gu"] += 1
        elif char.isalpha():
            counts["en"] += 1
    return max(counts, key=lambda k: (counts[k], k == "en"))


def _clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", text)
    return text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')


def _ascii_digits(text: str) -> str:
    return "".join(
        str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() else c for c in text
    )


def to_devanagari(text: str) -> str:
    """Rewrite Gujarati letters as the matching Devanagari letters."""
    return "".join(chr(ord(c) - 0x180) if ord(c) in _GUJARATI else c for c in text)


@lru_cache(maxsize=8192)
def to_latin(text: str) -> str:
    """Spell Hindi or Gujarati script in Latin letters. Other text is unchanged."""
    text = to_devanagari(unicodedata.normalize("NFC", text))
    # The dot below only marks borrowed sounds (ज़ फ़), and people skip it freely.
    text = unicodedata.normalize("NFD", text).replace(_NUKTA, "")
    out: list[str] = []
    i = 0
    while i < len(text):
        char = text[i]
        if char in _CONSONANTS:
            out.append(_CONSONANTS[char])
            following = text[i + 1] if i + 1 < len(text) else ""
            if following == _VIRAMA:
                i += 1
            elif following in _SIGNS:
                out.append(_SIGNS[following])
                i += 1
            elif following and (following in _CONSONANTS or following in _NASAL or following in _VOWELS):
                # The unwritten "a". It is silent at the end of a word, and also
                # in the middle when the next letter carries its own vowel
                # (नोटपैड is "notpad", not "notapad").
                after = text[i + 2] if i + 2 < len(text) else ""
                started = any(p[-1] in "aeiou" for p in out[:-1] if p)
                if not (started and following in _CONSONANTS and after in _SIGNS):
                    out.append("a")
        elif char in _VOWELS:
            out.append(_VOWELS[char])
        elif char in _SIGNS:
            out.append(_SIGNS[char])
        elif char in _NASAL:
            # Inside a word it is an n. At the end it only colours the vowel, and
            # people leave it out in typing: नहीं is "nahi", કરવું is "karvu".
            if i + 1 < len(text) and text[i + 1].isalpha():
                out.append("n")
        elif char == "ः":
            out.append("h")
        elif char != _VIRAMA:
            out.append(char)
        i += 1
    return "".join(out)


_ROMAN_RULES = [
    (re.compile(p), r)
    for p, r in (
        (r"aai(?=[^aeiou])", "ax"),  # टाइप must not become टैप. The x only marks the difference
        (r"chh", "c"), (r"ch", "c"), (r"ph", "f"), (r"(?<!a)x", "ks"), (r"q", "k"),
        (r"w", "v"), (r"z", "j"), (r"sh", "s"),
        (r"([kgcjtdpb])h", r"\1"),  # bandh = band, khol = kol
        (r"aa+", "a"), (r"ee+|ii+|iy(?=[aeiou])", "i"), (r"oo+|uu+", "u"),
        (r"ai|ei|ae|ay(?![aeiou])", "e"), (r"au|ou", "o"),
        (r"([a-z])\1+", r"\1"),  # pakka = paka
        (r"(?<=[aeiou])h$", ""),  # barah = bara
        (r"m(?=[bp])", "n"),
        (r"eh(?=[a-z])", "ah"),  # pehla = pahla
    )
]


# How words are shortened in messages.
_SHORT = {"kr": "kar", "kro": "karo", "krdo": "kardo", "krna": "karna", "krke": "karke", "krne": "karne", "krde": "karde",
          "kru": "karu", "krte": "karte", "krta": "karta", "nhi": "nahi", "mt": "mat", "yr": "yaar", "mje": "mujhe",
          "muje": "mujhe", "kse": "kaise", "bnd": "band", "bnao": "banao", "vol": "volume", "mein": "me", "nahin": "nahi",
          "hain": "hai", "yahan": "yaha", "kahan": "kaha", "wahan": "vaha", "yahaan": "yaha", "kahaan": "kaha", "haan": "ha",
          "han": "ha", "hoon": "hu", "hun": "hu", "karein": "kare", "karen": "kare",
          "sb": "sab", "sbse": "sabse", "tk": "tak", "h": "hai", "k": "ke", "rha": "raha", "rhi": "rahi", "rhe": "rahe", "bna": "bana",
          "chla": "chala", "chlao": "chalao", "lga": "laga", "lgao": "lagao", "hta": "hata", "htao": "hatao", "khl": "khol", "khlo": "kholo",
          "भाई": "bhaiya", "ભાઈ": "bhaiya", "bhai": "bhaiya", "भइया": "bhaiya", "भैया": "bhaiya", "भाइ": "bhaiya", "bhaiyya": "bhaiya",
          "bjao": "bajao", "jldi": "jaldi", "dkhao": "dikhao", "dikha": "dikha", "mjhe": "mujhe", "aur": "aur", "ek": "ek"}
_CONTRACTIONS = {"whats": "what's", "wheres": "where's", "hows": "how's", "dont": "don't", "cant": "can't", "im": "i'm",
                 "lets": "let's", "plz": "please", "pls": "please"}


@lru_cache(maxsize=8192)
def roman(word: str) -> str:
    """One agreed spelling for a Hindi or Gujarati word, however it was written."""
    word = to_latin(_SHORT.get(word.lower(), word.lower()))
    for pattern, replacement in _ROMAN_RULES:
        word = pattern.sub(replacement, word)
    return word


def attach(stem: str, ending: str) -> list[str]:
    """Join an ending to a word stem, in the ways people pronounce it.

    The weak "a" before the last letter drops out when a vowel follows, so
    mokal + i is said "mokli" and doosar + a is "doosra". Both are kept.
    """
    stem = to_latin(stem)
    forms = [stem + ending]
    if ending[:1] in tuple("aeiou") and re.search(r"[aeiou][^aeiou]+a[^aeiou]+$", stem):
        forms.append(re.sub(r"a([^aeiou]+)$", r"\1", stem) + ending)
    return forms


_SOUND_RULES = [
    (re.compile(p), r)
    for p, r in (
        (r"[^a-z0-9]", ""), (r"^kn", "n"), (r"^wr", "r"), (r"^ps", "s"),
        (r"tch", "C"), (r"chr", "kr"), (r"sch", "sk"), (r"chh?", "C"), (r"tion|sion", "Sn"),
        (r"sh", "S"), (r"ph", "f"), (r"ght", "t"), (r"dge", "j"), (r"ck", "k"), (r"qu?", "k"),
        (r"x", "ks"), (r"c(?=[eiy])", "s"), (r"c", "k"), (r"z", "j"), (r"^wh?", "v"),
        (r"(?<=[aeiou])w(?![aeiou])", ""), (r"wh?", "v"),
        (r"([kgjtdpbs])h", r"\1"), (r"(?<=[a-zCS])h", ""),
        (r"(?<=[bcdfgjklmnprstvCS])y", "i"), (r"(?<=[aeiou])y", ""),
        (r"m(?=[bp])", "n"),
        (r"^[aeiou]+", "A"), (r"([a-zCS])\1+", r"\1"), (r"[aeiou]", ""),
    )
]


@lru_cache(maxsize=16384)
def sound_key(text: str) -> str:
    """The consonant skeleton of a name, the same for its English and Indian spelling."""
    keys = []
    for word in to_latin(text.lower()).split():
        for pattern, replacement in _SOUND_RULES:
            word = pattern.sub(replacement, word)
        keys.append(word)
    return " ".join(k for k in keys if k)


@dataclass(frozen=True)
class Token:
    """One word, with where it came from so the original text can be recovered."""

    text: str  # lower case, ASCII digits, original script
    roman: str
    start: int
    end: int

    @property
    def is_break(self) -> bool:
        return self.text == ","


def tokenize(text: str) -> tuple[str, list[Token]]:
    """Split text into words. Returns the cleaned text the positions refer to."""
    text = _clean(text)
    tokens: list[Token] = []
    position = 0
    while position < len(text):
        word = _WORD.match(text, position)
        if word:
            raw = _ascii_digits(word.group().lower())
            tokens.append(Token(_CONTRACTIONS.get(raw, raw), roman(raw), word.start(), word.end()))
            position = word.end()
            continue
        pause = _BREAK.match(text, position)
        if pause:
            if tokens and not tokens[-1].is_break:
                tokens.append(Token(",", ",", pause.start(), pause.end()))
            position = pause.end()
            continue
        position += 1
    while tokens and tokens[-1].is_break:
        tokens.pop()
    return text, tokens


def normalize(text: str) -> str:
    """Lower case, single spaces, no punctuation. For comparing names."""
    return " ".join(t.text for t in tokenize(text)[1] if not t.is_break)


@lru_cache(maxsize=65536)
def edit_similarity(a: str, b: str) -> float:
    """How alike two strings are, from 0 to 1, counting swapped letters as one slip."""
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    if abs(len(a) - len(b)) > 0.6 * max(len(a), len(b)):
        return 0.0
    before_last: list[int] = []
    last = list(range(len(b) + 1))
    for i, char_a in enumerate(a, 1):
        row = [i]
        for j, char_b in enumerate(b, 1):
            cost = min(last[j] + 1, row[j - 1] + 1, last[j - 1] + (char_a != char_b))
            if i > 1 and j > 1 and char_a == b[j - 2] and a[i - 2] == char_b:
                cost = min(cost, before_last[j - 2] + 1)
            row.append(cost)
        before_last, last = last, row
    return 1.0 - last[-1] / max(len(a), len(b))


@dataclass(frozen=True)
class NameForms:
    """A name in each of the forms that comparing needs, worked out once."""

    plain: str
    joined: str
    sound: str
    roman: str
    english: bool


@lru_cache(maxsize=16384)
def name_forms(name: str) -> NameForms:
    plain = normalize(name)
    joined = plain.replace(" ", "")
    return NameForms(plain, joined, sound_key(plain).replace(" ", ""), roman(joined), script_of(plain) == "en")


def name_similarity(a: str, b: str) -> float:
    """How likely two names mean the same thing, across scripts. From 0 to 1."""
    return forms_similarity(name_forms(a), name_forms(b))


def forms_similarity(a: NameForms, b: NameForms) -> float:
    if not a.joined or not b.joined:
        return 0.0
    if a.plain == b.plain:
        return 1.0
    if a.joined == b.joined:
        return 0.98
    shortest = min(len(a.sound), len(b.sound))
    if a.sound == b.sound:
        # Two consonants prove little: "fl" is file, fill, full and fly.
        sound = 0.95 if shortest >= 3 else 0.80 if shortest == 2 else 0.5
    elif shortest >= 3 and a.sound.rstrip("s") == b.sound.rstrip("s"):
        sound = 0.92  # download and downloads
    else:
        sound = edit_similarity(a.sound, b.sound) * (0.8 if shortest < 4 else 0.92)
    if a.english and b.english:
        # Both already in English letters, so spelling is the better witness.
        return max(edit_similarity(a.joined, b.joined), sound * 0.88)
    return max(sound, edit_similarity(a.roman, b.roman))
