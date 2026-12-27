"""Amounts, sums, durations and times of day, as people say them in three languages.

    "25 times 48", "2000 का 15 प्रतिशत", "પચીસ ગુણ્યા ચાર"
    "half an hour", "डेढ़ घंटे", "10 મિનિટ"
    "6:30 pm", "कल सुबह साढ़े छह बजे", "સાંજે 5 વાગે"
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime, timedelta
from fractions import Fraction

from .numbers import word_value
from .text import Token, roman, tokenize

_BIG = {"hundred": 100, "thousand": 1000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "million": 1_000_000, "crore": 10_000_000, "crores": 10_000_000,
        **{roman(w): n for n, words in {100: "सौ સો", 1000: "हज़ार હજાર हजार", 100_000: "लाख લાખ", 10_000_000: "करोड़ કરોડ"}.items() for w in words.split()}}
# Hindi and Gujarati have words for one and a half, two and a half, and a quarter more or less.
_FIXED = {roman(w): v for v, words in {Fraction(3, 2): "डेढ़ દોઢ dedh", Fraction(5, 2): "ढाई અઢી dhai adhi", Fraction(1, 2): "आधा आधे आधी અડધો અડધા અડધી અડધું aadha adha half"}.items()
          for w in words.split()}
_SHIFTED = {roman(w): v for v, words in {Fraction(1, 2): "साढ़े સાડા saadhe sade", Fraction(1, 4): "सवा સવા sava", Fraction(-1, 4): "पौने પોણા paune pona"}.items() for w in words.split()}
_POINT = {"point", roman("दशमलव"), roman("પોઇન્ટ"), roman("पॉइंट")}


def read_amount(tokens: Sequence[Token], language: str = "en") -> Fraction | None:
    """ "2.5", "two hundred and fifty", "डेढ़ सौ", "સાડા ત્રણ હજાર". None if it is not one amount."""
    if not tokens or len(tokens) > 9:
        return None
    total, current, seen, shift = Fraction(0), Fraction(0), False, Fraction(0)
    decimals = ""
    for at, token in enumerate(tokens):
        text = token.text.rstrip("%")
        if decimals:
            digit = text if text.isdigit() else str(word_value(token, language))
            if not digit.isdigit():
                return None
            decimals += digit
        elif re.fullmatch(r"\d+(?:\.\d+)?", text) and len(text) <= 15:
            if current:
                return None
            current, seen = Fraction(text), True
        elif token.roman in _POINT and at + 1 < len(tokens):
            decimals = "."
        elif text in _BIG or token.roman in _BIG:
            size = _BIG.get(text) or _BIG[token.roman]
            value = (current if seen and current else Fraction(1)) + shift
            shift, seen = Fraction(0), True
            if size == 100:
                current = value * 100
            else:
                total, current = total + value * size, Fraction(0)
        elif token.roman in _SHIFTED and at + 1 < len(tokens):
            shift = _SHIFTED[token.roman]
        elif token.roman in _FIXED and not current:
            current, seen = _FIXED[token.roman], True
        elif (text == "and" and seen and at + 1 < len(tokens)) or (text == "a" and at + 1 < len(tokens) and tokens[at + 1].text in _BIG):
            continue
        else:
            value = word_value(token, language)
            if value is None and "-" in text:  # twenty-five
                parts = [word_value(Token(p, roman(p), 0, 0), language) for p in text.split("-")]
                value = sum(p for p in parts if p is not None) if parts and None not in parts else None
            # "Twenty five" adds up, "five twenty" does not.
            if value is None or (current and not (current % 100 == 0 or (20 <= current % 100 < 100 and current % 10 == 0 and 0 < value < 10))):
                return None
            current, seen = current + value, True
    if len(decimals) == 1 or not seen:
        return None
    return total + current + shift + (Fraction(f"0{decimals}") if decimals else 0)


# --- Sums ----------------------------------------------------------------------------------------------------

_OPERATORS: dict[tuple[str, ...], str] = {}
for _sign, _words in {
    "+": "plus, added to, प्लस, जोड़, जमा, धन, વત્તા, પ્લસ, ઉમેરો",
    "-": "minus, less, माइनस, घटा, ऋण, ઓછા, બાદ, માઇનસ",
    "*": "times, into, multiplied by, multiply by, x, गुणा, गुना, इंटू, ગુણ્યા, ગુણા, ગુણિયા, ઇન્ટુ, guna, gunya",
    "/": "divided by, divide by, upon, over, by, भाग, भागा, बटा, डिवाइडेड बाय, બાય, ભાગ્યા, ભાગે, ભાગિયા, ભાગ, bhag, bhagya",
}.items():
    for _phrase in _words.split(","):
        _OPERATORS[tuple(roman(w) for w in _phrase.split())] = _sign
_PERCENT = {roman(w) for w in ["percent", "percentage", "%", "प्रतिशत", "परसेंट", "फीसदी", "ટકા", "પરસેન્ટ", "taka", "pratishat"]}
_OF = {roman(w) for w in ["of", "का", "की", "के", "નું", "નો", "ની", "ના", "ka", "ke", "ki", "nu", "no", "na", "ni"]}
_SYMBOLS = {"×": "*", "÷": "/", "−": "-", "–": "-", "·": "*", "*": "*", "/": "/", "+": "+", "-": "-", "x": "*"}
_FIRST = {"add": "+", "sum": "+", "multiply": "*", "product": "*", "divide": "/", "subtract": "-"}
# "5 को 6 से गुणा करो", "100 માંથી 35 બાદ કરો": both numbers, and then what to do with them.
_LAST: dict[str, str] = {}
for _sign, _words in {"+": "जोड़ो जोड़ दो जोड़ना जोड़ योग સરવાળો ઉમેરો jodo sarvalo", "-": "घटाओ घटा घटाना બાદ બાદબાકી ઘટાડો ghatao bad",
                      "*": "गुणा गुना ગુણો ગુણાકાર ગુણી guna guno gunakar", "/": "भाग भागो ભાગો ભાગાકાર ભાગી bhag bhago bhagakar"}.items():
    _LAST.update({roman(w): _sign for w in _words.split() if len(w) > 2})
_LINKS = {roman(w) for w in ["को", "से", "और", "में", "का", "का", "की", "के", "વડે", "થી", "ને", "અને", "માંથી", "માં", "નો", "ની", "થી", "ko", "se", "aur", "vade", "thi", "ne", "ane", "mathi", "and", "by", "with", "from"]} | {","}
_DO = {roman(w) for w in ["करो", "कर", "करें", "कीजिए", "दो", "दीजिए", "करना", "करके", "કરો", "કર", "કરજો", "કરી", "આપો", "દો", "karo", "kar", "do", "kari"]}


def _pieces(raw: str) -> list[Token | str]:
    """Words, and the signs that stand between them."""
    raw = re.sub(r"(?<=\d),(?=\d{2,3}(?!\d))", "", raw.lower()).rstrip(" ?=.")
    raw = re.sub(r"(?<=\d)\s*([x×÷−–*/+-])\s*(?=\d)", r" \1 ", raw)
    found: list[Token | str] = []
    for part in raw.split():
        if part in _SYMBOLS:
            found.append(_SYMBOLS[part])
        else:
            found += tokenize(part)[1]
    return found


def read_sum(raw: str, language: str = "en") -> str | None:
    """The sum in signs, such as "25*48". None unless every word belongs to it."""
    pieces = _pieces(raw)
    if not 2 <= len(pieces) <= 24:
        return None
    first = pieces[0]
    if isinstance(first, Token) and (sign := _FIRST.get(first.text)):
        return _two_and_a_word(pieces[1:], sign, language, swapped=sign == "-")
    if raw.strip().lower() in ("one by one", "two by two"):
        return None
    return _signs_between(pieces, language) or _two_and_a_word(pieces, None, language)


def _signs_between(pieces: list[Token | str], language: str) -> str | None:
    """ "25 times 48", "15 percent of 2000" and "2000 का 15 प्रतिशत"."""
    parts: list[str] = []
    run: list[Token] = []

    def close() -> bool:
        nonlocal run
        value = read_amount(run, language)
        if value is None:
            return False
        parts.append(_plain(value))
        run = []
        return True

    at = 0
    while at < len(pieces):
        piece = pieces[at]
        if isinstance(piece, str):
            if not close():
                return None
            parts.append(piece)
            at += 1
            continue
        ending_percent = piece.text.endswith("%") and len(piece.text) > 1
        following = pieces[at + 1] if at + 1 < len(pieces) else None
        if (piece.roman in _PERCENT or ending_percent) and isinstance(following, Token) and following.roman in _OF:
            if ending_percent:
                run.append(piece)
            if not close():
                return None
            parts += ["/", "100", "*"]  # 15 percent of 2000
            at += 2
            continue
        if piece.roman in _OF and run and at + 2 <= len(pieces) - 1 and isinstance(pieces[-1], Token) and (
                pieces[-1].roman in _PERCENT or pieces[-1].text.endswith("%")):
            tail = [p for p in pieces[at + 1:] if isinstance(p, Token) and p.roman not in _PERCENT]
            if not close() or (value := read_amount(tail, language)) is None:
                return None
            parts += ["*", _plain(value), "/", "100"]  # 2000 का 15 प्रतिशत
            return "".join(parts)
        for size in (3, 2, 1):
            words = tuple(p.roman for p in pieces[at:at + size] if isinstance(p, Token))
            if len(words) == size and (sign := _OPERATORS.get(words)) and run and at + size < len(pieces):
                if not close():
                    return None
                parts.append(sign)
                at += size
                break
        else:
            run.append(piece)
            at += 1
    return "".join(parts) if run and close() and len(parts) >= 3 else None


def _two_and_a_word(pieces: list[Token | str], sign: str | None, language: str, swapped: bool = False) -> str | None:
    """ "Divide 100 by 5" and "100 को 5 से भाग दो"."""
    tokens = [p for p in pieces if isinstance(p, Token)]
    if len(tokens) != len(pieces):
        return None
    while tokens and tokens[-1].roman in _DO:
        tokens.pop()
    if sign is None:
        if not tokens or (sign := _LAST.get(tokens[-1].roman)) is None:
            return None
        tokens.pop()
    numbers: list[Fraction] = []
    run: list[Token] = []
    for token in [*tokens, None]:
        if token is None or token.roman in _LINKS or token.text in ("of", ","):
            if run:
                if (value := read_amount(run, language)) is None:
                    return None
                numbers.append(value)
                run = []
        else:
            run.append(token)
    if len(numbers) < 2 or (len(numbers) > 2 and sign not in "+*"):
        return None
    if swapped:  # subtract 5 from 20
        numbers.reverse()
    return sign.join(_plain(n) for n in numbers)


def _plain(value: Fraction) -> str:
    """A number that can be read back exactly: 12, 2.5 or (1/3)."""
    if value.denominator == 1:
        return str(value.numerator)
    text = f"{float(value):.10f}".rstrip("0")
    return text if Fraction(text) == value else f"({value.numerator}/{value.denominator})"


_SUM = re.compile(r"\s*(\d+(?:\.\d+)?|[()+\-*/])")


def work_out(expression: str) -> Fraction:
    """The result. Only numbers, the four signs and brackets are understood, and nothing is run.
    Raises ValueError for anything else, and ZeroDivisionError."""
    if len(expression) > 200:
        raise ValueError(expression[:40])
    parts, end = [], 0
    while end < len(expression.rstrip()):
        if (found := _SUM.match(expression, end)) is None:
            raise ValueError(expression)
        parts.append(found[1])
        end = found.end()
    parts.append("")

    def take(allowed: str) -> str | None:
        return parts.pop(0) if parts[0] and parts[0] in allowed else None

    def factor(depth: int) -> Fraction:
        if depth > 20:
            raise ValueError(expression)
        if take("-"):
            return -factor(depth + 1)
        if take("("):
            value = total(depth + 1)
            if not take(")"):
                raise ValueError(expression)
            return value
        if not parts[0] or not parts[0][0].isdigit():
            raise ValueError(expression)
        return Fraction(parts.pop(0))

    def product(depth: int) -> Fraction:
        value = factor(depth)
        while sign := take("*/"):
            value = value * factor(depth) if sign == "*" else value / factor(depth)
        return value

    def total(depth: int) -> Fraction:
        value = product(depth)
        while sign := take("+-"):
            value = value + product(depth) if sign == "+" else value - product(depth)
        return value

    result = total(0)
    if parts != [""]:
        raise ValueError(expression)
    return result


def show_number(value: Fraction) -> str:
    """12,34,567.89, with the digits grouped as in India."""
    rounded = round(value, 4)
    whole, _, rest = (f"{abs(float(rounded)):.4f}" if rounded.denominator != 1 else str(abs(rounded.numerator))).partition(".")
    if len(whole) > 3:
        head = whole[:-3]
        whole = ",".join([*(head[max(0, i - 2):i] for i in range(len(head), 0, -2))][::-1]) + "," + whole[-3:]
    rest = rest.rstrip("0")
    return ("-" if value < 0 else "") + whole + (f".{rest}" if rest else "")


def show_sum(expression: str) -> str:
    """ "2000*15/100" as people write it."""
    shown = re.sub(r"\d+(?:\.\d+)?", lambda m: show_number(Fraction(m[0])), expression)
    for sign, pretty in (("*", " × "), ("/", " ÷ "), ("+", " + "), ("-", " − ")):
        shown = shown.replace(sign, pretty)
    return " ".join(shown.split())


# --- Durations -------------------------------------------------------------------------------------------------------

_UNITS = {roman(w): size for size, words in {
    1: "second seconds sec secs सेकंड सेकेंड सेकेंड्स સેકન્ડ સેકંડ", 60: "minute minutes min mins मिनट मिनिट મિનિટ મિનીટ",
    3600: "hour hours hr hrs घंटा घंटे घंटों કલાક કલાકો ghanta ghante kalak", 86400: "day days दिन દિવસ din divas"}.items() for w in words.split()}


def read_duration(tokens: Sequence[Token], language: str = "en") -> int | None:
    """Seconds in "10 minutes", "an hour and a half", "डेढ़ घंटे" or "1 કલાક 20 મિનિટ"."""
    words: list[Token] = []
    for token in tokens:
        if "-" in token.text:  # a 10-minute timer
            words += [Token(p, roman(p), token.start, token.end) for p in token.text.split("-") if p]
        elif token.is_break:
            return None
        else:
            words.append(token)
    total, run, last = Fraction(0), [], 0
    for token in words:
        if (size := _UNITS.get(token.roman)) and not (token.roman == "min" and not run):
            kept = [t for t in run if t.text not in ("a", "an", "of", "and") and t.roman not in (roman("और"), roman("અને"))] if len(run) > 1 else run
            if len(run) == 1 and run[0].text in ("a", "an"):
                value: Fraction | None = Fraction(1)
            elif [t.text for t in run] in (["a", "couple", "of"], ["couple", "of"]):
                value = Fraction(2)
            elif "quarter" in [t.text for t in kept]:
                value = Fraction(1, 4)
            elif len(run) >= 3 and [t.text for t in run[-3:]] == ["and", "a", "half"]:  # one and a half hours
                value = read_amount(run[:-3], language)
                value = value + Fraction(1, 2) if value is not None else None
            else:
                value = read_amount(kept, language)
            if value is None:
                return None
            total, run, last = total + value * size, [], size
        else:
            run.append(token)
    if run:  # an hour and a half
        if not (last and [t.text for t in run] == ["and", "a", "half"]):
            return None
        total += Fraction(last, 2)
    return round(total) if 1 <= total <= 366 * 86400 else None


# --- Times of day ----------------------------------------------------------------------------------------------------------

_MORNING, _NOON, _EVENING, _NIGHT = "morning", "noon", "evening", "night"
_PARTS = {roman(w): part for part, words in {
    _MORNING: "am a.m a.m. morning सुबह सवेरे સવારે સવારના subah savare", _NOON: "afternoon दोपहर બપોરે બપોરના dopahar bapore",
    _EVENING: "pm p.m p.m. evening शाम સાંજે સાંજના sham shaam sanje", _NIGHT: "night tonight रात રાત્રે રાતે રાતના raat raate ratre"}.items() for w in words.split()}
_TOMORROW = {roman("tomorrow"), *(roman(w) for w in ["कल", "કાલે", "આવતીકાલે", "kal", "kale"])}
_TODAY = {roman("today"), roman("tonight"), *(roman(w) for w in ["आज", "આજે", "aaj", "aaje"])}
_OCLOCK = {roman(w) for w in ["बजे", "બજે", "વાગે", "વાગ્યે", "વાગ્યા", "baje", "vage", "vagye", "vagya", "o'clock", "oclock"]}
_FILLING = {roman(w) for w in ["the", "in", "at", "को", "के", "की", "का", "પર", "ને", "ના", "ko", "ke", "ka", "of", "this"]}


def _together(tokens: Sequence[Token]) -> list[Token]:
    """Speech recognition writes "six p m" and not "6 pm"."""
    joined: list[Token] = []
    for token in tokens:
        if token.text in ("m", "m.") and joined and joined[-1].text in ("a", "p", "a.", "p."):
            half = joined.pop()
            token = Token(f"{half.text[0]}m", f"{half.text[0]}m", half.start, token.end)
        joined.append(token)
    return joined


def read_clock(tokens: Sequence[Token], language: str = "en") -> str | None:
    """A time of day as "18:30". With a "?" when it could be morning or evening, and
    "tomorrow " in front when that was said."""
    if not tokens or len(tokens) > 8 or any(t.is_break for t in tokens):
        return None
    part, day, spoken, rest = "", "", False, []
    tokens = _together(tokens)
    for token in tokens:
        joined = re.fullmatch(r"(\d{1,2}(?:[:.]\d{2})?)(am|pm|a\.m|p\.m)\.?", token.text)
        if joined:  # 6pm
            rest.append(Token(joined[1], joined[1], token.start, token.end))
            part = _MORNING if joined[2][0] == "a" else _EVENING
        elif token.roman in _TOMORROW:
            day = "tomorrow "
        elif token.roman in _PARTS:
            part = _PARTS[token.roman]
        elif token.roman in _TODAY:
            continue
        elif token.roman in _OCLOCK:
            spoken = True
        elif token.roman not in _FILLING:
            rest.append(token)
    words = [t.text for t in rest]
    if words in (["noon"], ["midday"]):
        return f"{day}12:00"
    if words == ["midnight"]:
        return f"{day}00:00"
    hour, minute = -1, 0
    if len(rest) == 1 and (exact := re.fullmatch(r"(\d{1,2})[:.](\d{2})", words[0])):
        hour, minute = int(exact[1]), int(exact[2])
        spoken = True
    elif len(rest) >= 3 and words[1] in ("past", "to") and words[0] in ("half", "quarter"):
        value = read_amount(rest[2:], language)
        if value is None or value.denominator != 1:
            return None
        minutes = 30 if words[0] == "half" else 15
        hour, minute = (int(value), minutes) if words[1] == "past" else ((int(value) - 1) % 12 or 12, 60 - minutes)
        spoken = True
    elif (value := read_amount(rest, language)) is not None:
        hour, minute = int(value), round((value - int(value)) * 60)
    elif len(rest) == 2 and all(re.fullmatch(r"\d{1,2}", w) for w in words):  # 6 30
        hour, minute = int(words[0]), int(words[1])
    elif len(rest) in (2, 3) and (value := read_amount(rest[:1], language)) is not None and (more := read_amount(rest[1:], language)) is not None:
        hour, minute = int(value), int(more)  # six thirty
        spoken = spoken or bool(part)
    if not (0 <= hour <= 23 and 0 <= minute <= 59) or (hour > 12 and part == _MORNING):
        return None
    if part == _MORNING:
        hour %= 12
    elif part in (_NOON, _EVENING) and hour < 12:
        hour += 12
    elif part == _NIGHT and hour <= 12:
        hour = hour + 12 if 7 <= hour < 12 else hour % 12  # 9 at night is 21:00, and 2 at night is 2:00
        if tokens[0].roman in _TODAY and hour < 7:
            day = "tomorrow "
    unsure = not part and 1 <= hour <= 12 and not (len(words) == 1 and words[0].startswith("0"))
    return f"{day}{hour:02}:{minute:02}{'?' if unsure else ''}"


def next_time(at: str, now: datetime) -> datetime:
    """When a time like "18:30", "06:00?" or "tomorrow 07:15" comes next. ValueError if it is none."""
    found = re.fullmatch(r"(tomorrow )?([01]?\d|2[0-3]):([0-5]\d)(\?)?", at.strip())
    if not found:
        raise ValueError(at)
    day = now + timedelta(days=1) if found[1] else now
    hour, minute = int(found[2]), int(found[3])
    hours = {hour, (hour + 12) % 24} if found[4] else {hour}
    if found[1] and found[4]:
        hours = {hour % 12 if hour % 12 >= 5 else hour % 12 + 12}  # "tomorrow at 7" is the morning, "tomorrow at 3" is not
    options = [day.replace(hour=h, minute=minute, second=0, microsecond=0) for h in hours]
    if not found[1]:
        options = [o if o > now else o + timedelta(days=1) for o in options]
    return min(options)
