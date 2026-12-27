"""Describe the screen to an AI model in words, leaving out what is private."""

from __future__ import annotations

from ..core.match import clean_name, usable
from ..core.private import hide_lone_numbers, is_private, keeps_its_value, mentions_a_code, redact
from ..desktop.base import Control, Snapshot

_MOST_LINES = 160
_LONGEST_NAME, _LONGEST_VALUE = 90, 240


def describe(snapshot: Snapshot) -> str:
    """A list such as: [12] button "Save". Shorter and more exact than a picture."""
    window = snapshot.window
    lines = [f'Window: "{_harmless(window.title)}" ({window.app})' if window else "Nothing is open. This is the desktop."]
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
    if any(mentions_a_code(line) for line in lines):
        # The code may stand in an element of its own. Keep the [numbers] of the controls.
        lines = [line[:line.find("]") + 1] + hide_lone_numbers(line[line.find("]") + 1:]) for line in lines]
    return "\n".join(lines)


def _harmless(text: str) -> str:
    """Words from the screen, without what is private and without signs that could end the list
    or look like an entry of it."""
    return redact(" ".join(text.split())).translate(_SIGNS)


_SIGNS = str.maketrans({"<": "‹", ">": "›", '"': "'", "[": "(", "]": ")"})


def _line(control: Control) -> str | None:
    name = _harmless(clean_name(control.name))[:_LONGEST_NAME]
    if not usable(control):
        return f"    {name}" if control.role in ("text", "status bar", "tooltip") and len(name) > 1 else None
    if not name and control.role not in ("text box", "document", "checkbox", "dropdown"):
        return None
    parts = [f'[{control.id}] {control.role} "{name}"']
    if is_private(control):
        parts.append("(private box, not for you)")
    elif control.value and keeps_its_value(control):
        parts.append("(filled in)")
    elif control.value and control.value != control.name:
        parts.append(f'contains "{_harmless(control.value)[:_LONGEST_VALUE]}"')
    if control.state:
        parts.append(control.state)
    if control.focused:
        parts.append("has the cursor")
    if not control.enabled:
        parts.append("disabled")
    return " ".join(parts)
