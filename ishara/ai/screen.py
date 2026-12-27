"""Describe the screen to an AI model in words, leaving out what is private."""

from __future__ import annotations

import re

from ..core.match import clean_name, usable
from ..desktop.base import Control, Snapshot

_MOST_LINES = 160
_LONGEST_NAME, _LONGEST_VALUE = 90, 240


def describe(snapshot: Snapshot) -> str:
    """A list such as: [12] button "Save". Shorter and more exact than a picture."""
    window = snapshot.window
    lines = [f'Window: "{redact(window.title)}" ({window.app})' if window else "Nothing is open. This is the desktop."]
    said: set[tuple[str, str]] = set()
    count = left_out = 0
    for control in snapshot.controls:
        line = _line(control)
        if line is None:
            continue
        # Text repeated by the control around it adds nothing.
        words = clean_name(control.name)
        if control.role == "text" and ("any", words) in said:
            continue
        said |= {("any", words), (control.role, words)}
        if count >= _MOST_LINES:
            left_out += 1
            continue
        count += 1
        lines.append(line)
    if left_out:
        lines.append(f"({left_out} more not listed. Scroll to see further down.)")
    return "\n".join(lines)


def _line(control: Control) -> str | None:
    name = redact(" ".join(clean_name(control.name).split()))[:_LONGEST_NAME]
    if not usable(control):
        return f"    {name}" if control.role in ("text", "status bar", "tooltip") and len(name) > 1 else None
    if not name and control.role not in ("text box", "document", "checkbox", "dropdown"):
        return None
    parts = [f'[{control.id}] {control.role} "{name}"']
    if control.password:
        parts.append("(password box)")
    elif control.value and control.value != control.name:
        parts.append(f'contains "{redact(" ".join(control.value.split()))[:_LONGEST_VALUE]}"')
    if control.state:
        parts.append(control.state)
    if control.focused:
        parts.append("has the cursor")
    if not control.enabled:
        parts.append("disabled")
    return " ".join(parts)


_PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_AADHAAR = re.compile(r"\b[2-9]\d{3}[ -]\d{4}[ -]\d{4}\b(?![ -]?\d)")
_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
# Not \b here: Python does not count Hindi and Gujarati vowel signs as letters.
_CODE = re.compile(r"(?i)((?<!\w)(?:otp|one.?time|verification code|security code|cvv|pin|passcode|ओटीपी|ઓટીપી|पिन|પિન)(?!\w)\D{0,24})(\d{3,8})(?!\d)")


def redact(text: str) -> str:
    """Hide card, Aadhaar and PAN numbers and one-time codes."""
    text = _CODE.sub(lambda m: m[1] + "•" * len(m[2]), text)
    text = _PAN.sub("[PAN hidden]", text)
    text = _AADHAAR.sub("[Aadhaar hidden]", text)
    return _CARD.sub(lambda m: "[card hidden]" if _is_card(m.group()) else m.group(), text)


def _is_card(text: str) -> bool:
    """Card numbers contain a check digit, which ordinary long numbers fail."""
    digits = [int(c) for c in text if c.isdigit()]
    total = 0
    for i, digit in enumerate(reversed(digits)):
        doubled = digit * 2 if i % 2 else digit
        total += doubled - 9 if doubled > 9 else doubled
    return len(digits) >= 13 and total % 10 == 0
