"""What must not be written down or sent anywhere: passwords, codes and the numbers of cards and papers."""

from __future__ import annotations

import re

from ..desktop.base import Control

_HI, _GU = r"[\u0900-\u097f]", r"[\u0a80-\u0aff]"  # \b does not know Hindi and Gujarati vowel signs
SECRET_BOX = re.compile(
    r"passw|passcode|pass ?phrase|\bpin\b|\botp\b|one.?time|\bcvv|\bcvc|card.?num|security code|verification code|login code|\b2fa\b|"
    rf"पासवर्ड|ओटीपी|(?<!{_HI})पिन(?!{_HI})|सीवीवी|પાસવર્ડ|ઓટીપી|(?<!{_GU})પિન(?!{_GU})|સીવીવી", re.I)  # fmt: skip
HIDDEN = "••••"
# Harmless to type, and nobody else's business.
_PERSONAL_NUMBER = re.compile(r"(?:account|a/c|passport|licen[cs]e|customer|policy) ?(?:number|no\b|id\b)|aadhaar|aadhar|\bpan\b|\bupi id\b|\bifsc\b|"
                              r"खाता (?:संख्या|नंबर)|आधार|ખાતા નંબર|આધાર", re.I)


def is_private(control: Control | None) -> bool:
    """True for a box that holds a password, a PIN or a one-time code."""
    return control is not None and (control.password or bool(SECRET_BOX.search(f"{control.name} {control.key}")))


def keeps_its_value(control: Control) -> bool:
    """True for a box whose content the AI is not told, although Ishara may type into it."""
    return is_private(control) or bool(_PERSONAL_NUMBER.search(control.name))


_WORD = (r"otp|one.?time|verification|security code|login code|passcode|code|cvv|cvc|pin|ओटीपी|कोड|पिन|ઓટીપી|કોડ|પિન")
# A PIN code is part of an address in India, and no secret.
_BEFORE = re.compile(rf"(?i)((?<!\w)(?<!pin )(?<!postal )(?<!zip )(?<!area )(?<!error )(?<!course )(?<!subject )(?!pin ?code)(?:{_WORD})(?!\w)\D{{0,24}})(\d[\d \-]{{1,8}}\d)(?!\d)")
_AFTER = re.compile(rf"(?i)(?<!\w)(?:[A-Z]-)?(\d[\d \-]{{2,8}}\d)(?!\d)(?=\D{{0,40}}(?<!\w)(?<!postal )(?<!zip )(?<!area )(?!pin ?code)(?:{_WORD})(?!\w))")
_LONE = re.compile(r"(?<![\d.,:/\-])\d{4,8}(?![\d.,:/\-])")
_AADHAAR = re.compile(r"(?<!\d)[2-9२-९૨-૯]\d{3}[ -]?\d{4}[ -]?\d{4}(?![ -]?\d)")
_PAN = re.compile(r"(?i)(?<!\w)[a-z]{5}\d{4}[a-z](?!\w)")
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_QUERY = re.compile(r"(?i)\b((?:https?://|www\.)[^\s?#]+)[?#]\S+")


def redact(text: str) -> str:
    """Hide card, Aadhaar and PAN numbers, one-time codes, and what follows the "?" in an address."""
    text = _QUERY.sub(r"\1?…", text)
    text = _CARD.sub(lambda m: "[card hidden]" if _is_card(m.group()) else m.group(), text)
    text = _AFTER.sub(HIDDEN, text)
    text = _BEFORE.sub(lambda m: m[1] + HIDDEN, text)
    return _AADHAAR.sub("[Aadhaar hidden]", _PAN.sub("[PAN hidden]", text))


def mentions_a_code(text: str) -> bool:
    return bool(re.search(r"(?i)(?<!\w)(?:otp|one.?time|verification code|security code|login code|passcode|cvv|ओटीपी|ઓટીપી)(?!\w)", text))


def hide_lone_numbers(text: str) -> str:
    """For a screen that speaks of a code: the code itself may stand in an element of its own."""
    return _LONE.sub(HIDDEN, text)


def _is_card(text: str) -> bool:
    """Card numbers contain a check digit, which ordinary long numbers fail."""
    digits = [int(c) for c in text if c.isdigit()]
    total = 0
    for i, digit in enumerate(reversed(digits)):
        doubled = digit * 2 if i % 2 else digit
        total += doubled - 9 if doubled > 9 else doubled
    return len(digits) >= 13 and total % 10 == 0
